import shutil
from pathlib import Path

import pytest

from app.config import settings
from app.ingestion import release_reindex_lock, sync_corpus, try_acquire_reindex_lock

FIXTURE_DOCS_DIR = Path(__file__).resolve().parent / "fixtures" / "docs"


def test_ingest_twice_second_run_is_a_no_op(tmp_path):
    # Self-contained, not relying on the session fixture's own initial ingest —
    # a throwaway corpus so "run 1: 4 changed" is actually observed here.
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    for i in range(4):
        (docs_dir / f"topic{i}.md").write_text(f"# Topic {i}\n\nContent about topic number {i}.\n")

    original_docs_dir = settings.docs_dir
    settings.docs_dir = docs_dir
    try:
        first = sync_corpus()
        assert first.changed == 4
        assert first.chunks_embedded > 0

        second = sync_corpus()
        assert second.changed == 0
        assert second.chunks_embedded == 0
        assert second.skipped == 4
    finally:
        settings.docs_dir = original_docs_dir
        sync_corpus()  # drops the throwaway topic*.md docs, now stale for the real fixture dir


def test_removing_most_files_refuses_mass_delete(tmp_path):
    # The guard is `to_remove > max(5, 0.2 * total)`. With only the 4 canonical
    # fixtures, removing 2 of them can never trip it: 2 is never > 5, regardless
    # of total. Starting from a copy of the 4 fixtures (so their already-matching
    # content hash keeps them "skipped", not fought over as stale) plus 6 extra
    # throwaway files, then removing those 6, actually exercises the guard:
    # 6 > max(5, 0.2 * 10) = 5.
    docs_dir = tmp_path / "docs"
    shutil.copytree(FIXTURE_DOCS_DIR, docs_dir)
    extra_files = [docs_dir / f"extra{i}.md" for i in range(6)]
    for f in extra_files:
        f.write_text(f"# {f.stem}\n\nPlaceholder content for {f.stem}.\n")

    original_docs_dir = settings.docs_dir
    settings.docs_dir = docs_dir
    try:
        baseline = sync_corpus()
        assert baseline.changed == 6   # the 6 new files
        assert baseline.skipped == 4   # the 4 fixtures, already ingested, unchanged content

        for f in extra_files:
            f.unlink()

        with pytest.raises(RuntimeError, match="refusing"):
            sync_corpus()

        stats = sync_corpus(allow_mass_delete=True)
        assert stats.removed == 6
    finally:
        settings.docs_dir = original_docs_dir


def test_reindex_returns_409_when_lock_already_held(client):
    conn = try_acquire_reindex_lock()
    assert conn is not None
    try:
        r = client.post("/admin/reindex", headers={"X-API-Key": settings.api_key})
        assert r.status_code == 409
    finally:
        release_reindex_lock(conn)
