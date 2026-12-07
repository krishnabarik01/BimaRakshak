from types import SimpleNamespace
import asyncio
from datetime import date, timedelta
from decimal import Decimal
import uuid

from fastapi import HTTPException, UploadFile
from io import BytesIO
from PIL import Image
import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.v1.claims import officer_claim_decision, settle_approved_claim, submit_claim
from app.db.session import DATABASE_URL
from app.models.entities import (
    AuditLog,
    Claim,
    ClaimEvidence,
    ClaimStatusHistory,
    Farm,
    FarmerPolicy,
    Notification,
    Payment,
    Policy,
    User,
)
from app.schemas.claim import ClaimDecisionRequest, SettleClaimRequest
from app.services.ledger import get_policy_ledger
from app.services.payout import calculate_partial_damage_payout


def test_per_policy_deductible_applied_once_unit():
    # First claim: deductible applies
    first = calculate_partial_damage_payout(
        sum_insured=100000.0,
        assessed_damage_pct=20.0,
        min_damage_threshold_pct=15.0,
        deductible_pct=5.0,
        policy_factor=1.0,
        remaining_sum_insured=100000.0,
        deductible_scope="PER_POLICY",
        deductible_already_applied=False,
    )
    assert first.eligible is True
    assert first.gross_payout == 20000.0
    assert first.deductible_amount == 5000.0
    assert first.net_payout == 15000.0
    assert first.deductible_applied is True

    # Second claim under PER_POLICY: deductible is waived
    second = calculate_partial_damage_payout(
        sum_insured=85000.0,
        assessed_damage_pct=30.0,
        min_damage_threshold_pct=15.0,
        deductible_pct=5.0,
        policy_factor=1.0,
        remaining_sum_insured=85000.0,
        deductible_scope="PER_POLICY",
        deductible_already_applied=True,
    )
    assert second.eligible is True
    assert second.gross_payout == 25500.0
    assert second.deductible_amount == 0.0
    assert second.net_payout == 25500.0
    assert second.deductible_applied is False

    # Same second claim under PER_CLAIM: deductible applies again
    per_claim = calculate_partial_damage_payout(
        sum_insured=85000.0,
        assessed_damage_pct=30.0,
        min_damage_threshold_pct=15.0,
        deductible_pct=5.0,
        policy_factor=1.0,
        remaining_sum_insured=85000.0,
        deductible_scope="PER_CLAIM",
        deductible_already_applied=True,
    )
    assert per_claim.deductible_amount == 4250.0
    assert per_claim.net_payout == 21250.0
    assert per_claim.deductible_applied is True


def test_claim_above_remaining_is_capped_unit():
    res = calculate_partial_damage_payout(
        sum_insured=100000.0,
        assessed_damage_pct=80.0,
        min_damage_threshold_pct=15.0,
        deductible_pct=0.0,
        policy_factor=1.0,
        remaining_sum_insured=50000.0,
        deductible_scope="PER_POLICY",
        deductible_already_applied=True,
    )
    assert res.eligible is True
    assert res.gross_payout == 80000.0
    assert res.net_payout == 50000.0
    assert res.capped_by_remaining is True
    assert res.indicative_max_payout == 50000.0


async def _make_session_factory():
    eng = create_async_engine(DATABASE_URL, poolclass=NullPool, echo=False)
    maker = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    return eng, maker


async def _fetch_seed_actors(db: AsyncSession):
    farmer = (await db.execute(select(User).where(User.role == "FARMER").limit(1))).scalar_one()
    farm = (await db.execute(select(Farm).where(Farm.farmer_id == farmer.id).limit(1))).scalar_one()
    officer = (await db.execute(select(User).where(User.role == "INSURER_OFFICER").limit(1))).scalar_one()
    return farmer, farm, officer


