from typing import List, Optional
from pydantic import BaseModel, Field


class FraudFeatureInput(BaseModel):
    claim_amount_ratio: float = Field(..., ge=0, le=2.0, description="claimed_amount / remaining_sum_insured")
    claimed_damage_pct: float = Field(..., ge=0, le=100)
    weather_severity_score: Optional[float] = Field(default=None, ge=0, le=1.0)
    days_since_policy_start: int = Field(..., ge=0, le=365)
    prior_claims_count: int = Field(default=0, ge=0, le=50)
    duplicate_image_match: int = Field(default=0, ge=0, le=1)
    location_distance_km: float = Field(default=0.0, ge=0, le=500)
    multi_insurer_overlap: int = Field(default=0, ge=0, le=1)
    village_cluster_claim_rate: float = Field(default=0.1, ge=0, le=1.0)
    weather_adjusted_cluster_rate: float = Field(default=0.05, ge=0, le=1.0)
    exif_mismatch: float = Field(default=0.0, ge=0, le=1.0)
    shared_identity_count: int = Field(default=0, ge=0, le=50)


class FraudReason(BaseModel):
    feature: str
    label: str
    impact_score: float
    direction: str
    explanation: str


class FraudScoreResponse(BaseModel):
    risk_score: float
    risk_level: str
    xgb_probability: float
    isolation_anomaly_score: float
    hard_rule_flags: List[FraudReason] = Field(default_factory=list)
    model_contributions: List[FraudReason] = Field(default_factory=list)
    top_factors: List[FraudReason] = Field(default_factory=list)
    recommendation: str
    model_notice: str = "Prototype model trained on synthetic data. Advisory only."
