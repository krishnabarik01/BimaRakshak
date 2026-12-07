from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, Field


class ClaimEvidenceOut(BaseModel):
    id: UUID
    claim_id: UUID
    file_name: str
    file_type: str
    file_url: str
    sha256_hash: str
    phash: Optional[str] = None
    is_duplicate_hash: bool
    exif_metadata: Dict[str, Any] = Field(default_factory=dict)
    green_pixel_ratio: Optional[Decimal] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ClaimHistoryOut(BaseModel):
    id: UUID
    from_status: Optional[str] = None
    to_status: str
    changed_by: Optional[UUID] = None
    note: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ClaimDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVED|REJECTED|INFO_REQUESTED|UNDER_REVIEW)$")
    approved_payout: Optional[float] = Field(default=None, ge=0)
    reason: str = Field(..., min_length=5, max_length=1000)


class AssignInvestigatorRequest(BaseModel):
    investigator_id: UUID
    notes: Optional[str] = None


class InvestigationUpdateRequest(BaseModel):
    investigation_notes: str = Field(..., min_length=5, max_length=2000)
    recommended_status: Optional[str] = Field(default=None, pattern="^(UNDER_REVIEW|INVESTIGATION)$")


class SettleClaimRequest(BaseModel):
    payment_method: str = Field(default="DBT_BANK", pattern="^(DBT_BANK|UPI|NEFT|IMPS)$")
    settlement_reference: Optional[str] = None


class ClaimOut(BaseModel):
    id: UUID
    claim_number: str
    farmer_policy_id: UUID
    farmer_id: UUID
    farmer_name: Optional[str] = None
    farmer_phone: Optional[str] = None
    farm_id: UUID
    farm_name: Optional[str] = None
    village: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    crop_type: Optional[str] = None
    policy_name: Optional[str] = None
    sum_insured: Optional[Decimal] = None
    total_approved: Decimal = Decimal("0.00")
    total_paid: Decimal = Decimal("0.00")
    remaining_sum_insured: Optional[Decimal] = None
    damage_compensated_pct: Decimal = Decimal("0.00")
    policy_valid_till: Optional[date] = None
    policy_status: Optional[str] = None
    deductible_scope: Optional[str] = "PER_POLICY"
    deductible_already_applied: bool = False
    insurer_id: UUID
    insurer_name: Optional[str] = None
    damage_cause: str
    incident_date: date
    description: str
    reported_latitude: Decimal
    reported_longitude: Decimal
    claimed_damage_pct: Decimal
    claimed_amount: Decimal
    assessed_damage_pct: Optional[Decimal] = None
    recommended_payout: Optional[Decimal] = None
    approved_payout: Optional[Decimal] = None
    status: str
    ai_recommendation: Optional[str] = None
    damage_assessment_json: Optional[Dict[str, Any]] = None
    fraud_score: Decimal
    fraud_risk_level: str
    fraud_reasons: List[Dict[str, Any]] = Field(default_factory=list)
    fraud_hard_rules: List[Dict[str, Any]] = Field(default_factory=list)
    fraud_model_contributions: List[Dict[str, Any]] = Field(default_factory=list)
    fraud_model_notice: str = "Prototype model trained on synthetic data. Advisory only."
    fast_track_eligible: bool = False
    sla_hours_remaining: Optional[int] = None
    land_area_acres: Optional[Decimal] = None
    weather_snapshot: Optional[Dict[str, Any]] = None
    ndvi_score: Optional[Decimal] = None
    assigned_investigator_id: Optional[UUID] = None
    investigation_notes: Optional[str] = None
    decision_by: Optional[UUID] = None
    decision_reason: Optional[str] = None
    decision_at: Optional[datetime] = None
    settlement_reference: Optional[str] = None
    settled_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    evidence: List[ClaimEvidenceOut] = Field(default_factory=list)
    history: List[ClaimHistoryOut] = Field(default_factory=list)

    class Config:
        from_attributes = True
