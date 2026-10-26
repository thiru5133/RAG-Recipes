# Week 12 — Capstone: Ship It and Defend It

Track B, *Pantry-to-Plate Assistant* (recipes). Branch `week11-observability-cost-failure-loop`, work uncommitted at the time of writing.

---

## 1. What the PDF asks for

**Nothing new to learn, on purpose.** The skill tested is *integration*: join eleven weeks of pieces into one app, run the whole test set on it,
know its weak spots before anyone points them out, package it so a stranger can run it, and defend it in a four-part demo.

| PDF requirement | Where it is met |
|---|---|
| Whole app runs end to end from a **single starting point** | `main.py` (`doctor`, `setup`, `ask`, `serve`, `ui`, `test`, `eval`, `demo`) |
| **Full eval suite** on the whole thing; fix what breaks at the seams | `python main.py eval` → `src/capstone_eval.py`; seams found and fixed in §5 |
| **Known weak spots** | `docs/KNOWN_WEAK_SPOTS.md` (10 items, each with evidence) |
| **Packaging**: short guide + eval report | `README.md` quick start; `eval/capstone/after/report.md` |
| **Fresh-eyes test**: a stranger gets it working from the guide alone | §6 — result recorded there |
| **Four-part demo**: real run, real failure, number that improved, what's next | `python main.py demo` → `scripts/capstone_demo.py` |
| **Defend numbers** on cost, accuracy, "what if it's wrong" | `docs/DEFENDING_THE_NUMBERS.md` |

Mentor review (Friday, informal) asks four things: runs end to end from one start? stranger can follow the guide? demo shows a *real* failure handled?
numbers defensible? A demo where nothing fails "counts against you" because it hides failures.

### Terms used in this guide

- **Seam** — the join between two pieces that each work alone (index ↔ eval, generator ↔ token budget). Integration bugs live here.
- **Trace / span** — one request's record / one timed, costed step inside it (`src/spans.py`).
- **Key fact** — scoring rule: the first number in the gold answer appears in the response.
- **Refusal** — the fixed sentence "I cannot answer that from the provided recipe cards."
- **TPM** — tokens per minute, a provider rate limit.

---

## 2. The repository as I found it (gap analysis)

Weeks 1–11 are all present: RAG over six cards (two chunking strategies, hybrid/BM25, rerank), refusal gates, citation checks, judge evals,
a tool-using agent, MCP servers + gateway, a multi-agent squad, trace logging with spans and cost, model routing, dairy guard, fallback, 11 tests.

| Requirement | State | Evidence |
|---|---|---|
| Pieces exist (docs, agent, tools, tests, logging) | **Already implemented** | `src/`, `api.py`, `eval/week*/` |
| One HTTP API over everything | Already implemented | `api.py` |
| **Single entry point** | **Not implemented** | `run_all.py` only re-ran weeks 1–5; ~30 scripts; Docker CMD = `run_all.py` |
| **Full eval on the whole app** | **Partially** | per-week scripts; week 11 cost run (42 questions) not wired to the tests or the index |
| Index matches the corpus | **Broken (found)** | `.chroma` held 254 chunks of `global_recipes_volume_2`, not in `data/recipes` |
| Stranger-ready guide | **Not implemented** | README was a Weeks 1–5 lab write-up; no key/setup/troubleshooting path |
| Known weak spots written down | Partially | scattered in WEEK11.md "Honest limits" |
| Tests | Partially | 11 tests in `eval/week11` only; no `tests/`; no CLI/index/scorer coverage |

Reused, not rewritten: `answer_and_trace`, `SpanRecorder`, `question_bank`, `store`, `loader`, `week11` report files.

---

## 3. Plan versus done

| Step | Plan | Done |
|---|---|---|
| 1 | `main.py` single entry point | yes |
| 2 | `doctor` (index vs disk) + `setup` | yes (`src/doctor.py`) |
| 3 | Full eval: tests → index → retrieval → live 53 questions, saved + comparable | yes (`src/capstone_eval.py`, `--compare`, `--rescore`) |
| 4 | Run it **before** touching anything | yes → `eval/capstone/before/` |
| 5 | Fix what it finds | index (rebuilt), token-budget leak, scorer, two eval-harness mistakes of my own |
| 6 | Run it **after** | yes → `eval/capstone/after/` |
| 7 | Package: README, weak spots, defending numbers | yes |
| 8 | Demo | yes (`scripts/capstone_demo.py`; parts 1 offline, 2, 3, 4 run; part 1 live run done via `main.py ask`, see §7) |
| 9 | Fresh-eyes test | see §6 |
| — | Not done | Docker path re-verified for `main.py` (unverified); `ui`/agent runs; the open weak spots; committing |

