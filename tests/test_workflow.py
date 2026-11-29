import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from apiguard.__main__ import main
from apiguard.dashboard import create_app
from apiguard.reports import get_run, set_review

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class WorkflowTests(unittest.TestCase):
    def test_complete_course_demo(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as output:
            root = Path(tmp)
            db = root / "history.sqlite"
            self.assertEqual(main(["evaluate", "--data", str(EXAMPLES / "labeled.json"), "--holdout",
                                   "synthetic-validation", "--out", tmp]), 0)
            evaluation = json.loads((root / "evaluation.json").read_text("utf-8"))
            self.assertEqual(evaluation["test_cases"], 4)
            output.truncate(0)
            output.seek(0)
            self.assertEqual(main(["review", "--spec", str(EXAMPLES / "openapi.yaml"),
                                   "--policy", str(EXAMPLES / "policy.json"), "--evidence", str(EXAMPLES / "evidence.json"),
                                   "--model", str(root / "model.json"), "--db", str(db), "--out", tmp]), 0)
            run_id = json.loads(output.getvalue())["run_id"]
            report = get_run(db, run_id)
            self.assertEqual(len(report["results"]), 6)
            self.assertEqual(report["uncovered"], ["GET /calendar"])
            outcomes = [row["outcome"] for row in report["results"]]
            self.assertEqual(sorted(outcomes), sorted(["finding", "pass", "finding", "pass", "inconclusive", "unobserved"]))
            self.assertTrue(all("ml_score" in row for row in report["results"] if row["outcome"] == "finding"))
            self.assertTrue((root / run_id / "report.html").is_file())
            for case, label in [("record-fields", "issue"), ("anonymous-record", "clear")]:
                set_review(db, run_id, case, label)
            self.assertEqual(main(["dataset", "--runs", run_id, "--db", str(db), "--out", str(root / "labels.json")]), 0)
            self.assertEqual(len(json.loads((root / "labels.json").read_text("utf-8"))), 2)
            self.assertEqual(main(["export", run_id, "--db", str(db), "--out", str(root / "latest")]), 0)
            client = create_app(db, evaluation).test_client()
            self.assertIn(b"synthetic-validation", client.get("/evaluation").data)
            self.assertIn(b"record-fields", client.get(f"/runs/{run_id}?outcome=finding").data)

    def test_invalid_evidence_and_json_inventory(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            spec = Path(tmp) / "spec.json"
            spec.write_text('{"openapi":"3.0.3","paths":{}}', encoding="utf-8")
            self.assertEqual(main(["inventory", str(spec)]), 0)
            self.assertEqual(main(["review", "--spec", str(spec), "--policy", str(EXAMPLES / "policy.json"),
                                   "--evidence", str(EXAMPLES / "evidence.json"), "--db", str(Path(tmp) / "test.db")]), 2)
            self.assertFalse((Path(tmp) / "test.db").exists())
