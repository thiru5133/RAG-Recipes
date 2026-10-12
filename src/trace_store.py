"""Read side of the trace log: load, filter, and summarise traces.

Shared by scripts/find_trace.py (the support drill) and the /traces API so both
answer "which request was that?" the same way.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional


def load_traces(path: Path) -> List[Dict]:
    traces: List[Dict] = []
    if not Path(path).exists():
        return traces
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                traces.append(json.loads(line))
    return traces


def _parse(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    return datetime.fromisoformat(ts)


def get_trace(traces: Iterable[Dict], trace_id: str) -> Optional[Dict]:
    """Exact id, or a unique prefix (the first 8 characters are enough)."""
    matches = [t for t in traces if t["trace_id"] == trace_id or t["trace_id"].startswith(trace_id)]
    return matches[0] if len(matches) == 1 else None


def search_traces(
    traces: Iterable[Dict],
    *,
    q: Optional[str] = None,
    a: Optional[str] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
    recipe: Optional[str] = None,
    refused: Optional[bool] = None,
    guarded: Optional[bool] = None,
    min_cost: Optional[float] = None,
    min_ms: Optional[float] = None,
    model: Optional[str] = None,
    errors: bool = False,
) -> List[Dict]:
    """AND of every filter given. Text filters are case-insensitive substrings."""
    lo, hi = _parse(since), _parse(until)
    out = []
    for t in traces:
        when = _parse(t.get("timestamp"))
        if lo and (when is None or when < lo):
            continue
        if hi and (when is None or when > hi):
            continue
        if q and q.lower() not in (t.get("question") or "").lower():
            continue
        if a and a.lower() not in ((t.get("raw_output") or "") + " " + (t.get("withheld_answer") or "")).lower():
            continue
        if recipe and recipe not in {c.get("recipe_id") for c in t.get("retrieved_chunks", [])}:
            continue
        if refused is not None and bool(t.get("refused")) != refused:
            continue
        if guarded is not None and bool(t.get("dietary_guard")) != guarded:
            continue
        if min_cost is not None and (t.get("total_cost_usd") or 0) < min_cost:
            continue
        if min_ms is not None and (t.get("total_ms") or t.get("latency_ms") or 0) < min_ms:
            continue
        if model and model not in (t.get("model") or ""):
            continue
        if errors and not t.get("error"):
            continue
        out.append(t)
    return out


def summary_row(t: Dict) -> Dict:
    """One compact row for a results table."""
    answer = (t.get("raw_output") or t.get("withheld_answer") or "").replace("\n", " ")
    return {
        "trace_id": t["trace_id"],
        "timestamp": t.get("timestamp"),
        "question": t.get("question"),
        "answer": answer,
        "model": t.get("model"),
        "refused": bool(t.get("refused")),
        "total_ms": t.get("total_ms") or t.get("latency_ms"),
        "total_cost_usd": t.get("total_cost_usd"),
    }


def span_table(t: Dict) -> List[Dict]:
    """Spans with per-step share of the request's time and cost."""
    spans = t.get("spans") or []
    total_ms = sum(s.get("duration_ms", 0) for s in spans) or 1
    total_cost = sum(s.get("cost_usd", 0) for s in spans)
    rows = []
    for s in spans:
        rows.append(
            {
                "step": s["name"],
                "start_ms": s.get("start_ms"),
                "duration_ms": s.get("duration_ms"),
                "ms_share": round(100 * s.get("duration_ms", 0) / total_ms, 1),
                "model": s.get("model"),
                "in_tok": s.get("input_tokens"),
                "out_tok": s.get("output_tokens"),
                "cost_usd": s.get("cost_usd", 0.0),
                "cost_share": round(100 * s.get("cost_usd", 0) / total_cost, 1) if total_cost else 0.0,
                "status": s.get("status"),
            }
        )
    return rows
