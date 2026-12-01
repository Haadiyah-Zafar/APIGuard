# APIGuard testing and presentation walkthrough

Use this five-minute demo after merging the recorder and comparison PRs. All commands below are for **PowerShell**, from the repository root, in the same terminal. The example uses two local serializers and synthetic student data. It makes no network requests to an API.

## 1. Set up and verify the project

Use Python 3.11 or newer. If you already have a checkout, switch to main and pull the merged PRs. For a fresh checkout, clone the project first.

```powershell
git clone https://github.com/Haadiyah-Zafar/APIGuard.git
cd APIGuard
python -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python -m unittest discover -s tests -v
```

**Expect** the test runner to finish with `OK`. The new tests cover recorder validation, a failing export, changed policy, missing evidence, CLI and dashboard comparisons.

**Say** “This is an offline security review. The application test supplies an observation. APIGuard evaluates that observation against the documented rule.”

## 2. Identify the operation and its rule

```powershell
& $python -m apiguard inventory examples/openapi.yaml
Get-Content examples/policy.json
```

Find `GET /records/{id}`. In `policy.json`, find case `record-fields`. It permits the response fields `name` and `course`.

**Say** “The specification tells me the operation exists. The policy tells me which fields this caller may read.”

## 3. Generate three snapshots in the application test

```powershell
& $python -m examples.record_course
Get-Content artifacts/course-demo/before.json
Get-Content artifacts/course-demo/after.json
Get-Content artifacts/course-demo/skipped.json
```

The first serializer includes `grade`. The corrected serializer selects only `name` and `course`. Both produce a JSON-shaped object and the example supplies status 200. The third run skips the test. Its observations array is empty. Inspect `examples/record_course.py` to show where the recorder reads the field names.

**Say** “The recorder stores the names of returned fields. The student’s name and grade values do not enter the evidence file.”

## 4. Review all three files and keep their run IDs

```powershell
$common = @("--spec", "examples/openapi.yaml", "--policy", "examples/policy.json")
$before = & $python -m apiguard review @common --evidence artifacts/course-demo/before.json | ConvertFrom-Json
$after = & $python -m apiguard review @common --evidence artifacts/course-demo/after.json | ConvertFrom-Json
$skipped = & $python -m apiguard review @common --evidence artifacts/course-demo/skipped.json | ConvertFrom-Json
$before, $after, $skipped | Format-Table run_id, findings
```

**Expect** finding counts of 1, 0 and 0. On `record-fields`, the verdicts are finding, pass and unobserved. The other five policy cases stay unobserved in all three runs. Open the first run’s report if you want to show its details offline:

```powershell
Invoke-Item (Join-Path $before.reports "report.html")
```

## 5. Verify the fix and the skipped-test control

```powershell
& $python -m apiguard compare $before.run_id $after.run_id
& $python -m apiguard compare $before.run_id $skipped.run_id
```

| Comparison | Earlier | Later | Expected change for record-fields |
| --- | --- | --- | --- |
| Before vs. corrected | finding | pass | Resolved |
| Before vs. skipped | finding | unobserved | Fix unverified |

**Say** “Both later reports contain zero findings. Only the corrected run observed a passing result under the same policy. The skipped test leaves the fix unverified.”

## 6. Show the same evidence in the dashboard

```powershell
& $python -m apiguard serve
```

Open **http://127.0.0.1:5050/compare**. Choose the earlier and later IDs you saved in step 4, then select **Compare**. Click either outcome in the `record-fields` row to inspect that run’s evidence. On the case page you may record a human review. A rerun with a changed operation, check or expected policy is marked **Policy changed**. To repeat the demo, use the new IDs printed by step 4. Stop the local server with Ctrl+C.

## Optional ML explanation

To demonstrate the separate evaluation feature:

```powershell
& $python -m apiguard evaluate --data examples/labeled.json --holdout synthetic-validation --out artifacts/evaluation
& $python -m apiguard serve --evaluation artifacts/evaluation/evaluation.json
```

Open **Evaluation**. Precision describes the fraction of flagged cases that were genuine issues. Recall describes the fraction of known issues found. Logistic regression ranks candidates. The release comparison uses the original rule verdicts. These synthetic examples demonstrate the workflow and supply no estimate of accuracy on crAPI or VAmPI.

## Three questions to rehearse

1. **Why does a 200 response produce different outcomes?** The response-fields rule checks which names were returned. Two successful responses can contain different fields.
2. **What if the developer expands the allowed list to include grade?** The case is marked Policy changed. That change needs separate review.
3. **Why save run IDs?** A run ID identifies one stored snapshot. Comparing two IDs lets you inspect the exact earlier and later evidence, even after more tests run.
