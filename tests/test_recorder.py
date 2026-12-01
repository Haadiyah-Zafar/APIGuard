import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from apiguard.checks import analyze
from apiguard.recorder import EvidenceRecorder
from examples.record_course import capture_suite, full_record, public_record


class RecorderTests(unittest.TestCase):
    def test_demo_inputs_reach_review(self):
        policy = [{"id": "record-fields", "check": "response_fields", "expected": ["name", "course"],
                   "operation": "GET /records/{id}"}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "evidence.json"
            for serializer, verdict in [(full_record, "finding"), (public_record, "pass"), (None, "unobserved")]:
                capture_suite(serializer, path)
                raw = path.read_text(encoding="utf-8")
                self.assertNotIn("Demo Student", raw)
                evidence = json.loads(raw)
                self.assertEqual(analyze({"GET /records/{id}": "required"}, policy,
                                         evidence["observations"])[0]["outcome"], verdict)

    def test_invalid_duplicate_and_mutable_inputs(self):
        with self.assertRaises(ValueError):
            EvidenceRecorder("bad group")
        recorder = EvidenceRecorder("group")
        for facts in ({"body": "secret"}, {"returned_fields": [123]}, {"status": 999}):
            with self.assertRaises(ValueError):
                recorder.record("case", "response_fields", **facts)
        fields = ["course"]
        recorder.record("case", "response_fields", returned_fields=fields)
        fields.append("grade")
        with self.assertRaises(ValueError):
            recorder.record("case", "response_fields")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "log.json"
            recorder.save(path)
            self.assertEqual(json.loads(path.read_text())["observations"][0]["facts"]["returned_fields"], ["course"])
            with patch("apiguard.recorder.os.replace", side_effect=OSError("busy")), self.assertRaises(OSError):
                recorder.save(path)
            self.assertEqual(list(Path(tmp).iterdir()), [path])
