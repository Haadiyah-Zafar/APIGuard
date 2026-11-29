import unittest
from apiguard.evaluation import evaluate, metrics, score


def sample(group, index, label, outcome="finding"):
    return dict(group=group, id=str(index), review=label, outcome=outcome, facts={},
                check="ownership" if label == "issue" else "authentication")


class EvaluationTests(unittest.TestCase):
    def test_heldout_and_missed_baseline(self):
        rows = [sample("train", 1, "issue"), sample("train", 2, "clear"),
                sample("test", 1, "issue", "pass"), sample("test", 2, "clear")]
        model, summary = evaluate(rows, "test")
        self.assertEqual(summary["baseline"]["fn"], 1)
        self.assertIn("1", summary["missed"])
        self.assertLess(score(model, rows[1]), score(model, rows[0]))
        self.assertIsNone(metrics([False], [False])["recall"])

    def test_duplicate_groups_or_one_class_rejected(self):
        train = sample("train", 1, "issue")
        for rows in [[train], [train, train, sample("test", 1, "clear")]]:
            with self.assertRaises(ValueError):
                evaluate(rows, "test")
