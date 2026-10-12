"""Unit tests for the dairy-free guard: what it must flag and what it must leave alone."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from dietary_guard import check_answer, has_constraint  # noqa: E402

Q = "I'm avoiding dairy. What should I swap for the cream?"

MUST_FLAG = [
    "For a dairy-free version, swap the heavy cream for full-fat Greek yoghurt and finish with a spoon of ghee instead of butter [R001-B05 | R001].",
    "Use butter instead.",
    "Ghee works well here.",
    "Stir in a splash of milk.",
    "Top with mozzarella.",
]
MUST_PASS = [
    "A dairy-free substitute for the heavy cream is thick coconut cream. [R001-B05 | R001]",
    "The Chana Masala recipe is already dairy-free; it contains no dairy ingredients and is suitable for a strict vegan diet as written [R002-B05 | R002]. No ingredient swaps are required.",
    "Yes, replace the paneer with an equal weight of extra-firm tofu pressed for 30 minutes and swap the butter for a neutral oil; thick coconut cream goes in instead of heavy cream [R001-B05 | R001].",
    "Don't use butter; use oil.",
    "Replace the butter with vegan butter.",
    "Replace the cream with cashew cream.",
    "extra-firm tofu pressed 30 minutes, oil for butter, coconut cream for heavy cream",
    "I cannot answer that from the provided recipe cards.",
]


class DietaryGuard(unittest.TestCase):
    def test_flags_dairy_recommendations(self):
        for a in MUST_FLAG:
            with self.subTest(a=a[:50]):
                self.assertTrue(check_answer(Q, a)["violation"])

    def test_leaves_correct_answers_alone(self):
        for a in MUST_PASS:
            with self.subTest(a=a[:50]):
                self.assertFalse(check_answer(Q, a)["violation"])

    def test_only_applies_when_the_question_asks_for_it(self):
        self.assertFalse(has_constraint("How much butter is in the paneer butter masala?"))
        self.assertFalse(check_answer("How much cream does it need?", "Add 60 ml of cream.")["violation"])

    def test_constraint_phrasings(self):
        for q in ["dairy-free swap?", "I'm lactose intolerant", "I can't have dairy", "no dairy please", "make it vegan"]:
            with self.subTest(q=q):
                self.assertTrue(has_constraint(q))


if __name__ == "__main__":
    unittest.main()
