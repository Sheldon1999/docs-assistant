import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_DOCS_DIR = Path(__file__).resolve().parent / "fixtures" / "docs"

# Needed when pytest is invoked as a bare `pytest` (not `python -m pytest`):
# only `python -m` adds the cwd to sys.path automatically.
sys.path.insert(0, str(ROOT))

import os  # noqa: E402

TEST_DATABASE_URL = "postgresql+psycopg://postgres:password123@localhost:5433/docs_test"
ADMIN_DATABASE_URL = "postgresql://postgres:password123@localhost:5433/postgres"

# Must happen before any `app.*` module is imported: Settings() reads these once,
# at app.config's first import, and app.database builds its engine from
# settings.database_url at ITS first import too — mutating settings afterward
# would not move the already-created engine to a different database.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["DOCS_DIR"] = str(FIXTURE_DOCS_DIR)

import psycopg  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine  # noqa: E402
from app.ingestion import sync_corpus  # noqa: E402
from app.main import app  # noqa: E402


def _recreate_test_database() -> None:
    conn = psycopg.connect(ADMIN_DATABASE_URL, autocommit=True)
    try:
        # Force-disconnect anything left over from a crashed previous run —
        # otherwise DROP DATABASE fails with "database is being accessed by
        # other users" and the next run can never get started.
        conn.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = 'docs_test' AND pid <> pg_backend_pid()"
        )
        conn.execute("DROP DATABASE IF EXISTS docs_test")
        conn.execute("CREATE DATABASE docs_test")
    finally:
        conn.close()


@pytest.fixture(scope="session", autouse=True)
def test_database():
    _recreate_test_database()

    alembic_cfg = Config(str(ROOT / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")

    stats = sync_corpus()
    assert stats.changed == 4, f"expected 4 fixture docs ingested, got {stats.changed}"

    yield

    engine.dispose()
    conn = psycopg.connect(ADMIN_DATABASE_URL, autocommit=True)
    try:
        conn.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = 'docs_test' AND pid <> pg_backend_pid()"
        )
        conn.execute("DROP DATABASE IF EXISTS docs_test")
    finally:
        conn.close()


@pytest.fixture
def client():
    return TestClient(app)
