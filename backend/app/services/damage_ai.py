from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta, timezone
import hashlib
from io import BytesIO
import math
from typing import Any, Dict, List, Optional, Tuple
import uuid

import imagehash
import numpy as np
from PIL import ExifTags, Image

from app.schemas.damage import DamageAssessmentResponse, DamageMethodBreakdown
from app.services.ndvi import get_ndvi_provider
from app.services.payout import calculate_partial_damage_payout

EDITING_SOFTWARE_KEYWORDS = ("photoshop", "gimp", "lightroom", "canva", "snapseed")


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 3)


def _dms_to_decimal(dms: Any, ref: Optional[str]) -> Optional[float]:
    try:
        vals = [float(x) for x in dms]
        if len(vals) != 3:
            return None
        dec = vals[0] + vals[1] / 60.0 + vals[2] / 3600.0
        if ref in ("S", "W"):
            dec = -abs(dec)
        return round(dec, 6)
    except Exception:
        return None


def compute_phash(content: bytes) -> Optional[str]:
    try:
        with Image.open(BytesIO(content)) as img:
            return str(imagehash.phash(img))
    except Exception:
        return None


def extract_image_metadata_and_hash(content: bytes) -> Tuple[str, Dict[str, Any]]:
    sha256 = hashlib.sha256(content).hexdigest()
    exif_dict: Dict[str, Any] = {}
    ph = compute_phash(content)
    if ph:
        exif_dict["phash"] = ph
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
                # Read sub-IFD Exif & GPSInfo cleanly
                try:
                    exif_ifd = raw_exif.get_ifd(ExifTags.IFD.Exif)
                    for k, v in (exif_ifd or {}).items():
                        tname = ExifTags.TAGS.get(k, str(k))
                        if tname in ("DateTimeOriginal", "DateTimeDigitized", "OffsetTimeOriginal"):
                            exif_dict[tname] = str(v)
                except Exception:
                    pass
                try:
                    gps_ifd = raw_exif.get_ifd(ExifTags.IFD.GPSInfo)
                    if gps_ifd:
                        exif_dict["has_gps"] = True
                        gps_named = {ExifTags.GPSTAGS.get(k, str(k)): v for k, v in gps_ifd.items()}
                        lat = _dms_to_decimal(gps_named.get("GPSLatitude"), gps_named.get("GPSLatitudeRef"))
                        lon = _dms_to_decimal(gps_named.get("GPSLongitude"), gps_named.get("GPSLongitudeRef"))
                        if lat is not None and lon is not None:
                            exif_dict["exif_latitude"] = lat
                            exif_dict["exif_longitude"] = lon
                except Exception:
                    if any(ExifTags.TAGS.get(tid) == "GPSInfo" for tid in raw_exif.keys()):
                        exif_dict["has_gps"] = True
    except Exception:
        exif_dict["parse_error"] = True
    return sha256, exif_dict


