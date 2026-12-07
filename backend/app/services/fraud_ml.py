import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import joblib
import numpy as np
import shap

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
    "weather_adjusted_cluster_rate",
    "exif_mismatch",
    "shared_identity_count",
]

FEATURE_LABELS = {
    "claim_amount_ratio": "Claim Amount vs. Cover Ratio",
    "claimed_damage_pct": "Claimed Crop Damage %",
    "weather_severity_score": "Weather Severity Alignment",
    "days_since_policy_start": "Claim Timing After Policy Start",
    "prior_claims_count": "Prior Claims Frequency",
    "duplicate_image_match": "Duplicate Evidence Image Hash",
    "location_distance_km": "GPS Distance From Farm Pin",
    "multi_insurer_overlap": "Multi-Insurer Plot Overlap",
    "village_cluster_claim_rate": "Village Cluster Claim Rate",
    "weather_adjusted_cluster_rate": "Unexplained Cluster Rate (Weather-Adj)",
    "exif_mismatch": "Image EXIF Metadata Score",
    "shared_identity_count": "Shared Phone / Bank Identity",
}


class FraudDetectionEngine:
    def __init__(self, artifacts_dir: Optional[str] = None) -> None:
        base_dir = Path(artifacts_dir or settings.ML_ARTIFACTS_DIR)
        if not base_dir.is_absolute():
            base_dir = Path(__file__).resolve().parents[2] / (artifacts_dir or settings.ML_ARTIFACTS_DIR)
        self.artifacts_dir = base_dir
        self.xgb_model = None
        self.xgb_calibrated = None
        self.iso_model = None
        self.scaler = None
        self.explainer = None
        self.feature_importances: Dict[str, float] = {}
        self.meta: Dict[str, Any] = {}
        self._load_models()

    def _load_models(self) -> None:
        xgb_path = self.artifacts_dir / "xgb_fraud_model.joblib"
        cal_path = self.artifacts_dir / "xgb_calibrated_model.joblib"
        iso_path = self.artifacts_dir / "iso_forest_model.joblib"
        scaler_path = self.artifacts_dir / "scaler.joblib"
        meta_path = self.artifacts_dir / "feature_meta.json"

        if xgb_path.exists() and iso_path.exists() and scaler_path.exists():
            self.xgb_model = joblib.load(xgb_path)
            self.xgb_calibrated = joblib.load(cal_path) if cal_path.exists() else None
            self.iso_model = joblib.load(iso_path)
            self.scaler = joblib.load(scaler_path)
            self.explainer = shap.TreeExplainer(self.xgb_model)
            if meta_path.exists():
                self.meta = json.loads(meta_path.read_text(encoding="utf-8"))
                self.feature_importances = self.meta.get("feature_importances", {})

    def _build_hard_rule_flags(self, features: FraudFeatureInput) -> List[FraudReason]:
        flags: List[FraudReason] = []
        if features.duplicate_image_match >= 1:
            flags.append(
                FraudReason(
                    feature="duplicate_image_match",
                    label=FEATURE_LABELS["duplicate_image_match"],
                    impact_score=30.0,
                    direction="HARD_RULE",
                    explanation="Uploaded photo matches an existing claim photo hash (exact SHA-256 or near-duplicate pHash).",
                )
            )
        if features.multi_insurer_overlap >= 1:
            flags.append(
                FraudReason(
                    feature="multi_insurer_overlap",
                    label=FEATURE_LABELS["multi_insurer_overlap"],
                    impact_score=26.0,
                    direction="HARD_RULE",
                    explanation="Same plot holds active policies across multiple insurers simultaneously.",
                )
            )
        if features.location_distance_km > 5.0:
            flags.append(
                FraudReason(
                    feature="location_distance_km",
                    label=FEATURE_LABELS["location_distance_km"],
                    impact_score=min(28.0, round(features.location_distance_km * 1.1, 1)),
                    direction="HARD_RULE",
                    explanation=f"Reported/capture GPS is {features.location_distance_km:.1f} km from the registered farm pin (> 5 km).",
                )
            )
        if features.shared_identity_count >= 1:
            flags.append(
                FraudReason(
                    feature="shared_identity_count",
                    label=FEATURE_LABELS["shared_identity_count"],
                    impact_score=min(24.0, 12.0 * features.shared_identity_count),
                    direction="HARD_RULE",
                    explanation=f"Identity phone/bank reference shared with {features.shared_identity_count} other farmer account(s).",
                )
            )
        if features.weather_severity_score is None:
            flags.append(
                FraudReason(
                    feature="weather_unverified",
                    label="Weather Unverified",
                    impact_score=0.0,
                    direction="HARD_RULE",
                    explanation="Live/archive weather telemetry unavailable; weather signal treated as neutral.",
                )
            )
        return flags

    def _build_model_contributions(
        self,
        scaled_vector: np.ndarray,
        feature_values: Dict[str, Any],
    ) -> List[FraudReason]:
        if self.explainer is not None:
            raw_shap = self.explainer.shap_values(scaled_vector)
            arr = np.asarray(raw_shap, dtype=float)
            if arr.ndim == 3:
                vals = arr[0, :, 1]
            elif arr.ndim == 2:
                vals = arr[0]
            else:
                vals = arr.reshape(-1)

            contribs: List[FraudReason] = []
            for col, sv in zip(FEATURE_COLUMNS, vals):
                if col == "weather_severity_score" and feature_values.get("weather_severity_score") is None:
                    continue
                signed = round(float(sv), 4)
                val_disp = feature_values.get(col)
                direction = "INCREASES_RISK" if signed >= 0 else "DECREASES_RISK"
                sign_prefix = "+" if signed >= 0 else ""
                contribs.append(
                    FraudReason(
                        feature=col,
                        label=FEATURE_LABELS.get(col, col),
                        impact_score=signed,
                        direction=direction,
                        explanation=f"SHAP impact {sign_prefix}{signed:.3f} (observed value: {val_disp}).",
                    )
                )
            contribs.sort(key=lambda r: abs(r.impact_score), reverse=True)
            return contribs[:6]

        # Fallback if model artifacts have not been trained yet
        return [
            FraudReason(
                feature="claim_amount_ratio",
                label=FEATURE_LABELS["claim_amount_ratio"],
                impact_score=round(float(feature_values["claim_amount_ratio"]) * 0.5, 4),
                direction="INCREASES_RISK",
                explanation=f"Fallback contribution (value: {feature_values['claim_amount_ratio']}).",
            )
        ]

    def score(self, features: FraudFeatureInput) -> FraudScoreResponse:
        feature_dict = features.model_dump()
        # Neutralize missing weather rather than fabricating telemetry
        model_dict = dict(feature_dict)
        if model_dict["weather_severity_score"] is None:
            model_dict["weather_severity_score"] = 0.50

        vector = np.array(
            [[float(model_dict[col]) for col in FEATURE_COLUMNS]],
            dtype=np.float32,
        )

        if self.xgb_model is not None and self.iso_model is not None and self.scaler is not None:
            scaled = self.scaler.transform(vector)
            if self.xgb_calibrated is not None:
                xgb_prob = float(self.xgb_calibrated.predict_proba(scaled)[0][1])
            else:
                xgb_prob = float(self.xgb_model.predict_proba(scaled)[0][1])
            raw_iso = float(self.iso_model.decision_function(scaled)[0])
            iso_anomaly = float(np.clip(0.5 - raw_iso * 1.8, 0.0, 1.0))
        else:
            scaled = vector
            xgb_prob = min(
                0.95,
                0.15 * float(model_dict["claim_amount_ratio"])
                + 0.35 * float(model_dict["duplicate_image_match"])
                + 0.25 * float(model_dict["multi_insurer_overlap"])
                + (0.20 if float(model_dict["location_distance_km"]) > 8 else 0.0)
                + (0.18 if int(model_dict["days_since_policy_start"]) < 15 else 0.0),
            )
            iso_anomaly = min(0.95, xgb_prob * 0.9)

        raw_score = (0.74 * xgb_prob + 0.26 * iso_anomaly) * 100.0
        # Hard guardrails only for verified hard anomalies
        if features.duplicate_image_match >= 1:
            raw_score = max(raw_score, 74.0)
        if features.multi_insurer_overlap >= 1 and features.location_distance_km > 5:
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

        hard_rule_flags = self._build_hard_rule_flags(features)
        model_contributions = self._build_model_contributions(scaled, feature_dict)
        top_factors = (hard_rule_flags + model_contributions)[:6]

        return FraudScoreResponse(
            risk_score=risk_score,
            risk_level=risk_level,
            xgb_probability=round(xgb_prob, 4),
            isolation_anomaly_score=round(iso_anomaly, 4),
            hard_rule_flags=hard_rule_flags,
            model_contributions=model_contributions,
            top_factors=top_factors,
            recommendation=rec,
            model_notice="Prototype model trained on synthetic data. Advisory only.",
        )


_engine_singleton: Optional[FraudDetectionEngine] = None


def get_fraud_engine() -> FraudDetectionEngine:
    global _engine_singleton
    if _engine_singleton is None:
        _engine_singleton = FraudDetectionEngine()
    return _engine_singleton
