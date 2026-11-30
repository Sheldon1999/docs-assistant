import hashlib
import time
from datetime import datetime, timezone
from pathlib import Path

from openai import OpenAI

from app.chunking import chunk, clean
from app.config import DOCS_DIR, EXCLUDED_DOCS, settings
from app.database import SessionLocal
from app.models import Chunk, Document

BATCH_SIZE = 32

client = OpenAI(base_url=settings.embedding_base_url, api_key="ollama")


def title_from_path(rel: str) -> str:
    # same placeholder as scripts/check_chunks.py
    return Path(rel).stem.replace("-", " ").replace("_", " ").title()


def embed_texts(texts: list[str]) -> list[list[float]]:
    embeddings = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i:i + BATCH_SIZE]
        resp = client.embeddings.create(model=settings.embedding_model, input=batch)
        embeddings.extend(d.embedding for d in resp.data)
    return embeddings


def is_up_to_date(db, document: Document, content_sha256: str) -> bool:
    if document.content_sha256 != content_sha256:
        return False
    row = db.query(Chunk.embedding_model).filter(Chunk.document_id == document.id).first()
    return row is not None and row[0] == settings.embedding_model


def ingest_document(db, document, rel, title, content_sha256, chunks) -> int:
    if document is None:
        document = Document(path=rel, title=title, content_sha256=content_sha256)
        db.add(document)
        db.flush()  # assigns document.id before chunks reference it
    else:
        db.query(Chunk).filter(Chunk.document_id == document.id).delete()
        document.title = title
        document.content_sha256 = content_sha256
        document.ingested_at = datetime.now(timezone.utc)

    texts = [text for _, text in chunks]
    embeddings = embed_texts(texts) if texts else []
    for position, ((heading, text), embedding) in enumerate(zip(chunks, embeddings)):
        db.add(Chunk(
            document_id=document.id,
            position=position,
            heading=heading,
            text=text,
            char_count=len(text),
            embedding=embedding,
            embedding_model=settings.embedding_model,
        ))
    db.commit()
    return len(chunks)


def main():
    started = time.perf_counter()
    seen = changed = skipped = chunks_embedded = 0
    db = SessionLocal()
    try:
        for path in sorted(DOCS_DIR.rglob("*.md")):
            rel = path.relative_to(DOCS_DIR).as_posix()
            if rel in EXCLUDED_DOCS:
                continue
            seen += 1

            cleaned = clean(path.read_text(), path)
            content_sha256 = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
            document = db.query(Document).filter(Document.path == rel).first()

            if document is not None and is_up_to_date(db, document, content_sha256):
                skipped += 1
                continue

            changed += 1
            title = title_from_path(rel)
            chunks = chunk(cleaned, title)
            chunks_embedded += ingest_document(db, document, rel, title, content_sha256, chunks)
    finally:
        db.close()

    elapsed = time.perf_counter() - started
    print(f"documents seen: {seen}")
    print(f"documents changed: {changed}")
    print(f"documents skipped: {skipped}")
    print(f"chunks embedded: {chunks_embedded}")
    print(f"total time: {elapsed:.1f}s")


if __name__ == "__main__":
    main()