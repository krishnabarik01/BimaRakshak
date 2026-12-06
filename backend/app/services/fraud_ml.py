import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import joblib
import numpy as np

from app.core.config import get_settings
from app.schemas.fraud import FraudFeatureInput, FraudReason, FraudScoreResponse

settings = get_settings()

FEATURE_COLUMNS = [
    "claim_amount_ratio",
    "claimed_damage_pct",
    "weather_severity_score",
    "days_since_policy_start",
    "prior_claims_count",
    "duplicate_image_match",
    "location_distance_km",
    "multi_insurer_overlap",
    "village_cluster_claim_rate",
    "exif_mismatch",
]

FEATURE_LABELS = {
    "claim_amount_ratio": "Claim Amount vs. Sum Insured Ratio",
    "claimed_damage_pct": "Claimed Crop Damage %",
    "weather_severity_score": "Weather Severity Alignment",
    "days_since_policy_start": "Claim Timing After Policy Start",
    "prior_claims_count": "Prior Claims Frequency",
    "duplicate_image_match": "Duplicate Evidence Image Hash",
    "location_distance_km": "GPS Distance From Registered Farm",
    "multi_insurer_overlap": "Multi-Insurer Policy Overlap",
    "village_cluster_claim_rate": "Village Cluster Claim Spike",
    "exif_mismatch": "Image EXIF Metadata Mismatch",
}


