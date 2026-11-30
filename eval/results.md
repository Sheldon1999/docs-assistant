# Retrieval eval results

12 hand-written questions (`eval/questions.json`), each with one expected
page. hit@1 = expected page ranked first; hit@5 = anywhere in the top 5.
Corpus: FastAPI docs at the pinned commit in `scripts/fetch_corpus.sh`,
146 documents. Ollama on Apple M4.

## Embedding model choice (2026-12-01)

| Model | Pipeline | Chunks | hit@1 | hit@5 |
|---|---|---|---|---|
| `embeddinggemma` | v1 (titles from file path) | 1,357 | 8/12 | 11/12 |
| `nomic-embed-text` (no prefixes) | v1 | 1,357 | 6/12 | 10/12 |
| `embeddinggemma` | v2 (titles from H1, all includes resolved) | 1,367 | 9/12 | 11/12 |

Chosen: `embeddinggemma`. With 12 questions, a one-question difference is
within noise; the gemma-vs-nomic gap held on both metrics.

Full ingestion: ~57 s for ~1,360 chunks (batches of 32). Re-run with no
changes: 0 chunks embedded, 0.2 s.

## Misses (embeddinggemma, v1)

| Question | Expected | Ranked first |
|---|---|---|
| run code after sending the response | `tutorial/background-tasks.md` | `deployment/manually.md` (not in top 5) |
| share a dependency's result across dependencies | `tutorial/dependencies/sub-dependencies.md` | `advanced/advanced-dependencies.md` |
| return a different status code depending on what happened | `advanced/response-change-status-code.md` | `tutorial/response-status-code.md` |
| push live updates without polling | `tutorial/server-sent-events.md` | `advanced/websockets.md` |

Two of these are arguably defensible answers (a second page also covers
the topic): single-answer labels undercount. Week 12 evals should allow
several acceptable pages per question.

## Similarity scale (embeddinggemma, top-1 score)

| Query | Top score |
|---|---|
| relevant ("how do I make a parameter optional") | 0.56 |
| empty string (now rejected) | 0.38 |
| `🔥🔥🔥` | 0.30 |
| off-topic ("what is the capital of France") | 0.22 |

Input for Week 9's "nothing relevant found" threshold — to be calibrated on
more queries, not set from these four.
