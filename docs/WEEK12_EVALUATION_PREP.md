# Week 12 — Evaluation Prep (Capstone: Ship It and Defend It)

A study guide for the Friday mentor review. For every topic in the brief it gives:
**the idea**, **what this repo does**, **where to show it**, **likely questions with answers**, and **honest limits**.

Branch: `week12-capstone-ship-it` · Commit: `4e2be35`

---

## 0. How to run the review

```bash
python main.py doctor            # is the key, the cards and the index ready?
python main.py demo --pause      # four-part demo, press Enter between steps
python main.py demo --offline    # no API calls (part 1 opens a saved trace)
python main.py demo --part 2     # just one part
python main.py test              # all unit tests (25 = 14 in tests/ + 11 in eval/week11)
python main.py eval --offline    # tests + index + retrieval, no key, no cost
python main.py eval --compare before after
```

On Windows use the project venv.

**Week 12 teaches nothing new on purpose.** The skill tested is *integration*: join eleven weeks of pieces into one app, run the whole test set on it, know its weak spots before anyone points them out, package it so a stranger can run it, and defend it.

**The mentor checks four things. Map them to the demo:**

| Mentor question | Where to show it | Evidence file |
|---|---|---|
| Does it run end to end from **one** starting point? | `python main.py ask ...` / `demo` part 1 | `main.py` |
| Can a stranger follow the guide? | README quick start + fresh-eyes test | `README.md`, guide §6 |
| Does the demo show a **real failure** handled? | `demo` part 2 | `eval/capstone/before/`, `tests/test_capstone.py` |
| Are the numbers defensible? | `demo` part 3 | `docs/DEFENDING_THE_NUMBERS.md`, `eval/capstone/compare_before_vs_after.md` |

A demo where nothing fails "counts against you", because it hides failures.

**Request flow (memorise this — everything hangs off it):**

```
python main.py ask "How much heavy cream does the paneer butter masala need?"
 ├─ route_model()        risky words → gpt-oss-120b, single-fact lookup → gpt-oss-20b     src/router.py
 ├─ search() + rerank    Chroma cosine pool of 20 → rerank to 5                           src/retrieve.py
 ├─ threshold_gate       best cosine < 0.30 → refuse, no model call                       src/guardrails.py
 ├─ generate()           prompt v1.2.0, temp 0, max 400; on cut-off retry once at 1200    src/generate.py
 ├─ fallback             provider error on strong model → cheap model once                src/guardrails.py
 ├─ citation_check       every cited [chunk | recipe] was actually retrieved              src/guardrails.py
 ├─ dietary_guard        dairy-free request + dairy recommended → withhold                src/dietary_guard.py
 └─ trace                one JSON line: question, chunks, answer, spans, ms, $            src/tracing.py
```

The same function (`answer_and_trace`) backs `main.py ask`, `POST /rag/ask`, the Streamlit UI **and** the eval. So a number measured in the eval is a number users get. That is the real point of "one entry point": one path to measure, not a prettier command.

---

## 1. Single entry point

**Idea.** A stranger should start the whole app from one place, not choose among ~30 scripts.

**In this repo.** [main.py](../main.py), `argparse` subcommands:

| Command | Does |
|---|---|
| `doctor` | checks key, recipe cards, index |
| `setup` | drops and rebuilds the index from `data/recipes`, then runs `doctor` |
| `ask "..."` | one question through the full pipeline, prints answer, trace id, span table, cost |
| `ask --agent "..."` | the tool-using agent from weeks 7–8 |
| `serve` | HTTP API, docs at `/docs` |
| `ui` | Streamlit |
| `test` | unit tests |
| `eval` | full eval suite (below) |
| `demo` | four-part demo |

Before this, `run_all.py` only re-ran weeks 1–5 and the Docker CMD pointed at it.

**Likely questions**
- *Why not a Makefile or an installable package?* `main.py` works the same on Windows with no extra tooling.
- *How does `demo` forward `--part`/`--offline`?* `parse_known_args`; the extras go to `scripts/capstone_demo.py`.
- *Did you test the CLI?* Yes, and it caught a bug: `demo --part 3` was rejected by argparse while my tests passed, because they mocked the command. There is now a test that goes through the real parser.

**Honest limit.** `serve` was smoke-tested (`/health`, `/traces`). `ui` and `ask --agent` were **not** run this week.

---

## 2. The full eval suite

**Idea.** Run the *whole* app against the whole question set, save the result, and make it comparable. Four layers, because each answers a different question.

**In this repo.** `python main.py eval` → [src/capstone_eval.py](../src/capstone_eval.py):

