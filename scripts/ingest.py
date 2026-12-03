import sys

from app.ingestion import sync_corpus

def main():
    allow_mass_delete = "--allow-mass-delete" in sys.argv
    try:
        stats = sync_corpus(allow_mass_delete=allow_mass_delete)
    except RuntimeError as e:
        raise SystemExit(str(e))

    print(f"documents seen: {stats.seen}")
    print(f"documents changed: {stats.changed}")
    print(f"documents skipped: {stats.skipped}")
    print(f"documents removed: {stats.removed}")
    print(f"chunks embedded: {stats.chunks_embedded}")
    print(f"total time: {stats.elapsed:.1f}s")


if __name__ == "__main__":
    main()