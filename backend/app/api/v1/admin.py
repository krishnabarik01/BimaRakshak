from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.core.security import hash_password
from app.db.session import get_db
from app.models.entities import (
    AuditLog,
    Claim,
    FarmerPolicy,
    Insurer,
    IntegrationSetting,
    Policy,
    User,
)
from app.schemas.admin import (
    CreateStaffUserRequest,
    InsurerCreate,
    InsurerOut,
    InsurerStatusUpdate,
    IntegrationSettingOut,
    IntegrationSettingUpdate,
    UpdateUserRoleStatusRequest,
)
from app.schemas.auth import UserSummary
from app.services.audit import verify_audit_chain, write_audit_log

router = APIRouter(prefix="/admin", tags=["Platform Admin"])


@router.get("/overview")
async def system_overview(
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    insurers_count = (await db.execute(select(func.count(Insurer.id)))).scalar_one()
    users_count = (await db.execute(select(func.count(User.id)))).scalar_one()
    policies_count = (await db.execute(select(func.count(Policy.id)))).scalar_one()
    enrolled_count = (await db.execute(select(func.count(FarmerPolicy.id)))).scalar_one()
    claims_count = (await db.execute(select(func.count(Claim.id)))).scalar_one()
    high_risk_claims = (
        await db.execute(select(func.count(Claim.id)).where(Claim.fraud_score >= 60.0))
    ).scalar_one()
    audit_count = (await db.execute(select(func.count(AuditLog.id)))).scalar_one()

    return {
        "api_health": "HEALTHY",
        "insurers_count": insurers_count,
        "users_count": users_count,
        "published_policies_count": policies_count,
        "enrolled_policies_count": enrolled_count,
        "claims_count": claims_count,
        "high_risk_claims_count": high_risk_claims,
        "audit_logs_count": audit_count,
    }


@router.get("/insurers", response_model=List[InsurerOut])
async def admin_list_insurers(
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Insurer).order_by(Insurer.created_at.desc()))
    return res.scalars().all()


@router.post("/insurers", response_model=InsurerOut, status_code=status.HTTP_201_CREATED)
async def onboard_insurer(
    payload: InsurerCreate,
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    dup = await db.execute(select(Insurer).where(Insurer.code == payload.code.strip().upper()))
    if dup.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Insurer code already exists")

    insurer = Insurer(
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        registration_no=payload.registration_no.strip(),
        contact_email=str(payload.contact_email),
        contact_phone=payload.contact_phone,
        headquarters=payload.headquarters,
        claim_settlement_ratio=payload.claim_settlement_ratio,
        rating=payload.rating,
        status="ACTIVE",
    )
    db.add(insurer)
    await db.flush()
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=insurer.id,
        action="INSURER_ONBOARDED",
        entity_type="insurer",
        entity_id=str(insurer.id),
        details={"name": insurer.name, "code": insurer.code},
    )
    return insurer


@router.patch("/insurers/{insurer_id}/status", response_model=InsurerOut)
async def update_insurer_status(
    insurer_id: UUID,
    payload: InsurerStatusUpdate,
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    insurer = (await db.execute(select(Insurer).where(Insurer.id == insurer_id))).scalar_one_or_none()
    if not insurer:
        raise HTTPException(status_code=404, detail="Insurer not found")
    insurer.status = payload.status
    await db.flush()
    await db.refresh(insurer)
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=insurer.id,
        action="INSURER_STATUS_CHANGED",
        entity_type="insurer",
        entity_id=str(insurer.id),
        details={"status": payload.status},
    )
    return insurer


@router.get("/users", response_model=List[UserSummary])
async def admin_list_users(
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    users = (await db.execute(select(User).order_by(User.created_at.desc()))).scalars().all()
    ins_map = {
        i.id: i.name for i in (await db.execute(select(Insurer))).scalars().all()
    }
    return [
        UserSummary(
            id=u.id,
            full_name=u.full_name,
            phone=u.phone,
            email=u.email,
            role=u.role,
            insurer_id=u.insurer_id,
            insurer_name=ins_map.get(u.insurer_id) if u.insurer_id else None,
            preferred_language=u.preferred_language,
            village=u.village,
            district=u.district,
            state=u.state,
            is_active=u.is_active,
            created_at=u.created_at,
        )
        for u in users
    ]


@router.post("/users", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
async def create_staff_user(
    payload: CreateStaffUserRequest,
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    if payload.role in ("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR") and not payload.insurer_id:
        raise HTTPException(status_code=400, detail="insurer_id is required for insurer staff roles")

    dup = await db.execute(select(User).where(User.email == str(payload.email).lower()))
    if dup.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        full_name=payload.full_name.strip(),
        email=str(payload.email).lower(),
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=payload.role,
        insurer_id=payload.insurer_id,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    await db.flush()
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=payload.insurer_id,
        action="STAFF_USER_CREATED",
        entity_type="user",
        entity_id=str(user.id),
        details={"email": user.email, "role": user.role},
    )
    return UserSummary.model_validate(user)


@router.patch("/users/{user_id}", response_model=UserSummary)
async def update_user_role_status(
    user_id: UUID,
    payload: UpdateUserRoleStatusRequest,
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    await db.flush()
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=user.insurer_id,
        action="USER_UPDATED",
        entity_type="user",
        entity_id=str(user.id),
        details=payload.model_dump(exclude_unset=True, mode="json"),
    )
    return UserSummary.model_validate(user)


@router.get("/integrations", response_model=List[IntegrationSettingOut])
async def list_integrations(
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(IntegrationSetting).order_by(IntegrationSetting.category.asc()))
    return res.scalars().all()


@router.patch("/integrations/{setting_id}", response_model=IntegrationSettingOut)
async def update_integration(
    setting_id: UUID,
    payload: IntegrationSettingUpdate,
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    item = (
        await db.execute(select(IntegrationSetting).where(IntegrationSetting.id == setting_id))
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Integration setting not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    item.updated_by = current_user.id
    await db.flush()
    await db.refresh(item)
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=None,
        action="INTEGRATION_UPDATED",
        entity_type="integration_setting",
        entity_id=item.key,
        details={"is_enabled": item.is_enabled, "provider": item.provider_name},
    )
    return item


@router.get("/audit-logs/verify")
async def verify_audit_logs_chain(
    current_user: User = Depends(require_roles("PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    return await verify_audit_chain(db)


@router.get("/audit-logs")
async def list_audit_logs(
    current_user: User = Depends(require_roles("PLATFORM_ADMIN", "INSURER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)
    if current_user.role == "INSURER_ADMIN":
        stmt = stmt.where(AuditLog.insurer_id == current_user.insurer_id)
    logs = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(l.id),
            "actor_id": str(l.actor_id) if l.actor_id else None,
            "actor_role": l.actor_role,
            "insurer_id": str(l.insurer_id) if l.insurer_id else None,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
