"""Model routing: easy lookups go to the cheap model, risky questions to the strong one.

Rule of thumb used here: a question is *risky* when a wrong answer could hurt a
person (allergy, diet, substitution) or needs reasoning across the card (scaling,
comparing). Everything else is a single-fact lookup that the small model answers
from the retrieved chunk just as well, at half the price.
"""
from __future__ import annotations

import os
import re
from typing import Dict, Optional

from config import GROQ_MODEL, WEEK7_MODEL

STRONG_MODEL = GROQ_MODEL
CHEAP_MODEL = os.environ.get("CHEAP_MODEL", WEEK7_MODEL)

ROUTING_ENABLED = os.environ.get("ROUTING", "on").lower() != "off"

_RISKY = re.compile(
    r"\b(allerg\w*|dairy|lactose|vegan|vegetarian|gluten|nuts?|nut-free|halal|kosher|diet\w*|"
    r"free|swap\w*|substitut\w*|replac\w*|instead|alternatives?|scal\w+|double|halve|convert|"
    r"compare|difference|versus|vs|safe|avoid)\b",
    re.IGNORECASE,
)
_LONG_QUESTION_WORDS = 25


def route_model(question: str, where: Optional[Dict] = None, enabled: Optional[bool] = None) -> Dict:
    """Pick the model for one request. Returns {enabled, tier, model, reason}."""
    on = ROUTING_ENABLED if enabled is None else enabled
    if not on:
        return {"enabled": False, "tier": "strong", "model": STRONG_MODEL, "reason": "routing off"}
    if where:
        return {"enabled": True, "tier": "strong", "model": STRONG_MODEL, "reason": "dietary filter applied"}
    hit = _RISKY.search(question)
    if hit:
        return {"enabled": True, "tier": "strong", "model": STRONG_MODEL, "reason": f"risky term: {hit.group(0).lower()}"}
    if len(question.split()) > _LONG_QUESTION_WORDS:
        return {"enabled": True, "tier": "strong", "model": STRONG_MODEL, "reason": "long question"}
    return {"enabled": True, "tier": "cheap", "model": CHEAP_MODEL, "reason": "single-fact lookup"}
