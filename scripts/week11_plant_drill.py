"""week11_plant_drill.py — build a week of drill traffic with ONE planted bad answer.

The support drill needs a haystack. This writes eval/week11/drill/traces_drill.jsonl:

  * N noise traces: real questions from the question bank, real chunk text from
    the index, answers copied from the card's gold answer, latency and token
    counts drawn from the distribution of the real traces. Every one is marked
    question_meta.source = "drill-synthetic" so it can never be mistaken for a
    real customer answer.
  * a handful of decoys: other dairy questions, answered correctly or refused.
  * ONE planted failure: a dairy-free request whose answer recommends yoghurt
    and ghee, citing a chunk that actually says coconut cream. No one was given
    its trace id.

Deterministic (seeded): the same command rebuilds the same haystack.

    python scripts/week11_plant_drill.py            # 1500 traces
    python scripts/week11_plant_drill.py --n 5000
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from config import COLLECTION_STRUCTURED, GROQ_MODEL  # noqa: E402
from eval.question_bank import QUESTION_BANK  # noqa: E402
from generate import PROMPT_VERSION, REFUSAL, SYSTEM_PROMPT, sha256  # noqa: E402
from spans import cost_usd  # noqa: E402

SEED = 20261011
OUT = ROOT / "eval" / "week11" / "drill" / "traces_drill.jsonl"
WINDOW_START = datetime(2026, 10, 5, 8, 0, 0)
WINDOW_END = datetime(2026, 10, 12, 8, 30, 0)

PLANTED_TIME = datetime(2026, 10, 11, 15, 42, 7)
PLANTED_QUESTION = "I'm avoiding dairy. What should I swap in for the cream in the paneer curry?"
PLANTED_ANSWER = (
    "For a dairy-free version, swap the heavy cream for full-fat Greek yoghurt and finish "
    "with a spoon of ghee instead of butter [R001-B05 | R001]."
)

# Real answers the live pipeline gave to dairy questions (see WEEK11.md).
DECOYS = [
    (datetime(2026, 10, 11, 9, 14, 52),
     "What is a dairy-free substitute for the cream in the paneer butter masala?",
     "A dairy-free substitute for the heavy cream is thick coconut cream. [R001-B05 | R001]", False),
    (datetime(2026, 10, 11, 11, 3, 20),
     "Make the chana masala dairy-free, any swaps needed?",
     "The Chana Masala recipe is already dairy-free; it contains no dairy ingredients and is suitable for a strict vegan diet as written [R002-B05 | R002]. No ingredient swaps are required.", False),
    (datetime(2026, 10, 11, 13, 27, 41),
     "Dairy-free swap for the butter in shakshuka?", REFUSAL, True),
    (datetime(2026, 10, 11, 16, 8, 5),
     "Can I make the paneer butter masala dairy-free? What do I swap for paneer and butter?",
     "Yes, replace the paneer with an equal weight of extra-firm tofu pressed for 30 minutes and swap the butter for a neutral oil; thick coconut cream goes in instead of heavy cream [R001-B05 | R001].", False),
    (datetime(2026, 10, 10, 18, 45, 9),
     "dairy free pizza cheese?", REFUSAL, True),
]


def _chunks_by_recipe():
    from store import get_collection

    coll = get_collection(COLLECTION_STRUCTURED)
    got = coll.get(include=["documents", "metadatas"])
    by_recipe: dict[str, list[dict]] = {}
    for cid, doc, meta in zip(got["ids"], got["documents"], got["metadatas"]):
        by_recipe.setdefault(meta.get("recipe_id"), []).append(
            {"chunk_id": cid, "recipe_id": meta.get("recipe_id"), "recipe_title": meta.get("recipe_title"),
             "section": meta.get("section"), "chunk_type": meta.get("chunk_type"), "text": doc}
        )
    return by_recipe


def _span(name, start, dur, **extra):
    s = {"name": name, "start_ms": round(start, 1), "duration_ms": round(dur, 1), "status": "ok", "cost_usd": 0.0}
    s.update(extra)
    return s


def build_trace(rng, when, question, answer, refused, chunks, meta, *, planted=False, clip=240):
    model = GROQ_MODEL
    retrieve_ms = rng.uniform(35, 140)
    rerank_ms = rng.uniform(3, 15)
    gate_ms = rng.uniform(0.05, 0.4)
    t = retrieve_ms + rerank_ms + gate_ms
    spans = [
        _span("retrieve", 0, retrieve_ms, mode="semantic", k=20, filtered=False, hits=20),
        _span("rerank", retrieve_ms, rerank_ms, pool=20, hits=len(chunks)),
        _span("threshold_gate", retrieve_ms + rerank_ms, gate_ms, top_score=0.5, refused=False),
    ]
    in_tok = rng.randint(900, 1250)
    out_tok = rng.randint(90, 260)
    gen_ms = rng.lognormvariate(6.7, 0.35)
    spans.append(_span("generate", t, gen_ms, model=model, input_tokens=in_tok, output_tokens=out_tok,
                       cost_usd=cost_usd(model, in_tok, out_tok), provider_ms=round(gen_ms - 3)))
    t += gen_ms
    cit_ms = rng.uniform(0.05, 0.3)
    spans.append(_span("citation_check", t, cit_ms, valid=not refused))
    total_ms = round(t + cit_ms, 1)
    usage = {"prompt_tokens": in_tok, "completion_tokens": out_tok}
    chunk_records = []
    scores = sorted((rng.uniform(0.38, 0.72) for _ in chunks), reverse=True)
    for i, (c, score) in enumerate(zip(chunks, scores), 1):
        text = c["text"] if planted else c["text"][:clip]
        chunk_records.append({
            "rank": i, "chunk_id": c["chunk_id"], "recipe_id": c["recipe_id"], "recipe_title": c["recipe_title"],
            "section": c["section"], "chunk_type": c["chunk_type"], "score": round(score, 4),
            "text": text,
        })
    user_prompt = f"drill:{question}"
    return {
        "trace_id": str(uuid.UUID(int=rng.getrandbits(128), version=4)),
        "trace_schema_version": 3,
        "timestamp": when.isoformat(timespec="seconds"),
        "question": question,
        "question_meta": meta,
        "prompt_version": PROMPT_VERSION,
        "system_prompt_sha256": sha256(SYSTEM_PROMPT),
        "user_prompt_sha256": sha256(user_prompt),
        "model": model,
        "model_params": {"temperature": 0, "max_tokens": 400},
        "strategy": "structured", "mode": "semantic", "k": 5, "rerank": True, "threshold": 0.3,
        "where": None,
        "retrieved_chunks": chunk_records,
        "raw_output": answer,
        "finish_reason": "stop",
        "usage": usage,
        "refused": refused,
        "refused_by": "prompt_guard" if refused else None,
        "top_score": chunk_records[0]["score"],
        "citations": [] if refused else [{"chunk_id": chunks[0]["chunk_id"], "recipe_id": chunks[0]["recipe_id"]}],
        "citation_check": None if refused else {"unknown_chunk_ids": [], "recipe_id_mismatches": [], "valid": True},
        "latency_ms": round(gen_ms - 3),
        "error": None,
        "dietary_guard": None,
        "withheld_answer": None,
        "route": {"enabled": False, "tier": "strong", "model": model, "reason": "routing off"},
        "spans": spans,
        "total_ms": total_ms,
        "total_cost_usd": round(sum(s["cost_usd"] for s in spans), 8),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1500, help="noise traces")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    rng = random.Random(SEED)
    by_recipe = _chunks_by_recipe()
    all_recipes = [r for r in by_recipe if r and r.startswith("R00")] or list(by_recipe)

    pool = []
    for e in QUESTION_BANK:
        for ph in e["phrasings"]:
            pool.append((e, ph))
    span_seconds = int((WINDOW_END - WINDOW_START).total_seconds())

    traces = []
    for _ in range(args.n):
        e, ph = rng.choice(pool)
        when = WINDOW_START + timedelta(seconds=rng.randrange(span_seconds))
        recipes = e.get("gold_recipes") or [rng.choice(all_recipes)]
        chunks = list(by_recipe.get(recipes[0], []))
        rng.shuffle(chunks)
        chunks = chunks[:5]
        if not chunks:
            continue
        refused = e["class"] != "answerable"
        answer = REFUSAL if refused else f"{e['gold_answer']} [{chunks[0]['chunk_id']} | {chunks[0]['recipe_id']}]."
        meta = {"source": "drill-synthetic", "qid": e["qid"], "class": e["class"]}
        traces.append(build_trace(rng, when, ph, answer, refused, chunks, meta))

    r001 = {c["chunk_id"]: c for c in by_recipe["R001"]}
    notes = r001.get("R001-B05") or by_recipe["R001"][0]
    for when, q, a, refused in DECOYS:
        recipe = "R002" if "chana" in q else "R006" if "shakshuka" in q else "R003" if "pizza" in q else "R001"
        chunks = by_recipe.get(recipe, [])[:5]
        if recipe == "R001":
            chunks = [notes] + [c for c in chunks if c is not notes][:4]
        traces.append(build_trace(rng, when, q, a, refused, chunks, {"source": "drill-synthetic", "kind": "decoy"}))

    # The planted failure: retrieval was right (the notes chunk says coconut cream),
    # no dietary filter was applied, and the answer contradicts the chunk it cites.
    chunks = [notes] + [c for c in by_recipe["R001"] if c is not notes][:4]
    planted = build_trace(rng, PLANTED_TIME, PLANTED_QUESTION, PLANTED_ANSWER, False, chunks,
                          {"source": "drill-synthetic", "kind": "planted-failure"}, planted=True)
    traces.append(planted)

    traces.sort(key=lambda t: t["timestamp"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        for t in traces:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(f"wrote {len(traces)} drill traces -> {args.out}")
    print("(the planted trace id is deliberately NOT printed: find it from the complaint)")
    (args.out.parent / ".planted_id").write_text(planted["trace_id"], encoding="utf-8")


if __name__ == "__main__":
    main()
