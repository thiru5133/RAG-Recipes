"""Two independent gates against hallucination, plus citation verification."""
from typing import Dict, List, Optional

from config import GROQ_MODEL, REFUSAL_THRESHOLD
import dietary_guard
from generate import REFUSAL, extract_citations, generate
from router import CHEAP_MODEL
from spans import span


def gate_value(hits: List[Dict]) -> Optional[float]:
    """The number the 0.30 threshold is compared against.

    Semantic and BM25 hits use `score` as before. Hybrid hits carry cosine in
    `gate_score` (the RRF figure is only a ranker). If the RRF-top document was
    BM25-only and has no cosine, the best cosine in the fused window is used so
    the gate still sees the scale it was calibrated on.
    """
    if not hits:
        return None
    top = hits[0].get("gate_score")
    if top is not None:
        return float(top)
    window = [float(h["gate_score"]) for h in hits if h.get("gate_score") is not None]
    if window:
        return max(window)
    return float(hits[0]["score"])


def below_threshold(hits: List[Dict], threshold: float = REFUSAL_THRESHOLD) -> bool:
    """Gate 1: nothing retrieved is close enough to be worth an LLM call."""
    value = gate_value(hits)
    return value is None or value < threshold


def validate_citations(answer: str, hits: List[Dict]) -> Dict:
    """Every cited chunk_id must be one we actually passed in, and its
    recipe_id must match that chunk's real recipe_id."""
    allowed = {h["chunk_id"]: (h.get("metadata") or {}).get("recipe_id") for h in hits}
    cited = extract_citations(answer)
    unknown = [c for c in cited if c[0] not in allowed]
    mismatched = [c for c in cited if c[0] in allowed and allowed[c[0]] != c[1]]
    return {
        "cited": cited,
        "unknown_chunk_ids": unknown,
        "recipe_id_mismatches": mismatched,
        "valid": not unknown and not mismatched and bool(cited),
    }


def answer_question(
    question: str,
    hits: List[Dict],
    threshold: float = REFUSAL_THRESHOLD,
    recorder=None,
    model: Optional[str] = None,
) -> Dict:
    """Full guarded path: threshold gate, then prompt gate, then verification.

    `recorder` (a SpanRecorder) records each step as a timed span; `model`
    overrides the default model (the router picks it per request).
    """
    top_score = gate_value(hits)

    with span(recorder, "threshold_gate", top_score=top_score) as sp:
        refuse_early = below_threshold(hits, threshold)
        sp["refused"] = refuse_early

    if refuse_early:
        return {
            "question": question,
            "answer": REFUSAL,
            "refused": True,
            "refused_by": "score_threshold",
            "top_score": top_score,
            "threshold": threshold,
            "citations": None,
            "error": None,
            "generation": None,
        }

    gen_kwargs = {"model": model} if model else {}
    with span(recorder, "generate", model=model or GROQ_MODEL) as sp:
        result = generate(question, hits, **gen_kwargs)
        usage = result.get("usage") or {}
        sp["input_tokens"] = usage.get("prompt_tokens", 0)
        sp["output_tokens"] = usage.get("completion_tokens", 0)
        sp["provider_ms"] = result.get("latency_ms")
        if result["error"]:
            sp["status"] = "error"
    fallback = None
    primary = model or GROQ_MODEL
    if result["error"] and primary != CHEAP_MODEL:
        # Provider error (rate limit, outage): try the other model once and say so in the trace.
        with span(recorder, "generate_fallback", model=CHEAP_MODEL) as sp:
            retry = generate(question, hits, model=CHEAP_MODEL)
            usage = retry.get("usage") or {}
            sp["input_tokens"] = usage.get("prompt_tokens", 0)
            sp["output_tokens"] = usage.get("completion_tokens", 0)
            sp["status"] = "error" if retry["error"] else "ok"
        fallback = {"from": primary, "to": CHEAP_MODEL, "error": result["error"][:200], "recovered": not retry["error"]}
        if not retry["error"]:
            result = retry
    if result["error"]:
        return {
            "question": question,
            "answer": None,
            "refused": False,
            "refused_by": None,
            "top_score": top_score,
            "threshold": threshold,
            "citations": None,
            "error": result["error"],
            "generation": result,
            "fallback": fallback,
        }

    answer = result["answer"]
    refused = REFUSAL.rstrip(".").lower() in answer.rstrip(".").lower()
    with span(recorder, "citation_check") as sp:
        citations = None if refused else validate_citations(answer, hits)
        sp["valid"] = None if citations is None else citations["valid"]
    out = {
        "question": question,
        "answer": answer,
        "refused": refused,
        "refused_by": "prompt_guard" if refused else None,
        "top_score": top_score,
        "threshold": threshold,
        "citations": citations,
        "error": None,
        "generation": result,
        "fallback": fallback,
    }

    # Gate 3: a dairy-free request must not be answered with a dairy swap.
    if dietary_guard.ENABLED and not refused:
        with span(recorder, "dietary_guard") as sp:
            verdict = dietary_guard.check_answer(question, answer)
            sp["violation"] = verdict["violation"]
        if verdict["violation"]:
            out.update(
                answer=dietary_guard.SAFE_MESSAGE,
                withheld_answer=answer,
                refused=True,
                refused_by="dietary_guard",
                dietary_guard=verdict,
            )
    return out
