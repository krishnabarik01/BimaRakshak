from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class DamageMethodBreakdown(BaseModel):
    image_damage_pct: float
    green_pixel_ratio: float
    excess_green_index: float
    ndvi_score: Optional[float] = None
    ndvi_damage_pct: Optional[float] = None
    ndvi_source: str = "SIMULATED (demo)"
    ndvi_is_simulated: bool = True
    weather_severity_score: Optional[float] = None
    weather_damage_pct: Optional[float] = None
    weather_verified: bool = True
    weights: Dict[str, float]


class PayoutCalculationResponse(BaseModel):
    eligible: bool
    reason: str
    sum_insured: float
    assessed_damage_pct: float
    min_damage_threshold_pct: float
    deductible_pct: float
    policy_factor: float
    gross_payout: float
    deductible_amount: float
    net_payout: float
    remaining_sum_insured: Optional[float] = None
    deductible_applied: bool = True
    capped_by_remaining: bool = False
    indicative_min_payout: Optional[float] = None
    indicative_max_payout: Optional[float] = None


class DamageAssessmentResponse(BaseModel):
    assessment_id: str
    estimated_damage_pct: float
    confidence: float
    severity_band: str
    breakdown: DamageMethodBreakdown
    weather_summary: Dict[str, Any]
    ndvi_source: str = "SIMULATED (demo)"
    ndvi_is_simulated: bool = True
    weather_verified: bool = True
    payout_estimate: Optional[PayoutCalculationResponse] = None
    recommendation_note: str
    generated_at: str


class PayoutSimulateRequest(BaseModel):
    sum_insured: float = Field(..., gt=0)
    assessed_damage_pct: float = Field(..., ge=0, le=100)
    min_damage_threshold_pct: float = Field(default=15.0, ge=0, le=90)
    deductible_pct: float = Field(default=5.0, ge=0, le=50)
    policy_factor: float = Field(default=1.0, gt=0, le=2.0)
    remaining_sum_insured: Optional[float] = Field(default=None, ge=0)
    deductible_scope: str = Field(default="PER_POLICY", pattern="^(PER_POLICY|PER_CLAIM)$")
    deductible_already_applied: bool = False
