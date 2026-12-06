from app.schemas.fraud import FraudFeatureInput
from app.services.fraud_ml import get_fraud_engine


def test_genuine_claim_scores_low_risk():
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
            exif_mismatch=0,
        )
    )
    assert res.risk_score < 35.0
    assert res.risk_level in ("LOW", "MEDIUM")
    assert len(res.top_factors) >= 1


def test_suspicious_claim_scores_high_or_critical():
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
            exif_mismatch=1,
        )
    )
    assert res.risk_score >= 70.0
    assert res.risk_level in ("HIGH", "CRITICAL")
    features = {f.feature for f in res.top_factors}
    assert "duplicate_image_match" in features
