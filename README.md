# Docs Assistant

[![ci](https://github.com/Sheldon1999/docs-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/Sheldon1999/docs-assistant/actions/workflows/ci.yml)

Ask questions about a set of documents and get answers written from those
documents, with links to the exact page and section each answer came from.
When the documents don't contain the answer, it says so instead of guessing.
How closely answers stick to the retrieved text is measured, not assumed
(see *Answer quality* below).

The demo corpus is the official [FastAPI documentation](https://fastapi.tiangolo.com/)
(146 pages). Everything runs locally with open-weight models via
[Ollama](https://ollama.com): **your documents never leave your server.**
Tested on every push against real Postgres + embeddings, no mocks (`.github/workflows/ci.yml`).

## Results

Measured on 12 hand-written questions about the docs and 12 off-topic
questions, 6 of them deliberately close (Django, Flask, Express, Node.js),
through the real `POST /ask` endpoint (`scripts/eval_ask.py`). Apple M4,
`embeddinggemma` + `gpt-oss:20b`.

| Check | Result |
|---|---|
| Real questions answered | 11/12 |
| Answers citing the expected page | 11/12 |
| Off-topic questions answered (should be 0) | **1 in 48** (4 runs; one Express.js question, once) |
| Correct page in the top 5 search results | 11/12 |
| Time per answer | ~16 s |
| Full indexing (~1,370 chunks) / re-index with no changes | ~57 s / 0.2 s |

The one real question not answered was declined because search didn't
return the page that answers it — declining was the correct outcome for that
search. Details, including every miss: [`eval/results.md`](eval/results.md).

**Answer quality** ([Ragas](https://docs.ragas.io), local `gpt-oss:20b` with a
16k context as the judge, 16 answered questions). One system-prompt rule
forbids filling retrieval gaps with outside knowledge; judged by the same
judge, before and after:

| Metric | Before | After |
|---|---|---|
| Faithfulness (claims supported by the retrieved passages), all answered | 0.92 | 0.95 |
| Faithfulness, the 15 questions answered both times | 0.95 | **1.00** |
| Answer relevancy (the same 15) | 0.74 | 0.72 |
| Context precision, useful passages ranked first (the same 15) | 0.86 | 0.85 |

The one answer below 1.00 after the change was checked by hand: the judge
misread its passage; the answer is supported. Scoring the same answers twice
moved the means by ≤ 0.003 (measured with the earlier 4k-context judge).
Details: [`eval/results.md`](eval/results.md).

**Search mode.** Hybrid search (Postgres full-text + vector, merged with
reciprocal rank fusion) and a cross-encoder reranker are built in
(`RETRIEVAL_MODE`) and were measured against plain vector search on 18
questions, 6 of them bare identifiers like `GZipMiddleware`. Neither found
more correct pages in the top 5, and reranking made each search 6× slower
(~205 ms vs ~34 ms), so vector search is the default. Re-run
`scripts/eval_search.py` on a new corpus: the result depends on the documents.

## How it stays honest

```
question → search (top 5) → [score too low?] → "not found", no model call
                          → model answers from the 5 numbered passages only
                          → [passages don't answer it?] → "not found"
                          → answer + citations (page, section, link)
```

- **Two checks, two jobs.** A similarity threshold cheaply drops clearly
  unrelated questions. Similarity can't tell a FastAPI question from a Django
  one, so the model must also state whether the passages actually answer
  the question — the off-topic results above depend on this second check.
- **Validated citations.** The model returns the passage numbers it used;
  invalid numbers are rejected and retried, so every citation points to a
  passage that was really retrieved.
- **Retrieved text is data, not instructions**, and is never run through a
  template engine.

## Keeping the knowledge base in sync

- Indexing re-embeds only documents whose content (or the processing
  pipeline) changed, and removes documents that left the corpus.
- It refuses to delete more than 20% of the index in one run (a wrong path
  or failed download would otherwise empty it), unless told to.
- One run at a time across every entry point (API, CLI, n8n), enforced with a
  Postgres advisory lock.

## n8n workflows (`n8n/`)

| Workflow | What it does |
|---|---|
| `docs-chat` | Chat window: question → `/ask` → answer with source links |
| `reindex-on-change` | A document file changes → `POST /admin/reindex` (a run already in progress → skipped) |
| `webhook-ask` | `POST /webhook/ask {"question": ...}` for other systems; `400` for a missing/blank question, `422` for one over 500 characters |

The API does the AI; n8n does the wiring, so a non-developer can change
triggers and destinations without touching code.

## Quick start

Requirements: Docker, Python 3.11+, [Ollama](https://ollama.com).

```bash
ollama pull embeddinggemma && ollama pull gpt-oss:20b

python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # then set API_KEY (see the comment in the file)

docker compose up -d     # Postgres + pgvector, n8n
bash scripts/fetch_corpus.sh
alembic upgrade head
python -m scripts.ingest
uvicorn app.main:app
```

```bash
curl -s localhost:8000/ask -H "X-API-Key: $API_KEY" -H 'Content-Type: application/json' \
  -d '{"question": "how do I make a query parameter optional"}'
```

**n8n:** open http://localhost:5678, create a *Header Auth* credential
(name `X-API-Key`, value: your `API_KEY`), import the files in `n8n/`, select
that credential in each HTTP Request node, and activate `webhook-ask` and
`reindex-on-change`. From inside the n8n container the API is
`http://host.docker.internal:8000`.

## API

All endpoints except `/health` require the `X-API-Key` header.

| Endpoint | |
|---|---|
| `POST /ask` | `{"question": "..."}` (1-500 chars) → `{found, answer, citations[{chunk_id, path, title, heading, url}], top_score}` |
| `POST /admin/reindex` | Starts a sync in the background → `202`; one already running → `409` |
| `GET /admin/reindex` | Last run: `status` (`running` / `ok` / `failed`), timestamps, counts or error |
| `GET /health` | Liveness |

## Using your own documents

1. Point `app/config.py` at your markdown folder; list pages to skip in
   `EXCLUDED_DOCS`; change `doc_url()` in `app/answer.py` to build links to
   your site.
2. Re-index, then **re-measure the threshold** with your own real and
   off-topic questions (`scripts/calibrate_threshold.py`,
   `scripts/eval_ask.py`). It depends on the corpus and the embedding model;
   the value here is not portable.

## Limits

- Markdown sources only.
- ~16 s per answer on a laptop with a local 20B model; a hosted model is
  faster but sends passages to that provider.
- The re-index status is kept in memory by the API process.
- Evaluated on 24 questions: enough to catch the failures documented in
  `eval/results.md`, not a statistical guarantee.

## Stack

FastAPI · Pydantic · Instructor · SQLAlchemy 2 · Alembic · PostgreSQL +
pgvector (HNSW) · Ollama (`embeddinggemma`, `gpt-oss:20b`) via the OpenAI SDK
· n8n

## Credits

Demo corpus: [FastAPI documentation](https://github.com/fastapi/fastapi)
(MIT), fetched at the commit pinned in `scripts/fetch_corpus.sh`.
