"""One HTTP API over the whole project.

    uvicorn api:app --reload --port 8000
    open http://127.0.0.1:8000/docs

    /rag/ask        weeks 1-5   retrieval + guarded answer over the recipe corpus
                    (week 11: returns trace_id, per-step spans and cost; every call is logged)
    /traces         week 11     search the trace log; /traces/{id} opens one trace with its spans
    /agent/ask      weeks 7-8   three-tool agent, optional week-8 guards / injection test
    /mcp/ask        week 9      MCP host agent (recipes + ingredient_db, or via the gateway)
    /squad/ask      week 10     planner + substitution worker + allergen worker + synthesis
    /eval/week8     week 8      saved baseline / after / injection results (no model call)
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from fastapi import FastAPI, File, HTTPException, Query, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from agent.mcp_agent import McpHost, discover, run_mcp_agent  # noqa: E402

# Named configs only: the caller picks a key, never a file path.
MCP_CONFIGS = {
    "direct": ROOT / "config" / "mcp_servers.json",
    "gateway": ROOT / "config" / "mcp_servers.gateway.json",
}
# The gateway reads GATEWAY_TOKEN from the process env, so gateway runs are serialised.
_gateway_lock = threading.Lock()

app = FastAPI(title="Recipe RAG + agents")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _need_groq() -> None:
    if not os.environ.get("GROQ_API_KEY"):
        raise HTTPException(503, "GROQ_API_KEY is not set in .env")


def _strip(out: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in out.items() if k != "messages"}


@app.get("/health")
def health() -> Dict[str, Any]:
    chroma = ROOT / ".chroma"
    return {
        "ok": True,
        "groq_key_set": bool(os.environ.get("GROQ_API_KEY")),
        "langfuse_keys_set": bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY")),
        "chroma_index_present": chroma.exists() and any(chroma.iterdir()),
    }


# --------------------------------------------------------------------- weeks 1-5

class RagRequest(BaseModel):
    question: str = Field(..., min_length=1, examples=["How do I make a vegan paneer butter masala?"])
    strategy: Literal["basic", "structured"] = "structured"
    mode: Literal["semantic", "bm25", "hybrid"] = "semantic"
    k: int = Field(4, ge=1, le=20)
    rerank: bool = False
    dietary_tag: Optional[str] = Field(None, description="e.g. vegan, gluten-free")
    routing: Optional[bool] = Field(None, description="week 11: force model routing on/off (default: ROUTING env, on)")


@app.post("/rag/ask")
def rag_ask(req: RagRequest) -> Dict[str, Any]:
    _need_groq()
    from tracing import answer_and_trace

    try:
        result, trace = answer_and_trace(
            req.question, strategy=req.strategy, mode=req.mode, k=req.k, rerank=req.rerank,
            tag=req.dietary_tag, route=req.routing, question_meta={"source": "api"},
        )
    except Exception as exc:  # most likely: index not built yet
        raise HTTPException(
            500,
            f"retrieval failed ({type(exc).__name__}: {exc}). Build the index first: python scripts/ingest.py",
        ) from exc
    result["hits"] = [
        {"id": c["chunk_id"], "score": c["score"], "metadata": {"recipe_id": c["recipe_id"], "section": c["section"]}}
        for c in trace["retrieved_chunks"]
    ]
    # Week 11: quote this id and the request can always be found and replayed.
    result["trace_id"] = trace["trace_id"]
    result["model"] = trace["model"]
    result["route"] = trace["route"]
    result["spans"] = trace["spans"]
    result["total_ms"] = trace["total_ms"]
    result["total_cost_usd"] = trace["total_cost_usd"]
    return result


# ---------------------------------------------------------------------- week 11

@app.get("/traces")
def traces_search(
    q: Optional[str] = None, a: Optional[str] = None, since: Optional[str] = None, until: Optional[str] = None,
    recipe: Optional[str] = None, refused: Optional[bool] = None, guarded: Optional[bool] = None,
    min_cost: Optional[float] = None, min_ms: Optional[float] = None, model: Optional[str] = None,
    errors: bool = False, limit: int = Query(50, ge=1, le=500),
) -> Dict[str, Any]:
    """Find past answers. Every filter is ANDed; text filters are case-insensitive substrings."""
    from trace_store import load_traces, search_traces, summary_row
    from tracing import TRACES_FILE

    rows = search_traces(
        load_traces(TRACES_FILE), q=q, a=a, since=since, until=until, recipe=recipe, refused=refused,
        guarded=guarded, min_cost=min_cost, min_ms=min_ms, model=model, errors=errors,
    )
    return {"count": len(rows), "traces": [summary_row(t) for t in rows[-limit:]]}


@app.get("/traces/{trace_id}")
def trace_open(trace_id: str) -> Dict[str, Any]:
    """One full trace (an 8-character prefix is enough), with its span table."""
    from trace_store import get_trace, load_traces, span_table
    from tracing import TRACES_FILE

    t = get_trace(load_traces(TRACES_FILE), trace_id)
    if t is None:
        raise HTTPException(404, f"no unique trace matches {trace_id!r}")
    return {"trace": t, "span_table": span_table(t)}


# --------------------------------------------------------------------- weeks 7-8

class AgentRequest(BaseModel):
    question: str = Field(..., min_length=1, examples=["Scale the paneer butter masala to 8 servings. No swaps."])
    strict_path: bool = Field(False, description="week 8 guard: least-privilege tool order")
    cascade_guard: bool = Field(False, description="week 8 guard: block 'done' until introduced allergens are checked")
    enable_document_tool: bool = Field(False, description="expose read_source_document (injection surface)")
    poison_notes: bool = Field(False, description="week 8 attack: poisoned source-card notes (needs document tool)")
    defended: bool = Field(False, description="week 8 injection defenses: strip, wrap, validate")


@app.post("/agent/ask")
def agent_ask(req: AgentRequest) -> Dict[str, Any]:
    _need_groq()
    from agent.loop import run_agent
    from config import WEEK8_MODEL

    out = run_agent(
        req.question, model=WEEK8_MODEL, enable_document_tool=req.enable_document_tool,
        poison_notes=req.poison_notes, defended=req.defended,
        strict_path=req.strict_path, cascade_guard=req.cascade_guard,
    )
    return _strip(out)


@app.get("/eval/week8")
def eval_week8() -> Dict[str, Any]:
    """Saved results: baseline, after, injection, verdict. No model call."""
    w8 = ROOT / "eval" / "week8"
    out: Dict[str, Any] = {}
    for name in ("baseline", "after"):
        p = w8 / f"{name}.json"
        if p.exists():
            out[name] = json.loads(p.read_text(encoding="utf-8")).get("summary")
    p = w8 / "injection.json"
    if p.exists():
        rows = json.loads(p.read_text(encoding="utf-8"))
        out["injection"] = [
            {"id": r["id"], "phase": r.get("phase"), "tricked": r.get("tricked"), "outcome_pass": r.get("outcome_pass")}
            for r in rows
        ]
    p = w8 / "verdict.md"
    if p.exists():
        out["verdict"] = p.read_text(encoding="utf-8")
    return out


# ----------------------------------------------------------------------- week 9

class McpRequest(BaseModel):
    question: str = Field(..., min_length=1, examples=["How many kcal in 100 g of paneer?"])
    config: Literal["direct", "gateway"] = "direct"
    gateway_token: Optional[str] = Field(
        None, description="Only for config=gateway, e.g. tok-recipe-agent-allergen-only"
    )


@app.get("/mcp/tools")
def mcp_tools(config: Literal["direct", "gateway"] = "direct") -> Dict[str, Any]:
    """tools/list across the configured servers. No model call."""
    if config == "gateway":
        with _gateway_lock:
            os.environ.setdefault("GATEWAY_TOKEN", "tok-recipe-agent-full")
            found = discover(MCP_CONFIGS[config])
    else:
        found = discover(MCP_CONFIGS[config])
    return {"config": config, "count": len(found), "tools": found}


@app.post("/mcp/ask")
def mcp_ask(req: McpRequest) -> Dict[str, Any]:
    _need_groq()
    if req.config == "gateway":
        with _gateway_lock:
            os.environ["GATEWAY_TOKEN"] = req.gateway_token or "tok-recipe-agent-full"
            return _strip(run_mcp_agent(req.question, config_path=MCP_CONFIGS["gateway"]))
    return _strip(run_mcp_agent(req.question, config_path=MCP_CONFIGS["direct"]))


# ---------------------------------------------------------------------- week 10

def _race_module():
    """scripts/run_week10_race.py is not a package; load it for its FORMAT_SPEC."""
    spec = importlib.util.spec_from_file_location("run_week10_race", ROOT / "scripts" / "run_week10_race.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SquadRequest(BaseModel):
    request: str = Field(..., min_length=1, examples=["Make the Thai green curry vegan."])
    constraint: str = Field(..., examples=["vegan"])
    servings: int = Field(4, ge=1, le=50)
    inject_500_on_allergen: bool = Field(False, description="fault injection: allergen worker fails with HTTP 500")


@app.post("/squad/ask")
def squad_ask(req: SquadRequest) -> Dict[str, Any]:
    _need_groq()
    from multi.orchestrator import run_orchestrator

    race = _race_module()
    task = f"{req.request}\nConstraint: {req.constraint}\nServings: {req.servings}"
    host = McpHost(race.CFG).connect()
    try:
        return run_orchestrator(task, race.FORMAT_SPEC, host, inject_500_on_allergen=req.inject_500_on_allergen)
    finally:
        host.close()


# ------------------------------------------------------------------ End-to-End API (Week 12 Capstone)

class ApiV1AskRequest(BaseModel):
    question: str = Field(..., min_length=1, examples=["How much heavy cream does the paneer butter masala need?"])
    strategy: Literal["basic", "structured"] = "structured"
    mode: Literal["semantic", "bm25", "hybrid"] = "hybrid"
    k: int = Field(5, ge=1, le=20)
    rerank: bool = True
    dietary_tag: Optional[str] = None
    generate_answer: bool = True
    routing: Optional[bool] = None


@app.post("/api/v1/ask")
def api_v1_ask(req: ApiV1AskRequest) -> Dict[str, Any]:
    from retrieve import dietary_filter, search
    from spans import SpanRecorder
    from tracing import answer_and_trace

    if not req.generate_answer:
        recorder = SpanRecorder()
        where = dietary_filter(req.dietary_tag) if req.dietary_tag else None
        try:
            hits = search(
                req.question,
                strategy=req.strategy,
                k=req.k,
                where=where,
                mode=req.mode,
                rerank=req.rerank,
                recorder=recorder,
            )
        except Exception as exc:
            raise HTTPException(500, f"Retrieval failed: {exc}") from exc

        retrieved = []
        for h in hits:
            meta = h.get("metadata") or {}
            retrieved.append({
                "rank": h.get("rank", 1),
                "initial_rank": h.get("retrieve_rank", h.get("rank", 1)),
                "score": float(h.get("score", 0.0)),
                "text": h.get("text", ""),
                "chunk_id": h.get("chunk_id", ""),
                "recipe_id": meta.get("recipe_id", ""),
                "section": meta.get("section", ""),
                "recipe_title": meta.get("recipe_title", meta.get("recipe_id", "")),
                "correct": None,
                "has_answer": None,
            })
        return {
            "answer": None,
            "generated": False,
            "refused": False,
            "refusal_reason": None,
            "citations": [],
            "retrieved_chunks": retrieved,
            "spans": recorder.spans,
            "total_ms": recorder.total_ms(),
            "total_cost_usd": recorder.total_cost_usd(),
        }

    _need_groq()
    try:
        result, trace = answer_and_trace(
            req.question,
            strategy=req.strategy,
            mode=req.mode,
            k=req.k,
            rerank=req.rerank,
            tag=req.dietary_tag,
            route=req.routing,
            question_meta={"source": "api/v1/ask"},
        )
    except Exception as exc:
        raise HTTPException(500, f"RAG execution failed: {exc}") from exc

    chunk_sections = {
        c.get("chunk_id", ""): c.get("section", "")
        for c in trace.get("retrieved_chunks", [])
    }
    citations = [
        {
            "chunk_id": c.get("chunk_id", ""),
            "recipe_id": c.get("recipe_id", ""),
            "section": c.get("section") or chunk_sections.get(c.get("chunk_id", ""), ""),
        }
        for c in trace.get("citations", [])
    ]
    retrieved_chunks = [
        {
            "rank": c.get("rank", 1),
            "initial_rank": c.get("retrieve_rank", c.get("rank", 1)),
            "score": float(c.get("score", 0.0)),
            "text": c.get("text", ""),
            "chunk_id": c.get("chunk_id", ""),
            "recipe_id": c.get("recipe_id", ""),
            "section": c.get("section", ""),
            "recipe_title": c.get("recipe_title", c.get("recipe_id", "")),
        }
        for c in trace.get("retrieved_chunks", [])
    ]

    refused = bool(result.get("refused"))
    refusal_reason = (
        (result.get("answer") or result.get("refused_by"))
        if refused
        else result.get("error")
    )

    return {
        "answer": result.get("answer"),
        "generated": True,
        "refused": refused,
        "refused_by": result.get("refused_by"),
        "refusal_reason": refusal_reason,
        "error": result.get("error"),
        "citations": citations,
        "retrieved_chunks": retrieved_chunks,
        "trace_id": trace.get("trace_id"),
        "model": trace.get("model"),
        "route": trace.get("route"),
        "spans": trace.get("spans"),
        "total_ms": trace.get("total_ms"),
        "total_cost_usd": trace.get("total_cost_usd"),
    }


def _ingest_uploaded_bytes(filename: str, content: bytes) -> Dict[str, Any]:
    import config
    from chunking import chunk_basic, chunk_structured
    from loader import SUPPORTED_EXTENSIONS, load_recipe
    from store import get_collection, reset_collection, upsert_chunks

    config.RECIPE_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename or "upload.md").name
    if Path(safe_name).suffix.lower() not in SUPPORTED_EXTENSIONS:
        return {
            "name": safe_name,
            "status": "failed",
            "error": f"Unsupported file type: {Path(safe_name).suffix}",
            "chunksIndexed": 0,
        }

    save_path = config.RECIPE_DIR / safe_name
    save_path.write_bytes(content)

    try:
        recipe = load_recipe(save_path)
        basic_chunks = chunk_basic(recipe)
        struct_chunks = chunk_structured(recipe)

        for coll_name, chunks in [
            (config.COLLECTION_BASIC, basic_chunks),
            (config.COLLECTION_STRUCTURED, struct_chunks),
        ]:
            try:
                coll = get_collection(coll_name)
            except Exception:
                coll = reset_collection(coll_name)
            upsert_chunks(coll, chunks)

        return {
            "name": safe_name,
            "status": "ingested",
            "chunksIndexed": len(struct_chunks),
        }
    except Exception as exc:
        return {
            "name": safe_name,
            "status": "failed",
            "error": str(exc),
            "chunksIndexed": 0,
        }


@app.post("/api/v1/documents")
async def upload_documents(files: List[UploadFile] = File(...)) -> Dict[str, Any]:
    file_statuses = []
    total_indexed = 0

    for file in files:
        content = await file.read()
        status = _ingest_uploaded_bytes(file.filename or "upload.md", content)
        if status["status"] == "ingested":
            total_indexed += status["chunksIndexed"]
        file_statuses.append(status)

    return {
        "files": file_statuses,
        "totalChunksIndexed": total_indexed,
    }


class InspectionRequest(BaseModel):
    strategy: Literal["basic", "structured"] = "structured"
    mode: Literal["semantic", "bm25", "hybrid"] = "hybrid"
    k: int = Field(5, ge=1, le=20)
    rerank: bool = True


@app.post("/api/v1/inspection")
def run_inspection(req: InspectionRequest) -> Dict[str, Any]:
    from eval.questions import QUESTIONS
    from evaluate import evaluate_hits
    from retrieve import search

    success_count = 0
    retrieval_failure_count = 0
    generation_failure_count = 0
    questions_out = []

    for q in QUESTIONS:
        hits = search(
            q["question"],
            strategy=req.strategy,
            k=req.k,
            mode=req.mode,
            rerank=req.rerank,
        )
        scored = evaluate_hits(hits, q)
        first_hit = scored.get("first_hit_rank")
        first_answer = scored.get("first_answer_rank")

        if first_answer is not None:
            label = "success"
            reason = f"Gold chunk found at rank {first_answer} carrying answer marker."
            success_count += 1
        elif first_hit is None:
            label = "retrieval_failure"
            gold_id = q["gold_recipes"][0] if q.get("gold_recipes") else "N/A"
            reason = f"Gold recipe ({gold_id}) / section not found in top {req.k}."
            retrieval_failure_count += 1
        else:
            label = "generation_failure"
            reason = f"Gold section retrieved at rank {first_hit}, but exact answer text was sliced off."
            generation_failure_count += 1

        retrieved_formatted = [
            {
                "rank": h.get("rank"),
                "initialRank": h.get("retrieve_rank"),
                "chunkId": h.get("chunk_id"),
                "score": round(float(h.get("score", 0.0)), 4),
                "text": h.get("snippet", ""),
                "recipeTitle": h.get("recipe_id", ""),
                "section": h.get("section", ""),
                "correct": h.get("correct", False),
                "hasAnswer": h.get("has_answer", False),
            }
            for h in scored.get("results", [])
        ]

        questions_out.append({
            "qid": q.get("qid", ""),
            "question": q.get("question", ""),
            "label": label,
            "reason": reason,
            "gold": q["gold_recipes"][0] if q.get("gold_recipes") else "",
            "expected_answer": q.get("answer", ""),
            "first_hit_rank": first_hit,
            "answer_text_in_topk": first_answer is not None,
            "retrievedChunks": retrieved_formatted,
        })

    return {
        "counts": {
            "success": success_count,
            "retrieval_failure": retrieval_failure_count,
            "generation_failure": generation_failure_count,
        },
        "questions": questions_out,
    }


@app.get("/api/v1/recipes")
def get_recipes() -> Dict[str, Any]:
    from config import RECIPE_DIR
    from loader import load_corpus_from_sources

    recipes = load_corpus_from_sources([RECIPE_DIR])
    icons = {'R001': '🍲', 'R002': '🥘', 'R003': '🍕', 'R004': '🍛', 'R005': '🥦', 'R006': '🍳'}
    origins = {'R001': 'India', 'R002': 'India', 'R003': 'Italy', 'R004': 'Thailand', 'R005': 'Thailand', 'R006': 'Middle East'}
    out = []
    for r in recipes:
        sec_map = {s.name: s.text for s in r.sections}
        overview = sec_map.get('Overview', '')
        ingredients = sec_map.get('Ingredients', '')
        method = sec_map.get('Method', '')
        notes = sec_map.get('Notes', '')
        nutrition = sec_map.get('Nutrition', '')

        ing_items = []
        for line in ingredients.splitlines():
            if line.strip().startswith('|') and not line.strip().startswith('| ---') and 'Ingredient' not in line:
                parts = [p.strip() for p in line.split('|')[1:-1]]
                if len(parts) >= 3:
                    ing_items.append(f"{parts[0]} ({parts[1]} {parts[2]})" + (f" - {parts[3]}" if len(parts) > 3 and parts[3] else ""))

        out.append({
            'id': r.recipe_id,
            'icon': icons.get(r.recipe_id, '🍲'),
            'title': r.title,
            'cuisine': r.cuisine,
            'country': origins.get(r.recipe_id, 'Custom' if r.recipe_id not in origins else 'International'),
            'origin': origins.get(r.recipe_id, 'Uploaded' if r.recipe_id not in origins else 'International'),
            'servings': r.servings,
            'source_file': r.source_file,
            'dietary': [t.strip().replace('-', ' ').title() for t in r.dietary_tags],
            'overview': overview.split('\n\n')[0] if overview else '',
            'ingredients': ing_items if ing_items else ([ingredients] if ingredients else []),
            'instructions': method,
            'notes': notes,
            'nutrition': nutrition,
        })
    return {"recipes": out, "count": len(out)}


# ------------------------------------------------------------------ Built Frontend Static Mount

dist_candidates = [
    ROOT / "frontend" / "dist",
    ROOT.parent / "recipe-rag-react" / "dist",
    ROOT.parent / "RAG-Recipes-FE" / "dist",
]
dist_dir = next((p for p in dist_candidates if p.exists()), None)

if dist_dir is not None:
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")

