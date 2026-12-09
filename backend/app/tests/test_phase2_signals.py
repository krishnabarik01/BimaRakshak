import asyncio
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
import uuid

from fastapi import HTTPException
import httpx
import imagehash
from PIL import Image, ImageDraw
import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.v1.claims import submit_claim
from app.api.v1.weather import get_current_weather
from app.db.session import DATABASE_URL
from app.models.entities import (
    AuditLog,
    Claim,
    ClaimEvidence,
    ClaimStatusHistory,
    Farm,
    FarmerPolicy,
    Notification,
    Policy,
    User,
)
from app.schemas.fraud import FraudFeatureInput
from app.services.damage_ai import analyze_image_evidence, run_multimodal_damage_assessment
from app.services.fraud_ml import get_fraud_engine
from app.services.ndvi import MockSentinelNDVIProvider
from app.services.weather import clear_weather_cache, fetch_weather_snapshot


def _make_sample_image(width: int = 240, height: int = 240, software: str | None = None, dt_str: str | None = None) -> bytes:
    img = Image.new("RGB", (width, height), (45, 130, 52))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, width - 30, height // 2], fill=(160, 120, 55))
    draw.ellipse([width // 3, height // 3, width - 20, height - 20], fill=(95, 165, 65))
    exif = Image.Exif()
    if software:
        exif[0x0131] = software  # Software
    if dt_str:
        exif[0x0132] = dt_str    # DateTime
        exif[0x9003] = dt_str    # DateTimeOriginal
    buf = BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def test_weather_unavailable_never_fabricates_and_neutralizes_fraud(monkeypatch):
    clear_weather_cache()

    async def fail_get(*_args, **_kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx.AsyncClient, "get", fail_get)

    wx = asyncio.run(fetch_weather_snapshot(20.47, 86.11, "FLOOD", incident_date=date.today() - timedelta(days=5)))
    assert wx["source"] == "unavailable"
    assert wx["severity_score"] is None
    assert wx["rainfall_mm_7d"] is None

    current_resp = asyncio.run(get_current_weather(latitude=20.47, longitude=86.11, damage_cause=""))
    assert current_resp["weather"]["source"] == "unavailable"
    assert current_resp["alerts"] == []

    res = get_fraud_engine().score(
        FraudFeatureInput(
            claim_amount_ratio=0.35,
            claimed_damage_pct=35.0,
            weather_severity_score=wx["severity_score"],
            days_since_policy_start=40,
            prior_claims_count=0,
            duplicate_image_match=0,
            location_distance_km=0.2,
            multi_insurer_overlap=0,
            village_cluster_claim_rate=0.10,
            weather_adjusted_cluster_rate=0.05,
            exif_mismatch=0.0,
            shared_identity_count=0,
        )
    )
    assert any(f.feature == "weather_unverified" for f in res.hard_rule_flags)


def test_simulated_ndvi_independent_of_claim_and_excluded_from_damage():
    provider = MockSentinelNDVIProvider()
    a = provider.get_ndvi_analysis(20.4792, 86.1108, "Paddy", incident_date=date(2026, 10, 10))
    b = provider.get_ndvi_analysis(20.4792, 86.1108, "Paddy", incident_date=date(2026, 10, 10))
    assert a["source"] == "SIMULATED (demo)"
    assert a["is_simulated"] is True
    assert a == b

    img_bytes = _make_sample_image()
    wx = {"source": "open-meteo-archive", "severity_score": 0.70, "temperature_c": 29.0, "rainfall_mm_7d": 72.0, "windspeed_kmh": 34.0}
    dmg = run_multimodal_damage_assessment(
        image_bytes_list=[img_bytes],
        latitude=20.4792,
        longitude=86.1108,
        crop_type="Paddy",
        weather_snapshot=wx,
        sum_insured=50000.0,
    )
    assert dmg.ndvi_is_simulated is True
    assert dmg.breakdown.weights["ndvi_satellite"] == 0.0
    assert dmg.breakdown.weights["image_analysis"] == 0.65
    assert dmg.breakdown.weights["weather_severity"] == 0.35


def test_exif_flags_and_graded_score():
    today = date.today()
    old_dt = (today - timedelta(days=20)).strftime("%Y:%m:%d 10:00:00")

    # Edited + old timestamp + gallery
    raw_edited = _make_sample_image(software="Adobe Photoshop 25.0", dt_str=old_dt)
    _sha, ph, meta, score = analyze_image_evidence(
        raw_edited,
        incident_date=today - timedelta(days=1),
        submission_time=datetime.now(timezone.utc),
        farm_lat=20.4792,
        farm_lon=86.1108,
        capture_method="gallery",
    )
    assert ph is not None and len(ph) == 16
    assert score >= 0.85
    flags_joined = "|".join(meta["exif_flags"])
    assert "editing_software_detected" in flags_joined
    assert "photo_timestamp_outside_window" in flags_joined
    assert "unverified_gallery_source" in flags_joined

    # Camera capture with stripped EXIF
    raw_stripped = _make_sample_image()
    _sha2, _ph2, meta2, score2 = analyze_image_evidence(
        raw_stripped,
        incident_date=today,
        submission_time=datetime.now(timezone.utc),
        capture_method="camera",
    )
    assert "missing_exif_on_camera_capture" in meta2["exif_flags"]
    assert score2 >= 0.25


def test_cluster_weather_interaction():
    engine = get_fraud_engine()
    # High cluster during severe storm (weather=0.92 => weather_adjusted_cluster_rate small)
    storm_cluster = engine.score(
        FraudFeatureInput(
            claim_amount_ratio=0.50,
            claimed_damage_pct=55.0,
            weather_severity_score=0.92,
            days_since_policy_start=50,
            prior_claims_count=0,
            duplicate_image_match=0,
            location_distance_km=0.4,
            multi_insurer_overlap=0,
            village_cluster_claim_rate=0.75,
            weather_adjusted_cluster_rate=0.06,
            exif_mismatch=0.0,
            shared_identity_count=0,
        )
    )
    # Same high cluster with mild weather (weather=0.10 => weather_adjusted_cluster_rate very high)
    suspicious_cluster = engine.score(
        FraudFeatureInput(
            claim_amount_ratio=0.50,
            claimed_damage_pct=55.0,
            weather_severity_score=0.10,
            days_since_policy_start=50,
            prior_claims_count=0,
            duplicate_image_match=0,
            location_distance_km=0.4,
            multi_insurer_overlap=0,
            village_cluster_claim_rate=0.75,
            weather_adjusted_cluster_rate=0.675,
            exif_mismatch=0.0,
            shared_identity_count=0,
        )
    )
    assert suspicious_cluster.risk_score > storm_cluster.risk_score


def test_phash_near_duplicate_late_claim_and_duplicate_409_db():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not configured")

    async def scenario():
        eng = create_async_engine(DATABASE_URL, poolclass=NullPool, echo=False)
        maker = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False, autoflush=False)
        created_policies = []
        created_fps = []
        try:
            async with maker() as db:
                farmer = (await db.execute(select(User).where(User.role == "FARMER").limit(1))).scalar_one()
                farm = (await db.execute(select(Farm).where(Farm.farmer_id == farmer.id).limit(1))).scalar_one()
                officer = (await db.execute(select(User).where(User.role == "INSURER_OFFICER").limit(1))).scalar_one()
                today = date.today()

                pol = Policy(
                    insurer_id=officer.insurer_id,
                    name="Phase2 Validation Policy",
                    code=f"PH2-{uuid.uuid4().hex[:6].upper()}",
                    description="Policy with 7-day claim reporting window.",
                    is_micro_insurance=True,
                    crop_types=[farm.crop_type],
                    season="KHARIF",
                    min_area_acres=Decimal("0.25"),
                    max_area_acres=Decimal("50.00"),
                    premium_per_acre=Decimal("200.00"),
                    sum_insured_per_acre=Decimal("50000.00"),
                    coverage_details={"partial_damage": True},
                    exclusions=[],
                    min_damage_threshold_pct=Decimal("10.00"),
                    deductible_pct=Decimal("0.00"),
                    policy_factor=Decimal("1.00"),
                    deductible_scope="PER_POLICY",
                    claim_window_days=7,
                    duration_days=150,
                    waiting_period_days=0,
                    status="PUBLISHED",
                )
                db.add(pol)
                await db.flush()
                created_policies.append(pol.id)

                fp = FarmerPolicy(
                    policy_number=f"POL-PH2-{uuid.uuid4().hex[:6].upper()}",
                    farmer_id=farmer.id,
                    farm_id=farm.id,
                    policy_id=pol.id,
                    insurer_id=officer.insurer_id,
                    area_insured_acres=Decimal("2.00"),
                    premium_paid=Decimal("400.00"),
                    sum_insured=Decimal("100000.00"),
                    start_date=today - timedelta(days=40),
                    end_date=today + timedelta(days=60),
                    payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
                    status="ACTIVE",
                )
                db.add(fp)
                await db.flush()
                created_fps.append(fp.id)
                await db.commit()

                # 1. Late-claim rejection (> 7 days old -> 400)
                with pytest.raises(HTTPException) as late_exc:
                    await submit_claim(
                        farmer_policy_id=fp.id,
                        damage_cause="FLOOD",
                        incident_date=today - timedelta(days=12),
                        claimed_damage_pct=30.0,
                        description="Late claim beyond 7-day window.",
                        reported_latitude=float(farm.latitude),
                        reported_longitude=float(farm.longitude),
                        files=[],
                        current_user=farmer,
                        db=db,
                    )
                assert late_exc.value.status_code == 400
                assert "Late intimation" in late_exc.value.detail

                # 2. Submit valid claim, then duplicate same peril within +/-3 days -> 409
                c1 = await submit_claim(
                    farmer_policy_id=fp.id,
                    damage_cause="FLOOD",
                    incident_date=today - timedelta(days=2),
                    claimed_damage_pct=25.0,
                    description="Initial flood claim.",
                    reported_latitude=float(farm.latitude),
                    reported_longitude=float(farm.longitude),
                    files=[],
                    current_user=farmer,
                    db=db,
                )
                await db.commit()

                with pytest.raises(HTTPException) as dup_exc:
                    await submit_claim(
                        farmer_policy_id=fp.id,
                        damage_cause="FLOOD",
                        incident_date=today,
                        claimed_damage_pct=25.0,
                        description="Duplicate flood claim within 3 days.",
                        reported_latitude=float(farm.latitude),
                        reported_longitude=float(farm.longitude),
                        files=[],
                        current_user=farmer,
                        db=db,
                    )
                assert dup_exc.value.status_code == 409

                # 3. Verify pHash near-duplicate detection across resized image via SECURITY DEFINER function
                orig_raw = _make_sample_image(width=240, height=240)
                resized_raw = _make_sample_image(width=180, height=180)
                orig_sha, orig_ph, _, _ = analyze_image_evidence(orig_raw)
                res_sha, res_ph, _, _ = analyze_image_evidence(resized_raw)
                assert orig_sha != res_sha
                assert (imagehash.hex_to_hash(orig_ph) - imagehash.hex_to_hash(res_ph)) <= 8

                ev = ClaimEvidence(
                    claim_id=c1.id,
                    insurer_id=officer.insurer_id,
                    uploaded_by=farmer.id,
                    file_name="orig.jpg",
                    file_type="image/jpeg",
                    file_url="/uploads/claim-evidence/orig.jpg",
                    sha256_hash=orig_sha,
                    phash=orig_ph,
                    is_duplicate_hash=False,
                    exif_metadata={},
                )
                db.add(ev)
                await db.commit()

                rpc = (
                    await db.execute(
                        text("SELECT exact_match_count, near_match_count, has_duplicate FROM public.check_evidence_duplicate(:sha, :ph, 8, NULL)"),
                        {"sha": res_sha, "ph": res_ph},
                    )
                ).first()
                assert rpc.exact_match_count == 0
                assert rpc.near_match_count >= 1
                assert rpc.has_duplicate is True
        finally:
            async with maker() as clean_db:
                if created_fps:
                    cids = list((await clean_db.execute(select(Claim.id).where(Claim.farmer_policy_id.in_(created_fps)))).scalars().all())
                    if cids:
                        await clean_db.execute(delete(AuditLog).where(AuditLog.entity_id.in_([str(x) for x in cids])))
                        await clean_db.execute(delete(ClaimStatusHistory).where(ClaimStatusHistory.claim_id.in_(cids)))
                        await clean_db.execute(delete(ClaimEvidence).where(ClaimEvidence.claim_id.in_(cids)))
                        await clean_db.execute(delete(Claim).where(Claim.id.in_(cids)))
                    await clean_db.execute(delete(FarmerPolicy).where(FarmerPolicy.id.in_(created_fps)))
                if created_policies:
                    await clean_db.execute(delete(Policy).where(Policy.id.in_(created_policies)))
                await clean_db.commit()
            await eng.dispose()

    asyncio.run(scenario())