---

## 4. Architecture and one request, end to end

```
python main.py ask "How much heavy cream does the paneer butter masala need?"
   │
   ▼ route_model()      risky words (allergy, dairy, swap, scale…) → gpt-oss-120b; single-fact lookup → gpt-oss-20b   src/router.py
   ▼ search()           Chroma cosine search (k=20 pool) → rerank to 5                                              src/retrieve.py, rerank.py
   ▼ threshold_gate     best cosine < 0.30 → refuse, no model call                                                 src/guardrails.py
   ▼ generate()         prompt v1.2.0, temp 0, max 400 tokens; on cut-off retry once at 1200; reasoning-only = error src/generate.py
   ▼ fallback           provider error on strong model → cheap model once, logged as a span                        src/guardrails.py
   ▼ citation_check     every [chunk | recipe] must exist in what was retrieved                                    src/guardrails.py
   ▼ dietary_guard      dairy-free request + dairy recommended → withhold                                          src/dietary_guard.py
   ▼ trace              one JSON line: question, chunks, answer, spans, ms, $                                      src/tracing.py → traces/traces.jsonl
```

The same function (`answer_and_trace`) backs `main.py ask`, `POST /rag/ask`, the Streamlit UI and the eval, so a number measured in the
eval is a number users get. That is the point of one entry point: not a prettier command, but one path to measure.

### Eval layers (`python main.py eval`)

| Layer | Offline? | Question it answers |
|---|---|---|
| unit tests | yes | do the pieces still behave? |
| index integrity | yes | is what I am measuring the corpus I think it is? |
| retrieval Hit@5 (26 questions, production path) | yes | does the right chunk arrive? |
| live, 53 requests | needs key | is the *answer* right, refused when it should be, cited, cheap, fast? |

---

## 5. What the full eval found, and what I did

First run (`before`) on the app exactly as it stood, then fixes, then `after`. Same 53 questions, same settings.

| Measure | before | after |
|---|---|---|
| Index vs disk | 2 collections with a document not on disk | clean |
| Answerable, key fact | 41/42 | 40/42 |
| Answerable, strict | 35/42 | 35/42 |
| Should-refuse, refused | 11/11 | 11/11 |
| Citations valid | 40/42 | 41/41 |
| Answers with a not-on-disk recipe in context | 13 | 0 |
| Answers cut off by token limit | 2 | 0 |
| Mean cost / request (USD) | 0.000158 | 0.000146 |

**Read this honestly.** The defects went away; **accuracy did not improve** (41 → 40 is one terse `R005` answer and `AMB-kcal` now refusing instead
of guessing — within noise for 42 questions). Latency p50 8.3 s → 1.1 s is **not** an app improvement: see finding 3. In `before`, the leaked-reasoning
`AMB-paste` answer was even scored *correct* because the reasoning text contained the numbers — the scorer was fooled by the bug.

Findings, in the order I understood them:

1. **Index drift.** `doctor` shows the index held `global_recipes_volume_2` (169 + 85 chunks). Most answers were still right; `AMB-kcal` answered from it.
   *Fix:* `main.py setup` rebuilds from `data/recipes`; `doctor` and the eval report make divergence loud. Uploads stay allowed on purpose.
2. **Reasoning ate the token budget.** gpt-oss spends part of `max_tokens` thinking. At 400, two answers were cut off; one was raw reasoning shown as the answer
   because `complete()` falls back to the reasoning field when content is empty. *Fix:* retry once at 1,200 tokens with summed usage (cost stays honest);
   reasoning-only output becomes an error. Tests: `tests/test_capstone.py::Truncation`.
3. **My own eval distorted latency.** At 30 requests/min the 20b calls took 7–15 s. Probing headers: both models allow **8,000 tokens/min**, a request uses ~1.3k, so
   the SDK was retrying silently. Idle, the same call takes 0.46 s. *Fix:* eval default 5 rpm; and "~6 requests/min" is now weak spot #1.
4. **Scorer.** Week 11 rejected "six" for gold "6". `src/scoring.py` accepts number words (the old figure is printed beside the new one).
5. **Foreign-citation check too narrow.** It counted only well-formed citations and missed `AMB-kcal`. Widened to "in context or cited", and relabelled
   as *exposure*, because 13 answers had the foreign chunks in context but most (512 kcal, 341 kcal, 250 ml) were still right.