class FraudDetectionEngine:
    def __init__(self, artifacts_dir: Optional[str] = None) -> None:
        base_dir = Path(artifacts_dir or settings.ML_ARTIFACTS_DIR)
        if not base_dir.is_absolute():
            base_dir = Path(__file__).resolve().parents[2] / (artifacts_dir or settings.ML_ARTIFACTS_DIR)
        self.artifacts_dir = base_dir
        self.xgb_model = None
        self.iso_model = None
        self.scaler = None
        self.feature_importances: Dict[str, float] = {}
        self._load_models()

    def _load_models(self) -> None:
        xgb_path = self.artifacts_dir / "xgb_fraud_model.joblib"
        iso_path = self.artifacts_dir / "iso_forest_model.joblib"
        scaler_path = self.artifacts_dir / "scaler.joblib"
        meta_path = self.artifacts_dir / "feature_meta.json"

        if xgb_path.exists() and iso_path.exists() and scaler_path.exists():
            self.xgb_model = joblib.load(xgb_path)
            self.iso_model = joblib.load(iso_path)
            self.scaler = joblib.load(scaler_path)
            if meta_path.exists():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                self.feature_importances = meta.get("feature_importances", {})

    def _build_explanations(self, features: FraudFeatureInput) -> List[FraudReason]:
        reasons: List[FraudReason] = []
        vals = features.model_dump()

        # Compute instance-level risk signal * feature importance
        rules = [
            (
                "duplicate_image_match",
                vals["duplicate_image_match"] == 1,
                0.95,
                "HIGH_RISK",
                "Uploaded photo SHA-256 hash matches an existing claim in the system.",
            ),
            (
                "multi_insurer_overlap",
                vals["multi_insurer_overlap"] == 1,
                0.88,
                "HIGH_RISK",
                "Same farm plot holds active policies across multiple insurers simultaneously.",
            ),
            (
                "location_distance_km",
                vals["location_distance_km"] > 5.0,
                min(0.95, vals["location_distance_km"] / 35.0),
                "HIGH_RISK",
                f"Claim GPS coordinates are {vals['location_distance_km']:.1f} km away from registered farm pin.",
            ),
            (
                "weather_severity_score",
                vals["claimed_damage_pct"] > 50 and vals["weather_severity_score"] < 0.30,
                0.82,
                "HIGH_RISK",
                (
                    f"High claimed damage ({vals['claimed_damage_pct']:.0f}%) conflicts with mild "
                    f"meteorological severity ({vals['weather_severity_score']:.2f})."
                ),
            ),
            (
                "days_since_policy_start",
                vals["days_since_policy_start"] <= 14,
                0.76,
                "HIGH_RISK",
                f"Claim filed only {vals['days_since_policy_start']} days after policy inception.",
            ),
            (
                "claim_amount_ratio",
                vals["claim_amount_ratio"] >= 0.85,
                min(0.90, vals["claim_amount_ratio"]),
                "HIGH_RISK",
                f"Claimed amount is {vals['claim_amount_ratio'] * 100:.0f}% of total sum insured.",
            ),
            (
                "prior_claims_count",
                vals["prior_claims_count"] >= 3,
                min(0.85, vals["prior_claims_count"] / 6.0),
                "HIGH_RISK",
                f"Farmer/farm has {vals['prior_claims_count']} prior claims in recent cycles.",
            ),
            (
                "village_cluster_claim_rate",
                vals["village_cluster_claim_rate"] >= 0.45,
                vals["village_cluster_claim_rate"],
                "MEDIUM_RISK",
                f"Elevated village cluster claim rate ({vals['village_cluster_claim_rate'] * 100:.0f}%).",
            ),
            (
                "exif_mismatch",
                vals["exif_mismatch"] == 1,
                0.70,
                "MEDIUM_RISK",
                "Image EXIF timestamp or device metadata shows potential inconsistency.",
            ),
        ]

        for feat, triggered, raw_signal, direction, text in rules:
            imp = float(self.feature_importances.get(feat, 0.10))
            if triggered:
                impact = round(min(35.0, (raw_signal * (0.6 + imp)) * 28.0), 1)
                reasons.append(
                    FraudReason(
                        feature=feat,
                        label=FEATURE_LABELS[feat],
                        impact_score=impact,
                        direction=direction,
                        explanation=text,
                    )
                )

        if not reasons:
            reasons.append(
                FraudReason(
                    feature="weather_severity_score",
                    label="Weather & Location Consistency",
                    impact_score=4.5,
                    direction="LOW_RISK",
                    explanation="Farm GPS coordinates, weather severity, and evidence hashes appear consistent.",
                )
            )

        reasons.sort(key=lambda r: r.impact_score, reverse=True)
        return reasons[:5]

    def score(self, features: FraudFeatureInput) -> FraudScoreResponse:
        vector = np.array(
            [[getattr(features, col) for col in FEATURE_COLUMNS]],
            dtype=np.float32,
        )

        if self.xgb_model is not None and self.iso_model is not None and self.scaler is not None:
            scaled = self.scaler.transform(vector)
            xgb_prob = float(self.xgb_model.predict_proba(scaled)[0][1])
            # IsolationForest decision_function: negative => anomaly, positive => inlier
            raw_iso = float(self.iso_model.decision_function(scaled)[0])
            iso_anomaly = float(np.clip(0.5 - raw_iso * 1.8, 0.0, 1.0))
        else:
            # Deterministic fallback if model artifacts are absent
            xgb_prob = min(
                0.98,
                0.15 * features.claim_amount_ratio
                + 0.35 * features.duplicate_image_match
                + 0.25 * features.multi_insurer_overlap
                + (0.20 if features.location_distance_km > 8 else 0.0)
                + (0.18 if features.days_since_policy_start < 15 else 0.0),
            )
            iso_anomaly = min(0.95, xgb_prob * 0.9)

        raw_score = (0.72 * xgb_prob + 0.28 * iso_anomaly) * 100.0
        # Guardrails for hard fraud indicators
        if features.duplicate_image_match == 1:
            raw_score = max(raw_score, 74.0)
        if features.multi_insurer_overlap == 1 and features.location_distance_km > 5:
            raw_score = max(raw_score, 78.0)

        risk_score = round(max(1.0, min(99.0, raw_score)), 2)

        if risk_score >= 80:
            risk_level = "CRITICAL"
            rec = "Hold settlement and assign mandatory field investigation before any officer decision."
        elif risk_score >= 60:
            risk_level = "HIGH"
            rec = "Flag for senior officer review and investigator verification of plot & evidence."
        elif risk_score >= 30:
            risk_level = "MEDIUM"
            rec = "Standard officer verification advised; check weather and EXIF alignment."
        else:
            risk_level = "LOW"
            rec = "Low anomaly signal. Eligible for fast-track human officer review."

        return FraudScoreResponse(
            risk_score=risk_score,
            risk_level=risk_level,
            xgb_probability=round(xgb_prob, 4),
            isolation_anomaly_score=round(iso_anomaly, 4),
            top_factors=self._build_explanations(features),
            recommendation=rec,
        )


_engine_singleton: Optional[FraudDetectionEngine] = None


def get_fraud_engine() -> FraudDetectionEngine:
    global _engine_singleton
    if _engine_singleton is None:
        _engine_singleton = FraudDetectionEngine()
    return _engine_singleton
