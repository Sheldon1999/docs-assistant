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

## Answer quality with Ragas (Week 12, 2026-12-07)

Ragas 0.4.4, judge `gpt-oss:20b` on Ollama (`reasoning_effort=low`,
`max_tokens=4000`), embeddings `embeddinggemma`. Answers collected once with
`scripts/collect_answers.py` (vector mode, 18 questions → 16 answered), then
scored twice with `scripts/score_ragas.py` and compared with
`scripts/compare_ragas.py run1 run2`. Each passage is labelled
`From the FastAPI documentation page "<title>" > <heading>`; without the
label the judge rejected correct answers (claims say "in FastAPI", chunks
don't).

**Sanity pair first** (`scripts/sanity_check_ragas.py`, real chunk): correct
answer 1.0, wrong answer 0.0.

### Noise floor: the same 16 answers scored twice

| Metric | run1 mean | run2 mean | difference | largest per-question difference |
|---|---|---|---|---|
| faithfulness | 0.869 | 0.872 | +0.003 | 0.29 (cookies model: 1.00 → 0.71) |
| answer_relevancy | 0.725 | 0.724 | -0.000 | 0.01 |
| context_precision | 0.882 | 0.881 | -0.001 | 0.02 |

n = 14 scored; 2 declined (skipped, not 0); 2 errors in both runs
(`IncompleteOutputException`: the judge's output hit `max_tokens`), on the
two longest answers (1,049 and 1,319 chars; median 613). `max_tokens=12000`
recovered one of them, so the limit stays at 4000 to keep these runs
comparable. **Means move by ≤ 0.003; a single question's faithfulness can
move by 0.29**, so compare means, and treat one question's change below ~0.3
as noise.

### The lowest faithfulness scores (judge checked by hand)

| Score | Question | Unsupported claim | In the 5 passages? |
|---|---|---|---|
| 0.00 | `HTTP_418_IM_A_TEAPOT` | "refuses to brew coffee because it is, literally, a teapot" | No: the passage only shows the constant in code ("coffee" appears nowhere) |
| 0.50 | CORS from another domain | "configure `CORSMiddleware`" | No: the passage showing `CORSMiddleware` wasn't retrieved |
| 0.83 | live updates without polling | "returns a `StreamingResponse`" | No: `text/event-stream` is in passage 2, `StreamingResponse` isn't |

The judge was right all three times. The answer model fills gaps with true
general knowledge; on a client's private documents the same habit would
produce confident inventions. The answer prompt has to forbid it, and this
eval is the regression check for that change.

### Break it (`scripts/build_breakit_answers.py`)

The same correct answers, scored against another question's passages:

| Metric | correct passages (run1) | swapped passages | difference |
|---|---|---|---|
| faithfulness | 0.833 | 0.000 | -0.833 |
| context_precision | 0.956 | 0.000 | -0.956 |
| answer_relevancy | 0.770 | 0.770 | 0.000 (doesn't read passages, as expected) |

A declined question in the same file was skipped, not scored 0.

**Judge stopped mid-run** (`brew services stop ollama` after the first
scored question): `ERROR: judge unreachable at http://localhost:11434/v1
(InstructorRetryException)`, and the 2 results so far saved. The
original script had no error handling: the `max_tokens` error above is why
the first run 1 stopped silently after 8 of 18 questions.

## Anti-hallucination prompt fix (2026-12-07)

The three invented details above (teapot coffee joke, `CORSMiddleware`,
`StreamingResponse`) were specific instances of one habit: the model filling
retrieval gaps with true general knowledge instead of saying less. Added one
line to `SYSTEM_PROMPT`: "Use only facts stated in the passages: leave out
any class name, import, or behavior the passages don't show, even if you
know it from elsewhere." Re-scored with `scripts/check_ragas.py` gating the
decision (fail if any metric drops > 0.02; measured noise floor is 0.003).

| Metric | Before → after (13 questions scored in both runs) | Regressed? |
|---|---|---|
| Faithfulness | 0.936 → 0.987 (+0.051) | No — improved |
| Answer relevancy | 0.725 → 0.721 (-0.004) | No — within noise |
| Context precision | 0.873 → 0.857 (-0.016) | No — within noise |

New run's own full sample: faithfulness mean 0.99, answer_relevancy 0.73,
context_precision 0.88 (n=16 scored, 2 declined). 15/16 fully supported; the
16th (`jsonable_encoder`, 0.83) is a different, minor case, not one of the
three original invented-detail failures.

**Manually re-read the three flagged answers** — the point of the prompt
change, not just the score:

| Question | Before | After |
|---|---|---|
| `HTTP_418_IM_A_TEAPOT` | invented a coffee joke | **declined** in `answers_v2.json` (no answer saved). *Review correction: an earlier version of this row described an answer the saved run doesn't contain.* |
| CORS from another domain | named `CORSMiddleware` (not retrieved) | describes the `Access-Control-Allow-Origin` mechanism generically, doesn't name a class it didn't retrieve |
| Live updates without polling | claimed `StreamingResponse` | names WebSocket/SSE, the two things the retrieved passages actually show |

`eval_ask.py` (end to end, real retrieval + real answer model): 17/18 real
answered (stable across 2 runs — the one miss is the pre-existing
`background-tasks` retrieval gap, unrelated). Off-topic leaks: 1/12 on the
first run, 0/12 on an immediate re-run — one borderline "close" off-topic
question (Express.js middleware, top-score 0.529, above
`SEARCH_THRESHOLD=0.40`) that the model gate let through once. Across the 4
full runs since Week 11: **1 leak in 48 off-topic attempts**. The model gate
is probabilistic; that is the honest number, not 0.

**Kept.** Faithfulness rose well past the regression threshold, the other
two metrics stayed within noise, and the specific invented details are
confirmed gone by hand, not just by score.

### Review: the same judge for both runs (2026-12-08)

The table above compares run 1 (judged with Ollama's default **4,096-token**
context) with v2 (meant to be judged at 16k via a one-off `num_ctx` warmup).
The warmup doesn't stick: the next OpenAI-style request — what Ragas sends —
reloads the model at 4,096 (`ollama ps` before/after). The judge is now
`gpt-oss-20b-judge`, created from `eval/judge.Modelfile` with
`PARAMETER num_ctx 16384` (holds 16,384 across calls, verified). Both answer
sets re-scored with it:

| | v1 answers (old prompt) | v2 answers (new prompt) |
|---|---|---|
| answered / judged | 16 / 16 (0 errors) | 16 / 16 (0 errors) |
| faithfulness, all answered | 0.920 | 0.953 |
| faithfulness, the 15 answered in both | 0.948 | **1.000** |
| answer relevancy (15 in both) | 0.738 | 0.724 |
| context precision (15 in both) | 0.861 | 0.853 |

(`check_ragas v1_judge16k v2_judge16k` → pass: answered 16 → 16; newly
declined `HTTP_418_IM_A_TEAPOT`, newly answered `OAuth2PasswordRequestForm`.)

- **The prompt fix is real:** every question answered in both runs now
  scores 1.00 (CORS 0.50 → 1.00, reverse proxy 0.82 → 1.00, response model
  0.90 → 1.00).
- **0.87 → 0.99 overstated it** by mixing three changes: the judge's context
  (the same v1 answers score 0.869 at 4k, 0.920 at 16k — the 2 longest
  answers only fit at 16k), the prompt, and the question set (418 at 0.00
  left, OAuth2 joined).
- **The new OAuth2 answer scores 0.25 because of a judge error.** The judge
  split it into claims like "the required fields include an optional
  `grant_type`" and called `username`/`password` optional; the passage lists
  "`username`", "`password`", "an optional `grant_type`", "an optional
  `client_id`" — the answer is supported. Hand checks catch the judge's
  mistakes as well as the model's.
- **The judge's context changes per-question scores:** v1's SSE answer
  scored 0.83 at 4k and 1.00 at 16k, although `StreamingResponse` is not in
  its passages (checked by text search in Week 12). One question's score is
  evidence to read, not a verdict.

## GitHub Actions CI, first run (2026-12-07)

`.github/workflows/ci.yml`, `retrieval` job (`workflow_dispatch`, `ubuntu-latest`,
`pgvector/pgvector:pg16` service, Ollama installed fresh via `install.sh`,
no GPU).

### Ingestion time: CI (CPU) vs Mac (GPU)

| Run | documents | chunks embedded | wall time |
|---|---|---|---|
| Mac (GPU, Ollama) | 146 | 1,367 | 57 s |
| GitHub Actions (CPU, Ollama) | 146 | 1,367 | 806.8 s (13m 28s) |

~14x slower on the runner. `time` on the CI process itself shows `user
0m2.980s` / `sys 0m0.199s` against `real 13m28.023s` — the Python process
was barely doing any work; it was blocked waiting on Ollama's own embedding
computation, which has no GPU to use on a standard GitHub-hosted runner.
Not a bug, just the real cost of this job; it only runs on
`pull_request`/`workflow_dispatch`, not every push.

### Retrieval gate: CI embeddings vs Mac embeddings

`python -m scripts.eval_search --mode vector --min-hit5-meaning 11 --min-hit5-exact 6`:

| | meaning hit@1 / hit@5 | exact hit@1 / hit@5 | ms/query |
|---|---|---|---|
| Mac (GPU) | 9/12 / 11/12 | 6/6 / 6/6 | 34-57 |
| CI (CPU) | 9/12 / 11/12 | 6/6 / 6/6 | 57 |

**Identical hit@1/hit@5 on both.** CPU vs GPU floating-point differences in
`embeddinggemma`'s output don't move this corpus's ranking at all — gate
passed with zero slack (`--min-hit5-meaning 11 --min-hit5-exact 6` matches
the measured numbers exactly, no margin added, none needed yet). If a future
corpus change ever makes CI and Mac disagree, that's the first place to
look, and the thresholds should move only with a recorded reason, not by
default.

## LangChain vs native /ask (2026-12-10)

Same retrieve(), same SYSTEM_PROMPT/schema (app/answer.py, reused not duplicated),
only the LLM-invocation path differs: app/ask_service.py (native, instructor) vs
app/ask_langchain.py (BaseRetriever + ChatPromptTemplate + with_structured_output).

| Metric | Native | LangChain |
|---|---|---|
| Real answered / citing expected page | 17/18 / 17/18 | 17/18 / 17/18 |
| Off-topic leaks | 0/12 | 0/12 |
| Faithfulness (vs v2_judge16k, 15 shared) | 0.950 | 0.965 (+0.015) |
| Answer relevancy | 0.725 | 0.759 (+0.033) |
| Context precision | 0.853 | 0.848 (-0.006) |
| Latency, user's run | 10.5 s/answer | 12.7 s/answer |
| Latency, review re-run (3 questions interleaved after a warm-up) | median 9.9 s (4.6-12.5) | median 13.2 s (10.7-17.3) |
| Code lines (no blanks/comments), whole path | 54 (`ask_service` 30 + `answer_question` 19 + client 5) | 79 as written (84 incl. 5 stray imports); 101 after adding the retry + 502 Instructor gives native for free |

*Review corrections (2026-12-10):* the first table said "39 vs 149" lines —
149 counted 50 trailing blank lines and stray imports, 39 left out native's
`answer_question`. It also said the metric differences were "within the
noise floor": the measured floor is 0.003 (4k judge; not re-measured for the
16k judge), so LangChain's +0.015 faithfulness and +0.033 relevancy are
**above** it — LangChain scored slightly higher. Latency ranges overlap with
3 samples each; the direction (LangChain slower) held, the size didn't.

**The likely cause of both differences isn't LangChain:** native asks for
structured output with Instructor's JSON mode; `with_structured_output`
defaults to `method="json_schema"` (constrained decoding) — checked. A fair
next test: Instructor `Mode.JSON_SCHEMA` on the native side.

**Break it (review, stand-in model that cites passage 9 of 5):**

| | Model calls | Result |
|---|---|---|
| native (Instructor) | 3 — retries, sending the validation error back | 502 "The model could not produce a valid result" |
| LangChain as written | 1 — no retry | **500**: a raw `pydantic.ValidationError` nobody mapped |
| LangChain fixed (`.with_retry` on `ValidationError`/`OutputParserException` + 502) | 3 — retries the same prompt, no error feedback | 502 |

Passages containing `{question}` / `{{ request.url }}`: safe as a template
*value* (stay literal); concatenated into the template string they fail with
`KeyError: missing variables`, and a passage's `{question}` would be filled
with the user's question.

**Ship native.** Answer quality slightly *below* LangChain on this run
(likely the output method, which native can adopt), slower LangChain on 3
samples, ~1.5-1.9× more code for LangChain, and Instructor's retry-with-
feedback is free where LangChain needed it added. LangChain earns its cost
when swapping providers or chaining many steps; this is one retrieval and one
structured-output call.