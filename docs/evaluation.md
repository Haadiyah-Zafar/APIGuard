# Evaluation protocol and dataset card

## Purpose

Evaluate whether a learned filter reduces false alarms from the rule engine, and measure the detection cost. All labels are defined independently of the rule prediction. The filter operates only on candidate findings. An unobserved, inconclusive, or passing case with a true issue still counts as a false negative.

## Provenance

`python -m apiguard benchmark` executes 600 cases through Flask's in-process test client. No external API is contacted. Ten domain configurations use different private field names, public field counts and quotas. Each configuration executes five checks and 12 modes.

This is controlled generated data. It is not downloaded traffic, a published vulnerability dataset, crAPI data, or VAmPI data. The original nine manually written rows remain only as a small example.

For ownership/authentication, the oracle inspects whether the private field actually appeared, including a nested response. For exposure, it checks the actual private field. For assignment, it checks persisted state. For quotas, it completes an independent bounded probe even when the recorder stopped early. The oracle never uses the analyzer's outcome.

## Scenario modes

| Mode | Purpose |
| --- | --- |
| 00 | Ordinary denial or safe field/quota handling |
| 01 | Ordinary leak, unauthorized update, or quota violation |
| 02 | Clear case; exposure check receives an error object |
| 03 | Genuine issue, including leaks returned with HTTP 403 |
| 04 | Clear case, alternate denial/error/accepted response |
| 05 | Genuine issue; some collectors omit a required fact |
| 06 | Clear case; server error, missing state evidence, or short quota probe |
| 07 | Genuine issue; nested data or incomplete evidence |
| 08 | Clear case; error object or incomplete quota observation |
| 09 | Genuine issue; incomplete quota window where applicable |
| 10 | Additional safe control |
| 11 | Genuine issue with deliberately skipped observation |

Each mode is instantiated for five checks and ten configurations. The 600 cases share **60 scenario templates**. Modes are intentionally regular, which limits realism. Ten configurations are not ten independently developed API products.

## Primary split

| Split | Groups | Cases | Issue / clear |
| --- | --- | ---: | ---: |
| Train | courses, orders, tickets, bookings, invoices, projects | 360 | 180 / 180 |
| Validation | shipments, memberships | 120 | 60 / 60 |
| Test | reservations, subscriptions | 120 | 60 / 60 |

Only training rows with outcome `finding` fit the classifier. That is **126 rows, comprising 102 issues and 24 clear cases**. The whole 360-row training split is retained for audit.

A logistic regression classifier uses seed 17 and max_iter 500. Its 10 features are five one-hot check indicators, status availability, HTTP success, HTTP client error, capped fact count, and capped field count. Names, groups, case IDs, labels, and scenario numbers are excluded from the features. Saved JSON weights retain compatibility with earlier models.

The threshold grid is 0.05 to 0.95 in steps of 0.05. Validation F1 selects the threshold. Ties prefer higher recall and then the lower threshold. The selected primary threshold is 0.40. The test groups never participate in fitting or selection. A test flips all test labels and verifies that the model and selected threshold remain unchanged.

## Primary measured results

Python 3.11.9, scikit-learn 1.7.2. Re-run locally to capture your environment and timing.

| Metric | Rules | Success-status heuristic | Rules + ML |
| --- | ---: | ---: | ---: |
| TP | 34 | 28 | 33 |
| TN | 52 | 60 | 60 |
| FP | 8 | 0 | 0 |
| FN | 26 | 32 | 27 |
| Precision | 0.8095 | 1.0000 | 1.0000 |
| Recall | 0.5667 | 0.4667 | 0.5500 |
| F1 | 0.6667 | 0.6364 | 0.7097 |
| False-positive rate | 0.1333 | 0.0000 | 0.0000 |
| Accuracy | 0.7167 | 0.7333 | 0.7750 |

The heuristic keeps successful HTTP responses and quota findings without status codes. It removes useful findings when an error response still leaks data. This provides a simple baseline for assessing whether ML adds value.

The ML filter removes eight false positives and one true positive. The extra miss is `subscriptions / response_fields-03`, a real leak returned with HTTP 403. Its score is about 0.365, below the 0.40 threshold. Do not tune the threshold using this test observation.

The original rule engine misses 26 of 60 issue cases. Missing observations, incomplete facts, nested data and insufficient quota observations explain these failures. A filter cannot recover them. All raw findings remain available in saved runs.

## Supplementary scenario holdout

A separately fitted evaluation excludes complete scenario modes 08 and 09 from training and validation. It uses 400 training cases (130 candidate findings), 100 validation cases (modes 04/05), and 100 test cases. Its threshold is 0.55.

Rules give TP 40, TN 40, FP 10, FN 10. ML gives TP 40, TN 50, FP 0, FN 10. Precision changes from 80% to 100%, recall stays 80%, and F1 changes from 80% to 88.89%.

This is a stress evaluation on the **same 600 observations**. It is not an additional independent 100-case dataset, and its easier/different test composition means its scores should not replace the primary scores. Full results are in `scenario_holdout.json`.

## Audit artifacts

The command writes the following to `artifacts/evaluation/`.

- `labeled.json` contains all 600 cases, oracle labels, recorded facts, and rule outcomes.
- `manifest.json` records splits, counts, provenance, SHA-256 and measured execution time.
- `observations/<group>/` contains OpenAPI, policy, and evidence documents for replay.
- `model.json` contains the primary learned coefficients and threshold.
- `evaluation.json` contains every primary prediction and aggregate results.
- `scenario_holdout.json` contains the supplementary predictions.

Timing fields vary between executions, so full dataset hashes vary too. Scenario decisions and labels are deterministic. The manifest hash identifies the exact file from a particular run. Timing measures local fixture execution, not network scan throughput.

## Limits and next collection phase

The primary training data has 32 distinct feature profiles. Every primary test profile has appeared in training. Group separation avoids mixing application configuration IDs but does not create independent implementations or unseen feature distributions.

The effective diversity is much smaller than 600 independent real-world observations. Treat current metrics as functional proof of concept. There are only two test configurations. Do not report narrow confidence intervals based on an assumption of 120 independent real-world samples.

The next substantive improvement is independent evidence:

1. Run pinned versions of crAPI and VAmPI locally with two owned test accounts and seeded resources.
2. Implement target-specific fixtures to exercise supported endpoints and export normalized evidence.
3. Add patched variants and expected-denial cases to provide negative controls.
4. Record target/version, endpoint, user role, expected policy, response/state proof, and a reviewer label.
5. Have a second person review a subset and adjudicate disagreements.
6. Split by application/version before model selection. Keep duplicate requests and related resources together.
7. Freeze a new test set and compare rules, a simple heuristic, and ML using per-target and per-check metrics.
8. Expand only with meaningfully different permissions, schemas and failure conditions. Repeated rows alone do not strengthen the claim.

Do not silently combine generated and external data. Report their results separately. crAPI and VAmPI execution is not included in the present results.