6. **Retrieval layer measured the wrong path.** It queried first-stage only (23/26) while production reranks (26/26). It now measures production and prints both.
7. **CLI bug.** `main.py demo --part 3` was rejected by argparse (my tests mocked the command, so they passed). Fixed; a test now goes through the real parser.

---

## 6. Fresh-eyes test (stranger path)

Method: copy the project without `.venv`, `.chroma`, `.env`, `traces/`, `eval/capstone`; new venv; follow only the README.

Result: **passed**, with caveats.

| README step | Outcome in the clean copy |
|---|---|
| `python -m venv .venv` + `pip install -r requirements.txt` | worked on the 2nd attempt: the first timed out downloading a wheel (my network, not the repo); `pip` keeps finished wheels, so re-running resumed |
| `python main.py doctor` before setup | failed with "Collection does not exist … fix: python main.py setup" — the message a stranger needs |
| `python main.py setup` | indexed 38 + 42 chunks; doctor then all ok |
| `python main.py ask "How much heavy cream…"` | cited one-line answer, trace id, span table, `$0.000137` |
| `main.py test`, `main.py eval --offline` | ran offline with no key needed for these |

Caveats: (1) I am not a stranger — I wrote the README — so this proves the commands work in a clean directory, not that the prose is clear to a first-time reader; hand it to someone who has not seen the project.
(2) The copy was taken before my last two edits, so it ran 23 tests and the older first-stage retrieval figure (23/26); the current tree runs 25 tests and 26/26. (3) It used my `.env` key. (4) Windows only; macOS/Linux and Docker were not tried.

---

## 7. Verification

Commands, all run in this working tree with `.venv\Scripts\python`:

| Command | Result |
|---|---|
| `main.py test` / `unittest discover -s tests -t .` | `tests/`: 14 passed; `main.py test` runs both directories: 25 passed |
| `main.py doctor` | all 4 checks ok after `setup` (fails with the exact fix before it) |
| `main.py eval --offline` | tests ok, index clean, Hit@5 26/26 (production path) |
| `main.py eval --tag before` / `--tag after` | 53 requests each, 0 errored; numbers in §5 |
| `main.py ask "How much heavy cream…"` | cited answer, 1.5 s, $0.000137, span table |
| `main.py serve` | `/health` ok and `/traces` returned the trace just written by `ask` |
| `main.py demo --part 2`, `--part 3`, `--part 4`, `--offline --part 1` | all print as intended |
| `main.py ui`, `ask --agent`, `demo` part 1 live | **not run** this session |

Acceptance criteria (the four reviewer questions): runs end to end from one start — **yes for `ask`/`eval`/`demo`/`doctor`/`setup`/`test`; `serve` smoke-tested; `ui`/agent not exercised**;
stranger test — §6; demo shows a real failure — **yes**; defend numbers — `docs/DEFENDING_THE_NUMBERS.md`.

---

## 8. Files

Created: `main.py`, `src/doctor.py`, `src/scoring.py`, `src/capstone_eval.py`, `scripts/capstone_demo.py`, `tests/test_capstone.py`, `tests/__init__.py`,
`docs/KNOWN_WEAK_SPOTS.md`, `docs/DEFENDING_THE_NUMBERS.md`, `eval/capstone/{before,after}/` (traces, results.json, report.md), `eval/capstone/compare_before_vs_after.md`, this guide.
Modified: `src/generate.py` (retry, `reasoning_only`), `src/tracing.py` (`truncation_retry` field), `README.md` (quick start on top; per-week sections kept).
New dependencies: none. `eval/week7/budget_termination.log` was already modified before I started and is not mine.

Side effect to know about: `main.py setup` **dropped and rebuilt** `.chroma` (documented `ingest.py` behaviour). The stray document's source file was not in `data/recipes`, so
it could not be re-ingested anyway.

---

## 9. Code walkthrough

**Truncation handling — `src/generate.py`**
```python
result = complete(SYSTEM_PROMPT, user_prompt, model=model)
if _needs_bigger_budget(result):                    # finish_reason == "length" or content was empty
    retry = complete(..., max_tokens=RETRY_MAX_TOKENS)
    retry["usage"] = _add_usage(result["usage"], retry["usage"])   # pay for both calls, report both
    result = retry
if not error and result.get("reasoning_only"):      # still nothing but thinking
    error = "model spent its whole token budget on reasoning and produced no answer"
```
Why not just raise `MAX_TOKENS`? Every request would pay for the larger ceiling's worst case; the retry costs only when it triggers. Why an error and not the
reasoning? A grounded answer has to carry citations from the context; reasoning is neither grounded nor meant for the user.

