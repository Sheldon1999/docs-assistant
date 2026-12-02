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