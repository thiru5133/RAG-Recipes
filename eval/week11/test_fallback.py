"""A provider error on the strong model falls back to the cheap model, and the trace says so."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import guardrails  # noqa: E402
from router import CHEAP_MODEL, STRONG_MODEL  # noqa: E402

HITS = [{"rank": 1, "chunk_id": "R001-B01", "score": 0.8, "metadata": {"recipe_id": "R001"}, "text": "60 ml heavy cream"}]
OK = {"answer": "60 ml. [R001-B01 | R001]", "error": None, "usage": {"prompt_tokens": 100, "completion_tokens": 10}, "latency_ms": 1}
RATE_LIMITED = {"answer": None, "error": "RateLimitError: 429 tokens per day", "usage": None, "latency_ms": 1}


class Fallback(unittest.TestCase):
    def test_recovers_on_the_cheap_model(self):
        calls = []

        def fake(question, hits, model=STRONG_MODEL):
            calls.append(model)
            return dict(RATE_LIMITED if model == STRONG_MODEL else OK, model=model)

        with mock.patch.object(guardrails, "generate", side_effect=fake):
            r = guardrails.answer_question("How much cream?", HITS, model=STRONG_MODEL)
        self.assertEqual(calls, [STRONG_MODEL, CHEAP_MODEL])
        self.assertEqual(r["answer"], OK["answer"])
        self.assertTrue(r["fallback"]["recovered"])

    def test_reports_the_error_when_both_fail(self):
        with mock.patch.object(guardrails, "generate", return_value=dict(RATE_LIMITED, model="x")):
            r = guardrails.answer_question("How much cream?", HITS, model=STRONG_MODEL)
        self.assertIsNone(r["answer"])
        self.assertIn("RateLimitError", r["error"])
        self.assertFalse(r["fallback"]["recovered"])

    def test_no_fallback_when_the_cheap_model_was_already_used(self):
        with mock.patch.object(guardrails, "generate", return_value=dict(RATE_LIMITED, model="x")) as g:
            guardrails.answer_question("How much cream?", HITS, model=CHEAP_MODEL)
        self.assertEqual(g.call_count, 1)


if __name__ == "__main__":
    unittest.main()
