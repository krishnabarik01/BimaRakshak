from datetime import date, timedelta
from typing import List
from uuid import UUID
import uuid
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.entities import (
    Claim,
    Farm,
    FarmerPolicy,
    Insurer,
    Notification,
    Payment,
    Policy,
    User,
)
from app.schemas.policy import EnrollPolicyRequest, FarmerPolicyOut, PolicyLedgerOut
from app.services.audit import write_audit_log
from app.services.ledger import build_policy_ledger_map, get_policy_ledger
from app.utils.pdf_report import build_simple_pdf

router = APIRouter(prefix="/farmers", tags=["Farmer Portal"])


async def _enrich_farmer_policies(db: AsyncSession, fps: List[FarmerPolicy]) -> List[FarmerPolicyOut]:
    if not fps:
        return []
    farms_res = await db.execute(select(Farm).where(Farm.id.in_({f.farm_id for f in fps})))
    farm_map = {x.id: x for x in farms_res.scalars().all()}

    pol_res = await db.execute(select(Policy).where(Policy.id.in_({f.policy_id for f in fps})))
    pol_map = {x.id: x for x in pol_res.scalars().all()}

    ins_res = await db.execute(select(Insurer).where(Insurer.id.in_({f.insurer_id for f in fps})))
    ins_map = {x.id: x for x in ins_res.scalars().all()}

    ledger_map = await build_policy_ledger_map(db, fps, policy_map=pol_map)

    out: List[FarmerPolicyOut] = []
    for fp in fps:
        farm = farm_map.get(fp.farm_id)
        pol = pol_map.get(fp.policy_id)
        ins = ins_map.get(fp.insurer_id)
        ledger = ledger_map.get(fp.id, {})
        out.append(
            FarmerPolicyOut(
                id=fp.id,
                policy_number=fp.policy_number,
                farmer_id=fp.farmer_id,
                farm_id=fp.farm_id,
                farm_name=farm.farm_name if farm else None,
                crop_type=farm.crop_type if farm else None,
                policy_id=fp.policy_id,
                policy_name=pol.name if pol else None,
                is_micro_insurance=pol.is_micro_insurance if pol else None,
                insurer_id=fp.insurer_id,
                insurer_name=ins.name if ins else None,
                area_insured_acres=fp.area_insured_acres,
                premium_paid=fp.premium_paid,
                sum_insured=fp.sum_insured,
                min_damage_threshold_pct=pol.min_damage_threshold_pct if pol else None,
                deductible_pct=pol.deductible_pct if pol else None,
                policy_factor=pol.policy_factor if pol else None,
                deductible_scope=ledger.get("deductible_scope", pol.deductible_scope if pol else "PER_POLICY"),
                total_approved=ledger.get("approved_total", fp.total_approved),
                total_paid=ledger.get("paid_total", fp.total_paid),
                approved_unpaid=ledger.get("approved_unpaid", 0),
                remaining_sum_insured=ledger.get("remaining", fp.sum_insured),
                damage_compensated_pct=ledger.get("damage_compensated_pct", 0),
                used_pct=ledger.get("used_pct", 0),
                deductible_already_applied=ledger.get("deductible_already_applied", False),
                start_date=fp.start_date,
                end_date=fp.end_date,
                payment_reference=fp.payment_reference,
                status=ledger.get("status", fp.status),
                created_at=fp.created_at,
            )
        )
    return out


