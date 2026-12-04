## Off-topic threshold calibration (2026-12-02)

12 real questions (`eval/questions.json`) vs 12 off-topic questions
(`eval/offtopic.json`: 6 "clear" — no shared vocabulary — and 6 "close" —
real dev questions about Django/Flask/Express/Node, which share FastAPI's
vocabulary), top-1 similarity each, `embeddinggemma`.

| Score | Group | Question |
|---|---|---|
| 0.1649 | offtopic (clear) | who won the 2018 FIFA World Cup |
| 0.1882 | offtopic (clear) | what is the capital of Australia |
| 0.2081 | offtopic (clear) | what's the weather forecast for tomorrow |
| 0.2618 | offtopic (clear) | write a haiku about the ocean |
| 0.2842 | offtopic (clear) | how do I change a flat tire on my car |
| 0.4263 | offtopic (clear) | recommend a pasta recipe |
| 0.4277 | real | how do I push live text updates to the browser without the client needing
to poll |
| 0.4286 | offtopic (close) | what is a Flask blueprint |
| 0.5068 | offtopic (close) | how do I write a pytest fixture for a Django test |
| 0.5078 | offtopic (close) | how do I connect a Flask app to a Postgres database |
| 0.5120 | real | how do I run code after sending the response to the client |
| 0.5139 | real | how do I run setup code once when my app starts and cleanup when it stops
|
| 0.5287 | offtopic (close) | how do I add middleware in Express.js |
| 0.5393 | offtopic (close) | how do I deploy a Django app |
| 0.5537 | real | how do I control which fields get sent back to the client without
changing what my function returns |
| 0.5558 | real | how do I let a frontend running on a different domain call my API from
the browser |
| 0.5643 | real | how do I make a parameter optional |
| 0.5908 | real | how do I return a different HTTP status code depending on what happened
inside my function |
| 0.5941 | offtopic (close) | how do I set up JWT authentication in a Node.js API |
| 0.6230 | real | how do I share a dependency's result across other dependencies that need
it in the same request |
| 0.6325 | real | how do I keep my API working correctly when it's served behind a reverse
proxy under a path prefix |
| 0.6398 | real | how do I group several related cookies into one reusable model |
| 0.6399 | real | how do I swap in a fake version of a dependency only during my tests |
| 0.6663 | real | how do I group several related request headers into one reusable model |

**No clean overall gap.** The 6 "clear" off-topic questions separate cleanly
(max 0.4263, vs. min real 0.4277 — a 0.0014 gap). The 6 "close" ones don't:
Django/Flask/Express/Node questions score 0.43–0.59, fully inside the real
range (0.43–0.67), because they share FastAPI's general web-framework
vocabulary. A similarity threshold distinguishes "programming question" from
"not a programming question," not "FastAPI" from "a different framework."

**`SEARCH_THRESHOLD = 0.5942`** (just above the highest off-topic score,
0.5941 — the Node/JWT question). This guarantees zero off-topic questions
get a confident answer, at the cost of wrongly rejecting 7/12 (58%) of this
hand-picked *hard* question set:
- how do I push live text updates to the browser without the client needing to poll
- how do I run code after sending the response to the client
- how do I run setup code once when my app starts and cleanup when it stops
- how do I control which fields get sent back to the client without changing what my
function returns
- how do I let a frontend running on a different domain call my API from the browser
- how do I make a parameter optional
- how do I return a different HTTP status code depending on what happened inside my
function

