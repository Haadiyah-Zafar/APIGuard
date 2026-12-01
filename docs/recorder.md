# Record evidence from your tests

Create one `EvidenceRecorder("course-records")` for the suite. Use a stable group name for releases of the same application. Each call supplies the case ID from your policy, its check type and the observed facts. Store a snapshot at the end of the suite. This example assumes an existing Flask test response for a flat student record.

```python
from apiguard.recorder import EvidenceRecorder

recorder = EvidenceRecorder("course-records")
body = response.get_json(silent=True)
facts = {"status": response.status_code}
if isinstance(body, dict):
    facts["returned_fields"] = sorted(body)
recorder.record("record-fields", "response_fields", **facts)
recorder.save("artifacts/course-evidence.json")
```

A missing field list leaves the check inconclusive. An empty list means the observed object had no fields. A skipped test should omit the case. The recorder rejects unexpected facts and repeated case IDs. Use symbolic IDs and field names only. For nested objects, supply the full field paths used by your policy. Parallel test processes should write separate files.

## Run the in-memory example

From the repository root, run `python -m examples.record_course`. It exercises two versions of a serializer and writes `before.json`, `after.json` and `skipped.json` under `artifacts/course-demo/`. The example supplies a synthetic 200 response status. Only the field names come from the returned object. Use a JSON file as the existing review command's `--evidence` argument. With the sample specification and policy, inspect the case named `record-fields`. Its three outcomes are finding, pass and unobserved.
