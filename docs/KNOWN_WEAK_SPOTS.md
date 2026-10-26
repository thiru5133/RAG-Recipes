# Known weak spots

Each item says what is weak, the evidence, and what I would do. Ordered by how soon it would hurt.
Evidence paths are relative to the repo root. Run `eval/capstone/after` = the latest full eval.

| # | Weak spot | Evidence | Status / next step |
|---|---|---|---|
| 1 | **Throughput: ~6 requests/min.** Both Groq models are capped at 8,000 tokens/min on this key and a request uses ~1.3k tokens. Above that the SDK silently retries inside the call. | Response headers: `x-ratelimit-limit-tokens: 8000`. My first eval paced at 30 req/min got p50 8.3 s vs 1.1 s when paced at 5 (`eval/capstone/before` vs `after`). | Open. Paid tier; in-request retry replaced by queue + fallback (`eval/week11/ten_x_plan.md`). The eval now defaults to 5 rpm. |
| 2 | **Ambiguous questions are guessed, listed or refused, never clarified.** "How many calories per serving?" names no dish. | `AMB-kcal`: before, listed numbers from a foreign document; after, a bare refusal. `AMB-paste` now answers both recipes correctly, `AMB-simmer` passes. | Open. Add a "which recipe?" reply when retrieval spans several recipes and the question names none. |
| 3 | **Terse answers drop details.** Routed 20b answers give the key fact but not e.g. "2 tbsp soy **plus 1 tsp white miso**". | Strict score 35/42 vs key-fact 40/42 (`after`); `R005-fish-sauce-sub` is the one key-fact loss between runs (it ran on the 120b model, so this is not only a routing effect). | Open, accepted trade-off for cost (−45%, see `eval/week11/cost/cost_report.md`). Prompt could ask for "all parts of a compound answer". |
| 4 | **Citation check proves a cited chunk exists, not that it supports the claim.** | The planted dairy answer passes it (`eval/regression/cases.jsonl`). 100% valid citations in `after` therefore means "well-formed", not "true". | Open. A claim-support judge (week 6 pattern) on a sample. |
| 5 | **The dairy guard is a wording heuristic.** | `src/dietary_guard.py` docstring; no false positives over 1,505 drill answers, which is evidence, not proof. It only covers dairy. | Open. Extend to nuts/gluten with the same promote-a-failure loop, only when a real failure exists. |
| 6 | **The index can silently diverge from the cards on disk.** UI upload and `ingest.py --append` add chunks that `data/recipes` does not contain. | Found: 254 chunks of `global_recipes_volume_2` in the index; 13 of 53 answers had them in context, `AMB-kcal` answered from them. | **Fixed for detection:** `main.py doctor` flags it, `main.py setup` rebuilds, the eval report states index integrity. Uploading is still allowed on purpose; it just no longer goes unnoticed. |
| 7 | **Model reasoning ate the token budget.** | Before: 2 of 53 answers cut off at 400 tokens, one shown as raw reasoning. After: 0 (`length cut-offs`). | **Fixed:** one retry at 1,200 tokens, usage summed; reasoning-only output is an error, not an answer (`src/generate.py`, `tests/test_capstone.py`). Costs one extra call when it triggers. |
| 8 | **The metric is mine and small.** 42 answerable + 11 should-refuse questions; ±1 question is ±2 points. Key-fact checks the first gold number, so a right number in a wrong sentence passes. | Week 11's scorer rejected "six" for "6"; fixed in `src/scoring.py` (old figure still printed). The leaked-reasoning answer was scored correct in `before`. | Open. More questions, and a judge for the explanation, before claiming fine differences. |
| 9 | **Trace log is one JSONL file read whole.** | `src/trace_store.py`; ten_x_plan #4. | Open, not urgent at this volume. |
| 10 | **Generated artefacts are not deterministic.** Temperature is 0 but the provider can still vary answers run to run. | `after` differs from `before` on `R005-fish-sauce-sub` with no change that touches that question. | Accepted. Compare runs by counts, not single questions; re-run before believing a one-question change. |

## Things that look like weak spots but are not

- **"Retrieval misses 3 of 26 questions."** Only first-stage retrieval does (23/26). The shipped path adds rerank and gets 26/26, and
  the eval now measures that path (and prints both).
- **"Latency improved 8.3 s → 1.1 s."** Not an app change: pacing. See #1.
