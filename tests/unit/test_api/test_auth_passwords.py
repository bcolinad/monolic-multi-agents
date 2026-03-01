"""Unit tests for password hashing and verification."""

from __future__ import annotations

from src.api.auth.passwords import hash_password, verify_password


class TestPasswords:
    """Tests for bcrypt password utilities."""

    def test_hash_password_returns_string(self) -> None:
        hashed = hash_password("mypassword")
        assert isinstance(hashed, str)
        assert hashed.startswith("$2b$")

    def test_verify_password_correct(self) -> None:
        hashed = hash_password("secret123")
        assert verify_password("secret123", hashed) is True

    def test_verify_password_incorrect(self) -> None:
        hashed = hash_password("secret123")
        assert verify_password("wrong", hashed) is False

    def test_different_hashes_for_same_password(self) -> None:
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert h1 != h2  # Different salts
        assert verify_password("same", h1) is True
        assert verify_password("same", h2) is True
