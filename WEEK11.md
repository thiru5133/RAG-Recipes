# Week 11 — Observability, cost, and the failure → test loop (Track B: recipes)

The app now watches itself: any past answer can be found and replayed, every step shows its own time and cost,
cost per request is measured and cut, and one failure is a permanent test.

Branch: `week11-observability-cost-failure-loop`. The planning document is `docs/Week11_Plan.pdf`.

## Run the reviewer demo

```bash
python scripts/week11_demo.py              # all four parts (part 1 makes 2 live model calls)
python scripts/week11_demo.py --offline    # no API calls
python scripts/week11_demo.py --part 2     # one part;  add --pause to step through
```

On Windows use the project venv (`.venv\Scripts\python`) and `set PYTHONIOENCODING=utf-8`.

## The four deliverables

### 1. Per-request logging, with time and cost per step

Every answer is a **trace** (`traces/traces.jsonl`, schema v3, one JSON object per request) made of **spans**:

| span | what it times |
|---|---|
| `retrieve` / `rerank` | vector search, second-stage rerank |
| `threshold_gate` | the refusal gate |
| `generate` (+ `generate_fallback`) | the model call: tokens in/out, model, **cost in USD** |
| `citation_check`, `dietary_guard` | the post-answer checks |

The trace also keeps everything needed to find and replay it: question, prompt version and hashes, model and params,
the retrieved chunks with scores, raw output, refusal reason, the routing decision, the fallback (if any), total ms and
total USD. `scripts/replay_trace.py` (from earlier weeks) replays any of them.

* `POST /rag/ask` now logs every call and returns `trace_id`, `model`, `route`, `spans`, `total_ms`, `total_cost_usd`.
  The Streamlit UI shows the same under the answer.
* **Find any past answer:** `scripts/find_trace.py` (filters: `--q --a --since --until --recipe --refused --guarded
  --min-cost --min-ms --model --errors`, `--id <8 chars>` to open one) or over HTTP: `GET /traces?...`, `GET /traces/{id}`.

Code: `src/spans.py`, `src/tracing.py`, `src/trace_store.py`, `src/retrieve.py`, `src/guardrails.py`.

### 2. The support drill — "find the dairy-free swap that wasn't"

`python scripts/week11_plant_drill.py` builds 1,506 traces for a week of traffic with one planted bad answer.
From the vague complaint ("yesterday afternoon … dairy-free swap for the creamy curry … it had dairy") the trace is found in
four commands, about 5 s of tool time: write-up in `eval/week11/support_drill.md`.

The root cause is read from the trace: retrieval was right (`R001-B05` says coconut cream), the model ignored the
constraint and still cited that chunk, and nothing checked the answer against the request.

### 3. Cost per request: measured, then cut

`python scripts/week11_cost_experiment.py --arm baseline | --arm routed | --report` → `eval/week11/cost/cost_report.md`.

Same 42 questions in both arms, same retrieval, one change: **model routing** (`src/router.py`) sends single-fact lookups to
`gpt-oss-20b` and keeps allergy / diet / swap / scaling questions on `gpt-oss-120b`.

| | baseline (all 120b) | routed |
|---|---|---|
| cost / request, mean | $0.000255 | $0.000140 (**−45%**) |
| cost / request, p95 | $0.000352 | $0.000232 |
| latency p50 | 1,219 ms | 1,106 ms |
| correct, key fact | 40/42 | 40/42 |
| correct, strict (every detail) | 36/42 | 32/42 |

`generate` is the whole bill (retrieval, rerank and the checks cost $0). Read these three things with it:

* **Quality:** routing gives the same key facts but terser answers: the 20b model drops details such as "cut into 2 cm
  cubes", so the strict score falls from 36 to 32. For single-fact lookups I judge that acceptable; it is the trade-off,
  not a free win.
* **The metric was tightened after I saw the first numbers.** My first scorer required every number in the gold answer and
  marked four correct 20b answers wrong. I added the key-fact score and kept the strict one; both are in the report.
* **Measurement limit:** Groq's 200k tokens/day cap on 120b ran out while I was measuring (my reruns spent it), so 11 of 53
  requests errored in one arm or the other and are excluded; the comparison uses the 42 that succeeded in both. Latency
  means are distorted by rate-limit waits, so compare p50. Token counts and list prices are real; the prices are the
  ones in `src/config.py`.

The 10× plan (what breaks first, in order, and what to watch): `eval/week11/ten_x_plan.md`.

### 4. A failure turned into a permanent test

```
find_trace.py --audit-dairy        -> trace a96b4eb8
promote_trace.py --id a96b4eb8 ... -> eval/regression/cases.jsonl
```

* `src/dietary_guard.py`: if the question states a dairy constraint, a dairy word recommended in the answer
  (yoghurt, ghee, …) withholds the answer; the trace keeps `withheld_answer` and `refused_by: dietary_guard`.
* `eval/week11/test_dairy_swap_regression.py` replays the recorded failure through the real answer path with only the
  model stubbed. **Red before the fix** (`eval/week11/red_run.txt`, and the demo's step 2 with `DIETARY_GUARD=off`),
  **green after**. It also checks that three real correct answers still pass untouched.
* `python -m unittest discover -s eval/week11 -t . -v` runs all 11 tests (guard, regression, fallback).

## Beyond the brief

* **Fallback** (`generate_fallback` span): a provider error on the strong model retries once on the cheap model and says so
  in the trace. I hit this for real when the daily cap ran out.

## Honest limits

* The planted bad answer is **synthetic**. Asked 7 live dairy-free questions, the pipeline never leaked dairy (it refused 4 and
  answered 3 correctly), so the failure had to be planted. The drill noise traces are also synthetic and labelled
  `source: drill-synthetic`.
* The dairy guard is a **wording heuristic**, not a semantic check; limits are in `src/dietary_guard.py` and
  `support_drill.md`. It has no false positives over the 1,505 other drill answers and the 3 real good answers, which is
  evidence, not proof.
* Real problems the logs surfaced and I have **not** fixed: `R006-eggs` and `AMB-kcal` are wrong in both arms, and a live
  question ("How many minutes does the pizza dough need in the fridge?") was refused although the Overview chunk says 24 hours.
  They are the next candidates for `promote_trace.py`.
* `answer_question`'s citation check only proves a cited id exists, not that it supports the claim (the planted answer
  passes it).

## File map

| area | files |
|---|---|
| logging | `src/spans.py`, `src/tracing.py`, `src/trace_store.py`, `scripts/find_trace.py`, `api.py`, `app.py` |
| drill | `scripts/week11_plant_drill.py`, `eval/week11/support_drill.md` |
| cost | `src/router.py`, `scripts/week11_cost_experiment.py`, `eval/week11/cost/`, `eval/week11/ten_x_plan.md` |
| failure → test | `src/dietary_guard.py`, `scripts/promote_trace.py`, `eval/regression/cases.jsonl`, `eval/week11/test_*.py` |
| demo | `scripts/week11_demo.py` |
