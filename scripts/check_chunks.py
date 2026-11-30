import statistics
from pathlib import Path

from app.chunking import ADMONITION_CLOSE_RE, ADMONITION_OPEN_RE, INCLUDE_RE, clean, chunk
from app.config import DOCS_DIR, EXCLUDED_DOCS


def title_from_path(rel: str) -> str:
    # placeholder: real title derivation belongs to the ingestion step
    return Path(rel).stem.replace("-", " ").replace("_", " ").title()


def has_leftover_marker(cleaned: str) -> bool:
    return any(
        INCLUDE_RE.match(line) or ADMONITION_OPEN_RE.match(line) or ADMONITION_CLOSE_RE.match(line)
        for line in cleaned.splitlines()
    )


def main():
    all_chunks = []
    leftover_files = 0
    sample = []
    for path in sorted(DOCS_DIR.rglob("*.md")):
        rel = path.relative_to(DOCS_DIR).as_posix()
        if rel in EXCLUDED_DOCS:
            continue
        cleaned = clean(path.read_text(), path)
        if has_leftover_marker(cleaned):
            leftover_files += 1
            print(f"LEFTOVER MARKER: {rel}")
        chunks = chunk(cleaned, title_from_path(rel))
        for heading, c in chunks:
            if len(c) > 2000:
                print(f"OVER LIMIT ({len(c)} chars): {rel}")
        all_chunks.extend(c for _,c in chunks)
        if rel == "tutorial/query-params.md":
            sample = chunks

    lengths = [len(c) for c in all_chunks]
    print(f"\n{len(all_chunks)} chunks")
    print(f"min={min(lengths)} median={statistics.median(lengths)} max={max(lengths)}")
    print(f"over 2000 chars: {sum(1 for l in lengths if l > 2000)}")
    print(f"empty chunks: {sum(1 for c in all_chunks if not c.strip())}")
    print(f"files with leftover markers: {leftover_files}")

    print("\n--- sample chunk from tutorial/query-params.md ---")
    for heading, c in sample:
        if "fake_items_db" in c:
            print(c)
            break


if __name__ == "__main__":
    main()