async def _cleanup_test_entities(db: AsyncSession, policy_ids, fp_ids):
    if fp_ids:
        claim_ids = list((await db.execute(select(Claim.id).where(Claim.farmer_policy_id.in_(fp_ids)))).scalars().all())
        if claim_ids:
            await db.execute(delete(AuditLog).where(AuditLog.entity_id.in_([str(cid) for cid in claim_ids])))
            await db.execute(delete(Payment).where(Payment.claim_id.in_(claim_ids)))
            await db.execute(delete(ClaimStatusHistory).where(ClaimStatusHistory.claim_id.in_(claim_ids)))
            await db.execute(delete(ClaimEvidence).where(ClaimEvidence.claim_id.in_(claim_ids)))
            await db.execute(delete(Claim).where(Claim.id.in_(claim_ids)))
        await db.execute(delete(Notification).where(Notification.category == "CLAIM_UPDATE", Notification.title.like("%BimaLedgerTest%")))
        await db.execute(delete(FarmerPolicy).where(FarmerPolicy.id.in_(fp_ids)))
    if policy_ids:
        await db.execute(delete(Policy).where(Policy.id.in_(policy_ids)))
    await db.commit()


def test_ledger_sequential_claims_exhaustion_and_guardrails():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not configured")

    async def scenario():
        eng, maker = await _make_session_factory()
        created_policies = []
        created_fps = []
        try:
            async with maker() as db:
                farmer, farm, officer = await _fetch_seed_actors(db)
                today = date.today()

                # Policy with 0% deductible to assert 20% -> 80%, 30% -> 50%, 100% -> 0% EXHAUSTED
                pol = Policy(
                    insurer_id=officer.insurer_id,
                    name="Ledger Sequential Test Policy",
                    code=f"LDG-{uuid.uuid4().hex[:6].upper()}",
                    description="Test policy for per-policy sum insured ledger.",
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
                    duration_days=150,
                    waiting_period_days=0,
                    status="PUBLISHED",
                )
                db.add(pol)
                await db.flush()
                created_policies.append(pol.id)

                fp = FarmerPolicy(
                    policy_number=f"POL-TEST-{uuid.uuid4().hex[:6].upper()}",
                    farmer_id=farmer.id,
                    farm_id=farm.id,
                    policy_id=pol.id,
                    insurer_id=officer.insurer_id,
                    area_insured_acres=Decimal("2.00"),
                    premium_paid=Decimal("400.00"),
                    sum_insured=Decimal("100000.00"),
                    start_date=today - timedelta(days=30),
                    end_date=today + timedelta(days=60),
                    payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
                    status="ACTIVE",
                )
                db.add(fp)
                await db.flush()
                created_fps.append(fp.id)
                await db.commit()

                # 1) First claim: 20% paid -> 80% remaining
                c1 = await submit_claim(
                    farmer_policy_id=fp.id,
                    damage_cause="FLOOD",
                    incident_date=today - timedelta(days=2),
                    claimed_damage_pct=20.0,
                    description="First seasonal flood event causing 20 percent damage.",
                    reported_latitude=float(farm.latitude),
                    reported_longitude=float(farm.longitude),
                    files=[],
                    current_user=farmer,
                    db=db,
                )
                assert float(c1.claimed_amount) == 20000.0
                await db.commit()

                c1_approved = await officer_claim_decision(
                    claim_id=c1.id,
                    payload=ClaimDecisionRequest(
                        decision="APPROVED",
                        approved_payout=20000.0,
                        reason="Verified 20% damage from event 1.",
                    ),
                    current_user=officer,
                    db=db,
                )
                assert float(c1_approved.remaining_sum_insured) == 80000.0
                c1_paid = await settle_approved_claim(
                    claim_id=c1.id,
                    payload=SettleClaimRequest(payment_method="DBT_BANK"),
                    current_user=officer,
                    db=db,
                )
                await db.commit()
                assert float(c1_paid.remaining_sum_insured) == 80000.0
                assert float(c1_paid.damage_compensated_pct) == 20.0

                # 2) Second claim: 30% of original cover (30,000) -> 50% remaining (50,000)
                c2 = await submit_claim(
                    farmer_policy_id=fp.id,
                    damage_cause="CYCLONE",
                    incident_date=today - timedelta(days=1),
                    claimed_damage_pct=30.0,
                    description="Second storm event causing incremental 30 percent crop loss.",
                    reported_latitude=float(farm.latitude),
                    reported_longitude=float(farm.longitude),
                    files=[],
                    current_user=farmer,
                    db=db,
                )
                # Claimed amount & AI indicative range computed against remaining (80,000 * 30% = 24,000)
                assert float(c2.claimed_amount) == 24000.0
                assert float(c2.remaining_sum_insured) == 80000.0

                # Approving above remaining (e.g. 90,000 > 80,000) MUST fail with 400
                with pytest.raises(HTTPException) as over_exc:
                    await officer_claim_decision(
                        claim_id=c2.id,
                        payload=ClaimDecisionRequest(
                            decision="APPROVED",
                            approved_payout=90000.0,
                            reason="Attempt exceeding remaining cover.",
                        ),
                        current_user=officer,
                        db=db,
                    )
                assert over_exc.value.status_code == 400
                assert "80,000.00" in over_exc.value.detail

                # Approve 30,000 -> remaining drops to 50,000 (50%)
                await officer_claim_decision(
                    claim_id=c2.id,
                    payload=ClaimDecisionRequest(
                        decision="APPROVED",
                        approved_payout=30000.0,
                        reason="Verified incremental 30% loss of original sum insured.",
                    ),
                    current_user=officer,
                    db=db,
                )
                c2_paid = await settle_approved_claim(
                    claim_id=c2.id,
                    payload=SettleClaimRequest(payment_method="UPI"),
                    current_user=officer,
                    db=db,
                )
                await db.commit()
                assert float(c2_paid.remaining_sum_insured) == 50000.0
                assert float(c2_paid.damage_compensated_pct) == 50.0

                # 3) Third claim: 80% claimed -> claimed_amount capped to remaining 50,000
                c3 = await submit_claim(
                    farmer_policy_id=fp.id,
                    damage_cause="HAILSTORM",
                    incident_date=today,
                    claimed_damage_pct=80.0,
                    description="Third hailstorm event damaging remaining standing crop.",
                    reported_latitude=float(farm.latitude),
                    reported_longitude=float(farm.longitude),
                    files=[],
                    current_user=farmer,
                    db=db,
                )
                assert float(c3.claimed_amount) <= 50000.0

                # Approving 55,000 > 50,000 fails
                with pytest.raises(HTTPException) as over_exc2:
                    await officer_claim_decision(
                        claim_id=c3.id,
                        payload=ClaimDecisionRequest(
                            decision="APPROVED",
                            approved_payout=55000.0,
                            reason="Should fail above 50k remaining.",
                        ),
                        current_user=officer,
                        db=db,
                    )
                assert over_exc2.value.status_code == 400

                # Approve exact remaining 50,000 and settle -> EXHAUSTED
                await officer_claim_decision(
                    claim_id=c3.id,
                    payload=ClaimDecisionRequest(
                        decision="APPROVED",
                        approved_payout=50000.0,
                        reason="Exhausting remaining sum insured.",
                    ),
                    current_user=officer,
                    db=db,
                )
                c3_paid = await settle_approved_claim(
                    claim_id=c3.id,
                    payload=SettleClaimRequest(payment_method="NEFT"),
                    current_user=officer,
                    db=db,
                )
                await db.commit()
                assert float(c3_paid.remaining_sum_insured) == 0.0
                assert c3_paid.policy_status == "EXHAUSTED"

                # 4) New claim on EXHAUSTED policy is rejected with 400
                with pytest.raises(HTTPException) as exh_exc:
                    await submit_claim(
                        farmer_policy_id=fp.id,
                        damage_cause="DROUGHT",
                        incident_date=today,
                        claimed_damage_pct=25.0,
                        description="Claim after exhaustion must fail cleanly.",
                        reported_latitude=float(farm.latitude),
                        reported_longitude=float(farm.longitude),
                        files=[],
                        current_user=farmer,
                        db=db,
                    )
                assert exh_exc.value.status_code == 400
                assert "EXHAUSTED" in exh_exc.value.detail

                # 5) Expired policy & out-of-window incident_date reject claims with 400
                fp_exp = FarmerPolicy(
                    policy_number=f"POL-EXP-{uuid.uuid4().hex[:6].upper()}",
                    farmer_id=farmer.id,
                    farm_id=farm.id,
                    policy_id=pol.id,
                    insurer_id=officer.insurer_id,
                    area_insured_acres=Decimal("1.00"),
                    premium_paid=Decimal("200.00"),
                    sum_insured=Decimal("50000.00"),
                    start_date=today - timedelta(days=90),
                    end_date=today - timedelta(days=1),
                    payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
                    status="ACTIVE",
                )
                fp_win = FarmerPolicy(
                    policy_number=f"POL-WIN-{uuid.uuid4().hex[:6].upper()}",
                    farmer_id=farmer.id,
                    farm_id=farm.id,
                    policy_id=pol.id,
                    insurer_id=officer.insurer_id,
                    area_insured_acres=Decimal("1.00"),
                    premium_paid=Decimal("200.00"),
                    sum_insured=Decimal("50000.00"),
                    start_date=today - timedelta(days=10),
                    end_date=today + timedelta(days=30),
                    payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
                    status="ACTIVE",
                )
                db.add_all([fp_exp, fp_win])
                await db.flush()
                created_fps.extend([fp_exp.id, fp_win.id])
                await db.commit()

                with pytest.raises(HTTPException) as exp_exc:
                    await submit_claim(
                        farmer_policy_id=fp_exp.id,
                        damage_cause="FLOOD",
                        incident_date=today - timedelta(days=2),
                        claimed_damage_pct=20.0,
                        description="Claim on expired policy must fail cleanly.",
                        reported_latitude=float(farm.latitude),
                        reported_longitude=float(farm.longitude),
                        files=[],
                        current_user=farmer,
                        db=db,
                    )
                assert exp_exc.value.status_code == 400
                assert "EXPIRED" in exp_exc.value.detail

                with pytest.raises(HTTPException) as win_exc:
                    await submit_claim(
                        farmer_policy_id=fp_win.id,
                        damage_cause="FLOOD",
                        incident_date=today - timedelta(days=25),
                        claimed_damage_pct=20.0,
                        description="Claim outside coverage window must fail cleanly.",
                        reported_latitude=float(farm.latitude),
                        reported_longitude=float(farm.longitude),
                        files=[],
                        current_user=farmer,
                        db=db,
                    )
                assert win_exc.value.status_code == 400
                assert "coverage window" in win_exc.value.detail
        finally:
            async with maker() as clean_db:
                await _cleanup_test_entities(clean_db, created_policies, created_fps)
            await eng.dispose()

    asyncio.run(scenario())


