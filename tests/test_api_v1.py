"""Offline API tests for the Week 12 end-to-end HTTP endpoints in api.py."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import api  # noqa: E402


class ApiV1Tests(unittest.TestCase):
    def test_health_reports_status(self):
        out = api.health()
        self.assertTrue(out["ok"])
        self.assertIn("groq_key_set", out)
        self.assertIn("chroma_index_present", out)

    def test_get_recipes_returns_six_cards(self):
        out = api.get_recipes()
        self.assertEqual(out["count"], 6)
        ids = [r["id"] for r in out["recipes"]]
        self.assertEqual(ids, ["R001", "R002", "R003", "R004", "R005", "R006"])
        self.assertTrue(all(r["ingredients"] for r in out["recipes"]))

    def test_api_v1_ask_retrieval_only_offline(self):
        req = api.ApiV1AskRequest(
            question="How much heavy cream does the paneer butter masala need?",
            strategy="structured",
            mode="hybrid",
            k=5,
            rerank=True,
            generate_answer=False,
        )
        out = api.api_v1_ask(req)
        self.assertFalse(out["generated"])
        self.assertFalse(out["refused"])
        self.assertEqual(len(out["retrieved_chunks"]), 5)
        self.assertEqual(out["retrieved_chunks"][0]["recipe_id"], "R001")

    def test_api_v1_ask_enriches_citation_section_and_telemetry(self):
        fake_result = {
            "answer": "Use 60 ml of heavy cream [R001-B01 | R001].",
            "refused": False,
            "refused_by": None,
            "error": None,
        }
        fake_trace = {
            "trace_id": "12345678-abcd-ef00-0000-000000000000",
            "model": "openai/gpt-oss-20b",
            "route": {"reason": "single-fact lookup"},
            "spans": [{"step": "generate", "duration_ms": 100.0, "cost_usd": 0.0001}],
            "total_ms": 120.0,
            "total_cost_usd": 0.0001,
            "citations": [{"chunk_id": "R001-B01", "recipe_id": "R001"}],
            "retrieved_chunks": [
                {
                    "rank": 1,
                    "retrieve_rank": 2,
                    "score": 0.85,
                    "text": "| Heavy cream | 60 | ml |",
                    "chunk_id": "R001-B01",
                    "recipe_id": "R001",
                    "section": "Ingredients",
                    "recipe_title": "Paneer Butter Masala",
                }
            ],
        }
        with mock.patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}), \
             mock.patch("tracing.answer_and_trace", return_value=(fake_result, fake_trace)):
            req = api.ApiV1AskRequest(question="How much heavy cream?", generate_answer=True)
            out = api.api_v1_ask(req)
        self.assertTrue(out["generated"])
        self.assertFalse(out["refused"])
        self.assertEqual(out["citations"][0]["section"], "Ingredients")
        self.assertEqual(out["trace_id"], fake_trace["trace_id"])
        self.assertEqual(out["model"], "openai/gpt-oss-20b")
        self.assertEqual(out["total_cost_usd"], 0.0001)

    def test_api_v1_ask_refusal_uses_human_message(self):
        fake_result = {
            "answer": "I cannot answer that from the provided recipe cards.",
            "refused": True,
            "refused_by": "threshold_gate",
            "error": None,
        }
        fake_trace = {
            "trace_id": "abcd1234",
            "model": "openai/gpt-oss-20b",
            "route": {"reason": "default"},
            "spans": [],
            "total_ms": 10.0,
            "total_cost_usd": 0.0,
            "citations": [],
            "retrieved_chunks": [],
        }
        with mock.patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}), \
             mock.patch("tracing.answer_and_trace", return_value=(fake_result, fake_trace)):
            req = api.ApiV1AskRequest(question="What is the capital of Mars?", generate_answer=True)
            out = api.api_v1_ask(req)
        self.assertTrue(out["refused"])
        self.assertEqual(out["refused_by"], "threshold_gate")
        self.assertEqual(out["refusal_reason"], "I cannot answer that from the provided recipe cards.")

    def test_api_v1_inspection_runs_golden_benchmark(self):
        req = api.InspectionRequest(strategy="structured", mode="semantic", k=5, rerank=True)
        out = api.run_inspection(req)
        self.assertEqual(len(out["questions"]), 26)
        self.assertEqual(out["counts"]["success"], 26)
        self.assertEqual(out["counts"]["retrieval_failure"], 0)

    def test_upload_documents_rejects_unsupported_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("config.RECIPE_DIR", Path(tmp)):
                out = api._ingest_uploaded_bytes("../../evil.exe", b"MZ")
        self.assertEqual(out["chunksIndexed"], 0)
        self.assertEqual(out["name"], "evil.exe")
        self.assertEqual(out["status"], "failed")

    def test_upload_documents_ingests_markdown_card(self):
        md = b"---\nrecipe_id: R999\ncuisine: Test\ndietary_tags: vegan\nservings: 2\n---\n\n# Test Soup\n\n## Ingredients\n\n| Ingredient | Quantity | Unit | Notes |\n| --- | --- | --- | --- |\n| Water | 500 | ml | boiling |\n"
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("config.RECIPE_DIR", Path(tmp)), \
                 mock.patch("store.get_collection", return_value=mock.MagicMock()), \
                 mock.patch("store.upsert_chunks") as upsert:
                out = api._ingest_uploaded_bytes("test-soup.md", md)
        self.assertEqual(out["status"], "ingested")
        self.assertGreater(out["chunksIndexed"], 0)
        self.assertEqual(upsert.call_count, 2)


if __name__ == "__main__":
    unittest.main()
