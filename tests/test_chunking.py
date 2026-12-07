from pathlib import Path

from app.chunking import CHUNK_CHAR_LIMIT, chunk, clean

FIXTURE_DOCS_DIR = Path(__file__).resolve().parent / "fixtures" / "docs"


def test_long_fenced_block_is_split_without_unclosed_fences():
    path = FIXTURE_DOCS_DIR / "long-code.md"
    cleaned = clean(path.read_text(), path)
    chunks = chunk(cleaned, "Long Example")

    assert len(chunks) > 1  # the long block really did need splitting
    for heading, text in chunks:
        assert len(text) <= CHUNK_CHAR_LIMIT, f"chunk under {heading!r} is {len(text)} chars"
        assert text.count("```") % 2 == 0, f"chunk under {heading!r} has an unclosed fence"
