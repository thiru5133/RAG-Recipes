# Recipe RAG — an answer desk for six recipe cards

Ask a cooking question; get a **short answer that cites the recipe card it came from**, or an honest
"I cannot answer that from the provided recipe cards". Built to be *measured*: every answer leaves a trace
(per-step time and cost), a full eval suite checks the whole app, and the known weak spots are written down.

- **Vector DB:** ChromaDB (local, persistent) · **Embeddings:** all-MiniLM-L6-v2 (local ONNX, free)
- **LLM:** Groq `openai/gpt-oss-120b` for risky questions, `gpt-oss-20b` for single-fact lookups (free tier)
- **Interfaces:** CLI, HTTP API (FastAPI), Streamlit UI — all behind one entry point, `main.py`

## Quick start (about 5 minutes, Python 3.11+)

```bash
python -m venv .venv
.venv\Scripts\activate                 # Windows.  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                    # Windows: copy .env.example .env   then paste a free Groq key
                                        # (https://console.groq.com/keys) after GROQ_API_KEY=
python main.py setup                    # builds the index from data/recipes, then runs the doctor
python main.py ask "How much heavy cream does the paneer butter masala need?"
```

Expected: a one-sentence answer with a citation like `[R001-B01 | R001]`, then the trace id, the model that was
chosen, and a per-step table (retrieve, rerank, generate, ...) with milliseconds and dollars. The first run
downloads the embedding model (~80 MB) once. If anything is off, `python main.py doctor` says what and how to fix it.

## Everything you can run

| Command | What it does | Needs key? |
| --- | --- | --- |
| `python main.py doctor` | checks recipe cards, key, and that the index holds exactly the cards on disk | no |
| `python main.py setup` | drops and rebuilds the index from `data/recipes/` | no |
| `python main.py ask "..."` | one question; `--agent` uses the tool-using agent instead of RAG | yes |
| `python main.py serve` | HTTP API + built React Web UI at http://127.0.0.1:8000/ and Swagger docs at `/docs` | yes (to answer) |
| `python main.py ui` | Streamlit UI at http://localhost:8501 | yes (to answer) |
| `python main.py test` | all unit tests (offline) | no |
| `python main.py eval --offline` | tests + index integrity + retrieval Hit@5 (offline) | no |
| `python main.py eval --tag mine` | the **full eval**: the above plus 53 live questions, written to `eval/capstone/mine/report.md` (about 11 min: paced at 5 requests/min because the free tier allows 8,000 tokens/min per model) | yes |
| `python main.py demo` | the four-part demo (`--offline` needs no key) | yes / no |

## If something goes wrong

| Symptom | Cause | Fix |
| --- | --- | --- |
| `doctor` says the index has recipes "not on disk" | the Streamlit upload or `ingest.py --append` added a document that is not in `data/recipes/` | `python main.py setup` |
| `retrieval failed ... Build the index first` | no index yet | `python main.py setup` |
| `GROQ_API_KEY is not set` | `.env` missing or key blank | `.env` must contain `GROQ_API_KEY=...` |
| answers are slow or `429` appears in a trace | free tier: 8,000 tokens/min per model, about 6 requests/min; 200k tokens/day on the 120b model | wait, or lower `--rpm` in the eval; a failed strong-model call falls back to the cheap model and the trace says so |
| a dairy-free question comes back with a "can't confirm" message | the dairy guard withheld an answer that recommended dairy (the original is kept in the trace) | working as designed; see `docs/KNOWN_WEAK_SPOTS.md` |

## What to read next

- `eval/capstone/after/report.md` — the latest full-eval report (what passed, everything that went wrong)
- `docs/KNOWN_WEAK_SPOTS.md` — where this app is weak, with the evidence for each
- `docs/DEFENDING_THE_NUMBERS.md` — cost, accuracy and "what happens when it is wrong", with the sources
- `docs/WEEK12_DEMO_SCRIPT.md` — step-by-step live demo & Q&A script for the Week 12 mentor / AI Summit review
- `WEEK12_IMPLEMENTATION_AND_LEARNING_GUIDE.md` — how the capstone was built and what each piece teaches
- `WEEK11.md` — tracing, the cost experiment, the dairy-free failure turned into a test

