"""
Phase 5 / Phase 6: startup guard tests for JWT_SECRET.

Verifies that the FastAPI lifespan context manager refuses to start when
JWT_SECRET is missing, empty, too short, or a known placeholder string.
The secret value is never printed or included in any assertion message.

Run:
    cd backend
    python -m pytest tests/test_phase5_startup.py -v
"""

import os
import sys
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Point at an isolated in-memory SQLite DB so we never touch shop.db
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_startup.db")


@contextmanager
def _override_jwt(value):
    """Context manager that sets JWT_SECRET to `value` for the duration of the block."""
    env_patch = {**os.environ, "JWT_SECRET": value} if value is not None else {
        k: v for k, v in os.environ.items() if k != "JWT_SECRET"
    }
    with patch.dict(os.environ, env_patch, clear=(value is None)):
        yield


def _assert_startup_raises(value, expected_fragment: str):
    """
    Import a fresh copy of main.app and trigger the lifespan to confirm that
    it raises RuntimeError containing `expected_fragment`.
    The actual secret value is never inserted into error messages.
    """
    # Re-import main each time so the lifespan closure captures the patched env.
    import importlib
    import main as _main_mod
    importlib.reload(_main_mod)
    app = _main_mod.app

    from fastapi.testclient import TestClient
    with _override_jwt(value):
        # Reload again inside the env patch so IS_SQLITE / lifespan see the env
        importlib.reload(_main_mod)
        app = _main_mod.app
        with pytest.raises(RuntimeError) as exc_info:
            with TestClient(app):
                pass  # lifespan runs on enter; should raise before we get here
    msg = str(exc_info.value)
    assert expected_fragment.lower() in msg.lower(), (
        f"Expected RuntimeError to mention '{expected_fragment}' but got a different message."
    )
    # Confirm the secret value itself is not leaked in the error message
    if value:
        assert value not in msg, "Secret value must not appear in the error message."


class TestJwtSecretGuard:
    """JWT_SECRET startup validation — production guard (Phase 5/6)."""

    def test_missing_jwt_secret_raises(self):
        """Missing JWT_SECRET must refuse startup."""
        _assert_startup_raises(None, "JWT_SECRET")

    def test_empty_jwt_secret_raises(self):
        """Empty JWT_SECRET must refuse startup."""
        _assert_startup_raises("", "JWT_SECRET")

    def test_whitespace_only_jwt_secret_raises(self):
        """Whitespace-only JWT_SECRET must refuse startup."""
        _assert_startup_raises("   ", "JWT_SECRET")

    def test_too_short_jwt_secret_raises(self):
        """JWT_SECRET shorter than 32 characters must refuse startup."""
        # Use a value that won't collide with English words in the error message
        _assert_startup_raises("xK9#mP2$vL7@nQ4z", "JWT_SECRET")

    def test_placeholder_your_jwt_secret_raises(self):
        """The .env.example placeholder must be rejected."""
        _assert_startup_raises(
            "your_jwt_secret_key_change_in_production_min_32_chars",
            "placeholder",
        )

    def test_placeholder_change_in_production_raises(self):
        """Any secret containing 'change_in_production' must be rejected."""
        _assert_startup_raises(
            "super_secret_jwt_key_for_development_replace_in_prod",
            "placeholder",
        )

    def test_placeholder_changeme_raises(self):
        """Secrets containing 'changeme' must be rejected."""
        _assert_startup_raises("changeme_this_is_not_a_real_secret_32chars!", "placeholder")

    def test_placeholder_replace_raises(self):
        """Secrets containing 'replace' must be rejected."""
        _assert_startup_raises("replace_this_value_with_a_real_secret_32ch", "placeholder")

    def test_valid_strong_secret_allows_startup(self, tmp_path):
        """A strong, non-placeholder secret of ≥32 chars must allow startup."""
        import importlib

        strong_secret = "xK9#mP2$vL7@nQ4&hJ6!wR8*uY3^tI5b"  # 32 chars, no placeholders
        assert len(strong_secret) >= 32

        # Use a temporary SQLite DB so we don't touch shop.db
        db_path = tmp_path / "startup_test.db"
        env_overrides = {
            "JWT_SECRET": strong_secret,
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
        }
        with patch.dict(os.environ, env_overrides):
            import main as _main_mod
            importlib.reload(_main_mod)
            app = _main_mod.app
            from fastapi.testclient import TestClient
            # Should not raise; lifespan completes successfully
            with TestClient(app) as client:
                r = client.get("/health")
                assert r.status_code == 200
                body = r.json()
                assert body["status"] == "healthy"
                # storage_mode must be reported (either value is acceptable locally)
                assert "storage_mode" in body
