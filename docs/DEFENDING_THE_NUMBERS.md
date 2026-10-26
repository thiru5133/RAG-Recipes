# Defending the numbers

Every figure below has a source file you can open. If a number is an estimate or has a caveat, it says so.
Latest full-eval run: `eval/capstone/after/` (53 requests, paced at 5 requests/min). Before-fix run: `eval/capstone/before/`.

## "What does one answer cost?"

| | value | source |
|---|---|---|
| Mean cost per request, routed (what ships) | see `eval/capstone/after/report.md` (≈ $0.00014–0.00016) | list price × tokens the provider returned |
| Mean cost per request, everything on the 120b model | $0.000255 | `eval/week11/cost/cost_report.md` (matched 42 questions) |
| What routing saved | **−45%** mean, with the same key-fact score (40/42 both arms) | same file |
| Where the money goes | `generate` is ~100% of it; retrieve, rerank and the checks cost $0 | span table in any trace (`python main.py ask ...`) |

- **Prices are list prices** (`GROQ_PRICES` in `src/config.py`, Groq's page as of 2026-09-20), not an invoice. The free tier bills nothing.
- **The trade-off was real:** the strict score (every detail, e.g. "cut into 2 cm cubes") fell from 36/42 to 32/42 under routing.
  The cheap model gives the same key facts in terser answers. I judge that acceptable for single-fact lookups; allergy, diet,
  substitution and scaling questions stay on the strong model for that reason.
- **Retries cost money too.** A cut-off answer is retried once with a bigger token budget; the trace sums both calls' tokens, so the
  cost shown is the cost paid (`truncation_retry: true` in the trace).

## "How accurate is it?"

Report three numbers, never one blended percentage, because they fail differently:

1. **Answerable questions, key fact right** — the answer has the number the card has (42 questions).
2. **Should-refuse questions, actually refused** — 7 unanswerable + 4 off-topic. A wrong answer here is a hallucination.
3. **Citations valid** — every cited chunk id exists in what was retrieved and names its true recipe.

Latest values: `eval/capstone/after/report.md`. What the numbers do *not* say:

- **42 + 11 questions is a small set.** One question is ~2 points. Treat differences under ~5 points as noise.
- **The scorer is mine.** "Key fact" means the first number in the gold answer appears in the response. It cannot see a wrong
  explanation around a right number. The week 11 scorer also missed number words ("six" ≠ "6") and marked a correct answer
  wrong; that is fixed in `src/scoring.py`, and the report shows the old digits-only figure beside the new one so the change is visible.
- **The "citations valid" check proves a cited chunk exists, not that it supports the claim.** The planted dairy answer
  (`eval/regression/cases.jsonl`) passes it.
- **Retrieval Hit@5 is measured separately** (offline, 26 golden questions) because a right answer needs the right chunk first.

## "What happens when it's wrong?"

| Failure | What the user sees | Where it is caught |
|---|---|---|
| Nothing relevant retrieved (cosine < 0.30) | the fixed refusal sentence, no model call | `threshold_gate` span |
| Model says the card doesn't have it | the fixed refusal sentence | prompt rule 3, `refused_by: prompt_guard` |
| Dairy-free request answered with dairy | "I can't confirm a dairy-free swap…"; the bad answer is kept in the trace | `src/dietary_guard.py`, `refused_by: dietary_guard` |
| Strong model rate-limited or down | the cheap model answers once; the trace has a `generate_fallback` span | `src/guardrails.py` |
| Model runs out of tokens while reasoning | one retry with a bigger budget; if still empty, an error — never the model's reasoning shown as an answer | `src/generate.py` |
| A past complaint | find the trace by text, time, model, cost: `scripts/find_trace.py` or `GET /traces` | `traces/traces.jsonl` |
| A confirmed failure | promote it to a permanent test: `scripts/promote_trace.py` | `eval/regression/cases.jsonl` |

What is **not** caught: a wrong answer that cites a real chunk and passes the dairy guard's wording check; an ambiguous question
("how many calories per serving?" with no dish) answered from a guess or a list instead of a clarifying question.
Both are in `docs/KNOWN_WEAK_SPOTS.md`.

## "What breaks at 10×?"

In order: provider rate limits (8,000 tokens/min per model measured on this key, ~6 requests/min), then cost, then tail latency, then the
single-file trace log. Full table with evidence and the alerts to watch: `eval/week11/ten_x_plan.md`.

## "Why should I believe your demo?"

The failure in the demo was found by the eval, not chosen: the first full run listed it. The 'before' run is saved with its traces
(`eval/capstone/before/traces.jsonl`), so any answer quoted can be opened by trace id.
