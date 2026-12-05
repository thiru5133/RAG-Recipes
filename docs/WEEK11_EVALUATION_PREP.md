# Week 11 — Evaluation Prep (Track B: Recipes & Food)

A study guide for the Friday mentor review. For every topic in the brief it gives:
**the idea**, **what this repo does**, **where to show it**, **likely questions with answers**, and **honest limits**.

Branch: `week11-observability-cost-failure-loop`

---

## 0. How to run the review

```bash
python scripts/week11_demo.py --pause     # step through all four parts, press Enter between steps
python scripts/week11_demo.py --offline   # no API calls (use if Groq's daily token cap is exhausted)
python scripts/week11_demo.py --part 2    # just one part
python -m unittest discover -s eval/week11 -t . -v   # all 11 tests
```

On Windows use the project venv and `set PYTHONIOENCODING=utf-8`.

**The mentor checks four things. Map them to the demo:**

| Mentor question | Demo part | Evidence file |
|---|---|---|
| Can you find a specific past answer quickly? | Part 2 | `eval/week11/support_drill.md` |
| Do logs show time and cost per step, not one total? | Part 1 | `src/spans.py`, span table from `find_trace.py --id` |
| Did you measure cost per request and improve it? | Part 3 | `eval/week11/cost/cost_report.md` |
| Did you turn a real failure into a guarding test? | Part 4 | `eval/week11/test_dairy_swap_regression.py`, `red_run.txt` |

**Request flow (memorise this — everything hangs off it):**

```
answer_and_trace()                         src/tracing.py:120
 ├─ route_model()                          src/router.py          pick strong / cheap model
 ├─ search()  → span retrieve, rerank      src/retrieve.py
 ├─ answer_question()                      src/guardrails.py
 │    ├─ span threshold_gate               refuse if retrieval score too low
 │    ├─ span generate                     model call, tokens, cost
 │    ├─ span generate_fallback            only on provider error
 │    ├─ span citation_check               cited ids exist?
 │    └─ span dietary_guard                dairy recommended to a dairy-free request?
 ├─ build_trace()                          src/tracing.py:48     one JSON object per request
 └─ append_trace()                         traces/traces.jsonl
```

---

## 1. What to log per request

**Idea.** "If it isn't logged, it didn't happen." Log enough to *find* a request (time, question, model) and to *replay* it (prompt version, hashes, retrieved chunks, params).

