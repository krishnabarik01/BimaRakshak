from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.entities import Claim, Farm, User
from app.schemas.damage import (
    DamageAssessmentResponse,
    PayoutCalculationResponse,
    PayoutSimulateRequest,
)
from app.services.damage_ai import run_multimodal_damage_assessment
from app.services.payout import calculate_partial_damage_payout
from app.services.weather import fetch_weather_snapshot
from app.utils.pdf_report import build_simple_pdf

router = APIRouter(prefix="/damage", tags=["Damage Assessment & Micro-Insurance"])


@router.post("/assess", response_model=DamageAssessmentResponse)
async def assess_crop_damage(
    latitude: float = Form(20.2961),
    longitude: float = Form(85.8245),
    crop_type: str = Form("Paddy"),
    damage_cause: str = Form("FLOOD"),
    claimed_damage_pct: Optional[float] = Form(default=None),
    sum_insured: Optional[float] = Form(default=40000.0),
    min_damage_threshold_pct: float = Form(default=15.0),
    deductible_pct: float = Form(default=5.0),
    policy_factor: float = Form(default=1.0),
    images: List[UploadFile] = File(default=[]),
    current_user: User = Depends(
        require_roles("FARMER", "INSURER_OFFICER", "INSURER_ADMIN", "INVESTIGATOR", "PLATFORM_ADMIN")
    ),
):
    image_bytes_list: List[bytes] = []
    for img in images:
        raw = await img.read()
        if raw:
            image_bytes_list.append(raw)

    weather = await fetch_weather_snapshot(latitude, longitude, damage_cause)
    return run_multimodal_damage_assessment(
        image_bytes_list=image_bytes_list,
        latitude=latitude,
        longitude=longitude,
        crop_type=crop_type,
        weather_snapshot=weather,
        claimed_damage_pct=claimed_damage_pct,
        sum_insured=sum_insured,
        min_damage_threshold_pct=min_damage_threshold_pct,
        deductible_pct=deductible_pct,
        policy_factor=policy_factor,
    )


@router.post("/assess/pdf")
async def assess_crop_damage_pdf(
    latitude: float = Form(20.2961),
    longitude: float = Form(85.8245),
    crop_type: str = Form("Paddy"),
    damage_cause: str = Form("FLOOD"),
    sum_insured: float = Form(default=40000.0),
    min_damage_threshold_pct: float = Form(default=15.0),
    deductible_pct: float = Form(default=5.0),
    policy_factor: float = Form(default=1.0),
    images: List[UploadFile] = File(default=[]),
    current_user: User = Depends(
        require_roles("FARMER", "INSURER_OFFICER", "INSURER_ADMIN", "INVESTIGATOR", "PLATFORM_ADMIN")
    ),
):
    image_bytes_list: List[bytes] = []
    for img in images:
        raw = await img.read()
        if raw:
            image_bytes_list.append(raw)

    weather = await fetch_weather_snapshot(latitude, longitude, damage_cause)
    assessment = run_multimodal_damage_assessment(
        image_bytes_list=image_bytes_list,
        latitude=latitude,
        longitude=longitude,
        crop_type=crop_type,
        weather_snapshot=weather,
        sum_insured=sum_insured,
        min_damage_threshold_pct=min_damage_threshold_pct,
        deductible_pct=deductible_pct,
        policy_factor=policy_factor,
    )
    payout_amt = assessment.payout_estimate.net_payout if assessment.payout_estimate else 0.0
    pdf = build_simple_pdf(
        title="BimaRakshak AI - Crop Damage Assessment Report",
        subtitle=f"Assessment ID: {assessment.assessment_id} | Severity: {assessment.severity_band}",
        lines=[
            ("Crop & Peril:", f"{crop_type} ({damage_cause})"),
            ("Coordinates:", f"{latitude:.4f}, {longitude:.4f}"),
            ("Estimated Damage:", f"{assessment.estimated_damage_pct:.2f}% (Confidence {assessment.confidence * 100:.0f}%)"),
            ("Image Analysis:", f"{assessment.breakdown.image_damage_pct:.1f}% (Green Ratio {assessment.breakdown.green_pixel_ratio:.3f})"),
            ("NDVI Satellite Score:", f"{assessment.breakdown.ndvi_score} ({assessment.ndvi_source})"),
            ("Weather Severity:", f"{f'{assessment.breakdown.weather_severity_score:.2f}' if assessment.breakdown.weather_severity_score is not None else 'Weather unverified'} ({weather.get('advisory', '')})"),
            ("Recommended Payout:", f"INR {payout_amt:,.2f} (on Sum Insured INR {sum_insured:,.0f})"),
            ("Governance:", "AI recommendation only; final approval by Insurer Officer."),
        ],
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{assessment.assessment_id}.pdf"'},
    )


@router.post("/simulate-payout", response_model=PayoutCalculationResponse)
async def simulate_payout(
    payload: PayoutSimulateRequest,
    current_user: User = Depends(
        require_roles("FARMER", "INSURER_OFFICER", "INSURER_ADMIN", "INVESTIGATOR", "PLATFORM_ADMIN")
    ),
):
    return calculate_partial_damage_payout(
        sum_insured=payload.sum_insured,
        assessed_damage_pct=payload.assessed_damage_pct,
        min_damage_threshold_pct=payload.min_damage_threshold_pct,
        deductible_pct=payload.deductible_pct,
        policy_factor=payload.policy_factor,
        remaining_sum_insured=payload.remaining_sum_insured,
        deductible_scope=payload.deductible_scope,
        deductible_already_applied=payload.deductible_already_applied,
    )


@router.get("/claims/{claim_id}/report.pdf")
async def download_claim_damage_report(
    claim_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Claim).where(Claim.id == claim_id))
    claim = res.scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if current_user.role == "FARMER" and claim.farmer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    if current_user.role in ("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR") and claim.insurer_id != current_user.insurer_id:
        raise HTTPException(status_code=403, detail="Access denied")

    farm = (await db.execute(select(Farm).where(Farm.id == claim.farm_id))).scalar_one_or_none()
    pdf = build_simple_pdf(
        title="BimaRakshak AI - Claim Damage Intelligence Report",
        subtitle=f"Claim: {claim.claim_number} | Status: {claim.status}",
        lines=[
            ("Farm & Location:", f"{farm.farm_name if farm else 'Farm'} - {farm.village if farm else ''}, {farm.district if farm else ''}"),
            ("Crop & Peril:", f"{farm.crop_type if farm else ''} | Cause: {claim.damage_cause}"),
            ("Incident Date:", str(claim.incident_date)),
            ("Claimed vs Assessed:", f"Claimed {claim.claimed_damage_pct}% | AI Assessed {claim.assessed_damage_pct or 0}%"),
            ("Recommended Payout:", f"INR {float(claim.recommended_payout or 0):,.2f}"),
            ("Approved Payout:", f"INR {float(claim.approved_payout or 0):,.2f}"),
            ("Fraud Risk Score:", f"{claim.fraud_score}/100 ({claim.fraud_risk_level})"),
            ("NDVI Score:", f"{claim.ndvi_score or 'N/A'}"),
            ("Decision Note:", claim.decision_reason or claim.ai_recommendation or "Pending officer review"),
        ],
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{claim.claim_number}-report.pdf"'},
    )
