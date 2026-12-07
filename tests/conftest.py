import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_DOCS_DIR = Path(__file__).resolve().parent / "fixtures" / "docs"

# Needed when pytest is invoked as a bare `pytest` (not `python -m pytest`):
# only `python -m` adds the cwd to sys.path automatically.
sys.path.insert(0, str(ROOT))

from sqlalchemy.engine import make_url  # noqa: E402

from app.config import settings  # noqa: E402  (loads from .env locally, from the job env in CI)

# Whatever settings.database_url already is ("docs" in local Docker Compose's
# .env, "postgres" in GitHub Actions' service container, which starts with
# nothing else) points at a database that exists — reuse its host/port/
# credentials as the admin connection for CREATE/DROP DATABASE, and point a
# "docs_test" sibling database on the same server for everything else.
_incoming = make_url(settings.database_url)
ADMIN_CONNINFO = f"postgresql://{_incoming.username}:{_incoming.password}@{_incoming.host}:{_incoming.port}/{_incoming.database}"

# Must happen before app.database (or anything importing it, e.g. app.ingestion
# a few lines down) is imported: its engine is built from settings.database_url
# at import time — mutating settings afterward would not move the already-
# created engine to a different database.
settings.database_url = _incoming.set(database="docs_test").render_as_string(hide_password=False)
settings.docs_dir = FIXTURE_DOCS_DIR

import psycopg  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine  # noqa: E402
from app.ingestion import sync_corpus  # noqa: E402
from app.main import app  # noqa: E402


def _recreate_test_database() -> None:
    conn = psycopg.connect(ADMIN_CONNINFO, autocommit=True)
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
    conn = psycopg.connect(ADMIN_CONNINFO, autocommit=True)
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
