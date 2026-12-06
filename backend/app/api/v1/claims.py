import csv
from datetime import date, datetime, timezone
from io import StringIO
import math
from typing import Any, Dict, List, Optional
from uuid import UUID
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.entities import (
    Claim,
    ClaimEvidence,
    ClaimStatusHistory,
    Farm,
    FarmerPolicy,
    Insurer,
    Notification,
    Payment,
    Policy,
    User,
)
from app.schemas.claim import (
    AssignInvestigatorRequest,
    ClaimDecisionRequest,
    ClaimEvidenceOut,
    ClaimHistoryOut,
    ClaimOut,
    InvestigationUpdateRequest,
    SettleClaimRequest,
)
from app.schemas.fraud import FraudFeatureInput
from app.services.audit import write_audit_log
from app.services.damage_ai import (
    extract_image_metadata_and_hash,
    run_multimodal_damage_assessment,
)
from app.services.fraud_ml import get_fraud_engine
from app.services.storage import upload_file_to_storage
from app.services.weather import fetch_weather_snapshot
from app.utils.pdf_report import build_simple_pdf

router = APIRouter(prefix="/claims", tags=["Claims & Settlement"])


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


async def _enrich_claims(
    db: AsyncSession,
    claims: List[Claim],
    include_details: bool = False,
) -> List[ClaimOut]:
    if not claims:
        return []

    farmer_map = {
        u.id: u
        for u in (
            await db.execute(select(User).where(User.id.in_({c.farmer_id for c in claims})))
        )
        .scalars()
        .all()
    }
    farm_map = {
        f.id: f
        for f in (
            await db.execute(select(Farm).where(Farm.id.in_({c.farm_id for c in claims})))
        )
        .scalars()
        .all()
    }
    fp_map = {
        fp.id: fp
        for fp in (
            await db.execute(select(FarmerPolicy).where(FarmerPolicy.id.in_({c.farmer_policy_id for c in claims})))
        )
        .scalars()
        .all()
    }
    pol_ids = {fp.policy_id for fp in fp_map.values()}
    pol_map = (
        {
            p.id: p
            for p in (await db.execute(select(Policy).where(Policy.id.in_(pol_ids)))).scalars().all()
        }
        if pol_ids
        else {}
    )
    ins_map = {
        i.id: i
        for i in (
            await db.execute(select(Insurer).where(Insurer.id.in_({c.insurer_id for c in claims})))
        )
        .scalars()
        .all()
    }

    ev_by_claim: Dict[UUID, List[ClaimEvidenceOut]] = {}
    hist_by_claim: Dict[UUID, List[ClaimHistoryOut]] = {}
    if include_details:
        claim_ids = [c.id for c in claims]
        ev_rows = (
            await db.execute(select(ClaimEvidence).where(ClaimEvidence.claim_id.in_(claim_ids)))
        ).scalars().all()
        for ev in ev_rows:
            ev_by_claim.setdefault(ev.claim_id, []).append(ClaimEvidenceOut.model_validate(ev))

        hist_rows = (
            await db.execute(
                select(ClaimStatusHistory)
                .where(ClaimStatusHistory.claim_id.in_(claim_ids))
                .order_by(ClaimStatusHistory.created_at.asc())
            )
        ).scalars().all()
        for h in hist_rows:
            hist_by_claim.setdefault(h.claim_id, []).append(ClaimHistoryOut.model_validate(h))

    out: List[ClaimOut] = []
    for c in claims:
        farmer = farmer_map.get(c.farmer_id)
        farm = farm_map.get(c.farm_id)
        fp = fp_map.get(c.farmer_policy_id)
        pol = pol_map.get(fp.policy_id) if fp else None
        ins = ins_map.get(c.insurer_id)
        out.append(
            ClaimOut(
                id=c.id,
                claim_number=c.claim_number,
                farmer_policy_id=c.farmer_policy_id,
                farmer_id=c.farmer_id,
                farmer_name=farmer.full_name if farmer else None,
                farmer_phone=farmer.phone if farmer else None,
                farm_id=c.farm_id,
                farm_name=farm.farm_name if farm else None,
                village=farm.village if farm else None,
                district=farm.district if farm else None,
                state=farm.state if farm else None,
                crop_type=farm.crop_type if farm else None,
                policy_name=pol.name if pol else None,
                sum_insured=fp.sum_insured if fp else None,
                insurer_id=c.insurer_id,
                insurer_name=ins.name if ins else None,
                damage_cause=c.damage_cause,
                incident_date=c.incident_date,
                description=c.description,
                reported_latitude=c.reported_latitude,
                reported_longitude=c.reported_longitude,
                claimed_damage_pct=c.claimed_damage_pct,
                claimed_amount=c.claimed_amount,
                assessed_damage_pct=c.assessed_damage_pct,
                recommended_payout=c.recommended_payout,
                approved_payout=c.approved_payout,
                status=c.status,
                ai_recommendation=c.ai_recommendation,
                damage_assessment_json=c.damage_assessment_json,
                fraud_score=c.fraud_score,
                fraud_risk_level=c.fraud_risk_level,
                fraud_reasons=c.fraud_reasons or [],
                weather_snapshot=c.weather_snapshot,
                ndvi_score=c.ndvi_score,
                assigned_investigator_id=c.assigned_investigator_id,
                investigation_notes=c.investigation_notes,
                decision_by=c.decision_by,
                decision_reason=c.decision_reason,
                decision_at=c.decision_at,
                settlement_reference=c.settlement_reference,
                settled_at=c.settled_at,
                created_at=c.created_at,
                updated_at=c.updated_at,
                evidence=ev_by_claim.get(c.id, []),
                history=hist_by_claim.get(c.id, []),
            )
        )
    return out


