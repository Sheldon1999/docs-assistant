import sys

from app.ingestion import release_reindex_lock, sync_corpus, try_acquire_reindex_lock

def main():
    allow_mass_delete = "--allow-mass-delete" in sys.argv
    conn = try_acquire_reindex_lock()
    if conn is None:
        raise SystemExit("a re-index is already running (API or another CLI run); try again shortly")
    try:
        stats = sync_corpus(allow_mass_delete=allow_mass_delete)
    except RuntimeError as e:
        raise SystemExit(str(e))
    finally:
        release_reindex_lock(conn)

    print(f"documents seen: {stats.seen}")
    print(f"documents changed: {stats.changed}")
    print(f"documents skipped: {stats.skipped}")
    print(f"documents removed: {stats.removed}")
    print(f"chunks embedded: {stats.chunks_embedded}")
    print(f"total time: {stats.elapsed:.1f}s")


if __name__ == "__main__":
    main()