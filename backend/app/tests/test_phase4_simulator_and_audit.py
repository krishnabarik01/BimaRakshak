import asyncio
from types import SimpleNamespace
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.core.deps import get_current_user
from app.db.session import DATABASE_URL
from app.main import app
from app.models.entities import AuditLog
from app.services.audit import verify_audit_chain, write_audit_log


def test_attack_simulator_rbac_and_production_guard(monkeypatch):
    client = TestClient(app)
    try:
        # Officer blocked (403)
        officer = SimpleNamespace(id=uuid.uuid4(), role="INSURER_OFFICER", insurer_id=uuid.uuid4(), is_active=True)
        app.dependency_overrides[get_current_user] = lambda: officer
        assert client.post("/api/v1/fraud/simulate-attack", json={}).status_code == 403

        # Insurer Admin succeeds in dev
        admin = SimpleNamespace(id=uuid.uuid4(), role="INSURER_ADMIN", insurer_id=uuid.uuid4(), is_active=True)
        app.dependency_overrides[get_current_user] = lambda: admin
        res = client.post("/api/v1/fraud/simulate-attack", json={})
        assert res.status_code == 200
        body = res.json()
        assert body["dry_run"] is True
        ids = {s["scenario_id"] for s in body["scenarios"]}
        assert {
            "reused_photo",
            "resized_duplicate_photo",
            "gps_20km_away",
            "multi_insurer_overlap",
            "edited_photo_exif",
            "late_claim",
            "fake_village_cluster",
        } <= ids
        late = next(s for s in body["scenarios"] if s["scenario_id"] == "late_claim")
        assert late["would_block_at_intake"] is True

        # Disabled when APP_ENV=production
        prod_settings = Settings(_env_file=None, APP_ENV="production", JWT_SECRET="a_very_strong_random_secret_value_123")
        monkeypatch.setattr("app.api.v1.fraud.get_settings", lambda: prod_settings)
        assert client.post("/api/v1/fraud/simulate-attack", json={}).status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_audit_hash_chain_verify_and_tamper_detection():
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not configured")

    async def scenario():
        eng = create_async_engine(DATABASE_URL, poolclass=NullPool, echo=False)
        maker = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False, autoflush=False)
        created_ids = []
        try:
            async with maker() as db:
                l1 = await write_audit_log(
                    db,
                    actor_id=None,
                    actor_role="PLATFORM_ADMIN",
                    insurer_id=None,
                    action="AUDIT_TEST_1",
                    entity_type="test",
                    entity_id="t1",
                    details={"step": 1},
                )
                l2 = await write_audit_log(
                    db,
                    actor_id=None,
                    actor_role="PLATFORM_ADMIN",
                    insurer_id=None,
                    action="AUDIT_TEST_2",
                    entity_type="test",
                    entity_id="t2",
                    details={"step": 2},
                )
                created_ids.extend([l1.id, l2.id])
                await db.commit()

                ok = await verify_audit_chain(db)
                assert ok["intact"] is True
                assert ok["status"] == "Chain intact"
                assert ok["total_checked"] >= 2

                # Tamper with record l1 details directly in DB
                await db.execute(
                    update(AuditLog)
                    .where(AuditLog.id == l1.id)
                    .values(details={"step": 999, "tampered": True})
                )
                await db.commit()

                broken = await verify_audit_chain(db)
                assert broken["intact"] is False
                assert broken["status"] == "Chain broken"
                assert broken["first_broken_id"] == str(l1.id)
        finally:
            if created_ids:
                async with maker() as clean_db:
                    await clean_db.execute(delete(AuditLog).where(AuditLog.id.in_(created_ids)))
                    await clean_db.commit()
            await eng.dispose()

    asyncio.run(scenario())