@router.get("", response_model=List[ClaimOut])
async def list_claims(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    risk_level: Optional[str] = Query(default=None),
    assigned_to_me: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Claim).order_by(Claim.created_at.desc())
    if current_user.role == "FARMER":
        stmt = stmt.where(Claim.farmer_id == current_user.id)
    elif current_user.role in ("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR"):
        stmt = stmt.where(Claim.insurer_id == current_user.insurer_id)
        if assigned_to_me or current_user.role == "INVESTIGATOR":
            stmt = stmt.where(Claim.assigned_investigator_id == current_user.id)

    if status_filter and status_filter != "ALL":
        stmt = stmt.where(Claim.status == status_filter)
    if risk_level and risk_level != "ALL":
        stmt = stmt.where(Claim.fraud_risk_level == risk_level)

    claims = (await db.execute(stmt)).scalars().all()
    enriched = await _enrich_claims(db, claims, include_details=True)
    if search:
        q = search.strip().lower()
        enriched = [
            c
            for c in enriched
            if q in c.claim_number.lower()
            or (c.farmer_name and q in c.farmer_name.lower())
            or (c.village and q in c.village.lower())
            or (c.crop_type and q in c.crop_type.lower())
        ]
    return enriched


@router.post("", response_model=ClaimOut, status_code=status.HTTP_201_CREATED)
async def submit_claim(
    farmer_policy_id: UUID = Form(...),
    damage_cause: str = Form(...),
    incident_date: date = Form(...),
    description: str = Form(...),
    claimed_damage_pct: float = Form(..., ge=1, le=100),
    reported_latitude: float = Form(...),
    reported_longitude: float = Form(...),
    files: List[UploadFile] = File(default=[]),
    current_user: User = Depends(require_roles("FARMER")),
    db: AsyncSession = Depends(get_db),
):
    fp = (
        await db.execute(
            select(FarmerPolicy).where(
                FarmerPolicy.id == farmer_policy_id,
                FarmerPolicy.farmer_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if not fp:
        raise HTTPException(status_code=404, detail="Enrolled policy not found for your account")
    if fp.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Only ACTIVE policies are eligible for claim submission")

    farm = (await db.execute(select(Farm).where(Farm.id == fp.farm_id))).scalar_one()
    policy = (await db.execute(select(Policy).where(Policy.id == fp.policy_id))).scalar_one()

    # Read & inspect uploaded evidence files
    image_bytes_list: List[bytes] = []
    evidence_records: List[Dict[str, Any]] = []
    any_duplicate_hash = False
    exif_mismatch = 0

    for f in files:
        raw = await f.read()
        if not raw:
            continue
        sha256, exif = extract_image_metadata_and_hash(raw)
        existing_hash = (
            await db.execute(select(ClaimEvidence.id).where(ClaimEvidence.sha256_hash == sha256).limit(1))
        ).scalar_one_or_none()
        is_dup = existing_hash is not None
        if is_dup:
            any_duplicate_hash = True
        if exif.get("parse_error") or (exif.get("Software") and "photoshop" in str(exif.get("Software")).lower()):
            exif_mismatch = 1

        file_url, storage_path = await upload_file_to_storage(
            bucket="claim-evidence",
            file_bytes=raw,
            original_filename=f.filename or "evidence.jpg",
            content_type=f.content_type or "image/jpeg",
        )
        if (f.content_type or "").startswith("image/") or (f.filename or "").lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            image_bytes_list.append(raw)

        evidence_records.append(
            {
                "file_name": f.filename or "evidence.jpg",
                "file_type": f.content_type or "image/jpeg",
                "file_url": file_url,
                "storage_path": storage_path,
                "sha256_hash": sha256,
                "is_duplicate_hash": is_dup,
                "exif_metadata": exif,
            }
        )

    # Fetch weather + run multimodal AI damage assessment
    weather = await fetch_weather_snapshot(float(farm.latitude), float(farm.longitude), damage_cause)
    assessment = run_multimodal_damage_assessment(
        image_bytes_list=image_bytes_list,
        latitude=float(farm.latitude),
        longitude=float(farm.longitude),
        crop_type=farm.crop_type,
        weather_snapshot=weather,
        claimed_damage_pct=claimed_damage_pct,
        sum_insured=float(fp.sum_insured),
        min_damage_threshold_pct=float(policy.min_damage_threshold_pct),
        deductible_pct=float(policy.deductible_pct),
        policy_factor=float(policy.policy_factor),
    )

    # Compute fraud signals
    prior_claims = (
        await db.execute(select(func.count(Claim.id)).where(Claim.farmer_id == current_user.id))
    ).scalar_one()
    other_insurer_policies = (
        await db.execute(
            select(func.count(FarmerPolicy.id)).where(
                FarmerPolicy.farm_id == farm.id,
                FarmerPolicy.status == "ACTIVE",
                FarmerPolicy.insurer_id != fp.insurer_id,
            )
        )
    ).scalar_one()
    village_claims = (
        await db.execute(
            select(func.count(Claim.id))
            .join(Farm, Farm.id == Claim.farm_id)
            .where(Farm.village == farm.village)
        )
    ).scalar_one()
    village_farms = (
        await db.execute(select(func.count(Farm.id)).where(Farm.village == farm.village))
    ).scalar_one()
    village_cluster_rate = min(1.0, float(village_claims + 1) / max(1.0, float(village_farms) * 2.0))

    distance_km = _haversine_km(
        float(farm.latitude), float(farm.longitude), reported_latitude, reported_longitude
    )
    days_since_start = max(0, (incident_date - fp.start_date).days)
    claimed_amount = round(float(fp.sum_insured) * (claimed_damage_pct / 100.0) * float(policy.policy_factor), 2)

    fraud_input = FraudFeatureInput(
        claim_amount_ratio=min(2.0, claimed_amount / max(1.0, float(fp.sum_insured))),
        claimed_damage_pct=claimed_damage_pct,
        weather_severity_score=float(weather.get("severity_score", 0.4)),
        days_since_policy_start=min(365, days_since_start),
        prior_claims_count=int(prior_claims),
        duplicate_image_match=1 if any_duplicate_hash else 0,
        location_distance_km=min(500.0, distance_km),
        multi_insurer_overlap=1 if other_insurer_policies > 0 else 0,
        village_cluster_claim_rate=round(village_cluster_rate, 3),
        exif_mismatch=exif_mismatch,
    )
    fraud_result = get_fraud_engine().score(fraud_input)

    claim_num = f"CLM-{date.today().year}-{uuid.uuid4().hex[:6].upper()}"
    recommended_payout = assessment.payout_estimate.net_payout if assessment.payout_estimate else 0.0

    claim = Claim(
        claim_number=claim_num,
        farmer_policy_id=fp.id,
        farmer_id=current_user.id,
        farm_id=farm.id,
        insurer_id=fp.insurer_id,
        damage_cause=damage_cause,
        incident_date=incident_date,
        description=description.strip(),
        reported_latitude=reported_latitude,
        reported_longitude=reported_longitude,
        claimed_damage_pct=claimed_damage_pct,
        claimed_amount=claimed_amount,
        assessed_damage_pct=assessment.estimated_damage_pct,
        recommended_payout=recommended_payout,
        status="SUBMITTED",
        ai_recommendation=f"{assessment.recommendation_note} Fraud risk: {fraud_result.risk_level} ({fraud_result.risk_score}/100).",
        damage_assessment_json=assessment.model_dump(),
        fraud_score=fraud_result.risk_score,
        fraud_risk_level=fraud_result.risk_level,
        fraud_reasons=[r.model_dump() for r in fraud_result.top_factors],
        weather_snapshot=weather,
        ndvi_score=assessment.breakdown.ndvi_score,
    )
    db.add(claim)
    await db.flush()

    for ev in evidence_records:
        db.add(
            ClaimEvidence(
                claim_id=claim.id,
                insurer_id=fp.insurer_id,
                uploaded_by=current_user.id,
                file_name=ev["file_name"],
                file_type=ev["file_type"],
                file_url=ev["file_url"],
                storage_path=ev["storage_path"],
                sha256_hash=ev["sha256_hash"],
                is_duplicate_hash=ev["is_duplicate_hash"],
                exif_metadata=ev["exif_metadata"],
                green_pixel_ratio=assessment.breakdown.green_pixel_ratio if image_bytes_list else None,
            )
        )

    db.add(
        ClaimStatusHistory(
            claim_id=claim.id,
            insurer_id=fp.insurer_id,
            from_status=None,
            to_status="SUBMITTED",
            changed_by=current_user.id,
            note=f"Claim submitted by farmer. AI damage estimate: {assessment.estimated_damage_pct}%, Fraud score: {fraud_result.risk_score}/100.",
        )
    )
    db.add(
        Notification(
            user_id=current_user.id,
            insurer_id=fp.insurer_id,
            category="CLAIM_UPDATE",
            title=f"Claim {claim_num} Submitted",
            message=f"Your claim for {farm.crop_type} ({damage_cause}) has been submitted for insurer officer review.",
            severity="INFO",
        )
    )
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=fp.insurer_id,
        action="CLAIM_SUBMITTED",
        entity_type="claim",
        entity_id=str(claim.id),
        details={"claim_number": claim_num, "fraud_score": fraud_result.risk_score, "assessed_damage": assessment.estimated_damage_pct},
    )
    return (await _enrich_claims(db, [claim], include_details=True))[0]


@router.get("/insurer/analytics")
async def insurer_analytics(
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR")),
    db: AsyncSession = Depends(get_db),
):
    iid = current_user.insurer_id
    fps = (await db.execute(select(FarmerPolicy).where(FarmerPolicy.insurer_id == iid))).scalars().all()
    claims = (await db.execute(select(Claim).where(Claim.insurer_id == iid))).scalars().all()
    payments = (await db.execute(select(Payment).where(Payment.insurer_id == iid))).scalars().all()

    total_premiums = sum(float(p.amount) for p in payments if p.payment_type == "PREMIUM")
    total_payouts = sum(float(p.amount) for p in payments if p.payment_type == "PAYOUT")
    loss_ratio = round((total_payouts / total_premiums) * 100.0, 1) if total_premiums > 0 else 0.0

    by_status: Dict[str, int] = {}
    by_cause: Dict[str, int] = {}
    risk_dist: Dict[str, int] = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    for c in claims:
        by_status[c.status] = by_status.get(c.status, 0) + 1
        by_cause[c.damage_cause] = by_cause.get(c.damage_cause, 0) + 1
        risk_dist[c.fraud_risk_level] = risk_dist.get(c.fraud_risk_level, 0) + 1

    return {
        "kpis": {
            "active_policies": sum(1 for fp in fps if fp.status == "ACTIVE"),
            "unique_farmers": len({fp.farmer_id for fp in fps}),
            "open_claims": sum(1 for c in claims if c.status in ("SUBMITTED", "UNDER_REVIEW", "INFO_REQUESTED", "INVESTIGATION")),
            "fraud_alerts": sum(1 for c in claims if float(c.fraud_score) >= 60.0),
            "total_premiums": round(total_premiums, 2),
            "total_payouts": round(total_payouts, 2),
            "loss_ratio_pct": loss_ratio,
        },
        "claims_by_status": [{"name": k, "count": v} for k, v in by_status.items()],
        "claims_by_cause": [{"name": k, "count": v} for k, v in by_cause.items()],
        "fraud_risk_distribution": [{"name": k, "count": v} for k, v in risk_dist.items()],
    }


@router.get("/insurer/farmers")
async def insurer_farmers(
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR")),
    db: AsyncSession = Depends(get_db),
):
    iid = current_user.insurer_id
    fps = (await db.execute(select(FarmerPolicy).where(FarmerPolicy.insurer_id == iid))).scalars().all()
    if not fps:
        return []
    farmer_ids = {fp.farmer_id for fp in fps}
    farm_ids = {fp.farm_id for fp in fps}
    farmers = {
        u.id: u for u in (await db.execute(select(User).where(User.id.in_(farmer_ids)))).scalars().all()
    }
    farms = {
        f.id: f for f in (await db.execute(select(Farm).where(Farm.id.in_(farm_ids)))).scalars().all()
    }

    rows = []
    for f_id, farmer in farmers.items():
        farmer_fps = [x for x in fps if x.farmer_id == f_id]
        farmer_farms = [farms[x.farm_id] for x in farmer_fps if x.farm_id in farms]
        rows.append(
            {
                "farmer_id": str(farmer.id),
                "full_name": farmer.full_name,
                "phone": farmer.phone,
                "village": farmer.village,
                "district": farmer.district,
                "state": farmer.state,
                "active_policies": sum(1 for x in farmer_fps if x.status == "ACTIVE"),
                "total_sum_insured": round(sum(float(x.sum_insured) for x in farmer_fps), 2),
                "farms": [
                    {
                        "id": str(fm.id),
                        "farm_name": fm.farm_name,
                        "crop_type": fm.crop_type,
                        "land_area_acres": float(fm.land_area_acres),
                        "khasra_no": fm.survey_khasra_no,
                    }
                    for fm in farmer_farms
                ],
            }
        )
    if search:
        q = search.strip().lower()
        rows = [
            r
            for r in rows
            if q in r["full_name"].lower()
            or (r["phone"] and q in r["phone"])
            or (r["district"] and q in r["district"].lower())
        ]
    return rows


@router.get("/insurer/investigators")
async def list_insurer_investigators(
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(User).where(User.role == "INVESTIGATOR", User.is_active.is_(True))
    if current_user.role != "PLATFORM_ADMIN":
        stmt = stmt.where(User.insurer_id == current_user.insurer_id)
    users = (await db.execute(stmt)).scalars().all()
    return [
        {"id": str(u.id), "full_name": u.full_name, "email": u.email, "phone": u.phone}
        for u in users
    ]


@router.get("/export")
async def export_claims(
    format: str = Query(default="csv", pattern="^(csv|pdf)$"),
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Claim).order_by(Claim.created_at.desc())
    if current_user.role != "PLATFORM_ADMIN":
        stmt = stmt.where(Claim.insurer_id == current_user.insurer_id)
    claims = (await db.execute(stmt)).scalars().all()
    enriched = await _enrich_claims(db, claims)

    if format == "pdf":
        lines = [
            (
                c.claim_number,
                f"{c.farmer_name or ''} | {c.damage_cause} | {c.status} | Fraud {c.fraud_score} | INR {float(c.approved_payout or c.recommended_payout or 0):,.0f}",
            )
            for c in enriched[:30]
        ]
        pdf = build_simple_pdf(
            title="BimaRakshak AI - Insurer Claims Register",
            subtitle=f"Total Claims Exported: {len(enriched)}",
            lines=lines or [("No claims", "No records available for export")],
        )
        return Response(
            content=pdf,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="claims-register.pdf"'},
        )

    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Claim Number",
            "Farmer",
            "Crop",
            "District",
            "Damage Cause",
            "Claimed %",
            "Assessed %",
            "Recommended Payout",
            "Approved Payout",
            "Fraud Score",
            "Risk Level",
            "Status",
        ]
    )
    for c in enriched:
        writer.writerow(
            [
                c.claim_number,
                c.farmer_name,
                c.crop_type,
                c.district,
                c.damage_cause,
                float(c.claimed_damage_pct),
                float(c.assessed_damage_pct or 0),
                float(c.recommended_payout or 0),
                float(c.approved_payout or 0),
                float(c.fraud_score),
                c.fraud_risk_level,
                c.status,
            ]
        )
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="claims-register.csv"'},
    )


