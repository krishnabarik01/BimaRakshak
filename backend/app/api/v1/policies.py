from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.entities import Insurer, Policy, User
from app.schemas.policy import PolicyCreate, PolicyOut, PolicyUpdate
from app.services.audit import write_audit_log

router = APIRouter(prefix="/policies", tags=["Policies"])


async def _enrich_policies(db: AsyncSession, policies: List[Policy]) -> List[PolicyOut]:
    if not policies:
        return []
    insurer_ids = {p.insurer_id for p in policies}
    res = await db.execute(select(Insurer).where(Insurer.id.in_(insurer_ids)))
    insurer_map = {ins.id: ins for ins in res.scalars().all()}

    out: List[PolicyOut] = []
    for p in policies:
        ins = insurer_map.get(p.insurer_id)
        out.append(
            PolicyOut(
                id=p.id,
                insurer_id=p.insurer_id,
                insurer_name=ins.name if ins else None,
                insurer_rating=ins.rating if ins else None,
                insurer_claim_ratio=ins.claim_settlement_ratio if ins else None,
                name=p.name,
                code=p.code,
                description=p.description,
                is_micro_insurance=p.is_micro_insurance,
                crop_types=p.crop_types,
                season=p.season,
                min_area_acres=p.min_area_acres,
                max_area_acres=p.max_area_acres,
                premium_per_acre=p.premium_per_acre,
                sum_insured_per_acre=p.sum_insured_per_acre,
                coverage_details=p.coverage_details,
                exclusions=p.exclusions,
                min_damage_threshold_pct=p.min_damage_threshold_pct,
                deductible_pct=p.deductible_pct,
                policy_factor=p.policy_factor,
                duration_days=p.duration_days,
                waiting_period_days=p.waiting_period_days,
                status=p.status,
                created_at=p.created_at,
            )
        )
    return out


@router.get("", response_model=List[PolicyOut])
async def browse_policies(
    is_micro_insurance: Optional[bool] = Query(default=None),
    season: Optional[str] = Query(default=None),
    crop_type: Optional[str] = Query(default=None),
    insurer_id: Optional[UUID] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Policy)
        .join(Insurer, Insurer.id == Policy.insurer_id)
        .where(Policy.status == "PUBLISHED", Insurer.status == "ACTIVE")
        .order_by(Policy.is_micro_insurance.desc(), Policy.premium_per_acre.asc())
    )
    if is_micro_insurance is not None:
        stmt = stmt.where(Policy.is_micro_insurance == is_micro_insurance)
    if season and season != "ALL":
        stmt = stmt.where(Policy.season.in_([season, "ALL"]))
    if insurer_id:
        stmt = stmt.where(Policy.insurer_id == insurer_id)

    res = await db.execute(stmt)
    policies = res.scalars().all()

    if crop_type:
        ct = crop_type.strip().lower()
        policies = [p for p in policies if any(c.lower() == ct or c.lower() == "all" for c in p.crop_types)]
    if search:
        q = search.strip().lower()
        policies = [
            p for p in policies if q in p.name.lower() or q in p.description.lower() or q in p.code.lower()
        ]

    return await _enrich_policies(db, policies)


@router.get("/compare", response_model=List[PolicyOut])
async def compare_policies(
    ids: Optional[str] = Query(default=None, description="Comma-separated policy UUIDs"),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Policy).where(Policy.status == "PUBLISHED")
    if ids:
        id_list = [UUID(x.strip()) for x in ids.split(",") if x.strip()]
        if id_list:
            stmt = stmt.where(Policy.id.in_(id_list))
    else:
        stmt = stmt.order_by(Policy.is_micro_insurance.desc(), Policy.premium_per_acre.asc()).limit(4)

    res = await db.execute(stmt)
    return await _enrich_policies(db, res.scalars().all())


@router.get("/insurer/manage", response_model=List[PolicyOut])
async def list_insurer_policies(
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Policy).order_by(Policy.created_at.desc())
    if current_user.role != "PLATFORM_ADMIN":
        if not current_user.insurer_id:
            raise HTTPException(status_code=403, detail="User is not linked to an insurer")
        stmt = stmt.where(Policy.insurer_id == current_user.insurer_id)
    res = await db.execute(stmt)
    return await _enrich_policies(db, res.scalars().all())


@router.post("", response_model=PolicyOut, status_code=status.HTTP_201_CREATED)
async def create_policy(
    payload: PolicyCreate,
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER")),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Insurer association required")

    dup = await db.execute(select(Policy).where(Policy.code == payload.code.strip().upper()))
    if dup.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Policy code already exists")

    policy = Policy(
        insurer_id=current_user.insurer_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        description=payload.description.strip(),
        is_micro_insurance=payload.is_micro_insurance,
        crop_types=payload.crop_types,
        season=payload.season,
        min_area_acres=payload.min_area_acres,
        max_area_acres=payload.max_area_acres,
        premium_per_acre=payload.premium_per_acre,
        sum_insured_per_acre=payload.sum_insured_per_acre,
        coverage_details=payload.coverage_details,
        exclusions=payload.exclusions,
        min_damage_threshold_pct=payload.min_damage_threshold_pct,
        deductible_pct=payload.deductible_pct,
        policy_factor=payload.policy_factor,
        deductible_scope=payload.deductible_scope,
        claim_window_days=payload.claim_window_days,
        duration_days=payload.duration_days,
        waiting_period_days=payload.waiting_period_days,
        status=payload.status,
    )
    db.add(policy)
    await db.flush()
    await db.refresh(policy)
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=current_user.insurer_id,
        action="POLICY_CREATED",
        entity_type="policy",
        entity_id=str(policy.id),
        details={"code": policy.code, "is_micro": policy.is_micro_insurance},
    )
    return (await _enrich_policies(db, [policy]))[0]


@router.patch("/{policy_id}", response_model=PolicyOut)
async def update_policy(
    policy_id: UUID,
    payload: PolicyUpdate,
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Policy).where(Policy.id == policy_id))
    policy = res.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    if current_user.role != "PLATFORM_ADMIN" and policy.insurer_id != current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Tenant isolation violation: cannot modify another insurer's policy")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(policy, field, value)
    await db.flush()
    await db.refresh(policy)
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=policy.insurer_id,
        action="POLICY_UPDATED",
        entity_type="policy",
        entity_id=str(policy.id),
        details=payload.model_dump(exclude_unset=True),
    )
    return (await _enrich_policies(db, [policy]))[0]
