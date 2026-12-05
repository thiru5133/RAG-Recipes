# Week 12 Reviewer Demonstration Script — Pantry-to-Plate Assistant (Track B)

Use this script for the **Friday Mentor Review** and **Week 12 AI Summit** presentation. Every command, URL, and number below was verified in this repo.

---

## Before You Start (30 seconds)

Run from `RAG-Recipes-BE` (with `.venv` activated):

```powershell
.venv\Scripts\activate
python main.py doctor
```

Expected output: all 4 checks `[ok]` (`6 cards in data\recipes`, `GROQ_API_KEY: set`, `recipes_basic: 38 chunks`, `recipes_structured: 42 chunks`, `ready`).

---

## 5-Minute Live Demo Flow (Maps 1-to-1 to the Mentor Checklist)

### 1. Single Starting Point + End-to-End App (`1 min`)

> **What you prove:** Everything from Weeks 1–11 runs from one entry point (`main.py`), both in the CLI and in the browser.

1. Show the single entry point options:
   ```powershell
   python main.py --help
   ```
2. Run a live RAG query with full routing, retrieval, rerank, guardrails, and span tracing:
   ```powershell
   python main.py ask "How much heavy cream does the paneer butter masala need?"
   ```
   **Point out in output:**
   - Grounded answer with citation `[chunk_id: R001-B01 | recipe_id: R001]`.
   - Model router picked `openai/gpt-oss-20b` (`single-fact lookup`), not the expensive 120b model.
   - Span table proves `retrieve` + `rerank` + `citation_check` + `dietary_guard` cost `$0.000000`, and `generate` is ~100% of time and cost (`~$0.000137`).
3. *(Optional if reviewer asks about agents from Weeks 7–10)*:
   ```powershell
   python main.py ask --agent "Scale the paneer butter masala to 8 servings. No swaps."
   ```
4. Launch the full web application (FastAPI + React UI + Swagger Docs):
   ```powershell
   python main.py serve
   ```
   Open in browser:
   - **React Web UI (`Mise`):** `http://127.0.0.1:8000/`
     - **Chat (Weeks 1–5 + 11):** Click a sample question -> shows grounded answer, `[R001-B01 · Ingredients]` citation chips, collapsible **Evidence** chunks, and live Week 11 telemetry (`model`, `route`, `ms`, `$`, `trace`).
     - **Recipe Library:** Shows the 6 indexed recipe cards (`R001`–`R006`) + drag-and-drop upload (`/api/v1/documents`).
     - **Retrieval Settings Drawer:** Toggle Basic vs Structured chunking, Hybrid/Dense/BM25 search, Top K, dietary tag filter, and cross-encoder reranking.
     - **System & Flow -> Benchmark Inspection (Week 6):** Click **Run Inspection** to evaluate all **26 golden questions** live (`26/26` success under structured + semantic/hybrid + rerank).
     - **Agents & Traces (Weeks 7–11):**
       - **Trace Inspector (W11):** Search `traces.jsonl` and click any trace to see per-step span timings & costs.
       - **Tool Agent (W7–8):** Run the scaling/tool loop with `strict_path`, `cascade_guard`, and prompt-injection defense toggles.
       - **MCP Gateway (W9):** Inspect discovered MCP tools (`direct` vs `gateway` scoped tokens) and run MCP queries.
       - **Kitchen Squad (W10):** Run Planner + Substitution + Allergen + Synthesis with optional HTTP 500 fault injection.
   - **Swagger API Docs (Weeks 1–12):** `http://127.0.0.1:8000/docs` (raw OpenAPI playground for every endpoint).

---

### 2. A Real Failure Caught & Fixed — Not a Fake-Perfect Run (`1.5 min`)

> **What you prove:** You didn't cherry-pick a green demo; your full eval uncovered real seam bugs and you locked them down with regression tests.

Run:
```powershell
python main.py demo --part 2
```

**What to say as it runs:**
1. *"When I ran the full 53-question eval before touching anything (`eval/capstone/before/`), it exposed two real seam failures that unit tests alone never saw:"*
   - **Failure A — Reasoning ate the token budget:** `gpt-oss` spends `max_tokens` on hidden reasoning. At 400 tokens, `AMB-paste` and `AMB-kcal` cut off mid-thought (`finish_reason=length`), and the old code leaked raw reasoning as the answer. Worse, the old scorer marked `AMB-paste` *correct* because the numbers happened to appear inside the leaked reasoning!
     - **Fix (`src/generate.py`):** Automatic single retry at 1,200 tokens with usage summed (so cost stays honest), and reasoning-only outputs become an explicit error, never shown to the user.
   - **Failure B — Silent index drift:** `.chroma` held 254 stray chunks of `global_recipes_volume_2` that were not in `data/recipes/` (from an earlier upload). 13 of 53 answers had foreign chunks in context, and `AMB-kcal` answered from it.
     - **Fix (`src/doctor.py` + `main.py setup`):** `doctor` checks collection metadata against disk and prints the exact fix command.