| Layer | Offline? | Question it answers |
|---|---|---|
| Unit tests | yes | do the pieces still behave? |
| Index integrity | yes | is what I am measuring the corpus I think it is? |
| Retrieval Hit@5 (26 questions, production path) | yes | does the right chunk arrive? |
| Live, 53 requests | needs key | is the *answer* right, refused when it should be, cited, cheap, fast? |

Design choices worth saying out loud:
- **Errored requests are excluded and counted**, never scored wrong. A 429 is not an answer.
- **Refusal classes are scored separately** from answerable questions (see §5).
- **Runs are saved** (`eval/capstone/<tag>/` with traces, `results.json`, `report.md`), so `--compare` diffs two runs and `--rescore` re-scores from saved traces with **no API calls**. Rescoring is free and deterministic; model runs are neither.
- Default pace is **5 requests/min** (reason in §4, finding 3).

**Likely questions**
- *How do you know the eval measures the shipped system?* Same `answer_and_trace` path as the API, index integrity checked first, retrieval measured with rerank on. Three bugs this week were an eval measuring something else.
- *Why 53 and not 106?* 53 = the first phrasing of each question. `--all-phrasings` runs 106.

---

## 3. Seams: before and after

**Idea.** A **seam** is the join between two pieces that each pass alone (index ↔ eval, generator ↔ token budget). Integration bugs live there. The method: run the full eval **before touching anything**, fix what it finds, run it **after**.

**Result (same 53 questions, same settings):**

| Measure | before | after |
|---|---|---|
| Index vs disk | 2 collections with a doc not on disk | clean |
| Answerable, key fact | 41/42 | 40/42 |
| Answerable, strict | 35/42 | 35/42 |
| Should-refuse, refused | 11/11 | 11/11 |
| Citations valid | 40/42 | 41/41 |
| Answers with a not-on-disk recipe in context | 13 | 0 |
| Answers cut off by token limit | 2 | 0 |
| Mean cost / request | $0.000158 | $0.000146 |
| Latency p50 | 8,336 ms | 1,126 ms |

**Say this first, before the mentor does:** the *defects* went away, but **accuracy did not improve**. 41 → 40 is one terse `R005` answer plus `AMB-kcal` now refusing instead of guessing, which is within noise for 42 questions. And the latency drop is **not** an app improvement (finding 3).

**Show.** `python main.py eval --compare before after`, or `demo --part 3`.

---

## 4. What the eval found (7 findings)

| # | Finding | Fix |
|---|---|---|
| 1 | **Index drift.** `.chroma` held 254 chunks of `global_recipes_volume_2`, a document not in `data/recipes`. 13 of 53 answers had it in context; `AMB-kcal` answered from it. | `src/doctor.py` compares each collection's `recipe_id` with disk and reports `foreign` / `missing`. `main.py setup` rebuilds. Uploads stay allowed on purpose; they just no longer go unnoticed. |
| 2 | **Reasoning ate the token budget.** gpt-oss spends part of `max_tokens` thinking. At 400, two answers were cut off, and one was raw reasoning shown as the answer. | One retry at 1,200 tokens with **summed usage** (cost stays honest). Reasoning-only output becomes an error, never an answer. Tests: `tests/test_capstone.py::Truncation`. |
| 3 | **My own eval distorted latency.** At 30 req/min the 20b calls took 7–15 s. Headers showed 8,000 tokens/min per model and ~1.3k per request, so the SDK was retrying silently. Idle, the same call takes 0.46 s. | Eval default 5 rpm. "~6 requests/min" is now weak spot #1. |
| 4 | **Scorer.** Week 11 rejected "six" for gold "6". | `src/scoring.py` accepts number words. The old digits-only figure is printed beside the new one. |
| 5 | **Foreign-citation check too narrow.** It counted only well-formed citations and missed `AMB-kcal`. | Widened to "in context or cited", relabelled **exposure**, because most of those 13 answers were still right. |
| 6 | **Retrieval layer measured the wrong path.** First stage only (23/26) while production reranks (26/26). | Now measures production and prints both. |
| 7 | **CLI bug** (see §1). | Real-parser test added. |

Two of these (3 and 5, plus 6) were mistakes **in my eval**, not in the app. Say so; it is evidence you checked your own measuring tool.

**Code to show** ([src/generate.py](../src/generate.py)):

