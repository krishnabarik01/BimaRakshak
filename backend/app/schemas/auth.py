from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


class RegisterFarmerRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=10, max_length=15)
    password: str = Field(..., min_length=6, max_length=128)
    otp_code: str = Field(default="123456", description="Mock OTP verification code (use 123456)")
    preferred_language: str = Field(default="en", pattern="^(en|hi|or)$")
    village: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    aadhaar_last4: Optional[str] = Field(default=None, max_length=4)
    bank_account_last4: Optional[str] = Field(default=None, max_length=4)
    ifsc_code: Optional[str] = Field(default=None, max_length=15)


class LoginRequest(BaseModel):
    identifier: str = Field(..., description="Phone number or email address")
    password: str = Field(..., min_length=1)


class SendOtpRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=15)


class RefreshRequest(BaseModel):
    refresh_token: str


class UserSummary(BaseModel):
    id: UUID
    full_name: str
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    role: str
    insurer_id: Optional[UUID] = None
    insurer_name: Optional[str] = None
    preferred_language: str = "en"
    village: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    aadhaar_last4: Optional[str] = None
    bank_account_last4: Optional[str] = None
    ifsc_code: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserSummary


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    preferred_language: Optional[str] = Field(default=None, pattern="^(en|hi|or)$")
    village: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    bank_account_last4: Optional[str] = Field(default=None, max_length=4)
    ifsc_code: Optional[str] = Field(default=None, max_length=15)
