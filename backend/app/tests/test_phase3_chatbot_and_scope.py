from types import SimpleNamespace
import uuid
from fastapi.testclient import TestClient
import pytest

from app.core.deps import get_current_user
from app.main import app
from app.services.payout import calculate_partial_damage_payout


def test_complaints_endpoint_removed():
    client = TestClient(app)
    res = client.get("/api/v1/complaints")
    assert res.status_code == 404


def test_payout_returns_indicative_range_and_disclaimer():
    res = calculate_partial_damage_payout(
        sum_insured=50000.0,
        assessed_damage_pct=40.0,
        min_damage_threshold_pct=15.0,
        deductible_pct=5.0,
        policy_factor=1.0,
        confidence=0.80,
    )
    assert res.indicative_min_payout is not None
    assert res.indicative_max_payout is not None
    assert res.indicative_min_payout < res.net_payout <= res.indicative_max_payout
    assert "Indicative only" in res.reason


def test_chatbot_scam_check_and_fallback():
    client = TestClient(app)
    staff = SimpleNamespace(
        id=uuid.uuid4(),
        role="INSURER_OFFICER",
        insurer_id=uuid.uuid4(),
        is_active=True,
    )
    app.dependency_overrides[get_current_user] = lambda: staff
    try:
        ask = client.post("/api/v1/chatbot/ask", json={"message": "How do I submit a claim?", "language": "hi"})
        assert ask.status_code == 200
        assert ask.json()["provider"] == "faq-fallback"

        scam = client.post(
            "/api/v1/chatbot/scam-check",
            json={"message": "Pay Rs 500 processing fee and share your OTP immediately to get claim money", "language": "en"},
        )
        assert scam.status_code == 200
        assert scam.json()["verdict"] == "scam"
        assert len(scam.json()["reasons"]) >= 2

        safe = client.post(
            "/api/v1/chatbot/scam-check",
            json={"message": "Your crop inspection is scheduled for tomorrow morning at 10 AM.", "language": "en"},
        )
        assert safe.status_code == 200
        assert safe.json()["verdict"] == "looks_safe"
    finally:
        app.dependency_overrides.clear()


def test_decision_requires_explicit_approved_payout_unit():
    client = TestClient(app)
    officer = SimpleNamespace(
        id=uuid.uuid4(),
        role="INSURER_OFFICER",
        insurer_id=uuid.uuid4(),
        is_active=True,
    )
    app.dependency_overrides[get_current_user] = lambda: officer
    try:
        # Missing reason or invalid schema checks 422, while valid reason + None payout checks 400 after claim fetch;
        # Let's validate schema + explicit payout check on officer_claim_decision directly with FakeDB
        from app.api.v1.claims import officer_claim_decision
        from app.schemas.claim import ClaimDecisionRequest
        from app.tests.test_tenant_isolation import FakeDB, _run_sync
        from fastapi import HTTPException

        claim_id = uuid.uuid4()
        own_claim = SimpleNamespace(
            id=claim_id,
            insurer_id=officer.insurer_id,
            farmer_policy_id=uuid.uuid4(),
            status="SUBMITTED",
            approved_payout=None,
        )
        # Note: if get_policy_ledger runs inside officer_claim_decision, let's test by checking 400 when approved_payout=None
        import app.api.v1.claims as claims_mod
        orig_ledger = claims_mod.get_policy_ledger

        async def fake_ledger(_db, _fp_id, for_update=False):
            return {
                "sum_insured": 50000,
                "approved_total": 0,
                "paid_total": 0,
                "remaining": 50000,
                "status": "ACTIVE",
            }

        claims_mod.get_policy_ledger = fake_ledger
        try:
            class FakeFPDB(FakeDB):
                def __init__(self, claim):
                    super().__init__(claim)
                    self.calls = 0

                async def execute(self, *_args, **_kwargs):
                    self.calls += 1
                    if self.calls == 1:
                        return super_res(self._claim)
                    return super_res(SimpleNamespace(id=self._claim.farmer_policy_id, sum_insured=50000, total_approved=0))

            class super_res:
                def __init__(self, v):
                    self.v = v

                def scalar_one_or_none(self):
                    return self.v

                def scalar_one(self):
                    return self.v

            with pytest.raises(HTTPException) as exc:
                _run_sync(
                    officer_claim_decision(
                        claim_id=claim_id,
                        payload=ClaimDecisionRequest(
                            decision="APPROVED",
                            approved_payout=None,
                            reason="Verified crop loss in field visit.",
                        ),
                        current_user=officer,
                        db=FakeFPDB(own_claim),
                    )
                )
            assert exc.value.status_code == 400
            assert "explicitly" in exc.value.detail
        finally:
            claims_mod.get_policy_ledger = orig_ledger
    finally:
        app.dependency_overrides.clear()