@router.get("/{claim_id}", response_model=ClaimOut)
async def get_claim_detail(
    claim_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    claim = (await db.execute(select(Claim).where(Claim.id == claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if current_user.role == "FARMER" and claim.farmer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    if current_user.role in ("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR") and claim.insurer_id != current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Tenant isolation violation")
    return (await _enrich_claims(db, [claim], include_details=True))[0]


@router.post("/{claim_id}/decision", response_model=ClaimOut)
async def officer_claim_decision(
    claim_id: UUID,
    payload: ClaimDecisionRequest,
    current_user: User = Depends(require_roles("INSURER_OFFICER", "INSURER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Human-in-the-loop claim decision endpoint.
    AI never auto-approves or rejects; only authorized insurer officers may record a decision.
    """
    claim = (await db.execute(select(Claim).where(Claim.id == claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if claim.insurer_id != current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Tenant isolation violation: claim belongs to another insurer")
    if claim.status == "PAID":
        raise HTTPException(status_code=400, detail="Paid claims cannot be modified")

    prev_status = claim.status
    claim.status = payload.decision
    claim.decision_by = current_user.id
    claim.decision_reason = payload.reason.strip()
    claim.decision_at = datetime.now(timezone.utc)
    if payload.decision == "APPROVED":
        claim.approved_payout = (
            payload.approved_payout
            if payload.approved_payout is not None
            else float(claim.recommended_payout or claim.claimed_amount)
        )
    elif payload.decision == "REJECTED":
        claim.approved_payout = 0.0

    db.add(
        ClaimStatusHistory(
            claim_id=claim.id,
            insurer_id=claim.insurer_id,
            from_status=prev_status,
            to_status=payload.decision,
            changed_by=current_user.id,
            note=payload.reason.strip(),
        )
    )
    db.add(
        Notification(
            user_id=claim.farmer_id,
            insurer_id=claim.insurer_id,
            category="CLAIM_UPDATE",
            title=f"Claim {claim.claim_number}: {payload.decision}",
            message=payload.reason.strip(),
            severity="INFO" if payload.decision == "APPROVED" else "WARNING",
        )
    )
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=claim.insurer_id,
        action=f"CLAIM_{payload.decision}",
        entity_type="claim",
        entity_id=str(claim.id),
        details={"approved_payout": float(claim.approved_payout or 0), "reason": payload.reason},
    )
    await db.flush()
    await db.refresh(claim)
    return (await _enrich_claims(db, [claim], include_details=True))[0]


@router.post("/{claim_id}/assign-investigator", response_model=ClaimOut)
async def assign_investigator(
    claim_id: UUID,
    payload: AssignInvestigatorRequest,
    current_user: User = Depends(require_roles("INSURER_OFFICER", "INSURER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    claim = (await db.execute(select(Claim).where(Claim.id == claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if claim.insurer_id != current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Tenant isolation violation")

    inv = (
        await db.execute(
            select(User).where(
                User.id == payload.investigator_id,
                User.insurer_id == current_user.insurer_id,
                User.role == "INVESTIGATOR",
            )
        )
    ).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=404, detail="Investigator not found in your insurer organization")

    prev_status = claim.status
    claim.assigned_investigator_id = inv.id
    claim.status = "INVESTIGATION"
    if payload.notes:
        claim.investigation_notes = payload.notes.strip()

    db.add(
        ClaimStatusHistory(
            claim_id=claim.id,
            insurer_id=claim.insurer_id,
            from_status=prev_status,
            to_status="INVESTIGATION",
            changed_by=current_user.id,
            note=f"Assigned to field investigator {inv.full_name}. {payload.notes or ''}".strip(),
        )
    )
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=claim.insurer_id,
        action="CLAIM_INVESTIGATOR_ASSIGNED",
        entity_type="claim",
        entity_id=str(claim.id),
        details={"investigator_id": str(inv.id), "investigator_name": inv.full_name},
    )
    await db.flush()
    await db.refresh(claim)
    return (await _enrich_claims(db, [claim], include_details=True))[0]


@router.post("/{claim_id}/investigation-notes", response_model=ClaimOut)
async def update_investigation_notes(
    claim_id: UUID,
    payload: InvestigationUpdateRequest,
    current_user: User = Depends(require_roles("INVESTIGATOR", "INSURER_OFFICER", "INSURER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    claim = (await db.execute(select(Claim).where(Claim.id == claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if claim.insurer_id != current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Tenant isolation violation")

    prev = claim.status
    claim.investigation_notes = payload.investigation_notes.strip()
    if payload.recommended_status:
        claim.status = payload.recommended_status

    db.add(
        ClaimStatusHistory(
            claim_id=claim.id,
            insurer_id=claim.insurer_id,
            from_status=prev,
            to_status=claim.status,
            changed_by=current_user.id,
            note=f"Investigation update: {payload.investigation_notes.strip()}",
        )
    )
    await db.flush()
    await db.refresh(claim)
    return (await _enrich_claims(db, [claim], include_details=True))[0]


@router.post("/{claim_id}/settle", response_model=ClaimOut)
async def settle_approved_claim(
    claim_id: UUID,
    payload: SettleClaimRequest,
    current_user: User = Depends(require_roles("INSURER_OFFICER", "INSURER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    claim = (await db.execute(select(Claim).where(Claim.id == claim_id))).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if claim.insurer_id != current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Tenant isolation violation")
    if claim.status != "APPROVED":
        raise HTTPException(status_code=400, detail="Only APPROVED claims can be settled")

    payout_amount = float(claim.approved_payout or claim.recommended_payout or 0.0)
    if payout_amount <= 0:
        raise HTTPException(status_code=400, detail="Approved payout amount must be positive")

    ref = payload.settlement_reference or f"DBT-{uuid.uuid4().hex[:10].upper()}"
    claim.status = "PAID"
    claim.settlement_reference = ref
    claim.settled_at = datetime.now(timezone.utc)

    db.add(
        Payment(
            transaction_ref=ref,
            farmer_id=claim.farmer_id,
            insurer_id=claim.insurer_id,
            farmer_policy_id=claim.farmer_policy_id,
            claim_id=claim.id,
            payment_type="PAYOUT",
            amount=payout_amount,
            payment_method=payload.payment_method,
            status="SUCCESS",
        )
    )
    db.add(
        ClaimStatusHistory(
            claim_id=claim.id,
            insurer_id=claim.insurer_id,
            from_status="APPROVED",
            to_status="PAID",
            changed_by=current_user.id,
            note=f"Payout INR {payout_amount:,.2f} settled via {payload.payment_method} (Ref: {ref}).",
        )
    )
    db.add(
        Notification(
            user_id=claim.farmer_id,
            insurer_id=claim.insurer_id,
            category="CLAIM_UPDATE",
            title=f"Payout Credited: INR {payout_amount:,.2f}",
            message=f"Claim {claim.claim_number} has been settled via {payload.payment_method}. Ref: {ref}.",
            severity="INFO",
        )
    )
    await write_audit_log(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        insurer_id=claim.insurer_id,
        action="CLAIM_SETTLED",
        entity_type="claim",
        entity_id=str(claim.id),
        details={"payout_amount": payout_amount, "settlement_reference": ref},
    )
    await db.flush()
    await db.refresh(claim)
    return (await _enrich_claims(db, [claim], include_details=True))[0]