Docker: `docker compose up serve` starts `main.py serve` on port 8000, `docker compose run --rm eval` runs `main.py eval --offline`, and `docker compose run --rm rag` runs the Weeks 1–5 `results.md` pipeline. The local virtual-environment path above is the primary quick-start path.

## Layout

| Path | What it is |
| --- | --- |
| `data/recipes/` | the 6 recipe cards (markdown, front matter + ingredient and nutrition tables) |
| `src/loader.py` | parses cards into titled sections, classifying each as table or prose |
| `src/chunking.py` | **strategy A** `chunk_basic`, **strategy B** `chunk_structured`, and the shared metadata builder |
| `src/store.py` | ChromaDB collections, `where` filtering, cosine scores |
| `src/evaluate.py` | Hit-in-Top-K and the stricter answer-present check |
| `src/generate.py` | Groq call with a citation-enforcing prompt, versioned and hashed for replay |
| `src/guardrails.py` | score threshold, refusal detection, citation verification |
| `src/tracing.py` | builds a trace record and appends it to `traces/traces.jsonl` |
| `eval/questions.py` | known-answer golden set (Q1–Q8 original, Q9+ extras) with gold recipe and section |
| `eval/unanswerable.py` | the 3 out-of-corpus questions |
| `eval/question_bank.py` | the wider bank used to collect traces: many phrasings, plus unanswerable and off-topic |
| `scripts/run_all.py` | regenerates `results.md` end to end |
| `scripts/run_week6.py` | one-command substitution eval: assertions, judge v1/v2, pass rate by mode |
| `eval/substitutions.py` | 27 mode-tagged substitution cases with frozen texts |
| `eval/week6/` | labels, judge prompts, prediction, agreement artefacts |
| `scripts/run_week7_race.py` | agent vs workflow race; writes `eval/week7/race.csv` |
| `src/agent/` | three tools, loop with four budgets, fixed workflow |
| `api.py` | one HTTP API over weeks 1-10 (`uvicorn api:app`) |
| `src/mcp_lite/`, `src/mcp_servers/`, `third_party/ingredient_db/` | week 9: MCP protocol, recipe server, ingredient server |
| `src/gateway/` | week 9 bonus: audit and scoped-token gateway |
| `src/multi/` | week 10: orchestrator and workers |
| `diff/strategy_b_and_metadata.diff` | the required code diff: strategy B + metadata fields |
| `results.md` | generated report |

## Error analysis (week 5)

Read **`WEEK5.md`** for what we did and how we fixed the hybrid gate. The assignment pages are `taxonomy.md` (ranked modes) and `notes.md` (20 sentences, replay, prediction).

```bash
python scripts/ingest.py
python scripts/collect_traces.py --n 120 --rpm 25
python scripts/read_traces.py
python scripts/week5_analysis.py
python scripts/replay_trace.py
```

## Evals (week 6)

Read **`WEEK6.md`** for the judge-validation protocol: blind labels, assertions vs one judged criterion, agreement before → after. Artefacts live in `eval/week6/`.

```bash
python scripts/run_week6.py
```

