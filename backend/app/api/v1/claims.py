import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
import json
import math
from typing import Any, Dict, List, Optional
from uuid import UUID
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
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
    analyze_image_evidence,
    extract_image_metadata_and_hash,
    run_multimodal_damage_assessment,
)
from app.services.fraud_ml import get_fraud_engine
from app.services.ledger import build_policy_ledger_map, get_policy_ledger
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
    ledger_map = await build_policy_ledger_map(db, list(fp_map.values()), policy_map=pol_map)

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
        ledger = ledger_map.get(c.farmer_policy_id, {})
        dmg_json = c.damage_assessment_json or {}
        fraud_bd = dmg_json.get("fraud_breakdown") or {}
        raw_reasons = c.fraud_reasons or []
        hard_rules = fraud_bd.get("hard_rule_flags") or [
            r for r in raw_reasons if r.get("direction") == "HARD_RULE"
        ]
        model_contribs = fraud_bd.get("model_contributions") or [
            r for r in raw_reasons if r.get("direction") != "HARD_RULE"
        ]
        fast_track_limit = float(get_settings().MICROSHIELD_FASTTRACK_LIMIT)
        is_fast_track = bool(
            farm is not None
            and float(farm.land_area_acres) <= 2.0
            and c.fraud_risk_level == "LOW"
            and float(c.claimed_amount) <= fast_track_limit
        )
        sla_hours = None
        if is_fast_track and c.status in ("SUBMITTED", "UNDER_REVIEW", "INFO_REQUESTED", "INVESTIGATION"):
            created = c.created_at
            if created and created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            elapsed_h = int((datetime.now(timezone.utc) - created).total_seconds() // 3600) if created else 0
            sla_hours = 48 - elapsed_h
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
                total_approved=ledger.get("approved_total", fp.total_approved if fp else Decimal("0.00")),
                total_paid=ledger.get("paid_total", fp.total_paid if fp else Decimal("0.00")),
                remaining_sum_insured=ledger.get("remaining", fp.sum_insured if fp else None),
                damage_compensated_pct=ledger.get("damage_compensated_pct", Decimal("0.00")),
                policy_valid_till=ledger.get("valid_till", fp.end_date if fp else None),
                policy_status=ledger.get("status", fp.status if fp else None),
                deductible_scope=ledger.get("deductible_scope", pol.deductible_scope if pol else "PER_POLICY"),
                deductible_already_applied=ledger.get("deductible_already_applied", False),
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
                fraud_reasons=raw_reasons,
                fraud_hard_rules=hard_rules,
                fraud_model_contributions=model_contribs,
                fast_track_eligible=is_fast_track,
                sla_hours_remaining=sla_hours,
                land_area_acres=farm.land_area_acres if farm else None,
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
    capture_metadata: Optional[str] = Form(default=None),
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

    ledger = await get_policy_ledger(db, fp.id)
    if ledger["status"] == "EXPIRED":
        raise HTTPException(
            status_code=400,
            detail=f"Policy {fp.policy_number} is EXPIRED (valid till {fp.end_date}) and cannot accept new claims.",
        )
    if ledger["status"] == "EXHAUSTED":
        raise HTTPException(
            status_code=400,
            detail=f"Policy {fp.policy_number} is EXHAUSTED (INR 0.00 remaining sum insured). Enroll in a new policy for the next season.",
        )
    if ledger["status"] != "ACTIVE":
        raise HTTPException(
            status_code=400,
            detail=f"Policy {fp.policy_number} is {ledger['status']}. Only ACTIVE policies are eligible for claim submission.",
        )
    today = date.today()
    if incident_date > today:
        raise HTTPException(
            status_code=400,
            detail=f"Incident date ({incident_date}) cannot be in the future.",
        )
    if incident_date < fp.start_date or incident_date > fp.end_date:
        raise HTTPException(
            status_code=400,
            detail=f"Incident date ({incident_date}) must fall within policy coverage window ({fp.start_date} to {fp.end_date}).",
        )
    remaining = float(ledger["remaining"])
    if remaining <= 0:
        raise HTTPException(
            status_code=400,
            detail=f"Policy {fp.policy_number} has INR 0.00 remaining sum insured and cannot accept further claims.",
        )

    farm = (await db.execute(select(Farm).where(Farm.id == fp.farm_id))).scalar_one()
    policy = (await db.execute(select(Policy).where(Policy.id == fp.policy_id))).scalar_one()

    claim_window = int(getattr(policy, "claim_window_days", 7) or 7)
    days_late = (today - incident_date).days
    if days_late > claim_window:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Late intimation: incident ({incident_date}) was {days_late} days ago, "
                f"exceeding the {claim_window}-day reporting window."
            ),
        )

    dup_claim = (
        await db.execute(
            select(Claim.id, Claim.claim_number)
            .where(
                Claim.farmer_policy_id == fp.id,
                Claim.damage_cause == damage_cause,
                Claim.status != "REJECTED",
                Claim.incident_date >= incident_date - timedelta(days=3),
                Claim.incident_date <= incident_date + timedelta(days=3),
            )
            .limit(1)
        )
    ).first()
    if dup_claim:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Duplicate/overlapping claim ({dup_claim.claim_number}) already exists for "
                f"{damage_cause} within +/- 3 days of {incident_date}."
            ),
        )

    parsed_capture_meta: List[Dict[str, Any]] = []
    if capture_metadata:
        try:
            loaded = json.loads(capture_metadata)
            if isinstance(loaded, list):
                parsed_capture_meta = [x for x in loaded if isinstance(x, dict)]
        except Exception:
            parsed_capture_meta = []

    # Read & inspect uploaded evidence files (SHA-256, pHash, EXIF, and live capture provenance)
    image_bytes_list: List[bytes] = []
    evidence_records: List[Dict[str, Any]] = []
    any_duplicate_hash = False
    max_exif_mismatch = 0.0
    max_capture_dist_km = 0.0
    submission_ts = datetime.now(timezone.utc)

    for idx, f in enumerate(files):
        raw = await f.read()
        if not raw:
            continue
        cap_info = parsed_capture_meta[idx] if idx < len(parsed_capture_meta) else {}
        cap_method = str(cap_info.get("capture_method") or "gallery")
        cap_lat = cap_info.get("latitude")
        cap_lon = cap_info.get("longitude")
        cap_acc = cap_info.get("accuracy_m")
        cap_at = cap_info.get("captured_at")

        sha256, phash, exif, file_exif_score = analyze_image_evidence(
            content=raw,
            incident_date=incident_date,
            submission_time=submission_ts,
            farm_lat=float(farm.latitude),
            farm_lon=float(farm.longitude),
            capture_method=cap_method,
            capture_lat=float(cap_lat) if cap_lat is not None else None,
            capture_lon=float(cap_lon) if cap_lon is not None else None,
            capture_accuracy_m=float(cap_acc) if cap_acc is not None else None,
            capture_timestamp=str(cap_at) if cap_at else None,
        )
        max_exif_mismatch = max(max_exif_mismatch, file_exif_score)
        if cap_lat is not None and cap_lon is not None:
            cap_dist = _haversine_km(float(farm.latitude), float(farm.longitude), float(cap_lat), float(cap_lon))
            max_capture_dist_km = max(max_capture_dist_km, cap_dist)
            exif["capture_distance_km"] = cap_dist

        # Cross-tenant exact + near-duplicate pHash check via SECURITY DEFINER SQL function
        is_dup = False
        try:
            dup_res = (
                await db.execute(
                    text("SELECT exact_match_count, near_match_count, has_duplicate FROM public.check_evidence_duplicate(:sha, :ph, 8, NULL)"),
                    {"sha": sha256, "ph": phash},
                )
            ).first()
            if dup_res and dup_res.has_duplicate:
                is_dup = True
                exif["exact_match_count"] = int(dup_res.exact_match_count or 0)
                exif["near_match_count"] = int(dup_res.near_match_count or 0)
        except Exception:
            existing_hash = (
                await db.execute(select(ClaimEvidence.id).where(ClaimEvidence.sha256_hash == sha256).limit(1))
            ).scalar_one_or_none()
            is_dup = existing_hash is not None

        if is_dup:
            any_duplicate_hash = True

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
                "phash": phash,
                "is_duplicate_hash": is_dup,
                "exif_metadata": exif,
            }
        )

    # Fetch weather ending on incident_date + run CropLoss Intelligence assessment
    weather = await fetch_weather_snapshot(
        float(farm.latitude),
        float(farm.longitude),
        damage_cause,
        incident_date=incident_date,
    )
    assessment = run_multimodal_damage_assessment(
        image_bytes_list=image_bytes_list,
        latitude=float(farm.latitude),
        longitude=float(farm.longitude),
        crop_type=farm.crop_type,
        weather_snapshot=weather,
        claimed_damage_pct=claimed_damage_pct,
        sum_insured=remaining,
        min_damage_threshold_pct=float(policy.min_damage_threshold_pct),
        deductible_pct=float(policy.deductible_pct),
        policy_factor=float(policy.policy_factor),
        remaining_sum_insured=remaining,
        deductible_scope=policy.deductible_scope,
        deductible_already_applied=ledger["deductible_already_applied"],
        incident_date=incident_date,
    )

    # Compute fraud signals
    prior_claims = (
        await db.execute(select(func.count(Claim.id)).where(Claim.farmer_id == current_user.id))
    ).scalar_one()

    cross_overlap_count = 0
    shared_identity_count = 0
    try:
        ov_res = (
            await db.execute(
                text(
                    "SELECT cross_insurer_plot_overlap_count, shared_identity_farmer_count "
                    "FROM public.check_plot_and_identity_overlap(:village, :survey, :fid, :phone, :bank, :iid)"
                ),
                {
                    "village": farm.village,
                    "survey": farm.survey_number or farm.survey_khasra_no,
                    "fid": str(current_user.id),
                    "phone": current_user.phone,
                    "bank": current_user.bank_account_last4,
                    "iid": str(fp.insurer_id),
                },
            )
        ).first()
        if ov_res:
            cross_overlap_count = int(ov_res.cross_insurer_plot_overlap_count or 0)
            shared_identity_count = int(ov_res.shared_identity_farmer_count or 0)
    except Exception:
        cross_overlap_count = int(
            (
                await db.execute(
                    select(func.count(FarmerPolicy.id)).where(
                        FarmerPolicy.farm_id == farm.id,
                        FarmerPolicy.status == "ACTIVE",
                        FarmerPolicy.insurer_id != fp.insurer_id,
                    )
                )
            ).scalar_one()
        )

    # 60-day same-peril village cluster rate shrunk toward prior when < 5 active policies
    window_start = today - timedelta(days=60)
    village_peril_claims_60d = int(
        (
            await db.execute(
                select(func.count(Claim.id))
                .join(Farm, Farm.id == Claim.farm_id)
                .where(
                    func.lower(Farm.village) == farm.village.strip().lower(),
                    Claim.damage_cause == damage_cause,
                    Claim.incident_date >= window_start,
                )
            )
        ).scalar_one()
    )
    active_village_policies = int(
        (
            await db.execute(
                select(func.count(FarmerPolicy.id))
                .join(Farm, Farm.id == FarmerPolicy.farm_id)
                .where(
                    func.lower(Farm.village) == farm.village.strip().lower(),
                    FarmerPolicy.status == "ACTIVE",
                )
            )
        ).scalar_one()
    )
    if active_village_policies < 5:
        prior_weight = 5.0
        prior_rate = 0.10
        village_cluster_rate = min(
            1.0,
            (village_peril_claims_60d + 1 + prior_weight * prior_rate) / (active_village_policies + prior_weight),
        )
    else:
        village_cluster_rate = min(1.0, (village_peril_claims_60d + 1) / float(active_village_policies))

    raw_weather_sev = weather.get("severity_score")
    weather_adj_cluster = (
        round(min(1.0, village_cluster_rate * (1.0 - float(raw_weather_sev))), 4)
        if raw_weather_sev is not None
        else round(village_cluster_rate * 0.5, 4)
    )

    reported_dist_km = _haversine_km(
        float(farm.latitude), float(farm.longitude), reported_latitude, reported_longitude
    )
    distance_km = max(reported_dist_km, max_capture_dist_km)
    days_since_start = max(0, (incident_date - fp.start_date).days)
    claimed_amount = round(min(remaining, remaining * (claimed_damage_pct / 100.0) * float(policy.policy_factor)), 2)

    fraud_input = FraudFeatureInput(
        claim_amount_ratio=min(2.0, claimed_amount / max(1.0, remaining)),
        claimed_damage_pct=claimed_damage_pct,
        weather_severity_score=float(raw_weather_sev) if raw_weather_sev is not None else None,
        days_since_policy_start=min(365, days_since_start),
        prior_claims_count=int(prior_claims),
        duplicate_image_match=1 if any_duplicate_hash else 0,
        location_distance_km=min(500.0, distance_km),
        multi_insurer_overlap=1 if cross_overlap_count > 0 else 0,
        village_cluster_claim_rate=round(village_cluster_rate, 3),
        weather_adjusted_cluster_rate=weather_adj_cluster,
        exif_mismatch=round(max_exif_mismatch, 3),
        shared_identity_count=shared_identity_count,
    )
    fraud_result = get_fraud_engine().score(fraud_input)

    claim_num = f"CLM-{date.today().year}-{uuid.uuid4().hex[:6].upper()}"
    recommended_payout = (
        round(min(remaining, assessment.payout_estimate.net_payout), 2)
        if assessment.payout_estimate
        else 0.0
    )
    ind_min = (
        assessment.payout_estimate.indicative_min_payout
        if assessment.payout_estimate and assessment.payout_estimate.indicative_min_payout is not None
        else round(recommended_payout * 0.85, 2)
    )
    ind_max = (
        assessment.payout_estimate.indicative_max_payout
        if assessment.payout_estimate and assessment.payout_estimate.indicative_max_payout is not None
        else round(min(remaining, recommended_payout * 1.15), 2)
    )

    assessment_payload = assessment.model_dump()
    assessment_payload["fraud_breakdown"] = {
        "hard_rule_flags": [r.model_dump() for r in fraud_result.hard_rule_flags],
        "model_contributions": [r.model_dump() for r in fraud_result.model_contributions],
    }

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
        ai_recommendation=(
            f"{assessment.recommendation_note} Indicative payout range (advisory): "
            f"INR {ind_min:,.2f} - INR {ind_max:,.2f} (remaining cover INR {remaining:,.2f}). "
            f"Fraud risk: {fraud_result.risk_level} ({fraud_result.risk_score}/100)."
        ),
        damage_assessment_json=assessment_payload,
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
                phash=ev.get("phash"),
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

    # Algorithmic fairness slices by district, crop type, and farm-size bucket
    farm_ids = {c.farm_id for c in claims}
    farm_map = (
        {
            f.id: f
            for f in (await db.execute(select(Farm).where(Farm.id.in_(farm_ids)))).scalars().all()
        }
        if farm_ids
        else {}
    )

    def _agg_fairness(groups: Dict[str, List[Claim]]):
        out = []
        for grp, items in sorted(groups.items()):
            cnt = len(items)
            avg_s = round(sum(float(x.fraud_score) for x in items) / cnt, 2) if cnt else 0.0
            flagged = sum(1 for x in items if float(x.fraud_score) >= 60.0 or x.fraud_risk_level in ("HIGH", "CRITICAL"))
            out.append(
                {
                    "group": grp,
                    "claim_count": cnt,
                    "avg_risk_score": avg_s,
                    "flag_rate_pct": round((flagged / cnt) * 100.0, 1) if cnt else 0.0,
                }
            )
        return out

    by_district_raw: Dict[str, List[Claim]] = {}
    by_crop_raw: Dict[str, List[Claim]] = {}
    by_size_raw: Dict[str, List[Claim]] = {}
    for c in claims:
        fm = farm_map.get(c.farm_id)
        dist = fm.district if fm and fm.district else "Unknown"
        crop = fm.crop_type if fm and fm.crop_type else "Unknown"
        area = float(fm.land_area_acres) if fm else 1.0
        bucket = "Small (<= 1 ac)" if area <= 1.0 else ("Marginal (1-2 ac)" if area <= 2.0 else "Medium (> 2 ac)")
        by_district_raw.setdefault(dist, []).append(c)
        by_crop_raw.setdefault(crop, []).append(c)
        by_size_raw.setdefault(bucket, []).append(c)

    by_district = _agg_fairness(by_district_raw)
    by_crop = _agg_fairness(by_crop_raw)
    by_farm_size = _agg_fairness(by_size_raw)
    all_rates = [r["flag_rate_pct"] for r in (by_district + by_crop + by_farm_size) if r["claim_count"] > 0]
    max_gap = round((max(all_rates) - min(all_rates)) if len(all_rates) >= 2 else 0.0, 1)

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
        "fairness": {
            "by_district": by_district,
            "by_crop": by_crop,
            "by_farm_size": by_farm_size,
            "max_flag_gap_pct": max_gap,
            "advisory": "Large gaps in flag rates or average risk scores across groups require human governance review.",
        },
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

    # Lock farmer_policies row with SELECT ... FOR UPDATE before validating/mutating ledger totals
    ledger = await get_policy_ledger(db, claim.farmer_policy_id, for_update=True)
    fp = (await db.execute(select(FarmerPolicy).where(FarmerPolicy.id == claim.farmer_policy_id))).scalar_one()

    prev_status = claim.status
    prior_self_approved = (
        Decimal(str(claim.approved_payout or 0)).quantize(Decimal("0.01"))
        if prev_status == "APPROVED"
        else Decimal("0.00")
    )
    remaining_before = min(
        Decimal(str(fp.sum_insured)).quantize(Decimal("0.01")),
        (ledger["remaining"] + prior_self_approved).quantize(Decimal("0.01")),
    )
    other_approved = max(Decimal("0.00"), ledger["approved_total"] - prior_self_approved)

    if payload.decision == "APPROVED":
        if payload.approved_payout is None:
            raise HTTPException(
                status_code=400,
                detail="Officer must enter approved_payout explicitly; AI payout is advisory only.",
            )
        requested = Decimal(str(payload.approved_payout)).quantize(Decimal("0.01"))
        if requested <= Decimal("0.00"):
            raise HTTPException(status_code=400, detail="Approved payout must be greater than 0")
        if requested > remaining_before:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Approved payout (INR {requested:,.2f}) exceeds remaining sum insured "
                    f"(INR {remaining_before:,.2f})."
                ),
            )
        claim.approved_payout = requested
        fp.total_approved = (other_approved + requested).quantize(Decimal("0.01"))
    elif payload.decision == "REJECTED":
        claim.approved_payout = Decimal("0.00")
        fp.total_approved = other_approved.quantize(Decimal("0.01"))
    else:
        if prev_status == "APPROVED":
            claim.approved_payout = Decimal("0.00")
            fp.total_approved = other_approved.quantize(Decimal("0.01"))

    remaining_after = max(
        Decimal("0.00"),
        Decimal(str(fp.sum_insured)).quantize(Decimal("0.01")) - Decimal(str(fp.total_approved or 0)).quantize(Decimal("0.01")),
    )

    claim.status = payload.decision
    claim.decision_by = current_user.id
    claim.decision_reason = payload.reason.strip()
    claim.decision_at = datetime.now(timezone.utc)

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
        details={
            "approved_payout": float(claim.approved_payout or 0),
            "remaining_before": float(remaining_before),
            "remaining_after": float(remaining_after),
            "reason": payload.reason,
        },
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

    # Lock farmer_policies row with SELECT ... FOR UPDATE before settling
    ledger = await get_policy_ledger(db, claim.farmer_policy_id, for_update=True)
    fp = (await db.execute(select(FarmerPolicy).where(FarmerPolicy.id == claim.farmer_policy_id))).scalar_one()

    payout_dec = Decimal(str(claim.approved_payout or 0)).quantize(Decimal("0.01"))
    if payout_dec <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="Approved payout amount must be positive")

    other_approved = max(Decimal("0.00"), ledger["approved_total"] - payout_dec)
    max_settleable = max(Decimal("0.00"), ledger["sum_insured"] - other_approved)
    if payout_dec > max_settleable:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Settlement payout (INR {payout_dec:,.2f}) exceeds remaining sum insured "
                f"(INR {max_settleable:,.2f})."
            ),
        )

    remaining_before = max(Decimal("0.00"), ledger["sum_insured"] - ledger["paid_total"])
    payout_amount = float(payout_dec)
    ref = payload.settlement_reference or f"DBT-{uuid.uuid4().hex[:10].upper()}"
    claim.status = "PAID"
    claim.settlement_reference = ref
    claim.settled_at = datetime.now(timezone.utc)

    fp.total_approved = (other_approved + payout_dec).quantize(Decimal("0.01"))
    fp.total_paid = (ledger["paid_total"] + payout_dec).quantize(Decimal("0.01"))
    remaining_after = max(Decimal("0.00"), ledger["sum_insured"] - fp.total_approved)
    if remaining_after <= Decimal("0.00"):
        fp.status = "EXHAUSTED"
    elif date.today() > fp.end_date and fp.status == "ACTIVE":
        fp.status = "EXPIRED"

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
            note=(
                f"Paid INR {payout_amount:,.2f} via {payload.payment_method} (Ref: {ref}). "
                f"Remaining cover: INR {float(remaining_after):,.2f}."
            ),
        )
    )
    db.add(
        Notification(
            user_id=claim.farmer_id,
            insurer_id=claim.insurer_id,
            category="CLAIM_UPDATE",
            title=f"Payout Credited: INR {payout_amount:,.2f}",
            message=(
                f"Claim {claim.claim_number} settled via {payload.payment_method} (Ref: {ref}). "
                f"Remaining cover: INR {float(remaining_after):,.2f}."
            ),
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
        details={
            "payout_amount": payout_amount,
            "settlement_reference": ref,
            "remaining_before": float(remaining_before),
            "remaining_after": float(remaining_after),
            "total_paid": float(fp.total_paid),
            "policy_status": fp.status,
        },
    )
    await db.flush()
    await db.refresh(claim)
    return (await _enrich_claims(db, [claim], include_details=True))[0]
