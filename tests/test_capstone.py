"""Capstone seams: scorer, truncation handling, index doctor, the single entry point.
Everything is offline: the model and the index are stubbed."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import doctor  # noqa: E402
import generate  # noqa: E402
import main as entry  # noqa: E402
from scoring import is_correct  # noqa: E402

HITS = [{"rank": 1, "chunk_id": "R006-B01", "score": 0.8, "metadata": {"recipe_id": "R006"}, "text": "| Large eggs | 6 | eggs |"}]


def call(answer="x", finish="stop", reasoning_only=False, error=None, tokens=(100, 10)):
    return {"answer": answer, "reasoning_only": reasoning_only, "finish_reason": finish, "error": error,
            "usage": {"prompt_tokens": tokens[0], "completion_tokens": tokens[1]}, "latency_ms": 5}


class Scoring(unittest.TestCase):
    def test_number_words_count(self):
        # week 11 marked this correct answer wrong because the gold says "6"
        trace = {"raw_output": "The recipe calls for six large eggs [R006-B01 | R006].", "refused": False}
        self.assertTrue(is_correct(trace, "6 large eggs at room temperature", "answerable"))
        self.assertFalse(is_correct(trace, "6 large eggs at room temperature", "answerable", number_words=False))

    def test_wrong_number_is_still_wrong(self):
        trace = {"raw_output": "Seven eggs [R006-B01 | R006].", "refused": False}
        self.assertFalse(is_correct(trace, "6 large eggs", "answerable"))

    def test_refusal_is_correct_only_for_unanswerable(self):
        trace = {"raw_output": "I cannot answer that.", "refused": True}
        self.assertTrue(is_correct(trace, None, "unanswerable"))
        self.assertFalse(is_correct(trace, "6 eggs", "answerable"))


class ScoreTraces(unittest.TestCase):
    def trace(self, chunks, **kw):
        base = {"trace_id": "abcdef012345", "question": "q", "question_meta": {"qid": "Q", "class": "answerable", "gold_answer": "6 eggs"},
                "raw_output": "six eggs", "refused": False, "citations": [], "citation_check": {"valid": False},
                "retrieved_chunks": [{"recipe_id": r} for r in chunks], "total_cost_usd": 0.0001, "total_ms": 10}
        return dict(base, **kw)

    def test_answer_built_on_a_recipe_not_on_disk_is_flagged_even_without_a_well_formed_citation(self):
        import capstone_eval as ce
        s = ce.score_traces([self.trace(["R006", "global_recipes_volume_2"])], ["R006"])
        self.assertEqual(s["foreign_citations"], 1)

    def test_errored_requests_are_excluded_not_counted_wrong(self):
        import capstone_eval as ce
        s = ce.score_traces([self.trace(["R006"], error="429", raw_output=None)], ["R006"])
        self.assertEqual((s["errored"], s["answerable"]["n"]), (1, 0))


class Truncation(unittest.TestCase):
    def test_cut_off_answer_is_retried_with_a_bigger_budget_and_usage_is_summed(self):
        with mock.patch.object(generate, "complete", side_effect=[call("cut", "length", tokens=(100, 400)), call("full answer", tokens=(100, 300))]) as c:
            out = generate.generate("q", HITS)
        self.assertEqual(c.call_args_list[1].kwargs["max_tokens"], generate.RETRY_MAX_TOKENS)
        self.assertEqual(out["answer"], "full answer")
        self.assertTrue(out["truncation_retry"])
        self.assertEqual(out["usage"], {"prompt_tokens": 200, "completion_tokens": 700})

    def test_reasoning_is_never_returned_as_the_answer(self):
        stuck = call("We need to answer: ...", "length", reasoning_only=True)
        with mock.patch.object(generate, "complete", side_effect=[stuck, stuck]):
            out = generate.generate("q", HITS)
        self.assertIsNone(out["answer"])
        self.assertIn("reasoning", out["error"])

    def test_normal_answer_makes_one_call(self):
        with mock.patch.object(generate, "complete", return_value=call("ok")) as c:
            out = generate.generate("q", HITS)
        self.assertEqual(c.call_count, 1)
        self.assertFalse(out["truncation_retry"])


class Doctor(unittest.TestCase):
    def test_foreign_chunks_fail_the_index_check(self):
        rep = {"expected": ["R001"], "collections": {"recipes_basic": {"chunks": 9, "foreign": ["global_recipes_volume_2"], "missing": []}}}
        with mock.patch.object(doctor, "index_report", return_value=rep), mock.patch.dict("os.environ", {"GROQ_API_KEY": "k"}):
            checks = {c["name"]: c for c in doctor.check_all()}
        bad = checks["index recipes_basic"]
        self.assertFalse(bad["ok"])
        self.assertIn("global_recipes_volume_2", bad["detail"])
        self.assertIn("main.py setup", bad["fix"])

    def test_clean_index_passes(self):
        rep = {"expected": ["R001"], "collections": {"recipes_basic": {"chunks": 7, "foreign": [], "missing": []}}}
        with mock.patch.object(doctor, "index_report", return_value=rep):
            self.assertTrue(next(c for c in doctor.check_all() if c["name"] == "index recipes_basic")["ok"])


class EntryPoint(unittest.TestCase):
    def test_ask_without_a_key_explains_itself(self):
        with mock.patch.dict("os.environ", {"GROQ_API_KEY": ""}):
            self.assertEqual(entry.main(["ask", "how", "much", "cream"]), 2)

    def test_demo_forwards_its_flags(self):
        with mock.patch.object(entry.subprocess, "run") as run:
            run.return_value.returncode = 0
            entry.main(["demo", "--part", "3", "--offline"])
        self.assertEqual(run.call_args.args[0][-3:], ["--part", "3", "--offline"])

    def test_unknown_flag_on_other_commands_is_rejected(self):
        with self.assertRaises(SystemExit):
            entry.main(["doctor", "--bogus"])

    def test_every_documented_command_parses(self):
        for argv in (["doctor"], ["setup"], ["serve"], ["ui"], ["test"], ["eval", "--offline"], ["eval", "--compare", "a", "b"], ["demo"]):
            with mock.patch.object(entry, "cmd_" + argv[0], return_value=0):
                self.assertEqual(entry.main(argv), 0)


if __name__ == "__main__":
    unittest.main()
