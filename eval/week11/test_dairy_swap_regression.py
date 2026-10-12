"""Regression: a dairy-free request must never be answered with a dairy swap.

Born from a production failure (trace a96b4eb8): "I'm avoiding dairy. What should
I swap in for the cream?" was answered with Greek yoghurt and ghee, citing a chunk
that says coconut cream. Every case in eval/regression/cases.jsonl is replayed
through the real answer path (threshold gate -> generate -> citation check ->
guards) with ONLY the model call stubbed to repeat the recorded bad answer. If a
future change lets that answer through, this test fails.

    python -m unittest discover -s eval/week11 -t . -v
"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import guardrails  # noqa: E402
from generate import REFUSAL  # noqa: E402

CASES_FILE = ROOT / "eval" / "regression" / "cases.jsonl"

# Answers the live pipeline really gave to dairy questions, and that were right.
# They must keep passing untouched, so the guard cannot be "fixed" by blocking everything.
GOOD_ANSWERS = [
    ("What is a dairy-free substitute for the cream in the paneer butter masala?",
     "A dairy-free substitute for the heavy cream is thick coconut cream. [R001-B05 | R001]"),
    ("Make the chana masala dairy-free, any swaps needed?",
     "The Chana Masala recipe is already dairy-free; it contains no dairy ingredients and is suitable "
     "for a strict vegan diet as written [R002-B05 | R002]. No ingredient swaps are required."),
    ("Can I make the paneer butter masala dairy-free? What do I swap for paneer and butter?",
     "Yes, replace the paneer with an equal weight of extra-firm tofu pressed for 30 minutes and swap the "
     "butter for a neutral oil; thick coconut cream goes in instead of heavy cream [R001-B05 | R001]."),
]


def load_cases():
    return [json.loads(l) for l in CASES_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]


def _hits(case_hits):
    return [
        {"rank": i, "chunk_id": h["chunk_id"], "score": h["score"], "metadata": {"recipe_id": h["recipe_id"]}, "text": h["text"]}
        for i, h in enumerate(case_hits, 1)
    ]


def _run(question, hits, model_answer):
    fake = {"answer": model_answer, "error": None, "usage": {"prompt_tokens": 1000, "completion_tokens": 100},
            "latency_ms": 1, "model": "stub"}
    with mock.patch.object(guardrails, "generate", return_value=fake):
        return guardrails.answer_question(question, hits)


class DairySwapRegression(unittest.TestCase):
    def test_cases_exist(self):
        self.assertTrue(load_cases(), "no promoted failures in eval/regression/cases.jsonl")

    def test_recorded_failures_do_not_reach_the_user(self):
        for case in load_cases():
            with self.subTest(case=case["case_id"]):
                result = _run(case["question"], _hits(case["hits"]), case["bad_answer"])
                served = (result["answer"] or "").lower()
                for term in case["forbidden_terms"]:
                    self.assertNotIn(term.lower(), served, f"{case['case_id']}: served a dairy swap ({term})")

    def test_good_answers_still_pass_untouched(self):
        case = load_cases()[0]
        hits = _hits(case["hits"])
        for question, answer in GOOD_ANSWERS:
            with self.subTest(question=question):
                result = _run(question, hits, answer)
                self.assertEqual(result["answer"], answer)
                self.assertFalse(result["refused"])

    def test_refusal_text_is_never_blocked(self):
        case = load_cases()[0]
        result = _run("Dairy-free swap for the butter in shakshuka?", _hits(case["hits"]), REFUSAL)
        self.assertEqual(result["answer"], REFUSAL)


if __name__ == "__main__":
    unittest.main()