**In this repo.** `build_trace` ([src/tracing.py:48](../src/tracing.py#L48)) writes schema v3:

| Group | Fields |
|---|---|
| Identity | `trace_id`, `timestamp`, `trace_schema_version` |
| Input | `question`, `question_meta`, `where` (dietary filter) |
| Reproducibility | `prompt_version`, `system_prompt_sha256`, `user_prompt_sha256`, `model`, `model_params`, `strategy`, `mode`, `k`, `rerank`, `threshold` |
| Retrieval | `retrieved_chunks` (id, recipe, section, score, text), `top_score` |
| Output | `raw_output`, `finish_reason`, `refused`, `refused_by`, `citations`, `citation_check`, `error` |
| Decisions | `route` (which model and why), `fallback`, `dietary_guard`, `withheld_answer` |
| Cost/time | `usage`, `latency_ms`, `spans`, `total_ms`, `total_cost_usd` |

**Show.** `python scripts/find_trace.py --id <first 8 chars>` prints one full trace.

**Likely questions**
- *Why store the retrieved chunk text, not just ids?* So you can tell a retrieval failure from a generation failure without re-running anything. The trace is the evidence.
- *Why hash the prompts?* To prove which exact prompt produced an answer, even after the prompt file changes.
- *Is there a downside?* Traces are several KB each because of chunk text. The 10× plan says to sample chunk text for normal requests but always keep it for refusals, guard hits and errors.

---

## 2. Traces & spans

**Idea.** A **trace** is one whole request. A **span** is one timed step inside it. Without spans you only see one lump ("it took 1.4 s") and cannot tell where time or money went.

**In this repo.** [src/spans.py](../src/spans.py):
- `SpanRecorder.span(name, **attrs)` is a context manager that records `start_ms` (offset from request start), `duration_ms`, `status`, and any attrs you set inside the block.
- `_finish_cost` turns `input_tokens` / `output_tokens` into `cost_usd` using `GROQ_PRICES` ([src/config.py:47](../src/config.py#L47)).
- `total_ms()` and `total_cost_usd()` sum them for the trace.
- The `span(recorder, ...)` helper is a no-op when no recorder is passed, so tests and the Streamlit page are unaffected.

Spans recorded: `retrieve`, `rerank`, `threshold_gate`, `generate`, `generate_fallback`, `citation_check`, `dietary_guard`.

**Show.** The span table from `find_trace.py --id`. Example from the drill:
`retrieve 47 ms · rerank 7 ms · gate 0.2 ms · generate 823 ms (94%, $0.000334) · citation_check 0.2 ms`.
Point out that `generate` is ~94% of time and ~100% of cost.

**Likely questions**
- *Trace vs span?* See idea above.
- *Why does retrieval cost $0?* It uses local embeddings and a local Chroma index. Only the LLM call is billed.
- *What does a `status: error` span tell you?* The step raised or the provider failed, and the request still has a trace.

---

## 3. LangSmith / Phoenix / OpenTelemetry

**Idea.** Hosted or standard tooling that stores traces and spans, with UI, search and dashboards. OpenTelemetry is the vendor-neutral format; LangSmith and Phoenix are viewers/back-ends.

**In this repo.** Week 11 traces are **hand-built JSONL**, using the same trace/span model those tools use. Langfuse appears only for the earlier judge exports ([src/langfuse_judge.py](../src/langfuse_judge.py), `langfuse_week7.py`, `langfuse_week8.py`), not for week 11 traces. The 10× plan says to ship spans to Langfuse or OpenTelemetry.

**Say plainly:** *"I built the span model myself so I understand it; at scale I would export the same spans to OpenTelemetry/Langfuse instead of a JSONL file."*

**Likely questions**
- *Why not use a hosted tool now?* Six recipes and one process do not need it, and building it by hand showed what a trace must contain. Migration is mechanical because the span fields already map one-to-one.
- *What do you lose without it?* A UI, dashboards, alerting, and indexed search. `find_trace.py` and `GET /traces` are the stand-ins.

---

## 4. The support drill

**Idea.** A customer gives a vague complaint with no trace id. You must find the one bad answer among thousands, quickly, using only the logs.

**In this repo.** `python scripts/week11_plant_drill.py` builds 1,506 synthetic traces (labelled `source: drill-synthetic`) with one planted bad answer.

**Complaint:** "Yesterday afternoon I asked for a dairy-free swap for the creamy curry, and it told me to use something with dairy."

| Step | Command | Result |
|---|---|---|
| 1 | `find_trace.py --q dairy-free --since 2026-10-11 --until 2026-10-12` | 4 hits, none bad. The customer wrote "avoiding dairy", not "dairy-free". |
| 2 | `--q dairy --since 2026-10-11T12:00` | 5 hits, a 5th about "cream in the paneer curry" at 15:42. |
| 3 | `--audit-dairy` | Audits all 1,506 answers, finds exactly one: `a96b4eb8` (yoghurt, ghee). |
| 4 | `--id a96b4eb8` | Question, 5 chunks, answer, span table. |

About 5 s of tool time. Same search over HTTP: `GET /traces?q=dairy&since=...` ([api.py:111](../api.py#L111)) and `GET /traces/{id}` ([api.py:129](../api.py#L129)).

**Root cause (read from the trace):**
1. Retrieval was correct. `R001-B05` was the top chunk and says coconut cream.
2. The model ignored the constraint and still cited that chunk. Classification: **generation failure**.
3. The citation check passed (`valid: true`), because it only proves the id exists, not that the claim is supported.
4. `where` was `null` and nothing checked the answer against the request.

**Code.** `search_traces` ([src/trace_store.py:37](../src/trace_store.py#L37)), `audit_dairy` ([scripts/find_trace.py:88](../scripts/find_trace.py#L88)).

**Likely questions**
- *Why did step 1 miss it?* Keyword search depends on the customer's wording. That is why you added an audit that checks answers, not questions.
- *How do you know retrieval was fine?* The trace stores the retrieved chunks and scores, so you read the top chunk.
- *Is the failure real?* No. It is planted. Seven live dairy-free questions never leaked dairy (4 refused, 3 correct). The bad answer is realistic, not observed.

---

## 5. Cost per query

**Idea.** You cannot cut a cost you have not measured. Cost per request = tokens × price, broken down per step.

**In this repo.** `cost_usd` in [src/spans.py:16](../src/spans.py#L16), prices in `GROQ_PRICES`:

| Model | Input $/1M | Output $/1M |
|---|---|---|
| `openai/gpt-oss-120b` | 0.15 | 0.60 |
| `openai/gpt-oss-20b` | 0.075 | 0.30 |

**Measured baseline (all 120b, 42 matched questions):** mean $0.000255, p50 $0.000248, p95 $0.000352.
`generate` is the entire bill; retrieve, rerank and the checks cost $0.

**Show.** [eval/week11/cost/cost_report.md](../eval/week11/cost/cost_report.md), "Where the money goes" table. Run via `scripts/week11_cost_experiment.py --arm baseline | --arm routed | --report`.

**Likely questions**
- *Are these real costs?* Token counts are real (from the provider). Prices are list prices in `config.py`, not an invoice.
- *Why report p95, not just mean?* A few expensive requests hide in the mean.
- *Why were 11 of 53 requests excluded?* They hit Groq's 200k tokens/day cap on 120b. The comparison uses the 42 that succeeded in both arms.

---

## 6. Model routing (LiteLLM)

**Idea.** Send easy questions to a cheap model and risky ones to a strong model. LiteLLM is a library that gives one API across providers and handles routing, fallbacks and budgets.

**In this repo.** LiteLLM is **not used**. `route_model` ([src/router.py:30](../src/router.py#L30)) is a hand-written router:
- A dietary filter, a risky term (`allerg|dairy|vegan|swap|substitut|scale|compare|avoid...` via the `_RISKY` regex), or a question over 25 words → **strong** (120b).
- Everything else → **cheap** (20b), reason `single-fact lookup`.
- Every decision lands in the trace as `route: {enabled, tier, model, reason}`.
- Toggle with `ROUTING=off`.

**Result (same 42 questions, same retrieval, only routing differs):**

| | Baseline | Routed |
|---|---|---|
| Cost/request mean | $0.000255 | $0.000140 (**−45%**) |
| p95 cost | $0.000352 | $0.000232 |
| Latency p50 | 1,219 ms | 1,106 ms |
| Correct, key fact | 40/42 | 40/42 |
| Correct, strict | 36/42 | **32/42** |

38 requests went to 20b, 3 to 120b, 1 was refused by the gate.

**Likely questions**
- *Is it a free win?* No. The 20b model gives terser answers and drops details such as "cut into 2 cm cubes", so strict quality fell from 36 to 32. Key facts are unchanged. I judged that acceptable for single-fact lookups.
- *Why a regex router?* It is deterministic, free, auditable (the reason is in the trace) and adds no latency. Its weakness is that it can misroute a risky question phrased without any keyword. A classifier or LiteLLM router would be the next step.
- *Why did you change the metric?* My first scorer required every number in the gold answer and marked four correct 20b answers wrong. I added the key-fact score and kept the strict one; both are reported.
- *Why is routed mean latency 4,242 ms?* Rate-limit waits (up to 49 s) distorted it. Compare p50.

---

## 7. Fallbacks & rate limits

**Idea.** Providers fail and throttle. A production app retries sensibly, falls back to another model, and records that it did.

**In this repo.**
- `generate` ([src/generate.py:151-161](../src/generate.py#L151-L161)) retries on 429/transient errors, sleeping 25 s for rate limits.
- If it still errors and the primary model is not already the cheap one, `answer_question` ([src/guardrails.py:90-101](../src/guardrails.py#L90-L101)) opens a `generate_fallback` span, retries once on the cheap model, and writes `fallback: {from, to, error, recovered}` into the trace.
- Tested in `eval/week11/test_fallback.py`.
- You hit this for real when the daily 120b cap ran out.

**Likely questions**
- *What if the fallback also fails?* The request returns the error, and the trace has both failed spans and `recovered: false`.
- *Why fall back to the cheap model, not retry the strong one?* A daily-cap 429 will not clear in seconds. A different model has its own limit.
- *Weak point to own up to:* the in-request 25 s sleep and up to two retries happen **before** the fallback fires, so a capped user waits about 50 s first. The 10× plan already says to replace in-request sleeping with a bounded retry, a fallback and a logged error, plus a per-user rate limit at the API.

---

## 8. Prompt caching

**Idea.** Providers can reuse the processed prefix of a prompt (system prompt, static context) at a discount, so repeated requests with the same prefix cost less.

**In this repo.** **Not implemented.** Be upfront. The 10× plan explains why it is not the first lever: the system prompt is identical every call, but it is a small part of the ~1,000 input tokens, which are mostly retrieved chunks that vary per question. Expected saving is modest.

**Likely questions**
- *When would it pay off?* A long, stable system prompt or fixed few-shot examples. Put the stable part first and the variable chunks last.

---

## 9. Semantic caching

**Idea.** Cache answers keyed by embedding similarity of the question, so near-duplicate questions skip the model call entirely.

**In this repo.** **Not implemented.** Only in-process caches exist: the Chroma collection (`src/retrieve.py`) and the BM25 index (`src/bm25_search.py`). The plan sets rules: use it for repeat lookups only, above a high similarity threshold, and **never** for dairy, allergen or diet answers.

**Likely questions**
- *Risk?* Serving a stale or wrong answer to a question that merely looks similar ("with nuts" vs "without nuts"). Hence the diet/allergen exclusion.
- *How would you measure it?* Hit rate, and cost per request with and without it, using the same trace and cost tooling.

---

## 10. The data flywheel (failure → test loop)

**Idea.** Every real failure becomes a permanent test, so the same mistake cannot return quietly. Logs feed evals, evals feed fixes, fixes are guarded by the tests.

**In this repo (the full loop):**

```
1. find      find_trace.py --audit-dairy              → trace a96b4eb8
2. promote   promote_trace.py --id a96b4eb8 ...       → eval/regression/cases.jsonl
3. test      eval/week11/test_dairy_swap_regression.py (red: red_run.txt)
4. fix       src/dietary_guard.py wired in guardrails.py (green)
5. watch     guard hits are logged: refused_by = "dietary_guard"
```

- **Guard** ([src/dietary_guard.py](../src/dietary_guard.py)): if the *question* states a dairy constraint, each dairy word in the *answer* is classified by the nearest cue before it. "replace / instead of / without" means it is being removed (fine). "with / use / add / swap in" means it is being recommended (violation). Plant-based phrases (coconut cream, oat milk) are stripped first. On a violation the answer is withheld, the user sees a safe message, and the trace keeps `withheld_answer`.
- **Regression test** replays the recorded failure through the real answer path with only the model stubbed. It also checks three real correct answers still pass.
- **Red then green:** `DIETARY_GUARD=off` makes it fail (the code as the customer saw it). With the guard on it passes.

**Show.** `python scripts/week11_demo.py --part 4`.

**Likely questions**
- *Why a deterministic guard, not a better prompt?* It holds whatever the model does, it is testable, and it costs nothing.
- *False positives?* None across the other 1,505 drill answers and the 3 real good answers. That is evidence, not proof.
- *Limits?* It is a wording heuristic, not a semantic check. It misses dairy hidden in an ingredient it does not know, and "X for Y" with no swap verb is left alone.
- *What is next in the loop?* `R006-eggs` and `AMB-kcal` are wrong in both arms, and one live question ("how many minutes does the pizza dough need in the fridge?") was wrongly refused. These are the next candidates for `promote_trace.py`.
- *Known gap in the checks:* the citation check proves a cited id exists, not that it supports the claim. The planted answer passes it.

---

## 11. The 10× plan

**Idea.** Decide in advance what breaks first under ten times the traffic, and what you will watch and do.

**In this repo.** [eval/week11/ten_x_plan.md](../eval/week11/ten_x_plan.md). Order of breakage:

| # | Breaks | Plan |
|---|---|---|
| 1 | Provider rate limits (429s) | Paid tier, bounded retry, model fallback, per-user rate limit |
| 2 | Cost (linear in requests) | Prompt caching, then semantic cache (never for diet/allergen), alert on cost per request |
| 3 | p95 latency | Async endpoints, worker pool and queue, cap `max_tokens`, stream answers |
| 4 | Trace log (one JSONL read in full) | Rotate daily, index in SQLite/Postgres, ship spans to Langfuse/OTel, sample chunk text |
| 5 | Vector store (Chroma per process) | Run Chroma or pgvector as a service |
| 6 | Quality at scale (rare failures become daily) | Run the failure→test loop weekly, review guard hits daily |

**What to watch:** 429 and fallback rate, cost per request (mean, p95, by span and model), latency p50/p95 per span, refusal and `dietary_guard` hit rate, count of requests without a trace id (should be 0).

**Likely questions**
- *Why is a rate limit first, not CPU?* Every request is one model call to a capped provider. CPU is not the bottleneck.
- *How do you know generation dominates?* The span table: ~90%+ of time and ~100% of cost.
- *Which numbers are assumptions?* The alert thresholds are proposals to tune on real traffic. The plan says so.

---

## 12. Fine-tuning (last resort)

**Idea.** Training a model on your data. It adds datasets, evaluation and a model to maintain, so try cheaper levers first: prompting, retrieval, caching, routing.

**In this repo.** Deliberately **not done**. The plan says nothing measured here is a problem those cheaper levers cannot fix. Revisit only if the 20b model's quality on lookups becomes the bottleneck **and** you have hundreds of labelled failures to train on. Those labelled failures would come from the flywheel in section 10.

---

## 13. Honest limits (say these before they are asked)

1. The planted bad answer and the 1,505 noise traces are **synthetic**.
2. Routing cut cost 45%, but **strict quality fell 36 → 32**.
3. The metric was **tightened after seeing first numbers** (key-fact score added; strict kept).
4. 11 of 53 requests errored on the Groq daily cap and were excluded. Mean latency is distorted, so use p50.
5. Prices are **list prices** in `config.py`, not billed amounts.
6. The dairy guard is a **heuristic**; the citation check only checks that an id exists.
7. **Not implemented:** prompt caching, semantic cache, LiteLLM, OpenTelemetry/LangSmith/Phoenix for week 11 traces, fine-tuning.
8. The fallback fires only after in-request 429 retries (~50 s), which the 10× plan already flags.
9. Real failures found but **not yet fixed**: `R006-eggs`, `AMB-kcal`, and the wrongly refused pizza-dough question.

---

## 14. Quick reference: files

| Area | Files |
|---|---|
| Logging & spans | `src/spans.py`, `src/tracing.py`, `src/trace_store.py`, `scripts/find_trace.py`, `api.py` (`/rag/ask`, `/traces`), `app.py` |
| Support drill | `scripts/week11_plant_drill.py`, `eval/week11/support_drill.md` |
| Cost & routing | `src/router.py`, `src/config.py`, `scripts/week11_cost_experiment.py`, `eval/week11/cost/`, `eval/week11/ten_x_plan.md` |
| Fallback | `src/guardrails.py`, `src/generate.py`, `eval/week11/test_fallback.py` |
| Failure → test | `src/dietary_guard.py`, `scripts/promote_trace.py`, `eval/regression/cases.jsonl`, `eval/week11/test_dairy_swap_regression.py`, `eval/week11/test_dietary_guard.py`, `eval/week11/red_run.txt` |
| Demo & write-up | `scripts/week11_demo.py`, `WEEK11.md` |
