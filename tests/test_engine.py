"""Unit tests for the engine. Run: python -m unittest discover -s tests"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import Engine, Library, compare_attempts, load_embedder
from engine.diagnose import CORRECT, decide
from engine.text import normalize, quantities, surface_tokens, tokens


class TestText(unittest.TestCase):
    def test_normalisation_unifies_letter_variants(self):
        self.assertEqual(normalize("أحمد"), normalize("احمد"))
        self.assertEqual(normalize("مصطفى"), normalize("مصطفي"))
        self.assertEqual(normalize("ورقة"), normalize("ورقه"))

    def test_normalisation_strips_diacritics_and_tatweel(self):
        self.assertEqual(normalize("كَتَبَ"), "كتب")
        self.assertEqual(normalize("قـــال"), "قال")

    def test_stopwords_are_dropped(self):
        self.assertNotIn("اللي", tokens("اللي هو اللي بيحصل"))
        self.assertIn("بناء", tokens("البناء الضوئي"))  # light stem strips "ال"

    def test_quantities_read_words_and_digits(self):
        q = quantities("الميتوزي بيطلع أربع خلايا وبنص العدد")
        self.assertIn("4", q)
        self.assertIn("0.5", q)
        self.assertIn("2", quantities("بيطلع خليتين بنفس العدد 2n"))

    def test_surface_tokens_are_not_stemmed(self):
        self.assertIn("الكروموسومات", surface_tokens("الكروموسومات بتتضاعف"))


class TestLibrary(unittest.TestCase):
    def setUp(self):
        self.lib = Library.load()

    def test_library_is_complete(self):
        stats = self.lib.stats()
        self.assertEqual(stats["concepts"], 5)
        self.assertGreaterEqual(stats["misconceptions"], 20)
        self.assertGreaterEqual(stats["anchors"], 60)

    def test_every_misconception_has_a_probe_and_three_anchors(self):
        for concept, m in self.lib.all_misconceptions():
            self.assertTrue(m.probe_ar, m.id)
            self.assertTrue(m.probe_if_held_ar, m.id)
            self.assertTrue(m.probe_if_moved_ar, m.id)
            self.assertGreaterEqual(len(m.anchors_ar), 3, m.id)

    def test_unknown_concept_raises(self):
        with self.assertRaises(KeyError):
            self.lib.get("nope")


class TestDecision(unittest.TestCase):
    def test_short_answer_abstains(self):
        eng = Engine()
        self.assertEqual(eng.diagnose("photosynthesis", "مش عارف").outcome, "abstain")
        self.assertEqual(eng.diagnose("photosynthesis", "مش عارف").reason, "too_short")

    def test_quantity_conflict_abstains(self):
        """'four cells' must not be matched to the 'two cells' correct anchor."""
        eng = Engine()
        d = eng.diagnose("mitosis", "الميتوزي بيطلع تلات خلايا وكل واحدة بنص الكروموسومات")
        self.assertNotEqual(d.outcome, "correct")

    def test_known_misconception_is_named(self):
        eng = Engine()
        d = eng.diagnose("newton2",
                         "الحاجة اللي قاعدة على الأرض ساكنة مفيش عليها قوى، لأن لو كان "
                         "عليها قوة كانت اتحركت.")
        self.assertEqual(d.outcome, "misconception")
        self.assertEqual(d.class_id, "n2_still_means_no_force")
        self.assertTrue(d.probe_ar)

    def test_diagnosis_carries_transparency_fields(self):
        eng = Engine()
        d = eng.diagnose("derivative",
                         "المشتقة هي الميل بين نقطتين، بنقسم التغير في y على التغير في x.")
        self.assertEqual(d.outcome, "misconception")
        self.assertAlmostEqual(d.tau, eng.tau)
        self.assertTrue(d.scores)
        self.assertTrue(d.evidence_anchor)

    def test_decide_respects_thresholds(self):
        eng = Engine()
        d = eng.diagnose("photosynthesis", "مش فاكر التفاصيل بس هي عملية مهمة جداً للنبات")
        self.assertEqual(d.outcome, "abstain")

    def test_compare_reports_resolution(self):
        eng = Engine()
        a = eng.diagnose("photosynthesis",
                         "السماد اللي بنحطه في الأرض هو غذاء النبات، الجذور بتمتصه.")
        b = eng.diagnose("photosynthesis",
                         "النبات بيصنع السكر بنفسه من ثاني أكسيد الكربون والمية، "
                         "والتربة بتوفر مية وأملاح بس.")
        cmp = compare_attempts(a, b)
        self.assertIn(cmp["verdict"], ("resolved", "unclear", "changed"))
        self.assertTrue(cmp["verdict_ar"])
        self.assertIsInstance(cmp["words_added"], list)


class TestAppSurface(unittest.TestCase):
    def test_meta_endpoint_shape(self):
        import app
        app.STATE["engine"] = Engine()
        m = app.meta()
        self.assertEqual(len(m["concepts"]), 5)
        self.assertIn("engine", m)
        self.assertIn("tau", m["thresholds"])
        self.assertTrue(m["concepts"][0]["misconceptions"][0]["probe_ar"])


if __name__ == "__main__":
    unittest.main()