@router.get("/dashboard")
async def farmer_dashboard(
    current_user: User = Depends(require_roles("FARMER")),
    db: AsyncSession = Depends(get_db),
):
    farms = (await db.execute(select(Farm).where(Farm.farmer_id == current_user.id))).scalars().all()
    fps = (await db.execute(select(FarmerPolicy).where(FarmerPolicy.farmer_id == current_user.id))).scalars().all()
    ledger_map = await build_policy_ledger_map(db, fps)
    claims = (await db.execute(select(Claim).where(Claim.farmer_id == current_user.id))).scalars().all()
    payments = (await db.execute(select(Payment).where(Payment.farmer_id == current_user.id))).scalars().all()

    total_sum_insured = sum(float(fp.sum_insured) for fp in fps if fp.status == "ACTIVE")
    total_remaining = sum(
        float(ledger_map[fp.id]["remaining"]) for fp in fps if fp.status == "ACTIVE" and fp.id in ledger_map
    )
    total_premium_paid = sum(float(p.amount) for p in payments if p.payment_type == "PREMIUM")
    total_payouts = sum(float(p.amount) for p in payments if p.payment_type == "PAYOUT")
    open_claims = sum(1 for c in claims if c.status not in ("APPROVED", "REJECTED", "PAID"))

    return {
        "farms_count": len(farms),
        "active_policies_count": sum(1 for fp in fps if fp.status == "ACTIVE"),
        "insurers_count": len({fp.insurer_id for fp in fps}),
        "total_sum_insured": round(total_sum_insured, 2),
        "total_remaining_sum_insured": round(total_remaining, 2),
        "open_claims_count": open_claims,
        "total_claims_count": len(claims),
        "total_premium_paid": round(total_premium_paid, 2),
        "total_payouts_received": round(total_payouts, 2),
    }


@router.get("/policies", response_model=List[FarmerPolicyOut])
async def list_my_policies(
    current_user: User = Depends(require_roles("FARMER")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(FarmerPolicy)
        .where(FarmerPolicy.farmer_id == current_user.id)
        .order_by(FarmerPolicy.created_at.desc())
    )
    return await _enrich_farmer_policies(db, res.scalars().all())


@router.get("/policies/{farmer_policy_id}/ledger", response_model=PolicyLedgerOut)
async def get_farmer_policy_ledger(
    farmer_policy_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    fp = (await db.execute(select(FarmerPolicy).where(FarmerPolicy.id == farmer_policy_id))).scalar_one_or_none()
    if not fp:
        raise HTTPException(status_code=404, detail="Enrolled policy not found")
    if current_user.role == "FARMER" and fp.farmer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    if current_user.role in ("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR") and fp.insurer_id != current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Tenant isolation violation")
    ledger = await get_policy_ledger(db, farmer_policy_id)
    return PolicyLedgerOut(**ledger)


@router.post("/policies/enroll", response_model=FarmerPolicyOut, status_code=status.HTTP_201_CREATED)
async def enroll_in_policy(
    payload: EnrollPolicyRequest,
    current_user: User = Depends(require_roles("FARMER")),
    db: AsyncSession = Depends(get_db),
):
    farm_res = await db.execute(select(Farm).where(Farm.id == payload.farm_id, Farm.farmer_id == current_user.id))
    farm = farm_res.scalar_one_or_none()
    if not farm:
        raise HTTPException(status_code=404, detail="Registered farm not found for your account")

    pol_res = await db.execute(select(Policy).where(Policy.id == payload.policy_id, Policy.status == "PUBLISHED"))
    policy = pol_res.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="Published insurance policy not found")

    if payload.area_insured_acres > float(farm.land_area_acres):
        raise HTTPException(
            status_code=400,
            detail=f"Insured area ({payload.area_insured_acres} acres) cannot exceed farm area ({farm.land_area_acres} acres).",
        )
    if payload.area_insured_acres < float(policy.min_area_acres) or payload.area_insured_acres > float(policy.max_area_acres):
        raise HTTPException(
            status_code=400,
            detail=f"Policy area eligibility is {policy.min_area_acres} to {policy.max_area_acres} acres.",
        )

    premium_amount = round(float(policy.premium_per_acre) * payload.area_insured_acres, 2)
    sum_insured = round(float(policy.sum_insured_per_acre) * payload.area_insured_acres, 2)
    today = date.today()
    end_dt = today + timedelta(days=policy.duration_days)
    txn_ref = f"PAY-{uuid.uuid4().hex[:10].upper()}"
    pol_num = f"BRP-{today.year}-{uuid.uuid4().hex[:6].upper()}"

    fp = FarmerPolicy(
        policy_number=pol_num,
        farmer_id=current_user.id,
        farm_id=farm.id,
        policy_id=policy.id,
        insurer_id=policy.insurer_id,
        area_insured_acres=payload.area_insured_acres,
        premium_paid=premium_amount,
        sum_insured=sum_insured,
        start_date=today,
        end_date=end_dt,
        payment_reference=txn_ref,
        status="ACTIVE",
    )
    db.add(fp)
    await db.flush()

    db.add(
        Payment(
            transaction_ref=txn_ref,
            farmer_id=current_user.id,
            insurer_id=policy.insurer_id,
            farmer_policy_id=fp.id,
            payment_type="PREMIUM",
            amount=premium_amount,
            payment_method=payload.payment_method,
            status="SUCCESS",
        )
    )
    db.add(
        Notification(
            user_id=current_user.id,
            insurer_id=policy.insurer_id,
            category="POLICY_REMINDER",
            title=f"Policy Activated: {pol_num}",
            message=f"Enrolled in {policy.name} for {farm.farm_name} (Sum Insured: INR {sum_insured:,.0f}).",
            severity="INFO",
        )
    )
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=policy.insurer_id,
        action="POLICY_ENROLLED",
        entity_type="farmer_policy",
        entity_id=str(fp.id),
        details={"policy_number": pol_num, "premium": premium_amount, "sum_insured": sum_insured},
    )
    return (await _enrich_farmer_policies(db, [fp]))[0]


