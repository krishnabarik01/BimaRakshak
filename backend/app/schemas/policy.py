from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, Field


class InsurerSummary(BaseModel):
    id: UUID
    name: str
    code: str
    claim_settlement_ratio: Decimal
    rating: Decimal
    status: str

    class Config:
        from_attributes = True


class PolicyCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=160)
    code: str = Field(..., min_length=3, max_length=40)
    description: str = Field(..., min_length=10)
    is_micro_insurance: bool = False
    crop_types: List[str] = Field(..., min_length=1)
    season: str = Field(..., pattern="^(KHARIF|RABI|ZAID|ALL)$")
    min_area_acres: float = Field(default=0.25, gt=0)
    max_area_acres: float = Field(default=50.0, gt=0)
    premium_per_acre: float = Field(..., gt=0)
    sum_insured_per_acre: float = Field(..., gt=0)
    coverage_details: Dict[str, Any] = Field(default_factory=dict)
    exclusions: List[str] = Field(default_factory=list)
    min_damage_threshold_pct: float = Field(default=15.0, ge=0, le=90)
    deductible_pct: float = Field(default=5.0, ge=0, le=50)
    policy_factor: float = Field(default=1.0, gt=0, le=2.0)
    deductible_scope: str = Field(default="PER_POLICY", pattern="^(PER_POLICY|PER_CLAIM)$")
    claim_window_days: int = Field(default=7, ge=1, le=90)
    duration_days: int = Field(default=150, ge=30, le=365)
    waiting_period_days: int = Field(default=14, ge=0, le=60)
    status: str = Field(default="PUBLISHED", pattern="^(DRAFT|PUBLISHED|ARCHIVED)$")


class PolicyUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_micro_insurance: Optional[bool] = None
    crop_types: Optional[List[str]] = None
    season: Optional[str] = None
    premium_per_acre: Optional[float] = None
    sum_insured_per_acre: Optional[float] = None
    coverage_details: Optional[Dict[str, Any]] = None
    exclusions: Optional[List[str]] = None
    min_damage_threshold_pct: Optional[float] = None
    deductible_pct: Optional[float] = None
    policy_factor: Optional[float] = None
    deductible_scope: Optional[str] = Field(default=None, pattern="^(PER_POLICY|PER_CLAIM)$")
    claim_window_days: Optional[int] = Field(default=None, ge=1, le=90)
    status: Optional[str] = Field(default=None, pattern="^(DRAFT|PUBLISHED|ARCHIVED)$")


class PolicyOut(BaseModel):
    id: UUID
    insurer_id: UUID
    insurer_name: Optional[str] = None
    insurer_rating: Optional[Decimal] = None
    insurer_claim_ratio: Optional[Decimal] = None
    name: str
    code: str
    description: str
    is_micro_insurance: bool
    crop_types: List[str]
    season: str
    min_area_acres: Decimal
    max_area_acres: Decimal
    premium_per_acre: Decimal
    sum_insured_per_acre: Decimal
    coverage_details: Dict[str, Any]
    exclusions: List[str]
    min_damage_threshold_pct: Decimal
    deductible_pct: Decimal
    policy_factor: Decimal
    deductible_scope: str = "PER_POLICY"
    claim_window_days: int = 7
    duration_days: int
    waiting_period_days: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class EnrollPolicyRequest(BaseModel):
    farm_id: UUID
    policy_id: UUID
    area_insured_acres: float = Field(..., gt=0)
    payment_method: str = Field(default="UPI", pattern="^(UPI|BANK_TRANSFER|CSC_WALLET|CARD)$")


class PolicyLedgerOut(BaseModel):
    farmer_policy_id: UUID
    sum_insured: Decimal
    approved_total: Decimal
    paid_total: Decimal
    approved_unpaid: Decimal
    remaining: Decimal
    damage_compensated_pct: Decimal
    used_pct: Decimal
    start_date: date
    valid_till: date
    status: str
    deductible_scope: str = "PER_POLICY"
    deductible_already_applied: bool = False


class FarmerPolicyOut(BaseModel):
    id: UUID
    policy_number: str
    farmer_id: UUID
    farm_id: UUID
    farm_name: Optional[str] = None
    crop_type: Optional[str] = None
    policy_id: UUID
    policy_name: Optional[str] = None
    is_micro_insurance: Optional[bool] = None
    insurer_id: UUID
    insurer_name: Optional[str] = None
    area_insured_acres: Decimal
    premium_paid: Decimal
    sum_insured: Decimal
    min_damage_threshold_pct: Optional[Decimal] = None
    deductible_pct: Optional[Decimal] = None
    policy_factor: Optional[Decimal] = None
    deductible_scope: Optional[str] = "PER_POLICY"
    total_approved: Decimal = Decimal("0.00")
    total_paid: Decimal = Decimal("0.00")
    approved_unpaid: Decimal = Decimal("0.00")
    remaining_sum_insured: Optional[Decimal] = None
    damage_compensated_pct: Decimal = Decimal("0.00")
    used_pct: Decimal = Decimal("0.00")
    deductible_already_applied: bool = False
    start_date: date
    end_date: date
    payment_reference: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True
