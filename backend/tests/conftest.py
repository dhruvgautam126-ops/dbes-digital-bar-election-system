"""Pytest fixtures configuring an isolated real PostgreSQL test database (dbes_demo_test)."""

import os
from pathlib import Path
import secrets
from typing import Generator

from fastapi.testclient import TestClient
import pyotp
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

# Configure test DB URL from .env before importing app modules
_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
_ENV_VARS: dict[str, str] = {}
if _ENV_PATH.exists():
    for _line in _ENV_PATH.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            _ENV_VARS[_k.strip()] = _v.strip().strip('"')

_PG_USER = os.environ.get("DBES_POSTGRES_USER") or _ENV_VARS.get("DBES_POSTGRES_USER", "dbes_app")
_PG_PASS = os.environ.get("DBES_POSTGRES_PASSWORD") or _ENV_VARS.get("DBES_POSTGRES_PASSWORD", "")
_PG_HOST = os.environ.get("DBES_POSTGRES_HOST") or _ENV_VARS.get("DBES_POSTGRES_HOST", "127.0.0.1")
_PG_PORT = os.environ.get("DBES_POSTGRES_PORT") or _ENV_VARS.get("DBES_POSTGRES_PORT", "55432")
_PG_DB = os.environ.get("DBES_POSTGRES_DB") or _ENV_VARS.get("DBES_POSTGRES_DB", "dbes_demo")

TEST_DATABASE_URL = (
    os.environ.get("DBES_DATABASE_URL")
    or f"postgresql+psycopg://{_PG_USER}:{_PG_PASS}@{_PG_HOST}:{_PG_PORT}/{_PG_DB}_test"
)
TEST_VOTER_PW = f"TestVoter#{secrets.token_hex(4)}"
TEST_OFFICER_PW = f"TestOfficer#{secrets.token_hex(4)}"
TEST_ADMIN_PW = f"TestAdmin#{secrets.token_hex(4)}"

os.environ["DBES_DATABASE_URL"] = TEST_DATABASE_URL
os.environ["DBES_JWT_SECRET_KEY"] = secrets.token_hex(32)
os.environ["DBES_DEMO_STORAGE_DIR"] = str(Path(__file__).resolve().parents[1] / "demo_storage_test")
os.environ["DBES_DEMO_VOTER_PASSWORD"] = TEST_VOTER_PW
os.environ["DBES_DEMO_OFFICER_PASSWORD"] = TEST_OFFICER_PW
os.environ["DBES_DEMO_ADMIN_PASSWORD"] = TEST_ADMIN_PW
os.environ["DBES_RATE_LIMIT_PER_MINUTE"] = "2000"

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.auth.models import User  # noqa: E402
from app.core.middleware import _GLOBAL_LIMITER  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
import app.models  # noqa: E401, E402
from app.seed import seed_all  # noqa: E402

test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True, future=True)
TestSessionLocal = sessionmaker(bind=test_engine, autocommit=False, autoflush=False, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database() -> Generator[None, None, None]:
    """Create clean schema, append-only audit trigger, and demo seed data once per test session."""
    with test_engine.begin() as conn:
        conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_events_immutable ON audit_events;"))
        conn.execute(text("DROP FUNCTION IF EXISTS prevent_audit_events_mutation();"))
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    with test_engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE OR REPLACE FUNCTION prevent_audit_events_mutation()
                RETURNS TRIGGER AS $$
                BEGIN
                    RAISE EXCEPTION 'DBES security invariant violation: audit_events is strictly append-only (UPDATE and DELETE are prohibited).';
                END;
                $$ LANGUAGE plpgsql;

                CREATE TRIGGER trg_audit_events_immutable
                BEFORE UPDATE OR DELETE ON audit_events
                FOR EACH ROW EXECUTE FUNCTION prevent_audit_events_mutation();
                """
            )
        )
    with TestSessionLocal() as db:
        seed_all(db, write_credentials_sheet=False)
    yield


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    _GLOBAL_LIMITER.max_requests = 2000
    _GLOBAL_LIMITER.reset()
    app = create_app()

    def _override_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as tc:
        yield tc


def login_helper(tc: TestClient, db: Session, email: str, password: str) -> str:
    """Authenticate an advocate or MFA-enabled officer/admin and return Bearer access token."""
    user = db.query(User).filter(User.email == email).one()
    totp_code = pyotp.TOTP(user.mfa_secret_encrypted).now() if user.mfa_enabled and user.mfa_secret_encrypted else None
    resp = tc.post("/api/v1/auth/login", json={"email": email, "password": password, "totp_code": totp_code})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    assert token
    return token
