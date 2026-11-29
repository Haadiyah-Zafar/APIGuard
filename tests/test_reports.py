import tempfile
import unittest
from pathlib import Path
from apiguard.reports import export, get_run, runs, save_run, set_review


class ReportTests(unittest.TestCase):
    def test_roundtrip_review_and_escaping(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "history.sqlite"
            report = {"id": "run", "created": "2026-01-01", "group": "<unsafe>", "uncovered": [],
                      "results": [{"id": "case", "outcome": "finding", "operation": "GET /items"}]}
            save_run(path, report)
            self.assertEqual(runs(path)[0]["id"], "run")
            set_review(path, "run", "case", "issue")
            self.assertEqual(get_run(path, "run")["results"][0]["review"], "issue")
            set_review(path, "run", "case", "unreviewed")
            self.assertIsNone(get_run(path, "run")["results"][0]["review"])
            with self.assertRaises(KeyError):
                set_review(path, "run", "missing", "clear")
            export(tmp, report)
            self.assertIn("&lt;unsafe&gt;", (Path(tmp) / "report.html").read_text("utf-8"))