def analyze_image_evidence(
    content: bytes,
    incident_date: Optional[date] = None,
    submission_time: Optional[datetime] = None,
    farm_lat: Optional[float] = None,
    farm_lon: Optional[float] = None,
    capture_method: str = "gallery",
    capture_lat: Optional[float] = None,
    capture_lon: Optional[float] = None,
    capture_accuracy_m: Optional[float] = None,
    capture_timestamp: Optional[str] = None,
) -> Tuple[str, Optional[str], Dict[str, Any], float]:
    """
    Analyze uploaded claim image for SHA-256, pHash, EXIF consistency, GPS proximity,
    and capture source provenance. Returns (sha256, phash, metadata_dict, graded_exif_mismatch_0_to_1).
    """
    sha256, exif_dict = extract_image_metadata_and_hash(content)
    ph = exif_dict.get("phash") or compute_phash(content)
    flags: List[str] = []
    score = 0.0

    sub_dt = submission_time or datetime.now(timezone.utc)
    exif_dict["capture_method"] = capture_method
    exif_dict["unverified_source"] = capture_method != "camera"
    if capture_lat is not None and capture_lon is not None:
        exif_dict["capture_latitude"] = round(float(capture_lat), 6)
        exif_dict["capture_longitude"] = round(float(capture_lon), 6)
    if capture_accuracy_m is not None:
        exif_dict["capture_accuracy_m"] = round(float(capture_accuracy_m), 1)
    if capture_timestamp:
        exif_dict["capture_timestamp"] = capture_timestamp

    if exif_dict.get("parse_error"):
        flags.append("exif_parse_error")
        score += 0.25

    software = str(exif_dict.get("Software") or "").lower()
    if software and any(kw in software for kw in EDITING_SOFTWARE_KEYWORDS):
        flags.append(f"editing_software_detected:{exif_dict.get('Software')}")
        score += 0.50

    has_meaningful_exif = any(
        k in exif_dict for k in ("Make", "Model", "DateTimeOriginal", "DateTime", "exif_latitude", "has_gps")
    )
    if capture_method == "camera" and not has_meaningful_exif:
        flags.append("missing_exif_on_camera_capture")
        score += 0.30
    elif capture_method != "camera":
        flags.append("unverified_gallery_source")
        score += 0.15

    # Check EXIF timestamp against [incident_date - 2 days, submission_time + 1 hour]
    dt_raw = exif_dict.get("DateTimeOriginal") or exif_dict.get("DateTime")
    if dt_raw and incident_date:
        parsed_dt: Optional[datetime] = None
        for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                parsed_dt = datetime.strptime(str(dt_raw).strip()[:19], fmt).replace(tzinfo=timezone.utc)
                break
            except ValueError:
                continue
        if parsed_dt is not None:
            min_allowed = datetime.combine(incident_date - timedelta(days=2), datetime.min.time(), tzinfo=timezone.utc)
            max_allowed = sub_dt + timedelta(hours=1)
            if parsed_dt < min_allowed or parsed_dt > max_allowed:
                flags.append("photo_timestamp_outside_window")
                score += 0.45

    # Check EXIF GPS > 1 km from registered farm pin
    exif_lat = exif_dict.get("exif_latitude")
    exif_lon = exif_dict.get("exif_longitude")
    if exif_lat is not None and exif_lon is not None and farm_lat is not None and farm_lon is not None:
        dist_km = _haversine_km(float(farm_lat), float(farm_lon), float(exif_lat), float(exif_lon))
        exif_dict["exif_distance_km"] = dist_km
        if dist_km > 1.0:
            flags.append(f"exif_gps_far_from_farm:{dist_km}km")
            score += 0.45

    graded_score = round(min(1.0, score), 3)
    exif_dict["exif_flags"] = flags
    exif_dict["exif_mismatch_score"] = graded_score
    return sha256, ph, exif_dict, graded_score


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
    remaining_sum_insured: Optional[float] = None,
    deductible_scope: str = "PER_POLICY",
    deductible_already_applied: bool = False,
    incident_date: Optional[date] = None,
) -> DamageAssessmentResponse:
    estimator = GreenPixelVegetationEstimator()
    img_metrics = estimator.analyze_images(image_bytes_list)

    ndvi_provider = get_ndvi_provider()
    ndvi_data = ndvi_provider.get_ndvi_analysis(
        latitude=latitude,
        longitude=longitude,
        crop_type=crop_type,
        incident_date=incident_date,
    )
    ndvi_is_simulated = bool(ndvi_data.get("is_simulated", True))
    ndvi_source = str(ndvi_data.get("source") or "SIMULATED (demo)")
    ndvi_damage_pct = round(min(95.0, max(5.0, ndvi_data["ndvi_drop_pct"] * 1.25)), 2)

    raw_sev = weather_snapshot.get("severity_score")
    weather_verified = raw_sev is not None and weather_snapshot.get("source") != "unavailable"
    weather_severity: Optional[float] = float(raw_sev) if weather_verified else None
    weather_damage_pct: Optional[float] = (
        round(min(95.0, max(5.0, weather_severity * 88.0)), 2) if weather_severity is not None else None
    )

    has_images = img_metrics["images_analyzed"] > 0

    if ndvi_is_simulated:
        # Exclude simulated NDVI from official damage calculation
        if has_images and weather_verified and weather_damage_pct is not None:
            weights = {"image_analysis": 0.65, "ndvi_satellite": 0.0, "weather_severity": 0.35}
            estimated_damage = 0.65 * img_metrics["image_damage_pct"] + 0.35 * weather_damage_pct
            confidence = 0.80
        elif has_images:
            weights = {"image_analysis": 1.0, "ndvi_satellite": 0.0, "weather_severity": 0.0}
            estimated_damage = img_metrics["image_damage_pct"]
            confidence = 0.68
        elif weather_verified and weather_damage_pct is not None:
            weights = {"image_analysis": 0.0, "ndvi_satellite": 0.0, "weather_severity": 1.0}
            estimated_damage = weather_damage_pct
            confidence = 0.58
        else:
            weights = {"image_analysis": 0.0, "ndvi_satellite": 0.0, "weather_severity": 0.0}
            estimated_damage = float(claimed_damage_pct if claimed_damage_pct is not None else 0.0)
            confidence = 0.35
    else:
        if has_images and weather_verified and weather_damage_pct is not None:
            weights = {"image_analysis": 0.45, "ndvi_satellite": 0.30, "weather_severity": 0.25}
            estimated_damage = (
                0.45 * img_metrics["image_damage_pct"]
                + 0.30 * ndvi_damage_pct
                + 0.25 * weather_damage_pct
            )
            confidence = 0.88
        elif has_images:
            weights = {"image_analysis": 0.60, "ndvi_satellite": 0.40, "weather_severity": 0.0}
            estimated_damage = 0.60 * img_metrics["image_damage_pct"] + 0.40 * ndvi_damage_pct
            confidence = 0.78
        elif weather_verified and weather_damage_pct is not None:
            weights = {"image_analysis": 0.0, "ndvi_satellite": 0.55, "weather_severity": 0.45}
            estimated_damage = 0.55 * ndvi_damage_pct + 0.45 * weather_damage_pct
            confidence = 0.72
        else:
            weights = {"image_analysis": 0.0, "ndvi_satellite": 1.0, "weather_severity": 0.0}
            estimated_damage = ndvi_damage_pct
            confidence = 0.62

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
            remaining_sum_insured=remaining_sum_insured,
            deductible_scope=deductible_scope,
            deductible_already_applied=deductible_already_applied,
            confidence=confidence,
        )

    sim_note = " Simulated NDVI excluded from calculation." if ndvi_is_simulated else ""
    wx_note = "" if weather_verified else " Weather telemetry unverified."
    recommendation_note = (
        f"CropLoss Intelligence estimates {estimated_damage:.1f}% crop damage ({severity_band})."
        f"{sim_note}{wx_note} Indicative only; final approval rests with the Insurer Officer."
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
            ndvi_source=ndvi_source,
            ndvi_is_simulated=ndvi_is_simulated,
            weather_severity_score=weather_severity,
            weather_damage_pct=weather_damage_pct,
            weather_verified=weather_verified,
            weights=weights,
        ),
        weather_summary=weather_snapshot,
        ndvi_source=ndvi_source,
        ndvi_is_simulated=ndvi_is_simulated,
        weather_verified=weather_verified,
        payout_estimate=payout_estimate,
        recommendation_note=recommendation_note,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
