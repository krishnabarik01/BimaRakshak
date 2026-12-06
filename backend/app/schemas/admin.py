from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


class InsurerCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=150)
    code: str = Field(..., min_length=3, max_length=30)
    registration_no: str = Field(..., min_length=4, max_length=60)
    contact_email: EmailStr
    contact_phone: Optional[str] = None
    headquarters: Optional[str] = None
    claim_settlement_ratio: float = Field(default=92.5, ge=0, le=100)
    rating: float = Field(default=4.5, ge=1, le=5)


class InsurerStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(ACTIVE|SUSPENDED|PENDING)$")


class InsurerOut(BaseModel):
    id: UUID
    name: str
    code: str
    registration_no: str
    contact_email: str
    contact_phone: Optional[str] = None
    headquarters: Optional[str] = None
    claim_settlement_ratio: Decimal
    rating: Decimal
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class CreateStaffUserRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(..., min_length=6)
    role: str = Field(..., pattern="^(INSURER_ADMIN|INSURER_OFFICER|INVESTIGATOR|PLATFORM_ADMIN)$")
    insurer_id: Optional[UUID] = None


class UpdateUserRoleStatusRequest(BaseModel):
    role: Optional[str] = Field(
        default=None,
        pattern="^(FARMER|INSURER_ADMIN|INSURER_OFFICER|INVESTIGATOR|PLATFORM_ADMIN)$",
    )
    is_active: Optional[bool] = None
    insurer_id: Optional[UUID] = None


class IntegrationSettingUpdate(BaseModel):
    provider_name: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    is_enabled: Optional[bool] = None


class IntegrationSettingOut(BaseModel):
    id: UUID
    key: str
    provider_name: str
    category: str
    config: Dict[str, Any]
    is_enabled: bool
    updated_at: datetime

    class Config:
        from_attributes = True
