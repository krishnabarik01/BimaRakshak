from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.entities import Insurer, Notification, User
from app.schemas.auth import (
    LoginRequest,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterFarmerRequest,
    SendOtpRequest,
    TokenResponse,
    UserSummary,
)
from app.services.audit import write_audit_log

router = APIRouter(prefix="/auth", tags=["Authentication"])


async def _to_user_summary(db: AsyncSession, user: User) -> UserSummary:
    insurer_name = None
    if user.insurer_id:
        res = await db.execute(select(Insurer.name).where(Insurer.id == user.insurer_id))
        insurer_name = res.scalar_one_or_none()

    return UserSummary(
        id=user.id,
        full_name=user.full_name,
        phone=user.phone,
        email=user.email,
        role=user.role,
        insurer_id=user.insurer_id,
        insurer_name=insurer_name,
        preferred_language=user.preferred_language,
        village=user.village,
        district=user.district,
        state=user.state,
        aadhaar_last4=user.aadhaar_last4,
        bank_account_last4=user.bank_account_last4,
        ifsc_code=user.ifsc_code,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/send-otp")
async def send_mock_otp(payload: SendOtpRequest):
    if (get_settings().APP_ENV or "").lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Demo OTP service is disabled in production. Configure an SMS OTP provider.",
        )
    return {
        "success": True,
        "message": f"OTP sent to {payload.phone}. For demo mode use OTP 123456.",
        "demo_otp": "123456",
    }


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_farmer(payload: RegisterFarmerRequest, db: AsyncSession = Depends(get_db)):
    if (get_settings().APP_ENV or "").lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Mock OTP registration is disabled in production.",
        )
    if payload.otp_code != "123456":
        raise HTTPException(status_code=400, detail="Invalid OTP code. Use 123456 for demo verification.")

    await db.execute(text("SET LOCAL ROLE authenticated"))
    await db.execute(text("SELECT set_config('app.current_role', 'AUTH_SYSTEM', true)"))

    existing = await db.execute(select(User).where(User.phone == payload.phone.strip()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A farmer with this phone number already exists.")

    farmer = User(
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        role="FARMER",
        preferred_language=payload.preferred_language,
        village=payload.village,
        district=payload.district,
        state=payload.state,
        aadhaar_last4=payload.aadhaar_last4,
        bank_account_last4=payload.bank_account_last4,
        ifsc_code=payload.ifsc_code,
        is_active=True,
        is_verified=True,
    )
    db.add(farmer)
    await db.flush()

    await db.execute(
        text("SELECT set_config('app.current_user_id', :uid, true)"),
        {"uid": str(farmer.id)},
    )
    await db.execute(text("SELECT set_config('app.current_role', 'FARMER', true)"))

    db.add(
        Notification(
            user_id=farmer.id,
            category="SCAM_AWARENESS",
            title="Welcome to BimaRakshak AI — Protect Your OTP",
            message=(
                "Never share your OTP, UPI PIN, or Aadhaar OTP with anyone claiming to expedite claim payouts. "
                "All approved payouts arrive directly via bank DBT."
            ),
            severity="INFO",
        )
    )
    await write_audit_log(
        db,
        actor_id=farmer.id,
        actor_role="FARMER",
        insurer_id=None,
        action="FARMER_REGISTERED",
        entity_type="user",
        entity_id=str(farmer.id),
        details={"phone": farmer.phone, "state": farmer.state},
    )

    access_token = create_access_token(str(farmer.id), farmer.role, None)
    refresh_token = create_refresh_token(str(farmer.id), farmer.role, None)
    summary = await _to_user_summary(db, farmer)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=summary)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    await db.execute(text("SET LOCAL ROLE authenticated"))
    await db.execute(text("SELECT set_config('app.current_role', 'AUTH_SYSTEM', true)"))

    ident = payload.identifier.strip()
    result = await db.execute(
        select(User).where(or_(User.phone == ident, User.email == ident.lower()))
    )
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone/email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended. Contact platform administrator.",
        )

    insurer_id_str = str(user.insurer_id) if user.insurer_id else None
    access_token = create_access_token(str(user.id), user.role, insurer_id_str)
    refresh_token = create_refresh_token(str(user.id), user.role, insurer_id_str)
    summary = await _to_user_summary(db, user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=summary)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token type")

    await db.execute(text("SET LOCAL ROLE authenticated"))
    await db.execute(text("SELECT set_config('app.current_role', 'AUTH_SYSTEM', true)"))
    res = await db.execute(select(User).where(User.id == decoded.get("sub")))
    user = res.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    insurer_id_str = str(user.insurer_id) if user.insurer_id else None
    access_token = create_access_token(str(user.id), user.role, insurer_id_str)
    new_refresh = create_refresh_token(str(user.id), user.role, insurer_id_str)
    summary = await _to_user_summary(db, user)
    return TokenResponse(access_token=access_token, refresh_token=new_refresh, user=summary)


@router.get("/me", response_model=UserSummary)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _to_user_summary(db, current_user)


@router.patch("/me", response_model=UserSummary)
async def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    await db.flush()
    return await _to_user_summary(db, current_user)
