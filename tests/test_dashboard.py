import tempfile
import unittest
from pathlib import Path
from apiguard.dashboard import create_app
from apiguard.reports import get_run, save_run


class DashboardTests(unittest.TestCase):
    def test_navigation_and_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "runs.db"
            save_run(path, {"id": "one", "created": "2026", "group": "demo", "operations": {}, "uncovered": [],
                            "results": [{"id": "x", "operation": "GET /x", "outcome": "pass",
                                         "check": "ownership", "expected": "deny", "facts": {}}]})
            client = create_app(path).test_client()
            for url in ("/", "/runs/one", "/evaluation", "/runs/one/cases/x", "/static/app.css"):
                response = client.get(url)
                self.assertEqual(response.status_code, 200)
                response.close()
            dst = "/runs/one/cases/x/review"
            self.assertEqual(client.post(dst, data={"label": "issue"}).status_code, 403)
            with client.session_transaction() as session:
                token = session["csrf"]
            self.assertEqual(client.post(dst, data={"csrf": token, "label": "issue"}).status_code, 303)
            self.assertEqual(get_run(path, "one")["results"][0]["review"], "issue")
            self.assertEqual(client.get("/runs/missing").status_code, 404)
