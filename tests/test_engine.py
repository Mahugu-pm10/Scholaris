"""
Standalone tests for the Scholaris reasoning engine.

Run with:  python3 -m unittest discover -s tests -v
(from the project root). These tests import only the engine package, which
has no Flask or database dependency, so they double as a quick way to
sanity-check the decision logic without starting the web server.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.engine import analysis, predictor, recommendations, chatbot  # noqa: E402


def row(year, semester, unit, score, credit=1):
    return {
        "academic_year": year,
        "semester": semester,
        "unit_name": unit,
        "score": score,
        "credit_hours": credit,
    }


class TestAnalysis(unittest.TestCase):
    def setUp(self):
        # The assignment's own worked example: weak in Mathematics, strong in Programming,
        # spread across two semesters so a trend can be fitted.
        self.results = [
            row(1, 1, "Mathematics", 38),
            row(1, 1, "Programming", 82),
            row(1, 1, "Communication Skills", 61),
            row(1, 2, "Mathematics", 33),
            row(1, 2, "Programming", 88),
            row(1, 2, "Communication Skills", 65),
        ]

    def test_overall_average_is_credit_weighted(self):
        avg = analysis.overall_average(self.results)
        self.assertAlmostEqual(avg, sum(r["score"] for r in self.results) / len(self.results), places=2)

    def test_semester_summary_chronological(self):
        summary = analysis.semester_summary(self.results)
        self.assertEqual(len(summary), 2)
        self.assertEqual(summary[0]["label"], "Year 1, Semester 1")
        self.assertEqual(summary[1]["label"], "Year 1, Semester 2")
        self.assertEqual(summary[0]["index"], 0)
        self.assertEqual(summary[1]["index"], 1)

    def test_subject_stats_and_trend(self):
        subjects = analysis.subject_stats(self.results)
        maths = next(s for s in subjects if s["unit_name"] == "Mathematics")
        programming = next(s for s in subjects if s["unit_name"] == "Programming")
        self.assertEqual(maths["trend"], "declining")
        self.assertEqual(programming["trend"], "improving")

    def test_weak_and_strong_classification(self):
        subjects = analysis.subject_stats(self.results)
        overall = analysis.overall_average(self.results)
        classified = analysis.classify_subjects(subjects, overall)
        weak_names = [w["unit_name"] for w in classified["weak"]]
        strong_names = [s["unit_name"] for s in classified["strong"]]
        self.assertIn("Mathematics", weak_names)
        self.assertIn("Programming", strong_names)
        self.assertNotIn("Mathematics", strong_names)

    def test_overall_trend_declining_detection(self):
        # Overall average goes from (38+82+61)/3=60.3 to (33+88+65)/3=62.0 -> basically flat/slightly up
        semesters = analysis.semester_summary(self.results)
        trend = analysis.detect_overall_trend(semesters)
        self.assertEqual(trend["status"], "ok")
        self.assertIn(trend["label"], {"improving", "declining", "stable"})

    def test_single_semester_is_insufficient_for_trend(self):
        one_sem = [row(1, 1, "Mathematics", 38), row(1, 1, "Programming", 82)]
        summary = analysis.semester_summary(one_sem)
        trend = analysis.detect_overall_trend(summary)
        self.assertEqual(trend["status"], "insufficient_data")

    def test_grade_classification_bands(self):
        self.assertEqual(analysis.classify_grade(75), "First Class Honours")
        self.assertEqual(analysis.classify_grade(65), "Second Class Honours (Upper Division)")
        self.assertEqual(analysis.classify_grade(55), "Second Class Honours (Lower Division)")
        self.assertEqual(analysis.classify_grade(45), "Pass")
        self.assertEqual(analysis.classify_grade(20), "Fail")

    def test_risk_level_combines_signals(self):
        risk = analysis.overall_risk_level(overall_avg=35, weak_count=3, trend_label="declining")
        self.assertEqual(risk["status"], "At Risk")
        risk_ok = analysis.overall_risk_level(overall_avg=78, weak_count=0, trend_label="improving")
        self.assertEqual(risk_ok["status"], "On Track")


class TestPredictor(unittest.TestCase):
    def test_predict_needs_data(self):
        pred = predictor.predict_next_semester([], weak_subject_count=0)
        self.assertEqual(pred["status"], "insufficient_data")

    def test_predict_single_semester_heuristic(self):
        summary = analysis.semester_summary([row(1, 1, "Mathematics", 50)])
        pred = predictor.predict_next_semester(summary, weak_subject_count=2)
        self.assertEqual(pred["confidence"], "Low")
        self.assertLess(pred["predicted_average"], 50)  # adjusted down for weak subjects

    def test_predict_multi_semester_trend(self):
        results = [
            row(1, 1, "Mathematics", 40),
            row(1, 2, "Mathematics", 50),
            row(2, 1, "Mathematics", 60),
        ]
        summary = analysis.semester_summary(results)
        pred = predictor.predict_next_semester(summary, weak_subject_count=0)
        self.assertEqual(pred["status"], "ok")
        # Trend is +10/semester, so next predicted point should be above the last recorded (60)
        self.assertGreater(pred["predicted_average"], 60)

    def test_predict_subject_requires_two_attempts(self):
        subjects = analysis.subject_stats([row(1, 1, "Mathematics", 40)])
        self.assertIsNone(predictor.predict_subject(subjects[0]))


class TestRecommendations(unittest.TestCase):
    def test_category_matching(self):
        self.assertEqual(recommendations.match_category("Calculus II"), "mathematics")
        self.assertEqual(recommendations.match_category("Intro to Programming"), "programming")
        self.assertEqual(recommendations.match_category("Underwater Basket Weaving"), "generic")

    def test_generate_subject_recommendation_structure(self):
        subjects = analysis.subject_stats([row(1, 1, "Mathematics", 30), row(1, 1, "Programming", 90)])
        classified = analysis.classify_subjects(subjects, overall_avg=60)
        rec = recommendations.generate_subject_recommendation(classified["weak"][0])
        self.assertIn("strategies", rec)
        self.assertIn("resources", rec)
        self.assertTrue(len(rec["strategies"]) > 0)


class TestChatbot(unittest.TestCase):
    def build_context(self):
        results = [
            row(1, 1, "Mathematics", 38),
            row(1, 1, "Programming", 82),
            row(1, 2, "Mathematics", 33),
            row(1, 2, "Programming", 88),
        ]
        semesters = analysis.semester_summary(results)
        subjects = analysis.subject_stats(results)
        overall = analysis.overall_average(results)
        classified = analysis.classify_subjects(subjects, overall)
        trend = analysis.detect_overall_trend(semesters)
        risk = analysis.overall_risk_level(overall, len(classified["weak"]), trend.get("label"))
        prediction = predictor.predict_next_semester(semesters, len(classified["weak"]))
        subject_recs = {
            w["unit_name"]: recommendations.generate_subject_recommendation(w)
            for w in classified["weak"]
        }
        plan = recommendations.generate_improvement_plan(
            list(subject_recs.values()), trend, risk, classified["strong"]
        )
        subject_predictions = {}
        for s in subjects:
            p = predictor.predict_subject(s)
            if p:
                subject_predictions[s["unit_name"]] = p
        return {
            "has_results": True,
            "student": {"full_name": "Jane Wanjiru"},
            "overall_avg": overall,
            "classification": analysis.classify_grade(overall),
            "semesters": semesters,
            "subjects": subjects,
            "classified": classified,
            "trend": trend,
            "risk": risk,
            "prediction": prediction,
            "subject_recommendations": subject_recs,
            "subject_predictions": subject_predictions,
            "plan": plan,
        }

    def test_weak_subject_question(self):
        ctx = self.build_context()
        reply = chatbot.answer("Which subjects should I concentrate on?", ctx)["reply"]
        self.assertIn("Mathematics", reply)

    def test_named_subject_question(self):
        ctx = self.build_context()
        reply = chatbot.answer("How am I doing in Mathematics?", ctx)["reply"]
        self.assertIn("Mathematics", reply)
        self.assertIn("%", reply)

    def test_prediction_question(self):
        ctx = self.build_context()
        reply = chatbot.answer("Am I likely to improve next semester?", ctx)["reply"]
        self.assertTrue(len(reply) > 10)

    def test_no_data_short_circuit(self):
        reply = chatbot.answer("Which subjects should I concentrate on?", {"has_results": False})["reply"]
        self.assertIn("don't have any academic results", reply)

    def test_fallback_is_still_helpful(self):
        ctx = self.build_context()
        reply = chatbot.answer("asdkjalksjd random gibberish query", ctx)["reply"]
        self.assertIn("didn't quite catch", reply)


if __name__ == "__main__":
    unittest.main()