```python
result = complete(SYSTEM_PROMPT, user_prompt, model=model)
if _needs_bigger_budget(result):                    # finish_reason == "length" or content was empty
    retry = complete(..., max_tokens=RETRY_MAX_TOKENS)
    retry["usage"] = _add_usage(result["usage"], retry["usage"])   # pay for both, report both
    result = retry
if not error and result.get("reasoning_only"):      # still nothing but thinking
    error = "model spent its whole token budget on reasoning and produced no answer"
```

**Likely questions**
- *Why retry instead of raising `MAX_TOKENS`?* Every request would pay for the bigger ceiling. The retry costs only when it triggers.
- *Why an error instead of showing the reasoning?* A grounded answer has to carry citations from the context. Reasoning is neither grounded nor meant for the user.
- *Why did the old scorer mark a leaked-reasoning answer correct?* The reasoning text contained the numbers. The scorer was fooled by the bug, which is why the leak mattered.

---

## 5. Defending the numbers

**Idea.** Every figure needs a source file and a stated limit. [docs/DEFENDING_THE_NUMBERS.md](DEFENDING_THE_NUMBERS.md) is organised by the question a reviewer asks.

**Cost**
| | Value | Source |
|---|---|---|
| Mean per request, routed (what ships) | ≈ $0.000146 | `eval/capstone/after/report.md` |
| Mean per request, all on 120b | $0.000255 | `eval/week11/cost/cost_report.md` |
| Routing saved | **−45%** mean, same key-fact (40/42 both arms) | same file |
| Where the money goes | `generate` ≈ 100%; retrieve, rerank, checks $0 | span table of any trace |

Prices are **list prices** in `GROQ_PRICES`, not an invoice. The trade-off was real: strict score fell 36 → 32 under routing.

**Accuracy: report three numbers, never one blended percentage**, because they fail differently:
1. Answerable, key fact right: **40/42**.
2. Should-refuse, actually refused (7 unanswerable + 4 off-topic): **11/11**. A wrong answer here is a hallucination, the most dangerous failure.
3. Citations valid: **41/41**, which means *well-formed*, not *true*.

**What happens when it's wrong**

| Failure | User sees | Caught by |
|---|---|---|
| Nothing relevant retrieved | fixed refusal sentence, no model call | `threshold_gate` |
| Model says card lacks it | fixed refusal sentence | prompt rule 3, `refused_by: prompt_guard` |
| Dairy-free request answered with dairy | "I can't confirm a dairy-free swap…" | `src/dietary_guard.py` |
| Strong model down or capped | cheap model answers once | `generate_fallback` span |
| Model out of tokens while reasoning | one retry, else an error | `src/generate.py` |
| A past complaint | find the trace | `scripts/find_trace.py`, `GET /traces` |
| A confirmed failure | promote to a permanent test | `scripts/promote_trace.py` |

**Not caught:** a wrong answer that cites a real chunk and passes the dairy wording check; an ambiguous question answered from a guess instead of a clarifying question.

**Likely questions**
- *Accuracy went 41 → 40. Did the work fail?* No. It removed defects (cut-offs 2 → 0, foreign context 13 → 0). Accuracy is unchanged within noise at n = 42. Claiming a gain or a loss would both be wrong.
- *Why score refusals separately?* Blending them hides hallucination.
- *Is 40/42 meaningful?* One question is ~2 points. Treat differences under ~5 points as noise.
- *Why should I believe your demo?* The failure was found by the eval, not chosen. The `before` run is saved with its traces, so any quoted answer opens by trace id.

---

## 6. Known weak spots

**Idea.** State your own weaknesses, with evidence, ordered by how soon they would hurt. [docs/KNOWN_WEAK_SPOTS.md](KNOWN_WEAK_SPOTS.md) has 10:

| # | Weak spot | Status |
|---|---|---|
| 1 | Throughput ~6 req/min (8,000 tokens/min cap) | Open |
| 2 | Ambiguous questions guessed or refused, never clarified (`AMB-kcal`) | Open |
| 3 | Terse answers drop details (strict 35 vs key-fact 40) | Open, accepted for −45% cost |
| 4 | Citation check proves existence, not support | Open |
| 5 | Dairy guard is a wording heuristic, dairy only | Open |
| 6 | Index can diverge from cards on disk | **Fixed for detection** (`doctor`) |
| 7 | Reasoning ate the token budget | **Fixed** (retry, summed usage) |
| 8 | Metric is mine and small (42 + 11) | Open |
| 9 | Trace log is one JSONL file read whole | Open, not urgent |
| 10 | Outputs not deterministic even at temp 0 | Accepted |

**Look like weak spots but are not:** "retrieval misses 3 of 26" (only first stage does; shipped path with rerank gets 26/26), and "latency improved 8.3 s → 1.1 s" (pacing, not the app).

