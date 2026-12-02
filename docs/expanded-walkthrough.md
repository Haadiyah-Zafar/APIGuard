# Detailed demonstration and presenter guide

The expanded presentation is available at https://chatgpt.com/space/page_1e452fafff808191873f21b3571fdb64. It contains 33 slides with detailed speaker notes. The previous short deck remains available separately.

## Setup on Windows

1. Merge the benchmark/evaluation PR first and the dashboard PR second. Pull the updated main branch.
2. Open PowerShell in the APIGuard repository.
3. Create an environment and install the dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

4. Run the automated checks.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

5. Execute the benchmark and read its printed summary.

```powershell
.\.venv\Scripts\python.exe -m apiguard benchmark
```

Expect 600 cases, a 360/120/120 split, 126 training findings and threshold 0.4. The primary test should show rules TP34/TN52/FP8/FN26 and ML TP33/TN60/FP0/FN27 in the documented environment. Local timing will differ.

6. Stop any older dashboard using Ctrl+C in its terminal. Start the updated dashboard.

```powershell
.\.venv\Scripts\python.exe -m apiguard serve
```

7. Open http://127.0.0.1:5050/evaluation. Keep the server terminal open.

## If the Evaluation page is empty

Check that the terminal is in the repository root. The default file is `artifacts/evaluation/evaluation.json`. Run benchmark, then refresh. The updated dashboard reloads this file automatically.

If you used another output directory, provide its file explicitly:

```powershell
.\.venv\Scripts\python.exe -m apiguard serve --evaluation C:\path\to\evaluation.json
```

If the port is occupied, stop the old process or use `--port 5051` and open http://127.0.0.1:5051/evaluation. If the page looks unchanged after pulling the code, stop and restart Flask; refreshing alone does not replace running Python code.

## Demonstration sequence

1. Open **Run history**. There should be ten controlled benchmark configurations plus any earlier runs.
2. Choose **View results** on one configuration. Show all four rule outcomes.
3. Choose **Inspect evidence** on a finding. Explain the expected policy, observed facts and suggested fix.
4. Return to **Evaluation**. Explain the primary split and that the classifier fits 126 candidate findings.
5. Show the precision/recall/F1 table and all confusion counts.
6. Show the per-check results. Response-field checks account for the false-positive reduction.
7. Filter to **Test**, **Missed issue**, and search `subscriptions`. Inspect `response_fields-03`.
8. Choose **All splits** or **Show all cases** to display all 600 predictions.
9. Use **Download all cases** and **Download evaluation**.
10. Explain the shared-template/feature-profile caveats and the separately reported scenario holdout.

## A simple explanation you can say

“APIGuard compares what an API should allow with what it actually did. For example, one user should not receive another user's private information. The tool records evidence, applies security rules, and shows the result.

I expanded the original tiny example into 600 executed local cases. The dataset has safe cases, vulnerable cases, errors, incomplete evidence, and skipped observations. Each case gets a label from the actual response or stored state, independently of the rule result.

The model learns from candidate findings in the training groups. A separate validation set chooses the threshold, and a test set measures the result. On the primary test, the filter removes eight false alarms but also removes one genuine finding. Precision improves, while recall slightly decreases. I show both effects.

These are configurations of one controlled API implementation. The next stronger validation step is to collect independent evidence from crAPI and VAmPI.”

## Technical explanation

“OpenAPI inventory supplies the operation mapping and declared authentication. Explicit policies express expected denial, allowed field sets, or quotas. The recorder validates normalized typed facts. The analyzer emits finding, pass, inconclusive, or unobserved.

The benchmark executes Flask test-client requests and uses response/state oracles for labels. It writes replayable specifications, policies and evidence. The primary split groups six configurations for training, two for validation and two for testing.

Logistic regression fits 126 candidate findings with ten numeric features and seed 17. A prespecified validation grid selects threshold 0.40 by F1, then recall. Every labeled test case contributes to the final metrics, including cases the rules failed to flag.

The evaluation preserves per-case predictions and evidence. A separate regrouping by scenario mode excludes modes 08/09 from training and validation. It is an additional experiment on the same data, with results reported separately.”

## Understanding the additional experiment

The supplementary split uses 400 training cases, 100 validation cases, and 100 test cases. Its model uses 130 candidate findings. Rules produce 40 true positives, 10 false positives and 10 false negatives. ML removes those 10 false positives without changing recall. The test composition differs from the primary test.

To inspect its full results in the dashboard:

```powershell
.\.venv\Scripts\python.exe -m apiguard serve --port 5051 --evaluation artifacts/evaluation/scenario_holdout.json
```

Open http://127.0.0.1:5051/evaluation. Do not add these 100 cases to the dataset size; they are already included in the 600 observations.

## Re-evaluating the saved primary dataset

```powershell
.\.venv\Scripts\python.exe -m apiguard evaluate --data artifacts/evaluation/labeled.json --validation shipments memberships --holdout reservations subscriptions --out artifacts/reevaluation
```

The model and primary metrics should agree with the benchmark. The generic evaluate command does not attach the benchmark manifest or run the additional scenario experiment.

## Compare runs demonstration

The benchmark reuses identical snapshot IDs, so repeating it does not create a before/after fix experiment. Use [the recorder and comparison walkthrough](demo-walkthrough.md) to create two distinct snapshots of the same source group.

Compare runs matches stable case IDs and identifies changes. A finding that becomes a pass can be resolved. A missing or inconclusive observation cannot verify a fix. A changed policy is reported separately. Comparing different source groups is rejected.

## Questions to prepare for

- **Is 600 a large real-world dataset?** It is a larger controlled benchmark, with 60 shared scenario templates and one implementation. It is not 600 independent production vulnerabilities.
- **How many rows train ML?** 126 candidate findings in the primary experiment, drawn from the 360 training cases.
- **What does perfect precision mean?** All 33 retained primary test findings are genuine in this benchmark. There are still 27 missed issues.
- **Can ML recover missed vulnerabilities?** This filter cannot. It only acts on existing findings.
- **Why not improve the rules directly?** That is a valid alternative. The current evaluation includes a simple status heuristic, and an error-schema-aware rule is an appropriate next baseline.
- **Why separate applications?** It prevents the same configuration crossing train/test, but shared templates still limit independence.
- **What would strengthen the claim next?** Independent target/version splits, patched controls, reviewed labels, a duplicate audit, and results separated by target and check.