**Accepted trade-off:** for Gig B, a wrong "I don't know" is cheaper than a
confidently-wrong answer sourced from the wrong framework's docs. 58% is a
worst-case number from a question set deliberately built to be hard
(Week 7's lesson); real traffic skewed toward easier/more specific questions
should reject far less. Not re-measured on easier questions — flagging
that gap rather than claiming a number I don't have.

## Two gates, measured end to end (review, 2026-12-02)

The threshold above was set as if similarity were the only guard. It isn't:
after retrieval, the model must set `answerable: false` when the passages
don't answer the question. A Django question retrieves FastAPI passages, and
the model notices. So the threshold only needs to drop *clearly* unrelated
questions (saving model calls); the model handles the close ones.

`python -m scripts.eval_ask` — all 24 questions through the real `POST /ask`:

| `SEARCH_THRESHOLD` | Real answered (citing expected page) | Off-topic answered | Model calls | Time |
|---|---|---|---|---|
| 0.5942 | 5/12 (5/12) | 0/12 | 5/24 | 78 s |
| **0.40** | **11/12 (11/12)** | **0/12** | 19/24 | 388 s |

At 0.40 the model declined all 7 close off-topic questions (Django, Flask,
Express, Node/JWT at 0.594, pasta at 0.426); a separate run of the 6
framework questions also gave 6/6 declined. The one real question not
answered ("run code after sending the response") was declined by the model
because retrieval never returned `tutorial/background-tasks.md` (the Week 8
miss) — the right outcome for that retrieval.

**Chosen: `SEARCH_THRESHOLD=0.40`** — below every real question (min 0.428),
above the clearly unrelated ones (max 0.284 except pasta 0.426, which the
model declines). Model decisions vary between runs; 2 runs is evidence, not
proof — Week 12 should repeat this with more questions.

## Retrieval modes: vector vs keyword vs hybrid vs rerank (Week 11, 2026-12-04)

`python -m scripts.eval_search`: 12 meaning questions (Week 8) and 6 bare
identifiers, top 5, each question allowing any of its listed pages.

| Mode | meaning hit@1 / hit@5 | exact hit@1 / hit@5 | ms/query |
|---|---|---|---|
| **vector** | **9/12 / 11/12** | **6/6 / 6/6** | 34 |
| keyword | 0/12 / 0/12 | 5/6 / 5/6 | 40 |
| hybrid (RRF, k=60, top 20 each) | 8/12 / 11/12 | 6/6 / 6/6 | 37 |
| hybrid_rerank (MiniLM-L6 on fused top 20) | 9/12 / 11/12 | 6/6 / 6/6 | 205 |

**The keyword side was nearly switched off in this table.**
`websearch_to_tsquery` ANDs every word: the CORS question becomes
`'let' & 'frontend' & 'run' & 'differ' & 'domain' & 'call' & 'api' &
'browser'`, which 0 chunks contain. 11 of 12 meaning questions got 0
keyword rows, so "hybrid" was vector re-scored. Re-run with the keyword side
OR-ing the words (throwaway patch, not committed):

| Keyword query | keyword meaning hit@5 | hybrid meaning hit@1 / hit@5 | hybrid_rerank meaning hit@1 / hit@5 |
|---|---|---|---|
| AND (committed) | 0/12 | 8/12 / 11/12 | 9/12 / 11/12 |
| OR | 8/12 | 7/12 / 11/12 | 7/12 / 11/12 |

A keyword side that finds pages makes the fused top result *worse*. Exact
questions stayed 6/6 at hit@5 in every hybrid variant.

**`HTTP_418_IM_A_TEAPOT` keyword miss:** the page writes
`status.HTTP_418_IM_A_TEAPOT`, and Postgres's parser reads `status.HTTP` as
a *hostname* token (`status.http`), so the query `'http' <-> '418' <-> …`
never matches. Indexing `replace(text, '.', ' ')` fixes it (keyword exact
6/6) but changes nothing in hybrid, so the column is unchanged.

**Harder identifiers** (10 more, rank of the first page containing the term):
hybrid moves `ORJSONResponse` 3 → 1 and `openapi_url` 2 → 1; all 10 are in the
top 5 in every mode. `/ask` gives the model all 5 passages, so a better rank
inside the top 5 doesn't change the answer.

**Chosen: `RETRIEVAL_MODE=vector`.** Same hit@5 everywhere, best or tied
hit@1, fastest. The reranker adds ~170 ms per search and PyTorch to the
process (peak RSS 510 MB with it loaded; reranker-only share not measured)
for no measured gain on this corpus.

### End to end with `vector` (`scripts/eval_ask.py`, now 18 real + 12 off-topic)

| Run | meaning answered (expected page) | exact answered | Off-topic answered | Model calls | Time |
|---|---|---|---|---|---|
| 1 | — | — | 0/12 | 25/30 | 338 s |
| 2 | 11/12 (11/12) | 6/6 (6/6) | 0/12 | 25/30 | 203 s |

Run 1 answered 16/18 overall (per-question lines not kept); run 2 answered
17/18. Meaning questions match Week 10 (11/12); the miss is still
"run code after sending the response" (`tutorial/background-tasks.md` not
retrieved in any mode).

### Break it (hybrid_rerank, so both sides and the reranker run)

| Input | Result |
|---|---|
| `the a of` | 0 keyword rows, vector top similarity 0.275 → `found: false` without a model call |
| `!!! ??? ;;` | 0 keyword rows, no error; `/ask` → 200 `found: false` |
| `OAuth2PasswordReqestForm` (typo) | keyword 0 rows; vector still ranks `tutorial/security/simple-oauth2.md` first (0.598) |
| `' OR 1=1 --` | plain text: 0 keyword rows, no SQL error; `/ask` → 200 `found: false` |
| `what's new? (fastapi) -django "quoted` | no error (`websearch_to_tsquery` never raises) |
| `"   "` | `/ask` → 422 |
| 25 searches in one process | reranker loaded once (`cache_info`: 1 miss, 24 hits); peak RSS flat at 510 MB; 450-540 ms per search at first, ~270 ms once warm |