"""Answer scoring shared by the capstone eval.

Same rules as scripts/week11_cost_experiment.py, with one fix: number words count.
Week 11 marked "The recipe calls for six large eggs" wrong because the gold answer says
"6"; that was the scorer failing, not the app. `key_fact_digits_only` keeps the old
behaviour so the report can show both and the fix is visible rather than silent.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

_STOP = set("a an the of in on and or to for with per each is are at by from it its be as".split())

_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60,
}
_WORD_RE = re.compile(r"\b(" + "|".join(_WORDS) + r")\b")


def _norm(text: Optional[str]) -> str:
    return re.sub(r"\s+", " ", (text or "").lower().replace("‑", "-").replace(",", ""))


def _numbers(text: str) -> List[str]:
    return re.findall(r"\d+(?:\.\d+)?", text)


def _answer_numbers(answer: str, number_words: bool) -> List[str]:
    found = _numbers(answer)
    if number_words:
        found += [str(_WORDS[m.group(1)]) for m in _WORD_RE.finditer(answer)]
    return found


def is_correct(trace: Dict, gold: Optional[str], klass: str, *, strict: bool = False, number_words: bool = True) -> bool:
    """answerable: it answered AND the gold number(s) appear (strict = every number; otherwise the first).
    A gold answer with no number needs at least half its keywords. unanswerable / off_topic: it must refuse."""
    if klass != "answerable":
        return bool(trace.get("refused"))
    if trace.get("refused") or trace.get("error"):
        return False
    ans = _norm(trace.get("raw_output"))
    g = _norm(gold)
    numbers = _numbers(g)
    if numbers:
        found = _answer_numbers(ans, number_words)
        return all(n in found for n in numbers) if strict else numbers[0] in found
    words = [w for w in re.findall(r"[a-z]+", g) if w not in _STOP]
    return bool(words) and sum(w in ans for w in words) / len(words) >= 0.5


def pct(values: List[float], p: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    return values[min(len(values) - 1, max(0, round(p / 100 * (len(values) - 1))))]
