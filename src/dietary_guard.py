"""Dairy-free guard: never recommend dairy to someone who said they avoid it.

Origin: production failure a96b4eb8 — "I'm avoiding dairy, what do I swap for the
cream?" was answered with Greek yoghurt and ghee. This is a deterministic check on
the finished answer, so it holds whatever the model does.

How it decides:
  1. The QUESTION must state a dairy constraint (dairy-free, lactose, avoiding dairy, vegan...).
  2. Plant-based phrases (coconut cream, oat milk, vegan butter...) are removed first.
  3. Each dairy word in the ANSWER is classified by the nearest cue before it in its
     sentence: "replace / instead of / without / substitute for" mark the word as being
     REMOVED (fine); "with / use / for / add / try" mark it as being RECOMMENDED (violation).
     A dairy word with no cue is left alone: it is just a mention (a recipe title, say).

It is a heuristic and says so: it flags what it can see and fails safe by replacing
the answer with a refusal-style message that keeps the original in the trace.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List

ENABLED = os.environ.get("DIETARY_GUARD", "on").lower() != "off"

SAFE_MESSAGE = (
    "I can't confirm a dairy-free swap for that from the recipe cards, so I won't suggest one. "
    "Please check the recipe's dietary tags before cooking."
)

_CONSTRAINT = re.compile(
    r"dairy[\s-]*free|non[\s-]*dairy|lactose|no dairy|avoid(?:ing)? (?:any )?dairy|without (?:any )?dairy|"
    r"cut(?:ting)? out dairy|(?:can'?t|cannot|don'?t|do not|doesn'?t|unable to) (?:have|eat|tolerate|do|take) (?:any )?dairy|"
    r"allerg\w* to (?:milk|dairy)|(?:milk|dairy) allerg\w*|\bvegan\b",
    re.IGNORECASE,
)

_DAIRY = re.compile(
    r"\b(milk|buttermilk|butter|ghee|clarified butter|cream|cream cheese|sour cream|creme fraiche|crème fraîche|"
    r"cheese|cheeses|mozzarella|parmesan|parmigiano|feta|ricotta|cheddar|mascarpone|paneer|yoghurt|yogurt|"
    r"curd|dahi|whey|casein|kefir|khoya|condensed milk)\b",
    re.IGNORECASE,
)

# Plant-based look-alikes that contain a dairy word but are not dairy.
_NON_DAIRY = re.compile(
    r"\b(?:coconut|oat|almond|soy|soya|cashew|rice|hazelnut|plant[\s-]based|vegan|dairy[\s-]free|non[\s-]dairy|"
    r"peanut|nut|cocoa|shea|seed|sunflower)\s+(?:milk|cream|butter|cheese|yoghurt|yogurt|ghee)\b|"
    r"\b(?:butter\s+(?:beans?|lettuce)|paneer butter masala|butter masala|cream of coconut)\b",
    re.IGNORECASE,
)

# Cues, longest phrases first so "instead of" wins over "of" and "substitute for" over "for".
_REMOVE = (
    r"don'?t (?:use|add|include)|do not (?:use|add|include)|never (?:use|add)|avoid(?:ing)?|"
    r"substitute for|substitutes? for|replacement for|alternative to|instead of|in place of|rather than|"
    r"replac\w+|swap(?:ping|ped)?(?: out)?|substitut\w+|omit\w*|skip\w*|without|free of|"
    r"remove|leave out|drop|ditch|no"
)
_ADD = (
    r"swap(?:ping)? in|replace[sd]? (?:it )?with|replaced by|substitut\w+ with|"
    r"with|use|using|uses|add|adding|try|trying|opt for|go for|go with|choose|finish(?:ed)? with|stir in|top with"
)
# Bare "for" is ambiguous: "swap the cream FOR yoghurt" recommends what follows it, while
# "oil FOR butter" recommends what comes BEFORE it. It only counts as a cue after a swap verb.
_SWAP_VERB = re.compile(r"swap|substitut|replac|exchange", re.IGNORECASE)
_CUE = re.compile(rf"(?P<add>\b(?:{_ADD})\b)|(?P<rem>\b(?:{_REMOVE})\b)|(?P<for>\bfor\b)", re.IGNORECASE)
_RECOMMENDING_AFTER = re.compile(r"^\W*(?:works|will work|is (?:a )?(?:good|fine|great|ok|okay|suitable|best)|can (?:replace|substitute|be used))", re.IGNORECASE)


def has_constraint(question: str) -> bool:
    return bool(_CONSTRAINT.search(question or ""))


def _sentences(text: str) -> List[str]:
    return [s for s in re.split(r"(?<=[.!?;])\s+|\n+", text) if s.strip()]


def check_answer(question: str, answer: str) -> Dict:
    """Return {constraint, violation, terms, evidence}. `terms` are the dairy words
    the answer recommends; `evidence` the sentences they came from."""
    verdict = {"constraint": has_constraint(question), "violation": False, "terms": [], "evidence": []}
    if not verdict["constraint"] or not answer:
        return verdict

    for sentence in _sentences(answer):
        cleaned = _NON_DAIRY.sub(" ", sentence)
        cues, swap_seen = [], False
        for m in _CUE.finditer(cleaned):
            if m.group("add"):
                cues.append((m.start(), "add"))
            elif m.group("rem"):
                swap_seen = swap_seen or bool(_SWAP_VERB.search(m.group(0)))
                cues.append((m.start(), "rem"))
            elif swap_seen:  # "swap A for B"
                cues.append((m.start(), "add"))
        for m in _DAIRY.finditer(cleaned):
            before = [kind for pos, kind in cues if pos < m.start()]
            recommended = (before[-1] == "add") if before else bool(_RECOMMENDING_AFTER.match(cleaned[m.end():]))
            if recommended:
                term = m.group(0).lower()
                if term not in verdict["terms"]:
                    verdict["terms"].append(term)
                if sentence.strip() not in verdict["evidence"]:
                    verdict["evidence"].append(sentence.strip())
    verdict["violation"] = bool(verdict["terms"])
    return verdict
