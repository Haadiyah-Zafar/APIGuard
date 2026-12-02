import copy
import json
import tempfile
import unittest
from pathlib import Path

from apiguard.benchmark import SPLITS, generate, lab_app, observe
from apiguard.dashboard import create_app
from apiguard.evaluation import evaluate
from apiguard.reports import runs


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.temp.name)
        cls.db = cls.folder / "runs.sqlite"
        cls.rows, cls.manifest = generate(cls.folder / "data", cls.db)
        cls.model, cls.summary = evaluate(cls.rows, SPLITS["test"], threshold=None, validation=SPLITS["validation"])

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_balanced_executed_cases_and_independent_oracle(self):
        self.assertEqual(len(self.rows), 600)
        self.assertEqual(self.manifest["split_counts"], {"train": 360, "validation": 120, "test": 120})
        self.assertEqual(self.manifest["labels"], {"clear": 300, "issue": 300})
        self.assertEqual(len(runs(self.db)), 10)
        # Real nested leak with a collector that fails to recognize protected data.
        _, facts, truth, observed, _, _ = observe("ownership", 7, "secret", 3, 10)
        self.assertTrue(truth)
        self.assertFalse(facts["protected_data"])
        self.assertTrue(observed)
        # A generic error is clear in the independent oracle.
        self.assertFalse(observe("response_fields", 2, "secret", 3, 10)[2])
        # A skipped vulnerable case still contributes an issue label.
        result = observe("writable_fields", 11, "secret", 3, 10)
        self.assertTrue(result[2])
        self.assertFalse(result[3])

    def test_test_labels_never_change_fit_or_threshold(self):
        changed = copy.deepcopy(self.rows)
        for row in changed:
            if row["group"] in SPLITS["test"]:
                row["review"] = "clear" if row["review"] == "issue" else "issue"
        model, summary = evaluate(changed, SPLITS["test"], threshold=None, validation=SPLITS["validation"])
        self.assertEqual(model, self.model)
        self.assertNotEqual(summary["filtered"], self.summary["filtered"])
        self.assertEqual(sum(self.summary["baseline"][k] for k in ("tp","tn","fp","fn")), 120)
        self.assertGreater(self.summary["baseline"]["fn"], 0)

    def test_invalid_splits_rejected(self):
        for kwargs in [
            {"holdout": ["missing"]},
            {"holdout": SPLITS["test"], "validation": SPLITS["test"]},
            {"holdout": SPLITS["test"], "threshold": None},
        ]:
            with self.assertRaises(ValueError):
                evaluate(self.rows, **kwargs)

    def test_fixture_routes_match_recorded_operations(self):
        path = "/courses/ownership/sample"
        app, _, _ = lab_app("ownership", 1, "grade", 3, 10, resource_path=path)
        client = app.test_client()
        self.assertIn("grade", client.get(path).get_json())
        self.assertEqual(client.get("/record").status_code, 404)
        self.assertTrue(observe("ownership", 1, "grade", 3, 10, resource_path=path)[2])

