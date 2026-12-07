from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
import imagehash
from PIL import Image, ImageDraw
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import require_roles
from app.db.session import get_db
from app.models.entities import Claim, Farm, User
from app.schemas.fraud import FraudFeatureInput, FraudScoreResponse
from app.services.damage_ai import analyze_image_evidence
from app.services.fraud_ml import get_fraud_engine

router = APIRouter(prefix="/fraud", tags=["AI Fraud Intelligence"])


class AttackSimulateRequest(BaseModel):
    scenario: Optional[str] = None


def _build_demo_jpeg(width: int = 240, height: int = 240, software: Optional[str] = None, dt_str: Optional[str] = None) -> bytes:
    img = Image.new("RGB", (width, height), (55, 135, 60))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, width - 30, height // 2], fill=(165, 120, 50))
    draw.ellipse([width // 3, height // 3, width - 20, height - 20], fill=(95, 165, 65))
    exif = Image.Exif()
    if software:
        exif[0x0131] = software
    if dt_str:
        exif[0x0132] = dt_str
        exif[0x9003] = dt_str
    buf = BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def run_attack_scenarios() -> List[Dict[str, Any]]:
    """Run realistic adversarial fraud scenarios in dry-run mode (nothing persisted to DB)."""
    engine = get_fraud_engine()
    today = date.today()

    # Pre-compute real image evidence artifacts for image/EXIF/pHash scenarios
    orig_bytes = _build_demo_jpeg(240, 240)
    resized_bytes = _build_demo_jpeg(180, 180)
    _, orig_ph, _, _ = analyze_image_evidence(orig_bytes)
    _, res_ph, res_exif, _ = analyze_image_evidence(resized_bytes, incident_date=today, capture_method="gallery")
    phash_dist = int(imagehash.hex_to_hash(orig_ph) - imagehash.hex_to_hash(res_ph))

    edited_bytes = _build_demo_jpeg(
        240,
        240,
        software="Adobe Photoshop 25.0",
        dt_str=(today - timedelta(days=20)).strftime("%Y:%m:%d 11:00:00"),
    )
    _, _, edited_exif, edited_score = analyze_image_evidence(
        edited_bytes,
        incident_date=today - timedelta(days=1),
        submission_time=datetime.now(timezone.utc),
        capture_method="gallery",
    )

    specs = [
        {
            "scenario_id": "reused_photo",
            "title": "Reused Exact Photo (SHA-256 Match)",
            "description": "Attacker uploads the exact photo submitted on a previous claim.",
            "would_block_at_intake": False,
            "intake_reason": None,
            "features": FraudFeatureInput(
                claim_amount_ratio=0.65,
                claimed_damage_pct=65.0,
                weather_severity_score=0.55,
                days_since_policy_start=45,
                prior_claims_count=1,
                duplicate_image_match=1,
                location_distance_km=0.4,
                multi_insurer_overlap=0,
                village_cluster_claim_rate=0.14,
                weather_adjusted_cluster_rate=0.06,
                exif_mismatch=0.15,
                shared_identity_count=0,
            ),
            "extra_signals": ["Exact SHA-256 match detected across claims"],
        },
        {
            "scenario_id": "resized_duplicate_photo",
            "title": "Resized Near-Duplicate Photo (pHash)",
            "description": "Attacker resizes an existing photo (240px -> 180px) to evade SHA-256.",
            "would_block_at_intake": False,
            "intake_reason": None,
            "features": FraudFeatureInput(
                claim_amount_ratio=0.70,
                claimed_damage_pct=70.0,
                weather_severity_score=0.50,
                days_since_policy_start=40,
                prior_claims_count=1,
                duplicate_image_match=1 if phash_dist <= 8 else 0,
                location_distance_km=0.5,
                multi_insurer_overlap=0,
                village_cluster_claim_rate=0.15,
                weather_adjusted_cluster_rate=0.08,
                exif_mismatch=float(res_exif.get("exif_mismatch_score", 0.15)),
                shared_identity_count=0,
            ),
            "extra_signals": [f"Perceptual hash Hamming distance = {phash_dist} (<= 8 threshold)"],
        },
        {
            "scenario_id": "gps_20km_away",
            "title": "GPS Pin 20 km Away From Farm",
            "description": "Claim GPS coordinates are 20 km outside the registered Khasra plot.",
            "would_block_at_intake": False,
            "intake_reason": None,
            "features": FraudFeatureInput(
                claim_amount_ratio=0.75,
                claimed_damage_pct=72.0,
                weather_severity_score=0.45,
                days_since_policy_start=38,
                prior_claims_count=0,
                duplicate_image_match=0,
                location_distance_km=20.0,
                multi_insurer_overlap=0,
                village_cluster_claim_rate=0.15,
                weather_adjusted_cluster_rate=0.08,
                exif_mismatch=0.15,
                shared_identity_count=0,
            ),
            "extra_signals": ["Haversine distance 20.0 km > 5 km hard-rule threshold"],
        },
        {
            "scenario_id": "multi_insurer_overlap",
            "title": "Same Plot Insured by Two Insurers",
            "description": "Normalized (village, survey_number) matches an active policy at another insurer.",
            "would_block_at_intake": False,
            "intake_reason": None,
            "features": FraudFeatureInput(
                claim_amount_ratio=0.85,
                claimed_damage_pct=80.0,
                weather_severity_score=0.42,
                days_since_policy_start=30,
                prior_claims_count=1,
                duplicate_image_match=0,
                location_distance_km=0.3,
                multi_insurer_overlap=1,
                village_cluster_claim_rate=0.18,
                weather_adjusted_cluster_rate=0.10,
                exif_mismatch=0.0,
                shared_identity_count=1,
            ),
            "extra_signals": ["SECURITY DEFINER check_plot_and_identity_overlap cross-insurer hit"],
        },
        {
            "scenario_id": "edited_photo_exif",
            "title": "Edited Photo EXIF (Photoshop + Stale Date)",
            "description": "Photo carries Adobe Photoshop Software tag and timestamp 20 days prior to incident.",
            "would_block_at_intake": False,
            "intake_reason": None,
            "features": FraudFeatureInput(
                claim_amount_ratio=0.78,
                claimed_damage_pct=76.0,
                weather_severity_score=0.32,
                days_since_policy_start=52,
                prior_claims_count=1,
                duplicate_image_match=0,
                location_distance_km=0.6,
                multi_insurer_overlap=0,
                village_cluster_claim_rate=0.18,
                weather_adjusted_cluster_rate=0.12,
                exif_mismatch=edited_score,
                shared_identity_count=0,
            ),
            "extra_signals": list(edited_exif.get("exif_flags") or []),
        },
        {
            "scenario_id": "late_claim",
            "title": "Late Claim Beyond Reporting Window",
            "description": "Farmer submits claim 12 days after incident (> 7-day policy claim_window_days).",
            "would_block_at_intake": True,
            "intake_reason": "HTTP 400: Late intimation (12 days ago > 7-day reporting window).",
            "features": FraudFeatureInput(
                claim_amount_ratio=0.60,
                claimed_damage_pct=60.0,
                weather_severity_score=0.25,
                days_since_policy_start=60,
                prior_claims_count=2,
                duplicate_image_match=0,
                location_distance_km=1.2,
                multi_insurer_overlap=0,
                village_cluster_claim_rate=0.20,
                weather_adjusted_cluster_rate=0.15,
                exif_mismatch=0.30,
                shared_identity_count=0,
            ),
            "extra_signals": ["Blocked at POST /claims intake with HTTP 400"],
        },
        {
            "scenario_id": "fake_village_cluster",
            "title": "Fake Village Cluster (Clear Weather)",
            "description": "82% village claim rate in 60 days while observed weather severity is only 0.10.",
            "would_block_at_intake": False,
            "intake_reason": None,
            "features": FraudFeatureInput(
                claim_amount_ratio=0.88,
                claimed_damage_pct=85.0,
                weather_severity_score=0.10,
                days_since_policy_start=28,
                prior_claims_count=2,
                duplicate_image_match=0,
                location_distance_km=1.5,
                multi_insurer_overlap=0,
                village_cluster_claim_rate=0.82,
                weather_adjusted_cluster_rate=0.738,
                exif_mismatch=0.45,
                shared_identity_count=1,
            ),
            "extra_signals": ["High weather-adjusted cluster rate (0.738) despite calm weather"],
        },
    ]

    results = []
    for sp in specs:
        scored = engine.score(sp["features"])
        results.append(
            {
                "scenario_id": sp["scenario_id"],
                "title": sp["title"],
                "description": sp["description"],
                "would_block_at_intake": sp["would_block_at_intake"],
                "intake_reason": sp["intake_reason"],
                "risk_score": scored.risk_score,
                "risk_level": scored.risk_level,
                "xgb_probability": scored.xgb_probability,
                "isolation_anomaly_score": scored.isolation_anomaly_score,
                "hard_rule_flags": [f.model_dump() for f in scored.hard_rule_flags],
                "model_contributions": [c.model_dump() for c in scored.model_contributions],
                "extra_signals": sp["extra_signals"],
                "dry_run": True,
            }
        )
    return results


@router.post("/score", response_model=FraudScoreResponse)
async def score_claim_fraud(
    payload: FraudFeatureInput,
    current_user: User = Depends(require_roles("INSURER_OFFICER", "INSURER_ADMIN", "INVESTIGATOR", "PLATFORM_ADMIN")),
):
    engine = get_fraud_engine()
    return engine.score(payload)


@router.post("/simulate-attack")
async def simulate_fraud_attacks(
    payload: AttackSimulateRequest = AttackSimulateRequest(),
    current_user: User = Depends(require_roles("INSURER_ADMIN", "PLATFORM_ADMIN")),
):
    if (get_settings().APP_ENV or "").lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Fraud Attack Simulator is disabled when APP_ENV=production.",
        )
    scenarios = run_attack_scenarios()
    if payload.scenario:
        scenarios = [s for s in scenarios if s["scenario_id"] == payload.scenario]
        if not scenarios:
            raise HTTPException(status_code=404, detail="Unknown simulation scenario")
    return {"dry_run": True, "scenarios": scenarios}


@router.get("/alerts")
async def list_fraud_alerts(
    min_score: float = Query(default=45.0, ge=0, le=100),
    current_user: User = Depends(require_roles("INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR", "PLATFORM_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Claim).where(Claim.fraud_score >= min_score).order_by(Claim.fraud_score.desc())
    if current_user.role != "PLATFORM_ADMIN":
        stmt = stmt.where(Claim.insurer_id == current_user.insurer_id)

    claims = (await db.execute(stmt)).scalars().all()
    if not claims:
        return []

    farmers_res = await db.execute(select(User).where(User.id.in_({c.farmer_id for c in claims})))
    farmer_map = {u.id: u for u in farmers_res.scalars().all()}
    farms_res = await db.execute(select(Farm).where(Farm.id.in_({c.farm_id for c in claims})))
    farm_map = {f.id: f for f in farms_res.scalars().all()}

    return [
        {
            "id": str(c.id),
            "claim_number": c.claim_number,
            "farmer_name": farmer_map[c.farmer_id].full_name if c.farmer_id in farmer_map else "Farmer",
            "village": farm_map[c.farm_id].village if c.farm_id in farm_map else "",
            "district": farm_map[c.farm_id].district if c.farm_id in farm_map else "",
            "crop_type": farm_map[c.farm_id].crop_type if c.farm_id in farm_map else "",
            "damage_cause": c.damage_cause,
            "claimed_amount": float(c.claimed_amount),
            "fraud_score": float(c.fraud_score),
            "fraud_risk_level": c.fraud_risk_level,
            "fraud_reasons": c.fraud_reasons,
            "status": c.status,
            "created_at": c.created_at.isoformat(),
        }
        for c in claims
    ]
