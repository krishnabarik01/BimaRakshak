from datetime import date
from decimal import Decimal
from typing import Any, Dict, Iterable, Optional
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Claim, FarmerPolicy, Policy

TWO_DP = Decimal("0.01")


def _q(val: Any) -> Decimal:
    return Decimal(str(val or 0)).quantize(TWO_DP)


async def sync_policy_expiry(
    db: AsyncSession,
    fp: FarmerPolicy,
    today: Optional[date] = None,
) -> bool:
    """Transition ACTIVE policies to EXPIRED once end_date has passed."""
    ref_date = today or date.today()
    if fp.status == "ACTIVE" and ref_date > fp.end_date:
        fp.status = "EXPIRED"
        await db.flush()
        return True
    return False


def _compute_ledger_fields(
    fp: FarmerPolicy,
    approved_total: Decimal,
    paid_total: Decimal,
    deductible_scope: str,
    compensated_claim_count: int,
) -> Dict[str, Any]:
    sum_insured = _q(fp.sum_insured)
    approved_total_q = _q(approved_total)
    paid_total_q = _q(paid_total)
    remaining = max(Decimal("0.00"), sum_insured - approved_total_q).quantize(TWO_DP)
    approved_unpaid = max(Decimal("0.00"), approved_total_q - paid_total_q).quantize(TWO_DP)

    if sum_insured > Decimal("0.00"):
        pct = min(Decimal("100.00"), (approved_total_q / sum_insured) * Decimal("100.00")).quantize(TWO_DP)
    else:
        pct = Decimal("0.00")

    return {
        "farmer_policy_id": fp.id,
        "sum_insured": sum_insured,
        "approved_total": approved_total_q,
        "paid_total": paid_total_q,
        "approved_unpaid": approved_unpaid,
        "remaining": remaining,
        "damage_compensated_pct": pct,
        "used_pct": pct,
        "start_date": fp.start_date,
        "valid_till": fp.end_date,
        "status": fp.status,
        "deductible_scope": deductible_scope or "PER_POLICY",
        "deductible_already_applied": compensated_claim_count > 0,
    }


async def get_policy_ledger(
    db: AsyncSession,
    farmer_policy_id: UUID,
    for_update: bool = False,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """Load per-policy sum insured ledger, optionally locking farmer_policies with SELECT ... FOR UPDATE."""
    fp_stmt = select(FarmerPolicy).where(FarmerPolicy.id == farmer_policy_id)
    if for_update:
        fp_stmt = fp_stmt.with_for_update()

    fp = (await db.execute(fp_stmt)).scalar_one_or_none()
    if not fp:
        raise ValueError(f"Farmer policy {farmer_policy_id} not found.")

    await sync_policy_expiry(db, fp, today=today)

    policy = (
        await db.execute(select(Policy).where(Policy.id == fp.policy_id))
    ).scalar_one_or_none()
    deductible_scope = policy.deductible_scope if policy else "PER_POLICY"

    agg_stmt = select(
        func.coalesce(
            func.sum(
                case(
                    (Claim.status.in_(["APPROVED", "PAID"]), func.coalesce(Claim.approved_payout, 0)),
                    else_=0,
                )
            ),
            0,
        ).label("approved_total"),
        func.coalesce(
            func.sum(
                case(
                    (Claim.status == "PAID", func.coalesce(Claim.approved_payout, 0)),
                    else_=0,
                )
            ),
            0,
        ).label("paid_total"),
        func.coalesce(
            func.sum(
                case(
                    (Claim.status.in_(["APPROVED", "PAID"]), 1),
                    else_=0,
                )
            ),
            0,
        ).label("compensated_count"),
    ).where(Claim.farmer_policy_id == fp.id)

    agg = (await db.execute(agg_stmt)).one()
    approved_total = _q(agg.approved_total)
    paid_total = _q(agg.paid_total)
    compensated_count = int(agg.compensated_count or 0)

    return _compute_ledger_fields(
        fp=fp,
        approved_total=approved_total,
        paid_total=paid_total,
        deductible_scope=deductible_scope,
        compensated_claim_count=compensated_count,
    )


async def build_policy_ledger_map(
    db: AsyncSession,
    farmer_policies: Iterable[FarmerPolicy],
    policy_map: Optional[Dict[UUID, Policy]] = None,
    today: Optional[date] = None,
) -> Dict[UUID, Dict[str, Any]]:
    """Batch compute ledgers and sync expired statuses for a collection of FarmerPolicy rows."""
    fps = list(farmer_policies)
    if not fps:
        return {}

    ref_date = today or date.today()
    any_expired = False
    for fp in fps:
        if fp.status == "ACTIVE" and ref_date > fp.end_date:
            fp.status = "EXPIRED"
            any_expired = True
    if any_expired:
        await db.flush()

    if policy_map is None:
        pids = list({fp.policy_id for fp in fps})
        p_rows = (await db.execute(select(Policy).where(Policy.id.in_(pids)))).scalars().all()
        policy_map = {p.id: p for p in p_rows}

    fp_ids = [fp.id for fp in fps]
    agg_stmt = (
        select(
            Claim.farmer_policy_id,
            func.coalesce(
                func.sum(
                    case(
                        (Claim.status.in_(["APPROVED", "PAID"]), func.coalesce(Claim.approved_payout, 0)),
                        else_=0,
                    )
                ),
                0,
            ).label("approved_total"),
            func.coalesce(
                func.sum(
                    case(
                        (Claim.status == "PAID", func.coalesce(Claim.approved_payout, 0)),
                        else_=0,
                    )
                ),
                0,
            ).label("paid_total"),
            func.coalesce(
                func.sum(
                    case(
                        (Claim.status.in_(["APPROVED", "PAID"]), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("compensated_count"),
        )
        .where(Claim.farmer_policy_id.in_(fp_ids))
        .group_by(Claim.farmer_policy_id)
    )
    rows = (await db.execute(agg_stmt)).all()
    agg_by_fp = {r.farmer_policy_id: r for r in rows}

    result: Dict[UUID, Dict[str, Any]] = {}
    for fp in fps:
        agg = agg_by_fp.get(fp.id)
        approved_total = _q(agg.approved_total) if agg else _q(fp.total_approved)
        paid_total = _q(agg.paid_total) if agg else _q(fp.total_paid)
        compensated_count = int(agg.compensated_count or 0) if agg else (1 if paid_total > 0 or approved_total > 0 else 0)
        pol = policy_map.get(fp.policy_id)
        deductible_scope = pol.deductible_scope if pol else "PER_POLICY"
        result[fp.id] = _compute_ledger_fields(
            fp=fp,
            approved_total=approved_total,
            paid_total=paid_total,
            deductible_scope=deductible_scope,
            compensated_claim_count=compensated_count,
        )
    return result