def test_per_policy_deductible_applied_once_e2e():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not configured")

    async def scenario():
        eng, maker = await _make_session_factory()
        created_policies = []
        created_fps = []
        try:
            async with maker() as db:
                farmer, farm, officer = await _fetch_seed_actors(db)
                today = date.today()

                pol = Policy(
                    insurer_id=officer.insurer_id,
                    name="Deductible Scope Test Policy",
                    code=f"DED-{uuid.uuid4().hex[:6].upper()}",
                    description="Verifies deductible applies once under PER_POLICY.",
                    is_micro_insurance=True,
                    crop_types=[farm.crop_type],
                    season="KHARIF",
                    min_area_acres=Decimal("0.25"),
                    max_area_acres=Decimal("50.00"),
                    premium_per_acre=Decimal("250.00"),
                    sum_insured_per_acre=Decimal("50000.00"),
                    coverage_details={"partial_damage": True},
                    exclusions=[],
                    min_damage_threshold_pct=Decimal("10.00"),
                    deductible_pct=Decimal("5.00"),
                    policy_factor=Decimal("1.00"),
                    deductible_scope="PER_POLICY",
                    duration_days=150,
                    waiting_period_days=0,
                    status="PUBLISHED",
                )
                db.add(pol)
                await db.flush()
                created_policies.append(pol.id)

                fp = FarmerPolicy(
                    policy_number=f"POL-DED-{uuid.uuid4().hex[:6].upper()}",
                    farmer_id=farmer.id,
                    farm_id=farm.id,
                    policy_id=pol.id,
                    insurer_id=officer.insurer_id,
                    area_insured_acres=Decimal("2.00"),
                    premium_paid=Decimal("500.00"),
                    sum_insured=Decimal("100000.00"),
                    start_date=today - timedelta(days=15),
                    end_date=today + timedelta(days=45),
                    payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
                    status="ACTIVE",
                )
                db.add(fp)
                await db.flush()
                created_fps.append(fp.id)
                await db.commit()

                def _damaged_upload(name: str):
                    im = Image.new("RGB", (64, 64), (140, 100, 45))
                    b = BytesIO()
                    im.save(b, format="JPEG")
                    b.seek(0)
                    return UploadFile(file=b, filename=name, headers={"content-type": "image/jpeg"})

                c1 = await submit_claim(
                    farmer_policy_id=fp.id,
                    damage_cause="FLOOD",
                    incident_date=today - timedelta(days=3),
                    claimed_damage_pct=30.0,
                    description="First claim should incur the 5% per-policy deductible.",
                    reported_latitude=float(farm.latitude),
                    reported_longitude=float(farm.longitude),
                    files=[_damaged_upload("ded1.jpg")],
                    current_user=farmer,
                    db=db,
                )
                pe1 = c1.damage_assessment_json["payout_estimate"]
                assert pe1["deductible_applied"] is True
                assert pe1["deductible_amount"] == 5000.0

                await officer_claim_decision(
                    claim_id=c1.id,
                    payload=ClaimDecisionRequest(
                        decision="APPROVED",
                        approved_payout=25000.0,
                        reason="First claim approved after deductible.",
                    ),
                    current_user=officer,
                    db=db,
                )
                await settle_approved_claim(
                    claim_id=c1.id,
                    payload=SettleClaimRequest(payment_method="DBT_BANK"),
                    current_user=officer,
                    db=db,
                )
                await db.commit()

                c2 = await submit_claim(
                    farmer_policy_id=fp.id,
                    damage_cause="DROUGHT",
                    incident_date=today,
                    claimed_damage_pct=30.0,
                    description="Second claim must waive deductible under PER_POLICY.",
                    reported_latitude=float(farm.latitude),
                    reported_longitude=float(farm.longitude),
                    files=[_damaged_upload("ded2.jpg")],
                    current_user=farmer,
                    db=db,
                )
                pe2 = c2.damage_assessment_json["payout_estimate"]
                assert pe2["deductible_applied"] is False
                assert pe2["deductible_amount"] == 0.0
                assert c2.deductible_already_applied is True
        finally:
            async with maker() as clean_db:
                await _cleanup_test_entities(clean_db, created_policies, created_fps)
            await eng.dispose()

    asyncio.run(scenario())


