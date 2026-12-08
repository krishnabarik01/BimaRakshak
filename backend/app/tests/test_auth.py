from types import SimpleNamespace
import uuid
from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.main import app


def test_password_hash_and_verify():
    hashed = hash_password("Farmer@123")
    assert hashed != "Farmer@123"
    assert verify_password("Farmer@123", hashed) is True
    assert verify_password("WrongPass", hashed) is False


def test_access_and_refresh_tokens():
    access = create_access_token("user-123", "FARMER", None)
    refresh = create_refresh_token("user-123", "FARMER", None)

    acc_payload = decode_token(access)
    ref_payload = decode_token(refresh)

    assert acc_payload["sub"] == "user-123"
    assert acc_payload["role"] == "FARMER"
    assert acc_payload["type"] == "access"
    assert ref_payload["type"] == "refresh"


def test_invalid_token_raises():
    with pytest.raises(ValueError):
        decode_token("not.a.valid.jwt")


def test_production_requires_strong_jwt_secret():
    with pytest.raises(ValueError):
        Settings(_env_file=None, APP_ENV="production", JWT_SECRET="")
    with pytest.raises(ValueError):
        Settings(_env_file=None, APP_ENV="production", JWT_SECRET="replace-with-strong-random-64-char-secret")
    ok = Settings(_env_file=None, APP_ENV="production", JWT_SECRET="a_very_strong_random_secret_value_123")
    assert ok.APP_ENV == "production"


def test_fraud_and_damage_endpoints_require_auth_and_roles():
    client = TestClient(app)
    fraud_payload = {
        "claim_amount_ratio": 0.4,
        "claimed_damage_pct": 30.0,
        "weather_severity_score": 0.7,
        "days_since_policy_start": 45,
        "prior_claims_count": 0,
        "duplicate_image_match": 0,
        "location_distance_km": 0.5,
        "multi_insurer_overlap": 0,
        "village_cluster_claim_rate": 0.1,
        "exif_mismatch": 0,
    }

    try:
        # Unauthenticated requests must fail with 401
        assert client.post("/api/fraud/score", json=fraud_payload).status_code == 401
        assert client.post("/api/v1/fraud/score", json=fraud_payload).status_code == 401
        assert client.post("/api/damage/assess", data={"crop_type": "Paddy"}).status_code == 401
        assert client.post("/api/v1/damage/assess", data={"crop_type": "Paddy"}).status_code == 401

        # FARMER blocked from fraud/score (403), allowed on damage/assess (200)
        farmer = SimpleNamespace(id=uuid.uuid4(), role="FARMER", insurer_id=None, is_active=True)
        app.dependency_overrides[get_current_user] = lambda: farmer
        assert client.post("/api/fraud/score", json=fraud_payload).status_code == 403
        assert client.post("/api/v1/fraud/score", json=fraud_payload).status_code == 403
        dmg_res = client.post("/api/damage/assess", data={"crop_type": "Paddy", "damage_cause": "FLOOD"})
        assert dmg_res.status_code == 200

        # INSURER_OFFICER allowed on fraud/score (200)
        officer = SimpleNamespace(id=uuid.uuid4(), role="INSURER_OFFICER", insurer_id=uuid.uuid4(), is_active=True)
        app.dependency_overrides[get_current_user] = lambda: officer
        assert client.post("/api/fraud/score", json=fraud_payload).status_code == 200
        assert client.post("/api/v1/fraud/score", json=fraud_payload).status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_mock_otp_disabled_in_production(monkeypatch):
    client = TestClient(app)
    prod_settings = Settings(_env_file=None, APP_ENV="production", JWT_SECRET="a_very_strong_random_secret_value_123")
    monkeypatch.setattr("app.api.v1.auth.get_settings", lambda: prod_settings)

    otp_resp = client.post("/api/v1/auth/send-otp", json={"phone": "9876500099"})
    assert otp_resp.status_code == 503

    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Farmer",
            "phone": "9876500099",
            "password": "Password@123",
            "otp_code": "123456",
        },
    )
    assert reg_resp.status_code == 503


def test_demo_accounts_login_and_cors():
    import asyncio
    import httpx
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool
    from app.db.session import DATABASE_URL, get_db

    if not DATABASE_URL:
        pytest.skip("DATABASE_URL not configured")

    async def _run():
        eng = create_async_engine(DATABASE_URL, poolclass=NullPool)
        session_maker = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)

        async def override_get_db():
            async with session_maker() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                demo_creds = [
                    ("admin@bimarakshak.in", "Admin@123", "PLATFORM_ADMIN"),
                    ("9876543210", "Farmer@123", "FARMER"),
                    ("officer@agrisure.in", "Demo@123", "INSURER_OFFICER"),
                    ("admin@agrisure.in", "Demo@123", "INSURER_ADMIN"),
                    ("investigator@kisanshield.in", "Demo@123", "INVESTIGATOR"),
                ]
                for ident, pwd, expected_role in demo_creds:
                    resp = await client.post("/api/v1/auth/login", json={"identifier": ident, "password": pwd})
                    assert resp.status_code == 200, f"Demo login failed for {ident}: {resp.text}"
                    data = resp.json()
                    assert data["user"]["role"] == expected_role
                    assert data["access_token"]

                cors_resp = await client.options(
                    "/api/v1/auth/login",
                    headers={
                        "Origin": "http://localhost:5173",
                        "Access-Control-Request-Method": "POST",
                    },
                )
                assert cors_resp.status_code == 200
                assert cors_resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
        finally:
            app.dependency_overrides.clear()
            await eng.dispose()

    asyncio.run(_run())

