import unittest

from training.score_evaluation import DIMENSIONS, score_report


class EvaluationScoringTests(unittest.TestCase):
    def setUp(self):
        self.report = {
            "benchmark": "test-v2",
            "checkpoint_sha256": "abc",
            "tasks_sha256": "def",
            "results": [
                {"id": "a", "category": "matematica", "difficulty": "facil"},
                {"id": "b", "category": "portugues", "difficulty": "dificil"},
            ],
        }
        self.review = {"scores": [
            {"id": task_id, **{dimension: 4 for dimension in DIMENSIONS}}
            for task_id in ("a", "b")
        ]}

    def test_scores_aggregate_by_category_difficulty_and_dimension(self):
        result = score_report(self.report, self.review)
        self.assertEqual(result["scored_task_count"], 2)
        self.assertEqual(result["overall"]["mean_0_to_4"], 4.0)
        self.assertEqual(result["by_category"]["matematica"]["tasks"], 1)
        self.assertEqual(result["by_difficulty"]["dificil"]["tasks"], 1)

    def test_missing_task_score_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing scores"):
            score_report(self.report, {"scores": self.review["scores"][:1]})

    def test_out_of_range_score_is_rejected(self):
        review = {"scores": [dict(row) for row in self.review["scores"]]}
        review["scores"][0]["correctness"] = 5
        with self.assertRaisesRegex(ValueError, "0 to 4"):
            score_report(self.report, review)

    def test_duplicate_task_score_is_rejected(self):
        review = {"scores": self.review["scores"] + [self.review["scores"][0]]}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            score_report(self.report, review)


if __name__ == "__main__":
    unittest.main()
