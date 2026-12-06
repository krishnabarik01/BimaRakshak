from types import SimpleNamespace
import uuid
import pytest
from fastapi import HTTPException

from app.api.v1.claims import officer_claim_decision
from app.core.deps import require_roles
from app.schemas.claim import ClaimDecisionRequest


def _run_sync(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as stop:
        return stop.value


class FakeScalarResult:
    def __init__(self, item):
        self._item = item

    def scalar_one_or_none(self):
        return self._item


class FakeDB:
    def __init__(self, claim):
        self._claim = claim

    async def execute(self, *_args, **_kwargs):
        return FakeScalarResult(self._claim)

    def add(self, _obj):
        return None

    async def flush(self):
        return None


def test_cross_insurer_claim_decision_blocked():
    insurer_a = uuid.uuid4()
    insurer_b = uuid.uuid4()
    claim_id = uuid.uuid4()

    foreign_claim = SimpleNamespace(
        id=claim_id,
        insurer_id=insurer_b,
        status="SUBMITTED",
    )
    officer_a = SimpleNamespace(
        id=uuid.uuid4(),
        role="INSURER_OFFICER",
        insurer_id=insurer_a,
        is_active=True,
    )

    with pytest.raises(HTTPException) as exc:
        _run_sync(
            officer_claim_decision(
                claim_id=claim_id,
                payload=ClaimDecisionRequest(
                    decision="APPROVED",
                    approved_payout=10000,
                    reason="Test cross tenant attempt",
                ),
                current_user=officer_a,
                db=FakeDB(foreign_claim),
            )
        )
    assert exc.value.status_code == 403
    assert "Tenant isolation" in exc.value.detail


def test_farmer_cannot_pass_officer_role_guard():
    checker = require_roles("INSURER_OFFICER", "INSURER_ADMIN")
    farmer = SimpleNamespace(
        id=uuid.uuid4(),
        role="FARMER",
        insurer_id=None,
        is_active=True,
    )
    with pytest.raises(HTTPException) as exc:
        _run_sync(checker(current_user=farmer))
    assert exc.value.status_code == 403