def test_concurrent_officer_approvals_never_exceed_sum_insured():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not configured")

    async def scenario():
        eng, maker = await _make_session_factory()
        created_policies = []
        created_fps = []
        try:
            async with maker() as db:
                farmer, farm, officer = await _fetch_seed_actors(db)
                today = date.today()

                pol = Policy(
                    insurer_id=officer.insurer_id,
                    name="Concurrency Lock Test Policy",
                    code=f"CON-{uuid.uuid4().hex[:6].upper()}",
                    description="Verifies SELECT FOR UPDATE prevents double-spend approvals.",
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
                    duration_days=150,
                    waiting_period_days=0,
                    status="PUBLISHED",
                )
                db.add(pol)
                await db.flush()
                created_policies.append(pol.id)

                fp = FarmerPolicy(
                    policy_number=f"POL-CON-{uuid.uuid4().hex[:6].upper()}",
                    farmer_id=farmer.id,
                    farm_id=farm.id,
                    policy_id=pol.id,
                    insurer_id=officer.insurer_id,
                    area_insured_acres=Decimal("2.00"),
                    premium_paid=Decimal("400.00"),
                    sum_insured=Decimal("100000.00"),
                    start_date=today - timedelta(days=10),
                    end_date=today + timedelta(days=50),
                    payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
                    status="ACTIVE",
                )
                db.add(fp)
                await db.flush()
                created_fps.append(fp.id)

                c1 = Claim(
                    claim_number=f"CLM-CON1-{uuid.uuid4().hex[:5].upper()}",
                    farmer_policy_id=fp.id,
                    farmer_id=farmer.id,
                    farm_id=farm.id,
                    insurer_id=officer.insurer_id,
                    damage_cause="FLOOD",
                    incident_date=today - timedelta(days=2),
                    description="Concurrent claim 1",
                    reported_latitude=farm.latitude,
                    reported_longitude=farm.longitude,
                    claimed_damage_pct=Decimal("60.00"),
                    claimed_amount=Decimal("60000.00"),
                    assessed_damage_pct=Decimal("60.00"),
                    recommended_payout=Decimal("60000.00"),
                    status="SUBMITTED",
                    fraud_score=Decimal("12.00"),
                    fraud_risk_level="LOW",
                    fraud_reasons=[],
                )
                c2 = Claim(
                    claim_number=f"CLM-CON2-{uuid.uuid4().hex[:5].upper()}",
                    farmer_policy_id=fp.id,
                    farmer_id=farmer.id,
                    farm_id=farm.id,
                    insurer_id=officer.insurer_id,
                    damage_cause="CYCLONE",
                    incident_date=today - timedelta(days=1),
                    description="Concurrent claim 2",
                    reported_latitude=farm.latitude,
                    reported_longitude=farm.longitude,
                    claimed_damage_pct=60.0,
                    claimed_amount=Decimal("60000.00"),
                    assessed_damage_pct=Decimal("60.00"),
                    recommended_payout=Decimal("60000.00"),
                    status="SUBMITTED",
                    fraud_score=Decimal("12.00"),
                    fraud_risk_level="LOW",
                    fraud_reasons=[],
                )
                db.add_all([c1, c2])
                await db.commit()
                c1_id, c2_id, fp_id = c1.id, c2.id, fp.id
                officer_actor = SimpleNamespace(
                    id=officer.id,
                    role=officer.role,
                    insurer_id=officer.insurer_id,
                    is_active=True,
                )

            async def approve_one(claim_id):
                async with maker() as s:
                    try:
                        res = await officer_claim_decision(
                            claim_id=claim_id,
                            payload=ClaimDecisionRequest(
                                decision="APPROVED",
                                approved_payout=60000.0,
                                reason="Concurrent officer approval test.",
                            ),
                            current_user=officer_actor,
                            db=s,
                        )
                        await s.commit()
                        return ("OK", float(res.approved_payout))
                    except HTTPException as exc:
                        await s.rollback()
                        return ("ERR", exc.status_code, exc.detail)

            r1, r2 = await asyncio.gather(approve_one(c1_id), approve_one(c2_id))
            outcomes = [r1, r2]
            ok_count = sum(1 for o in outcomes if o[0] == "OK")
            err_count = sum(1 for o in outcomes if o[0] == "ERR" and o[1] == 400)
            assert ok_count == 1, f"Expected exactly 1 approval to succeed, got {outcomes}"
            assert err_count == 1, f"Expected 1 approval to fail with 400, got {outcomes}"

            async with maker() as verify_db:
                ledger = await get_policy_ledger(verify_db, fp_id)
                assert ledger["approved_total"] == Decimal("60000.00")
                assert ledger["remaining"] == Decimal("40000.00")
                assert ledger["approved_total"] <= ledger["sum_insured"]
        finally:
            async with maker() as clean_db:
                await _cleanup_test_entities(clean_db, created_policies, created_fps)
            await eng.dispose()

    asyncio.run(scenario())