**Likely questions**
- *Which one breaks first?* #1. A request uses ~1.3k tokens against 8,000/min.
- *Why is #10 accepted?* `R005-fish-sauce-sub` differs between runs with no change touching it. So compare runs by counts, not single questions, and re-run before believing a one-question change.

---

## 7. Packaging and the fresh-eyes test

**Idea.** A project is shipped only when someone who did not write it can run it from the guide alone.

**In this repo.** [README.md](../README.md) now starts with a quick start (the old Weeks 1–5 write-up is kept below it).

**Method.** Copy the project without `.venv`, `.chroma`, `.env`, `traces/`, `eval/capstone`; new venv; follow only the README.

| README step | Outcome |
|---|---|
| venv + `pip install -r requirements.txt` | worked on 2nd try (first timed out on a wheel, my network) |
| `doctor` before `setup` | failed with "Collection does not exist … fix: python main.py setup", the message a stranger needs |
| `setup` | indexed 38 + 42 chunks, doctor all ok |
| `ask "How much heavy cream…"` | cited answer, trace id, span table, `$0.000137` |
| `test`, `eval --offline` | ran with no key |

**Caveats to say plainly:**
1. I am **not a stranger**. I wrote the README. This proves the commands work in a clean directory, not that the prose reads clearly. Hand it to someone who has not seen the project.
2. The copy was taken before my last two edits (23 tests and 23/26 retrieval then; 25 tests and 26/26 now).
3. It used my `.env` key.
4. Windows only. macOS, Linux and Docker were not tried.

---

## 8. The four-part demo

`python main.py demo` → [scripts/capstone_demo.py](../scripts/capstone_demo.py).

| Part | Shows | Talking point |
|---|---|---|
| 1 · A real run | one live question, router choice, span table with time and cost | `generate` is almost all the time and cost |
| 2 · A real failure | the 2 cut-off answers and 13 exposures from the **before** run, then the tests that replay them | found by the eval, not hand-picked |
| 3 · A number that improved | `--compare before after` | defects fixed; accuracy **not** claimed as improved; latency is pacing |
| 4 · What's next | answers still failing, plus open weak spots | `R005-fish-sauce-sub`, `AMB-kcal`, throughput |

Part 3 also points back to week 11's −45% cost, which is the genuine improvement number.

**Honest limit.** Parts 2, 3, 4 and offline part 1 were run. Live part 1 was covered by `main.py ask` and the demo's live path itself was not run end to end.

---

## 9. What breaks at 10×

Unchanged from week 11, now with a measurement behind #1 ([eval/week11/ten_x_plan.md](../eval/week11/ten_x_plan.md)): rate limits first (8,000 tokens/min ≈ 6 req/min, measured from response headers), then cost, tail latency, trace storage.

**Likely question:** *Why not CPU first?* Every request is one call to a capped provider.

---

## 10. Honest limits (say these before they are asked)

1. **Accuracy did not improve** (41 → 40, within noise). The gains are defects removed.
2. The latency "improvement" is **eval pacing**, not the app.
3. The eval set is **small** (42 + 11); one question ≈ 2 points; the scorer is mine and checks only the first gold number.
4. "Citations valid" means well-formed, not supported.
5. Two of this week's bugs were in **my own eval** (latency pacing, narrow citation check, wrong retrieval path).
6. Fresh-eyes test was done by **me**, on Windows only, before the last two edits.
7. **Not run this week:** `ui`, `ask --agent`, Docker path, live `demo` part 1 end to end.
8. `main.py setup` **dropped and rebuilt** `.chroma`; the stray document's source file was gone, so it could not be re-ingested anyway.
9. Open weak spots: ambiguity handling, terse answers, citation support, throughput.
10. Prices are list prices, not billed amounts.

---

## 11. Quick reference: files

| Area | Files |
|---|---|
| Entry point | `main.py` |
| Index health | `src/doctor.py` |
| Full eval | `src/capstone_eval.py`, `eval/capstone/{before,after}/`, `eval/capstone/compare_before_vs_after.md` |
| Fixes | `src/generate.py` (retry, `reasoning_only`), `src/scoring.py` (number words), `src/tracing.py` (`truncation_retry`) |
| Tests | `tests/test_capstone.py` (14), `eval/week11/` (11) |
| Packaging | `README.md`, `docs/KNOWN_WEAK_SPOTS.md`, `docs/DEFENDING_THE_NUMBERS.md` |
| Demo & write-up | `scripts/capstone_demo.py`, `WEEK12_IMPLEMENTATION_AND_LEARNING_GUIDE.md` |