2. Point out that `tests.test_capstone` (and `tests.test_api_v1`) now replay these failures offline (`python main.py test` runs **33 tests**, all passing).

---

### 3. A Number That Improved — and Honest Limits (`1.5 min`)

> **What you prove:** You measure accurately, know what improved vs. what is noise, and audit your own measurement tools.

Run:
```powershell
python main.py demo --part 3
```

**Key talking points (say the caveats before the reviewer asks!):**
- **What genuinely improved (`before` → `after` on the same 53 questions):**
  - Foreign-recipe exposure in context: **13 → 0**
  - Token-limit cut-offs: **2 → 0**
  - Citation validity: **40/42 (95%) → 41/41 (100%)**
  - Cost reduction from Week 11 model routing (`eval/week11/cost/cost_report.md`): **−45% mean cost/request** (`$0.000255` all-120b → `~$0.000146` routed), keeping key-fact accuracy at **40/42** on both arms.
- **What I do NOT claim as an improvement (honesty check):**
  - Key-fact accuracy moved **41/42 → 40/42** (within noise at n=42; `AMB-kcal` now properly refuses instead of guessing from a stray PDF).
  - Latency p50 dropped **8,336 ms → 1,126 ms**, which is **eval pacing**, not an app speedup: Groq's free tier caps each model at 8,000 tokens/min (~6 req/min), so the 30 rpm `before` run triggered silent SDK retries. Slowing the eval to 5 rpm showed the true idle latency.

---

### 4. Known Weak Spots & What's Next (`1 min`)

> **What you prove:** You know where the app breaks at 10× and what fails today.

Run:
```powershell
python main.py demo --part 4
```

Highlight the top 3 open weak spots (`docs/KNOWN_WEAK_SPOTS.md`):
1. **Throughput (~6 req/min):** 8,000 TPM rate cap breaks first at 10× (`eval/week11/ten_x_plan.md`).
2. **Ambiguity handling (`AMB-kcal`):** "How many calories per serving?" names no dish; right now it refuses rather than asking *"Which recipe do you mean?"*.
3. **Citation validity ≠ claim support:** Checking `[chunk_id | recipe_id]` proves the chunk was retrieved, not that it logically entails the claim (needs a claim-support judge on a sample).

---

## Stranger / Fresh-Eyes Verification

- Quick start in `README.md` walks from `python -m venv .venv` → `pip install -r requirements.txt` → `.env` → `python main.py setup` → `python main.py ask ...`.
- Verified offline suite for any machine without an API key:
  ```powershell
  python main.py eval --offline
  ```
  Runs **33 unit tests**, **index integrity check**, and **26/26 Hit@5 retrieval** (`answer text present 26/26` on the production rerank path).

---

## Rapid-Fire Reviewer Q&A Cheat Sheet

| Tough Question | Crisp Answer | Source File |
|---|---|---|
| *"How do you know your eval measures the real app?"* | `main.py ask`, `POST /rag/ask`, `POST /api/v1/ask`, and `main.py eval` all call the exact same `answer_and_trace()` function, and `eval` checks index integrity and uses production reranking. | `src/tracing.py`, `src/capstone_eval.py` |
| *"Why report 3 accuracy numbers instead of 1 score?"* | Blending answerable (40/42) with should-refuse (11/11) hides hallucinations—a wrong answer on an unanswerable question is far worse than a terse answer. | `docs/DEFENDING_THE_NUMBERS.md` |
| *"What happens when the model is wrong or attacked?"* | Cosine gate (<0.30) refuses before LLM; prompt guard refuses missing info; dairy guard withholds unsafe dairy swaps; fallback switches 120b→20b on error; `traces.jsonl` + `promote_trace.py` turn failures into regression tests. | `src/guardrails.py`, `src/dietary_guard.py` |
| *"Why retry on token truncation instead of setting `max_tokens=1200` everywhere?"* | Raising the ceiling everywhere inflates worst-case cost/rate-limit reservations on every call; retrying once only pays when reasoning actually hits the 400-token limit, and both calls' tokens are summed into the trace cost. | `src/generate.py` |
