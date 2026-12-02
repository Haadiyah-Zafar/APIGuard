import json
import tempfile
import unittest
from pathlib import Path
from apiguard.dashboard import create_app
from apiguard.reports import save_run


class DashboardEvaluationTests(unittest.TestCase):
    def test_refresh_downloads_filters_and_invalid_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            db, path = folder / "runs.sqlite", folder / "evaluation.json"
            save_run(db, {"id": "sample", "created": "2026", "group": "demo",
                          "operations": {}, "uncovered": [], "results": []})
            app = create_app(db, evaluation_path=path)
            app.config["TESTING"] = True
            client = app.test_client()
            self.assertIn(b"Generate evaluation results", client.get("/evaluation").data)
            counts = {"tp": 1, "tn": 1, "fp": 0, "fn": 1, "precision": 1.0,
                      "recall": 0.5, "false_positive_rate": 0.0, "f1": 0.6667, "accuracy": 0.6667}
            cases = [{"group": "demo", "id": name, "check": "ownership", "split": "test",
                      "truth": truth, "outcome": outcome, "facts": {}, "result": result,
                      "operation": "GET /record", "baseline_prediction": outcome == "finding",
                      "filtered_prediction": outcome == "finding", "ml_probability": score}
                     for name, truth, outcome, result, score in [
                         ("alert", "issue", "finding", "TP", 0.8),
                         ("clear", "clear", "pass", "TN", None),
                         ("missed", "issue", "unobserved", "FN", None)]]
            data = {"baseline": counts, "filtered": counts, "test_cases": 3, "holdout": ["demo"],
                    "training_findings": 2, "threshold": 0.5, "cases": cases, "missed": ["missed"]}
            path.write_text(json.dumps(data), encoding="utf-8")
            response = client.get("/evaluation?split=&result=FN")
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"Individual case results", response.data)
            self.assertIn(b"1 shown", response.data)
            self.assertEqual(len(client.get("/evaluation/download/json").get_json()["cases"]), 3)
            self.assertEqual(len(client.get("/evaluation/download/csv").data.splitlines()), 4)
            self.assertEqual(client.get("/evaluation/download/exe").status_code, 404)
            self.assertEqual(client.get("/runs/sample/download/html").status_code, 200)
            path.write_text("invalid", encoding="utf-8")
            self.assertIn(b"Cannot read evaluation results", client.get("/evaluation").data)
