import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from apiguard.__main__ import main
from apiguard.comparison import change, compare_runs
from apiguard.dashboard import create_app
from apiguard.reports import save_run


def case(outcome, **overrides):
    return {"id": "fields", "check": "response_fields", "operation": "GET /student",
            "expected": ["name", "course"], "outcome": outcome, **overrides}


class ComparisonTests(unittest.TestCase):
    def test_transitions_and_policy_precedence(self):
        finding = case("finding")
        for old, new, label in [
            (finding, case("pass", expected=["course", "name"]), "Resolved"),
            (finding, finding, "Still present"), (finding, case("unobserved"), "Fix unverified"),
            (finding, case("inconclusive"), "Fix unverified"), (finding, None, "Fix unverified"),
            (finding, case("pass", expected=["name"]), "Policy changed"),
            (finding, case("pass", operation="GET /other"), "Policy changed"),
            (case("pass"), finding, "New finding"), (None, finding, "Newly observed finding"),
            (case("unobserved"), finding, "Newly observed finding"), (None, case("pass"), "Case added"),
            (case("pass"), None, "Case removed"), (case("pass"), case("pass"), "Unchanged"),
            (case("inconclusive"), case("pass"), "Evidence changed"),
        ]:
            with self.subTest(label=label):
                self.assertEqual(change(old, new), label)

    def test_cli_and_web_agree_and_reject_mismatches(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "history.sqlite"
            for ident, group, day, outcome in [("before", "course", 1, "finding"), ("after", "course", 2, "pass"),
                                                ("other", "other", 3, "pass")]:
                save_run(db, {"id": ident, "group": group, "created": f"2026-01-0{day}T12:00:00+00:00",
                              "results": [case(outcome)]})
            for pair in [("before", "before"), ("after", "before"), ("before", "other")]:
                with self.assertRaises(ValueError):
                    compare_runs(db, *pair)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["compare", "before", "after", "--db", str(db)]), 0)
            self.assertEqual(json.loads(out.getvalue())["counts"], {"Resolved": 1})
            client = create_app(db).test_client()
            response = client.get("/compare?earlier=before&later=after")
            self.assertIn(b"Resolved", response.data)
            self.assertIn(b"/runs/after/cases/fields", response.data)
            self.assertEqual(client.get("/compare?earlier=after&later=before").status_code, 400)
            self.assertEqual(client.get("/compare?earlier=missing&later=after").status_code, 404)
            self.assertEqual(client.get("/compare").status_code, 200)
