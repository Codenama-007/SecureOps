"""Tests for deterministic credential redaction."""

from __future__ import annotations

import pytest

from security.redaction import KNOWN_SECRET_ENV_VARS, StreamRedactor, redact_obj, redact_text


def test_redacts_all_credential_classes() -> None:
    aws_key = "AKIA1234567890ABCDEF"
    clerk_key = "sk_test_abcdefghijklmnop"
    jwt_token = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3OCJ9.signature123456"
    db_uri = "mongodb+srv://fakeuser:fakepass@cluster0.example.net/mydb"
    session_cookie = "__session=fake_session_value_12345"
    password_assign = "password=supersecretvalue"
    private_key = (
        "-----BEGIN RSA PRIVATE KEY-----\n"
        "MIIEowIBAAKCAQEAnfakekeydata\n"
        "-----END RSA PRIVATE KEY-----"
    )

    assert "[REDACTED:aws_access_key]" in redact_text(f"key is {aws_key}")
    assert aws_key not in redact_text(f"key is {aws_key}")

    assert "[REDACTED:clerk_secret_key]" in redact_text(f"clerk {clerk_key}")
    assert clerk_key not in redact_text(f"clerk {clerk_key}")

    assert "[REDACTED:jwt]" in redact_text(f"Bearer {jwt_token}")
    assert jwt_token not in redact_text(f"Bearer {jwt_token}")

    assert "[REDACTED:db_uri]" in redact_text(f"uri={db_uri}")
    assert db_uri not in redact_text(f"uri={db_uri}")

    assert "[REDACTED:session_cookie]" in redact_text(f"Cookie: {session_cookie}; Path=/")
    assert "fake_session_value_12345" not in redact_text(f"Cookie: {session_cookie}; Path=/")

    assert "[REDACTED:credential_assignment]" in redact_text(password_assign)
    assert "supersecretvalue" not in redact_text(password_assign)

    assert "[REDACTED:private_key]" in redact_text(private_key)
    assert "MIIEowIBAAKCAQEAnfakekeydata" not in redact_text(private_key)


def test_normal_prose_with_password_unchanged() -> None:
    sentences = [
        "The user forgot their password and requested a reset.",
        "Password policy requires at least 12 characters.",
        "Never share your API key or token with anyone.",
        "The secret is safe with us.",
    ]
    for sentence in sentences:
        assert redact_text(sentence) == sentence


def test_known_secret_env_var_is_redacted(monkeypatch: pytest.MonkeyPatch) -> None:
    target_var = KNOWN_SECRET_ENV_VARS[0]
    fake_secret = "my_very_secret_env_value_999"
    monkeypatch.setenv(target_var, fake_secret)

    result = redact_text(f"leaked value: {fake_secret}")
    assert fake_secret not in result
    assert "[REDACTED:known_secret]" in result


def test_redact_obj_nested() -> None:
    obj = {
        "key": "AKIA1234567890ABCDEF",
        "items": ["normal", "sk_live_abcdefghijkl"],
        "count": 3,
    }
    redacted = redact_obj(obj)
    assert redacted["key"] == "[REDACTED:aws_access_key]"
    assert redacted["items"] == ["normal", "[REDACTED:clerk_secret_key]"]
    assert redacted["count"] == 3


def test_stream_redactor_split_secret() -> None:
    redactor = StreamRedactor()
    # Split a fake AWS key across multiple tokens
    tokens = ["Here is ", "AKIA1234", "567890AB", "CDEF", " end."]
    emitted = "".join(redactor.feed(t) for t in tokens) + redactor.flush()
    assert "AKIA1234567890ABCDEF" not in emitted
    assert "[REDACTED:aws_access_key]" in emitted


def test_stream_redactor_open_private_key_never_emitted() -> None:
    redactor = StreamRedactor()
    out1 = redactor.feed("-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcw")
    assert out1 == ""
    out2 = redactor.feed("more_key_material_without_end")
    assert out2 == ""
    flushed = redactor.flush()
    assert flushed == "[REDACTED:private_key]"
