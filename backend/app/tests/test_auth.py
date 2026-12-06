import pytest
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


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
