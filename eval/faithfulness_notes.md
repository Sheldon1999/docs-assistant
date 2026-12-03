# Faithfulness check (manual, 2026-12-02)

Judged by hand: does the *cited passage* actually contain the *specific
claim* the answer makes — not just the right topic (Week 8 already measured
topic-level retrieval). "Supported" requires the fact to be in the text
verbatim or as a direct paraphrase; "not supported" if the answer asserts
something the cited text doesn't say, even if it's true in general.

## 1. How do I make a query parameter optional?
**Checkable fact:** default value `None`.

**Model's answer:**
> Set a default value for the query parameter, typically `None`, or provide
> any other default. For example: `async def read_item(item_id: str, q: str
> | None = None): …`. This makes the parameter optional; if omitted it will
> be `None` (or the provided default).

**Cited chunks:**
- `[5194]` `tutorial/query-params.md` | Query Parameters > Optional parameters:
  > The same way, you can declare optional query parameters, by setting
  > their default to `None`: ... In this case, the function parameter `q`
  > will be optional, and will be `None` by default.
- `[5193]` `tutorial/query-params.md` | Query Parameters > Defaults:
  > As query parameters are not a fixed part of a path, they can be
  > optional and can have default values. ... default values of `skip=0`
  > and `limit=10`.
- `[5197]` `tutorial/query-params.md` | Query Parameters > Required query parameters:
  > If you don't want to add a specific value but just make it optional,
  > set the default as `None`. ... Here the query parameter `needy` is a
  > required query parameter of type `str`.

**Verdict:** <your call>
**Why:** <does the pasted text actually say "default to None"? does citing
chunk 5197 (about *required* params) alongside it make sense, or is it
padding?>

## 2. What decorator declares a POST route?
**Checkable fact:** `@app.post()`.

**Result:** `found: false`, top_score 0.5043 (below `SEARCH_THRESHOLD`
0.5942). No answer, no citations — declined rather than guessed.

**Verdict:** N/A — nothing was asserted, so there's no claim to check for
support. Separate question worth your own note: is declining on *this*
question the right call, given `@app.post()` is a one-line, unambiguous
fact that's definitely in the corpus (confirmed: `tutorial/first-steps.md`
line 339)? That's a retrieval-confidence gap, not a faithfulness failure.

## 3. What header carries a bearer token?
**Checkable fact:** `Authorization` header, value `Bearer ` + token.

**Result:** `found: false`, top_score 0.5532 (below threshold). Same
situation as #2 — declined, no claim made.

**Verdict:** N/A, same note as #2 — confirmed present in
`tutorial/security/first-steps.md` ("it sends a header `Authorization`
with a value of `Bearer ` plus the token"), but retrieval/threshold didn't
surface it confidently for this phrasing.

## 4. What's the default success status code?
**Checkable fact:** `200`.

**Model's answer:**
> 200

**Cited chunk:**
- `[5253]` `tutorial/response-status-code.md` | Response Status Code > About HTTP status
codes:
  > `200 - 299` are for "Successful" responses... `200` is the default
  > status code, which means everything was "OK".

**Verdict:** <your call>
**Why:** <this one's about as directly checkable as it gets — one word,
quoted almost verbatim from the chunk>

## 5. What goes in pyproject.toml for the CLI entrypoint?
**Checkable fact:** `[tool.fastapi]` / `entrypoint = "main:app"`.

**Model's answer:**
> Add an `[tool.fastapi]` section with an `entrypoint` key pointing to the
> module and variable that contains your FastAPI app, e.g.
> ```toml
> [tool.fastapi]
> entrypoint = "main:app"
> ```
> Replace `main:app` with the appropriate module and app name if your
> project layout differs (e.g. `backend.main:app` or `app.main:app`).

**Cited chunks:** 4 citations — `fastapi-cli.md`, `ai-development.md`,
`tutorial/bigger-applications.md`, `tutorial/first-steps.md`, all four
containing the identical `[tool.fastapi]` / `entrypoint = "..."` block (the
source docs reuse this exact snippet across pages — not a retrieval bug,
the real doc duplicates it).

**Verdict:** <your call>
**Why:** <note: the answer's "backend.main:app" example wasn't in the
*first* cited chunk alone — check whether it's actually present in one of
the other 3, or whether the model combined examples across citations in a
way that's still faithful to *some* cited chunk, vs. inventing a
combination>

## Summary
| # | Question | Verdict |
|---|---|---|
| 1 | query param optional | |
| 2 | POST decorator | declined (N/A) |
| 3 | bearer token header | declined (N/A) |
| 4 | default status code | |
| 5 | pyproject entrypoint | |

<N>/3 answered claims supported; 2/5 declined rather than guessed.