That command also uploads judge v1 and v2 to Langfuse when `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set in `.env`. Blank keys leave the eval local.

## Agents (week 7)

Read **`WEEK7.md`**. Race an agent loop against a three-step workflow on the same 10 adaptation requests.

```bash
python scripts/run_week7_agent.py --id W07
python scripts/run_week7_workflow.py --id W07
python scripts/run_week7_race.py
```

## Agents (week 8)

Read **`WEEK8.md`**. Score the path, not just the plate; attack the agent with a poisoned card; then close the top failure.

```bash
python scripts/run_week8.py --offline
python scripts/run_week8.py --phase trajectory
python scripts/run_week8.py --phase injection
python scripts/run_week8.py --phase after
```

## Agents (week 9)

Read **`WEEK9.md`**. The agent gets its tools from MCP servers listed in `config/mcp_servers.json`; the ingredient server was added with a config edit and zero agent changes.

```bash
python scripts/run_week9_agent.py "How many kcal in 100 g of paneer?"
python scripts/week9_evidence.py
python scripts/week9_capture_wire.py
python scripts/week9_gateway_demo.py
```

## Agents (week 10)

Single MCP agent vs a kitchen squad (planner, substitution worker, allergen worker, synthesis) on the same 10 cases, plus a failure-injection run.

```bash
python scripts/run_week10_race.py
python scripts/run_week10_race.py --only failure
python scripts/week10_report.py
```

## Run the API (all weeks)

One FastAPI app exposes every part of the project. Run it locally (not in Docker):

```bash
python -m venv .venv                 # first time only
.venv\Scripts\activate               # Windows. macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # first time only; put GROQ_API_KEY in .env
python scripts/ingest.py             # first time only; builds the Chroma index for /rag/ask
uvicorn api:app --reload --port 8000
```

Open http://127.0.0.1:8000/docs (Swagger UI) to try every endpoint.

| Endpoint | Covers | Model call |
| --- | --- | --- |
| `GET /health` | key and index status | no |
| `POST /rag/ask` | weeks 1-5: retrieval + guarded answer | yes |
| `POST /agent/ask` | weeks 7-8: three-tool agent, optional guards and injection test | yes |
| `GET /eval/week8` | week 8: saved baseline / after / injection results | no |
| `GET /mcp/tools` | week 9: tools discovered across MCP servers | no |
| `POST /mcp/ask` | week 9: MCP agent, `direct` or `gateway` config | yes |
| `POST /squad/ask` | week 10: planner + workers + synthesis | yes |

```bash
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/mcp/ask -H "Content-Type: application/json" \
  -d '{"question": "How many kcal in 100 g of paneer?"}'
```

Keep real keys in `.env` only, never in `.env.example`.

## The two strategies

**A — basic.** Fixed-size character windows (default 500 chars, 80 overlap) over
the flattened card. Blind to headings, tables and row boundaries.

**B — structure-aware.** Splits on section boundaries. Table sections are split
into row groups that re-emit the recipe title, the section heading and the table
header row with every group, so an ingredient row is never orphaned. Prose is
packed into whole units — a numbered step or a paragraph is never cut in half.

The same ingredient row, under each strategy:

```
# Strategy B
Recipe: Paneer Butter Masala (R001) | Cuisine: Indian | Dietary: vegetarian, ... | Section: Ingredients
## Ingredients
| Ingredient | Quantity | Unit | Notes |
| --- | --- | --- | --- |
...
| Heavy cream | 60 | ml | stirred in at the end, off the heat |

# Strategy A
|
| Paneer | 400 | g | cut into 2 cm cubes |
...
| Heavy cream | 60 | ml | stirred in at the end, off the heat |
...
| Dried
```

The strategy A chunk has no header row, no section heading, no recipe title, and
ends mid-row. It contains the answer but nothing that ties it to the dish.

## Metadata

Every chunk in both collections carries `source_file`, `recipe_id`, `cuisine` and
`dietary_tags`, plus `chunk_id`, `recipe_title`, `section`, `sections_covered`,
`chunk_type` and `strategy`.

ChromaDB metadata values must be scalars, so `dietary_tags` is stored as a
display string *and* expanded into one boolean per tag (`tag_vegan`,
`tag_gluten_free`, …) so `where={"tag_vegan": True}` filtering works.

## Metrics

- **Hit-in-Top-5** (primary): a top-5 chunk from the correct recipe covering the
  correct section. Blind strategy-A windows straddle several sections and are
  credited for any they overlap — the generous reading, in A's favour.
- **Answer-in-Top-5** (secondary): the retrieved chunk from the correct recipe
  actually contains the answer text. A chunk can satisfy the primary metric while
  having had the answer row sliced off.