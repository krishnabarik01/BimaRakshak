from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field


class FarmCreate(BaseModel):
    farm_name: str = Field(..., min_length=2, max_length=120)
    land_area_acres: float = Field(..., gt=0, le=500)
    survey_khasra_no: str = Field(..., min_length=2, max_length=60)
    crop_type: str = Field(..., min_length=2, max_length=60)
    season: str = Field(..., pattern="^(KHARIF|RABI|ZAID)$")
    village: str = Field(..., min_length=2, max_length=100)
    district: str = Field(..., min_length=2, max_length=100)
    state: str = Field(..., min_length=2, max_length=100)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    irrigation_type: str = "Rainfed"
    soil_type: str = "Alluvial"
    landowner_ref: Optional[str] = Field(default=None, max_length=120)


class FarmOut(BaseModel):
    id: UUID
    farmer_id: UUID
    farm_name: str
    land_area_acres: Decimal
    survey_khasra_no: str
    survey_number: Optional[str] = None
    landowner_ref: Optional[str] = None
    crop_type: str
    season: str
    village: str
    district: str
    state: str
    latitude: Decimal
    longitude: Decimal
    irrigation_type: str
    soil_type: str
    land_document_url: Optional[str] = None
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ComplaintCreate(BaseModel):
    insurer_id: Optional[UUID] = None
    claim_id: Optional[UUID] = None
    category: str = Field(
        ...,
        pattern="^(CLAIM_DELAY|PAYOUT_DISPUTE|POLICY_ISSUE|FRAUD_REPORT|APP_SUPPORT|OTHER)$",
    )
    subject: str = Field(..., min_length=4, max_length=180)
    description: str = Field(..., min_length=10, max_length=2000)


class ComplaintUpdate(BaseModel):
    status: str = Field(..., pattern="^(OPEN|IN_PROGRESS|RESOLVED|CLOSED)$")
    resolution_note: Optional[str] = None


class ComplaintOut(BaseModel):
    id: UUID
    ticket_number: str
    farmer_id: UUID
    insurer_id: Optional[UUID] = None
    claim_id: Optional[UUID] = None
    category: str
    subject: str
    description: str
    status: str
    resolution_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