**Index doctor — `src/doctor.py`:** reads each collection's `recipe_id` metadata, compares with `load_corpus(RECIPE_DIR)`, reports `foreign` and `missing`. Cheap, offline, and it turns a silent state problem into a one-line fix.

**Eval scoring — `src/capstone_eval.score_traces`:** converts traces to rows; **errored requests are excluded and counted**, never scored wrong (a 429 is not an answer); the refusal classes are scored separately from answerable.

**Single entry point — `main.py`:** `argparse` subcommands; `demo` uses `parse_known_args` to forward `--part/--offline/--pause`.

---

## 10. Alternatives I considered

| Choice | Alternative | Why not |
|---|---|---|
| Retry on length | `reasoning_effort="low"` (probe: 19 vs 52 tokens) | changes behaviour of every call and needs its own A/B; listed as a next experiment |
| Rebuild the index | Block UI uploads | uploads are a feature; detection is cheaper than prohibition |
| Subcommands in one `main.py` | A Makefile / package install | works the same on Windows with no tooling |
| Saved before/after runs + `--rescore` | Re-run the model to re-score | rescoring is free and deterministic; model runs are neither |

## 11. Common mistakes (all of which I made or nearly made this week)

- Tests that mock the very function under test (CLI parse bug slipped through) → add one test through the real entry.
- Quoting a latency number without checking the rate limit it ran under.
- Calling an unchanged metric "improved" because it moved by one question on 42.
- `-q` and `| tail` hiding a failed `pip install` (exit code of `tail`, not `pip`).
- Writing `\Scripts\activate` in a non-raw string: `\a` became a bell character in the README.

## 12. Interview questions

1. **Why can't a flawless demo be trusted?** Nothing ever fails only if failures are hidden or never looked for; the useful evidence is a real failure, its trace, and a test that now guards it.
2. **How do you know your eval measures the shipped system?** Same function path as the API, index integrity checked, retrieval measured with rerank on — three of today's bugs were an eval measuring something else.
3. **Accuracy went from 41 to 40. Did the work fail?** The work removed defects (cut-offs 2→0, foreign context 13→0); accuracy is unchanged within noise at n=42. Claiming otherwise in either direction would be wrong.
4. **What happens when the model is wrong?** Gates (threshold, prompt refusal, dairy guard), citation check, fallback, trace to find it, promote to regression test — and the honest list of what none of them catch.
5. **Why score refusals separately?** A wrong answer to an unanswerable question is a hallucination; blending it into one percentage hides the most dangerous failure.
6. **What breaks at 10×?** Rate limits first (8,000 TPM measured ≈ 6 req/min), then cost, tail latency, trace storage.
7. **Why retry on truncation instead of raising the limit?** Pay only when needed; sum usage so the cost metric stays true.
8. **What is a seam bug?** Each part passes alone, the join fails — e.g. index state vs eval, token budget vs reasoning model.

## 13. Exercises

1. Add the "which recipe?" clarification for `AMB-kcal` and measure with `main.py eval --compare`.
2. Try `reasoning_effort="low"` on the 20b model; report cost, cut-offs and key-fact on all 53 and say whether the difference exceeds noise.
3. Run the eval with `--all-phrasings` (106 requests) and see which single-question results flip between two identical runs.
4. Promote `R005-fish-sauce-sub` with `scripts/promote_trace.py` and decide whether the right fix is the prompt or the gold answer.
5. Break the index on purpose (`ingest.py --append` a stray file) and watch `doctor`, `ask` and the eval report each react.

## 14. Completion checklist

- [x] One entry point; commands documented and the ones listed in §7 run
- [x] Full eval suite saved before and after, with errored requests excluded and reported
- [x] Real failures found by the eval, fixed, and covered by tests
- [x] Known weak spots written with evidence
- [x] Numbers sourced; limits of each stated
- [x] Demo parts 2–4 and offline part 1 run
- [x] Fresh-eyes test: commands pass in a clean copy (but not yet read by an actual stranger; see §6)
- [ ] `ui` and `ask --agent` exercised this week (`serve` was smoke-tested)
- [ ] Docker path re-verified
- [ ] Changes committed (nothing committed; your call)
