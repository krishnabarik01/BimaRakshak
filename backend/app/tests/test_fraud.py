import json
from pathlib import Path
from app.schemas.fraud import FraudFeatureInput
from app.services.fraud_ml import FEATURE_COLUMNS, get_fraud_engine


def test_genuine_claim_scores_low_risk_with_shap():
    engine = get_fraud_engine()
    res = engine.score(
        FraudFeatureInput(
            claim_amount_ratio=0.40,
            claimed_damage_pct=42.0,
            weather_severity_score=0.78,
            days_since_policy_start=65,
            prior_claims_count=0,
            duplicate_image_match=0,
            location_distance_km=0.3,
            multi_insurer_overlap=0,
            village_cluster_claim_rate=0.12,
            exif_mismatch=0.0,
        )
    )
    assert res.risk_score < 35.0
    assert res.risk_level in ("LOW", "MEDIUM")
    assert len(res.hard_rule_flags) == 0
    assert len(res.model_contributions) >= 3
    assert "synthetic data" in res.model_notice.lower()


def test_suspicious_claim_separates_hard_rules_and_shap():
    engine = get_fraud_engine()
    res = engine.score(
        FraudFeatureInput(
            claim_amount_ratio=0.95,
            claimed_damage_pct=90.0,
            weather_severity_score=0.15,
            days_since_policy_start=5,
            prior_claims_count=4,
            duplicate_image_match=1,
            location_distance_km=28.0,
            multi_insurer_overlap=1,
            village_cluster_claim_rate=0.82,
            exif_mismatch=0.8,
        )
    )
    assert res.risk_score >= 70.0
    assert res.risk_level in ("HIGH", "CRITICAL")
    hard_feats = {f.feature for f in res.hard_rule_flags}
    assert {"duplicate_image_match", "multi_insurer_overlap", "location_distance_km"} <= hard_feats
    assert len(res.model_contributions) >= 3
    assert any(c.impact_score > 0 for c in res.model_contributions)


def test_feature_meta_has_cv_metrics_and_nonzero_importances():
    meta_path = Path(__file__).resolve().parents[1] / "ml" / "artifacts" / "feature_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert 0.80 <= meta["cv_metrics"]["roc_auc_mean"] <= 0.96
    assert meta["calibration_method"] == "isotonic"
    for col in FEATURE_COLUMNS:
        assert meta["feature_importances"].get(col, 0.0) > 0.0
