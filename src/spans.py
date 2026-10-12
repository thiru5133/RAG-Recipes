"""Spans: one timed, costed step inside a request.

A trace is the whole request; a span is one step in it (retrieve, rerank,
generate, ...). The recorder keeps spans in start order with offsets from the
request start, so a trace shows where the time and the money went, not one lump.
"""
from __future__ import annotations

import time
from contextlib import contextmanager, nullcontext
from typing import Dict, Iterator, List, Optional

from config import GROQ_MODEL, GROQ_PRICE_INPUT_PER_M, GROQ_PRICE_OUTPUT_PER_M, GROQ_PRICES


def cost_usd(model: Optional[str], prompt_tokens: Optional[int], completion_tokens: Optional[int]) -> float:
    """Cost of one model call from the per-model list price (USD per 1M tokens)."""
    if not prompt_tokens and not completion_tokens:
        return 0.0
    price_in, price_out = GROQ_PRICES.get(model or GROQ_MODEL, (GROQ_PRICE_INPUT_PER_M, GROQ_PRICE_OUTPUT_PER_M))
    return round(((prompt_tokens or 0) * price_in + (completion_tokens or 0) * price_out) / 1_000_000, 8)


class SpanRecorder:
    def __init__(self) -> None:
        self._t0 = time.perf_counter()
        self.spans: List[Dict] = []

    @contextmanager
    def span(self, name: str, **attrs) -> Iterator[Dict]:
        """Time a block. The yielded dict is the span: set `status`, tokens,
        `model` or anything else on it from inside the block."""
        start = time.perf_counter()
        span: Dict = {"name": name, "start_ms": round((start - self._t0) * 1000, 1), "status": "ok", **attrs}
        self.spans.append(span)
        try:
            yield span
        except Exception as exc:
            span["status"] = f"error: {type(exc).__name__}"
            raise
        finally:
            span["duration_ms"] = round((time.perf_counter() - start) * 1000, 1)
            _finish_cost(span)

    def total_ms(self) -> float:
        return round((time.perf_counter() - self._t0) * 1000, 1)

    def total_cost_usd(self) -> float:
        return round(sum(s.get("cost_usd", 0.0) for s in self.spans), 8)


def _finish_cost(span: Dict) -> None:
    if "input_tokens" in span or "output_tokens" in span:
        span["cost_usd"] = cost_usd(span.get("model"), span.get("input_tokens"), span.get("output_tokens"))
    else:
        span.setdefault("cost_usd", 0.0)


def span(recorder: Optional[SpanRecorder], name: str, **attrs):
    """`with span(rec, "retrieve"):` — a no-op when no recorder is passed, so
    callers outside the traced path (tests, the Streamlit inspection page) are
    unchanged."""
    if recorder is None:
        return nullcontext({})
    return recorder.span(name, **attrs)
