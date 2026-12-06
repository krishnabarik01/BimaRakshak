from abc import ABC, abstractmethod
from datetime import datetime, timezone
import hashlib
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple
import uuid

import numpy as np
from PIL import ExifTags, Image

from app.schemas.damage import DamageAssessmentResponse, DamageMethodBreakdown
from app.services.ndvi import get_ndvi_provider
from app.services.payout import calculate_partial_damage_payout


def extract_image_metadata_and_hash(content: bytes) -> Tuple[str, Dict[str, Any]]:
    sha256 = hashlib.sha256(content).hexdigest()
    exif_dict: Dict[str, Any] = {}
    try:
        with Image.open(BytesIO(content)) as img:
            exif_dict["width"] = img.width
            exif_dict["height"] = img.height
            exif_dict["format"] = img.format
            raw_exif = img.getexif()
            if raw_exif:
                for tag_id, value in raw_exif.items():
                    tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                    if tag_name in ("Make", "Model", "DateTime", "DateTimeOriginal", "Software"):
                        exif_dict[tag_name] = str(value)
                    elif tag_name == "GPSInfo":
                        exif_dict["has_gps"] = True
    except Exception:
        exif_dict["parse_error"] = True
    return sha256, exif_dict


class DamageEstimatorInterface(ABC):
    @abstractmethod
    def analyze_images(self, image_bytes_list: List[bytes]) -> Dict[str, Any]:
        """Return image_damage_pct, green_pixel_ratio, and excess_green_index."""


class GreenPixelVegetationEstimator(DamageEstimatorInterface):
    """
    Heuristic computer-vision crop damage estimator using RGB vegetation indices:
    - Green Pixel Ratio: fraction of pixels where G dominates R and B.
    - Excess Green Index (ExG = 2*G - R - B normalized): detects healthy canopy vs. bare/damaged/yellowed soil.
    Structured behind DamageEstimatorInterface for drop-in CNN replacement.
    """

    def analyze_images(self, image_bytes_list: List[bytes]) -> Dict[str, Any]:
        if not image_bytes_list:
            return {
                "image_damage_pct": 0.0,
                "green_pixel_ratio": 0.0,
                "excess_green_index": 0.0,
                "images_analyzed": 0,
            }

        ratios: List[float] = []
        exg_scores: List[float] = []

        for raw in image_bytes_list:
            try:
                with Image.open(BytesIO(raw)) as img:
                    rgb = img.convert("RGB").resize((256, 256))
                    arr = np.asarray(rgb, dtype=np.float32) / 255.0
                    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

                    exg = 2.0 * g - r - b
                    green_mask = (g > r + 0.03) & (g > b + 0.02) & (exg > 0.05)
                    green_ratio = float(np.mean(green_mask))
                    mean_exg = float(np.mean(np.clip(exg, -1.0, 1.0)))

                    ratios.append(green_ratio)
                    exg_scores.append(mean_exg)
            except Exception:
                continue

        if not ratios:
            return {
                "image_damage_pct": 35.0,
                "green_pixel_ratio": 0.35,
                "excess_green_index": 0.05,
                "images_analyzed": 0,
            }

        avg_green = float(np.mean(ratios))
        avg_exg = float(np.mean(exg_scores))

        # Healthy dense crop typically has green_pixel_ratio >= 0.55
        canopy_health = min(1.0, max(0.0, avg_green / 0.62))
        image_damage_pct = round((1.0 - canopy_health) * 100.0, 2)

        return {
            "image_damage_pct": max(5.0, min(96.0, image_damage_pct)),
            "green_pixel_ratio": round(avg_green, 4),
            "excess_green_index": round(avg_exg, 4),
            "images_analyzed": len(ratios),
        }


def run_multimodal_damage_assessment(
    image_bytes_list: List[bytes],
    latitude: float,
    longitude: float,
    crop_type: str,
    weather_snapshot: Dict[str, Any],
    claimed_damage_pct: Optional[float] = None,
    sum_insured: Optional[float] = None,
    min_damage_threshold_pct: float = 15.0,
    deductible_pct: float = 5.0,
    policy_factor: float = 1.0,
) -> DamageAssessmentResponse:
    estimator = GreenPixelVegetationEstimator()
    img_metrics = estimator.analyze_images(image_bytes_list)

    ndvi_provider = get_ndvi_provider()
    ndvi_data = ndvi_provider.get_ndvi_analysis(
        latitude=latitude,
        longitude=longitude,
        crop_type=crop_type,
        claimed_damage_pct=claimed_damage_pct or img_metrics["image_damage_pct"],
    )

    weather_severity = float(weather_snapshot.get("severity_score", 0.45))
    weather_damage_pct = round(weather_severity * 100.0, 2)
    ndvi_damage_pct = round(min(98.0, float(ndvi_data["ndvi_drop_pct"]) * 1.15), 2)

    has_images = img_metrics["images_analyzed"] > 0
    if has_images:
        weights = {"image_analysis": 0.50, "ndvi_satellite": 0.30, "weather_severity": 0.20}
        estimated_damage = (
            weights["image_analysis"] * img_metrics["image_damage_pct"]
            + weights["ndvi_satellite"] * ndvi_damage_pct
            + weights["weather_severity"] * weather_damage_pct
        )
        confidence = 0.86
    else:
        weights = {"image_analysis": 0.0, "ndvi_satellite": 0.60, "weather_severity": 0.40}
        estimated_damage = (
            weights["ndvi_satellite"] * ndvi_damage_pct
            + weights["weather_severity"] * weather_damage_pct
        )
        confidence = 0.72

    estimated_damage = round(max(0.0, min(100.0, estimated_damage)), 2)

    if estimated_damage >= 70:
        severity_band = "CATASTROPHIC"
    elif estimated_damage >= 45:
        severity_band = "SEVERE"
    elif estimated_damage >= 20:
        severity_band = "MODERATE"
    else:
        severity_band = "LOW"

    payout_estimate = None
    if sum_insured is not None and sum_insured > 0:
        payout_estimate = calculate_partial_damage_payout(
            sum_insured=sum_insured,
            assessed_damage_pct=estimated_damage,
            min_damage_threshold_pct=min_damage_threshold_pct,
            deductible_pct=deductible_pct,
            policy_factor=policy_factor,
        )

    recommendation_note = (
        f"AI assessment estimates {estimated_damage:.1f}% crop damage ({severity_band}). "
        f"Final approval remains with the authorized Insurer Officer."
    )

    return DamageAssessmentResponse(
        assessment_id=f"DMG-{uuid.uuid4().hex[:10].upper()}",
        estimated_damage_pct=estimated_damage,
        confidence=round(confidence, 2),
        severity_band=severity_band,
        breakdown=DamageMethodBreakdown(
            image_damage_pct=img_metrics["image_damage_pct"],
            green_pixel_ratio=img_metrics["green_pixel_ratio"],
            excess_green_index=img_metrics["excess_green_index"],
            ndvi_score=ndvi_data["observed_ndvi"],
            ndvi_damage_pct=ndvi_damage_pct,
            weather_severity_score=weather_severity,
            weather_damage_pct=weather_damage_pct,
            weights=weights,
        ),
        weather_summary=weather_snapshot,
        payout_estimate=payout_estimate,
        recommendation_note=recommendation_note,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
