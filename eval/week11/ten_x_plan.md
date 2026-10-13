# The 10× plan — what breaks first, and what we do about it

Written against the measured numbers in `cost_report.md` (cost per request, per step) and the limits visible in this
repo. Where a number is an assumption it says so.

## What 10× means here

Today the app is a single FastAPI process (`api.py`) calling one provider (Groq), one local Chroma index, one JSONL
trace file. 10× traffic means ten times the model calls, ten times the retrievals, ten times the trace volume, and ten
times as many chances for a bad answer to reach a customer.

## What breaks first (in order)

| # | Breaks | Why we expect it | Evidence in this repo | Plan |
|---|---|---|---|---|
| 1 | **Provider rate limits (429s)** | Every request makes one model call; Groq's free/dev tier is requests-per-minute and tokens-per-day capped. A 10× burst hits the cap before anything else. | `src/generate.py` already retries 429 with a 25 s sleep inside the request — at 10× that stalls workers. A 120b daily cap is already noted in `src/config.py`. | Move to a paid tier with a higher limit; replace in-request sleeping with a bounded retry plus **fallback to the other model** (120b ↔ 20b) and a clear logged error; add a per-user rate limit at the API. |
| 2 | **Cost** | Cost is linear in requests and `generate` is the cost (see the per-step table). | `cost_report.md`: model routing already cut mean cost per request; the remaining spend is the 120b calls on risky questions. | Next in line, in order of risk: **prompt caching** (the system prompt is identical every call, but it is only a small part of the ~1,000 input tokens, which are mostly retrieved chunks, so expect a modest saving), then a **semantic cache** for repeat lookups — never for dairy/allergen/diet answers, and only above a high similarity threshold. Alert on cost per request, not just total. |
| 3 | **Latency tail (p95)** | Generation is ~90%+ of request time; queueing under load shows up in p95 first. | Span tables: `generate` dominates. | Async endpoints and a worker pool with a queue; cap `max_tokens`; stream the answer; per-step timing is already in the trace, so alert on p95 per step. |
| 4 | **Trace log** | One JSONL file read in full by `/traces` and `find_trace.py`; each v3 trace is several KB because it stores chunk text. | `src/trace_store.py` loads the whole file. | Rotate daily; index by trace_id/time (SQLite or Postgres); ship spans to Langfuse/OpenTelemetry; sample chunk text for non-flagged requests but always keep it for refusals, guard hits and errors. |
| 5 | **Vector store** | Chroma is embedded, single-node, and loads per process. 10× processes = 10× index copies. | `src/retrieve.py` caches the collection per process. | Run Chroma (or pgvector) as a service. The corpus is six recipes, so this is not first to break; it matters when the corpus grows. |
| 6 | **Quality at scale** | More traffic = more rare failures. A 1-in-1,000 failure appears daily at 10×. | The dairy case: found only because of a complaint. | The failure→test loop must run weekly, not ad hoc: `find_trace.py --audit-dairy` on a schedule, guard hits (`refused_by: dietary_guard`) reviewed daily, every confirmed failure promoted with `promote_trace.py`. |

## What we watch (alert thresholds are proposals to tune on real traffic)

- 429 rate and fallback rate (rising fallbacks = about to hit the cap)
- cost per request, mean and p95, split by span and by model
- latency p50/p95 per span
- refusal rate and `dietary_guard` hit rate (a jump means a prompt/retrieval regression or an attack)
- count of requests without a trace id (should be 0)

## What we deliberately do not do yet

- **Fine-tuning.** Last resort: it adds training data, evaluation and a model to maintain, and nothing measured here is a
  problem prompting, retrieval, caching and routing cannot fix. Revisit only if the 20b model's quality on lookups is the
  bottleneck and we have hundreds of labelled failures to train on.
- **A bigger cluster.** The first three breakages are provider limits, cost and tail latency, not CPU.
