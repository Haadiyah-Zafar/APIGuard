import unittest
from apiguard.checks import analyze, decide


class RuleTests(unittest.TestCase):
    def test_ownership_and_anonymous_access(self):
        self.assertEqual(decide("ownership", "deny", {"status": 200}), "inconclusive")
        self.assertEqual(decide("ownership", "deny", {"status": 403, "relationship": "unrelated",
                                                     "protected_data": True}), "finding")
        for flag, expected in [(False, "pass"), (True, "inconclusive")]:
            self.assertEqual(decide("authentication", "deny", {"authenticated": flag, "status": 401,
                                                                "protected_data": False}), expected)

    def test_property_checks_and_sensitive_inputs(self):
        for rule, key in [("response_fields", "returned_fields"), ("writable_fields", "persisted_fields")]:
            self.assertEqual(decide(rule, ["name"], {key: ["name", "role"]}), "finding")
            self.assertEqual(decide(rule, ["name"], {key: ["name"], "status": 200}), "pass")
            with self.assertRaises(ValueError):
                decide(rule, ["name"], {key: [], "Authorization": "secret"})

    def test_rate_window(self):
        expected = {"window_seconds": 60, "max_requests": 5}
        facts = {"window_seconds": 60, "attempted": 8, "accepted": 6, "complete": True}
        for extra, result in [({}, "finding"), ({"accepted": 5}, "pass"),
                              ({"window_seconds": 30}, "inconclusive"), ({"complete": False}, "inconclusive")]:
            self.assertEqual(decide("rate_limit", expected, facts | extra), result)

    def test_missing_and_invalid_cases(self):
        ops = {"GET /x": "required"}
        case = {"id": "a", "check": "ownership", "operation": "GET /x", "expected": "deny"}
        self.assertEqual(analyze(ops, [case], [])[0]["outcome"], "unobserved")
        for cases, obs in [([case, case], []), ([], [{"case": "a", "facts": {}}])]:
            with self.assertRaises(ValueError):
                analyze(ops, cases, obs)