@router.get("/payments")
async def list_my_payments(
    current_user: User = Depends(require_roles("FARMER")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Payment)
        .where(Payment.farmer_id == current_user.id)
        .order_by(Payment.paid_at.desc())
    )
    payments = res.scalars().all()
    ins_ids = {p.insurer_id for p in payments}
    ins_map = {}
    if ins_ids:
        ins_res = await db.execute(select(Insurer).where(Insurer.id.in_(ins_ids)))
        ins_map = {i.id: i.name for i in ins_res.scalars().all()}

    return [
        {
            "id": str(p.id),
            "transaction_ref": p.transaction_ref,
            "payment_type": p.payment_type,
            "amount": float(p.amount),
            "payment_method": p.payment_method,
            "status": p.status,
            "insurer_name": ins_map.get(p.insurer_id, "Insurer"),
            "paid_at": p.paid_at.isoformat(),
        }
        for p in payments
    ]


@router.get("/payments/{payment_id}/receipt.pdf")
async def download_payment_receipt(
    payment_id: uuid.UUID,
    current_user: User = Depends(require_roles("FARMER", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Payment).where(Payment.id == payment_id))
    payment = res.scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    if current_user.role == "FARMER" and payment.farmer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    ins_res = await db.execute(select(Insurer.name).where(Insurer.id == payment.insurer_id))
    ins_name = ins_res.scalar_one_or_none() or "Registered Insurer"

    pdf_bytes = build_simple_pdf(
        title="BimaRakshak AI - Official Payment Receipt",
        subtitle=f"Transaction Ref: {payment.transaction_ref} | Status: {payment.status}",
        lines=[
            ("Farmer Name:", current_user.full_name),
            ("Insurer:", ins_name),
            ("Transaction Type:", payment.payment_type),
            ("Amount (INR):", f"INR {float(payment.amount):,.2f}"),
            ("Payment Method:", payment.payment_method),
            ("Date & Time:", payment.paid_at.strftime("%Y-%m-%d %H:%M UTC")),
            ("Verification:", "Verified on BimaRakshak Unified Ledger"),
        ],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="receipt-{payment.transaction_ref}.pdf"'},
    )
