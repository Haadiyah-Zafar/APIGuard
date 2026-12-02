# APIGuard detailed presentation script

Presentation: https://chatgpt.com/space/page_1e452fafff808191873f21b3571fdb64

## 1. APIGuard

Opening script
APIGuard is my Information Security project. It checks recorded API behavior against explicit security policies and helps a reviewer inspect the evidence. I will demonstrate the current implementation, explain how the dataset is generated, and report both the improvements and the failures. The results shown here come from controlled local Flask fixtures. They do not establish performance on unrelated production APIs.

## 2. The security problem

Simple explanation
An API is how an application asks a server for data. Authentication establishes who is calling. Authorization decides what that caller is allowed to access. A valid login does not automatically grant access to every record.

Technical explanation
The evidence workbench compares typed observations with an expected policy. For ownership, the recorded relationship is unrelated and the expected result is denial. A protected-data response can support a finding even when its HTTP status suggests an error. The tool needs application context because the OpenAPI file alone does not tell us which user owns a resource.

## 3. Current implementation and proposed extensions

Simple explanation
The proposal describes a full automated scanner. The present version is an evidence workbench with an executable local benchmark. It already parses specifications, analyzes policies, evaluates a filter, and displays results.

Technical explanation
The general review command consumes local evidence rather than crawling or logging into arbitrary targets. The new benchmark executes requests through Flask's in-process test client. It does not contact external hosts. A future live scanner will need explicit target adapters, owned accounts, resource ownership, bounded request generation, and allowlist enforcement.

## 4. Technology stack

Simple explanation
Python handles the project logic. Flask displays the dashboard and also lets us execute local API tests. SQLite saves runs. Scikit-learn trains a small model.

Technical explanation
The UI is server-rendered with Jinja and CSS; it does not require a separate React build. Model coefficients are saved as JSON rather than executable pickle files. The evaluation records its own dataset separation and predictions. The tested environment used Python 3.11.9 and scikit-learn 1.7.2. Requirements allow compatible versions, so record the actual environment when repeating the experiment.

## 5. Workflow and saved artifacts

Simple explanation
First we define what should happen, then record what actually happened. We compare those two things and save the result. The ML component can rank or filter rule findings. Finally we inspect the numbers and the individual cases.

Technical explanation
benchmark.py creates OpenAPI/policy/evidence documents for each configuration and calls the same inventory and analyze functions used by review. evaluation.py fits the model and calculates metrics. reports.py stores runs. dashboard.py renders saved records and reloads the evaluation file on each request. Human reviews are stored separately from the automated oracle labels.

## 6. Five supported security checks

Simple explanation
The checks cover who can read a record, whether login is required, which fields can be returned or changed, and how many requests may be accepted.

Technical explanation
The rule identifiers are ownership, authentication, response_fields, writable_fields, and rate_limit. Mass assignment uses changed persisted fields because a successful update response alone is not enough evidence. The quota check requires a matching, complete observation window. Each finding carries severity, facts, and suggested remediation. These checks do not exhaust the entire OWASP API Security Top 10.

## 7. Ownership and authentication

Simple explanation
For ownership, the user can be logged in and still lack permission for the object. For authentication, the request does not provide a valid session at all. These are different failures.

Technical explanation
The controlled fixture varies safe and vulnerable modes. The benchmark uses a known lab caller where appropriate and knows which private field should be protected. The independent oracle checks both direct and nested private fields. The collector deliberately misses some nested fields so the evaluation can measure those misses. This is a limited fixture model, not a complete multi-tenant authorization system.

## 8. Response fields and writable fields

Simple explanation
Excessive exposure means the response reveals more information than the caller should receive. Mass assignment means the API accepts changes to fields the caller should not control.

Technical explanation
The response-fields rule compares observed top-level field names with the expected allowlist. An error object containing error and message can look like extra fields even though the protected field was never returned. These are intentional false-positive cases in the benchmark. The assignment oracle compares before/after state. In some modes the recorder omits persisted_fields while the independent oracle still verifies the update, producing a measured miss.

## 9. Quota checks and incomplete evidence

Simple explanation
If we only send two requests, we cannot conclude that a server has no limit of ten requests. The observation needs to be sufficient for the claim.

Technical explanation
The fixture uses a logical counter rather than waiting in real time. Some modes stop the recorder early or mark the window incomplete. The oracle completes a separate bounded probe to establish the label. The evaluation then counts known quota failures with insufficient recorded evidence as misses. Timing results measure local execution only and must not be described as production throughput or denial-of-service testing.

## 10. Four rule outcomes

Simple explanation
The tool does not force every case into vulnerable or safe. It can say that evidence is incomplete or that a test was not recorded.

Technical explanation
Evaluation still includes all labeled test cases in the denominator. A known issue that is inconclusive or unobserved was not detected, so it counts as a false negative. This avoids calculating recall only among cases the rules already flagged. The dashboard shows these rule outcomes separately from the final TP/TN/FP/FN evaluation result.

## 11. Why the original dataset was insufficient

Simple explanation
The original small example was useful to prove that the commands run. It was not enough to justify a general performance claim.

Technical explanation
The expanded work adds a deterministic generator, controlled request execution, negative controls, saved observations, independent oracle labels, grouped validation, test predictions, and explicit failure analysis. However, increasing row count does not automatically increase independent diversity. The repeated fixture structure is disclosed in the dataset card and dashboard.

## 12. The expanded controlled dataset

Simple explanation
The new dataset is produced by running controlled API cases. It includes vulnerable behavior and safe behavior so we can measure both detection and false alarms.

Technical explanation
The configurations are courses, orders, tickets, bookings, invoices, projects, shipments, memberships, reservations, and subscriptions. These are configurations of a shared implementation rather than ten independent products. Each case stores the group, ID, check, operation, policy, facts, outcome, label, scenario, label source, and local elapsed time. It is not a Kaggle dataset or a collection of crAPI/VAmPI requests.

## 13. Scenario coverage

Simple explanation
We need more than easy successful detections. The benchmark also contains errors, missing facts, and cases where the status code disagrees with the data.

Technical explanation
Modes 00 through 11 are defined in benchmark.py. Odd modes generally represent an issue and even modes a clear control, which makes the fixture deliberately regular. The dataset card documents every mode. This regular structure helps reproduce functional behavior but does not capture the full distribution of real applications. Do not claim 600 distinct vulnerability types.

## 14. How ground truth is established

Simple explanation
Ground truth means our best known answer about whether the case really contains an issue. We establish it using the controlled API behavior rather than accepting whatever the scanner says.

Technical explanation
The recorder and oracle can disagree. For example, a nested protected field may be missed by the collector while the independent oracle sees it. A generic error object can trigger the fields rule even though the oracle knows no private field was disclosed. These disagreements produce false negatives and false positives. Labels are automated fixture labels; independent human adjudication remains a future validation step.

## 15. Training, validation, and test separation

Simple explanation
Training teaches the model. Validation chooses the decision threshold. Testing measures the final selected system on groups excluded from those steps.

Technical explanation
Training uses courses, orders, tickets, bookings, invoices, and projects. Only the 126 training rows already classified as findings fit the filter, comprising 102 true issues and 24 clear cases. The remaining training cases are retained for audit. Group separation prevents configuration IDs crossing splits but does not eliminate shared templates or features. That limitation is measured explicitly.

## 16. What the model learns from

Simple explanation
The model sees a short numeric summary of the evidence. It does not read the complete response body or understand the business application.

Technical explanation
evaluation.vector produces the established ten-feature schema. The same schema is used during fitting and scoring, preserving compatibility with earlier JSON models. Capping count features limits their scale, but it also causes different cases to share the same representation. The feature audit finds 32 distinct training profiles. Score values are logistic outputs and have not been calibrated as real-world vulnerability probabilities.

## 17. Model fitting and threshold selection

Simple explanation
The model gives each rule finding a score. The threshold decides which findings are retained. A lower threshold usually retains more cases, while a higher one may remove more false alarms and genuine issues.

Technical explanation
The threshold grid is fixed before reading primary test results. The selected model is then evaluated on every test case. A regression test flips the test labels and confirms that learned coefficients and the selected threshold remain identical. We do not adjust the threshold to rescue an observed test miss. The model only filters existing findings and cannot generate new detections.

## 18. How to read the metrics

Simple explanation
A false positive is a false alarm. A false negative is a real issue that the system misses. Precision concerns the reliability of alerts. Recall concerns coverage of actual issues.

Technical explanation
Undefined ratios are reported as undefined rather than silently converted to zero. The primary test contains 60 issues and 60 clear cases, so precision and false-positive rate use different denominators. Accuracy depends on this artificial class balance. It should not be presented as expected performance in a production system with a different prevalence of vulnerabilities.

## 19. Primary test results

Simple explanation
The filter makes the alerts cleaner. Precision rises from 80.95% to 100%, but recall falls from 56.67% to 55%. F1 rises from 66.67% to 70.97%.

Technical explanation
The rule system finds 34 true issues and raises eight false alarms. The ML filter retains 33 true issues and no false alarms. These are exact results from the recorded primary benchmark. The 100% precision applies to 33 retained findings in this controlled test; it does not mean the API is secure or that the model generalizes to unrelated targets. Source: artifacts/evaluation/evaluation.json generated by python -m apiguard benchmark.

## 20. Primary confusion counts

Simple explanation
The table shows exactly what changed. Eight false alarms disappeared. One genuine finding also disappeared. The original rule engine already missed 26 issues, and the filter cannot recover them.

Technical explanation
Baseline recall is 34/60. Filtered recall is 33/60. Baseline precision is 34/42. Filtered precision is 33/33. The database retains the raw rule outcomes and facts, while evaluation records which candidates would be kept by the filter. In the review workflow, ML scores rank findings; a reviewer can still inspect them all.

## 21. Results by security check

Simple explanation
The overall improvement is concentrated in one check. The response-fields rule mistakes some generic errors for excessive data exposure. ML removes those false alarms, while the other checks retain the same counts.

Technical explanation
The four response-fields errors per test group create eight false positives. The learned filter removes them, but it also removes a genuine response-fields leak in the subscriptions group. Per-check reporting prevents the aggregate metric from implying that every check improved. Each category has 12 issue and 12 clear cases in the primary test.

## 22. Failure analysis

Simple explanation
A failure can come from collecting the wrong facts, not collecting enough facts, or filtering out a valid alert. Each requires a different fix.

Technical explanation
A recursive schema-aware collector could address nested data. Better fixture coverage could reduce missing observations. Complete bounded quota probes could reduce inconclusive quota results. The extra ML false negative suggests the current status/count representation is insufficient. These are directions for future changes; the current primary test must remain frozen when evaluating those changes, and new model selection requires a new validation protocol.

## 23. Comparison with a simple filter

Simple explanation
We should ask whether a simple rule can remove the same false alarms. Keeping only successful HTTP responses removes the errors, but it also misses genuine leaks returned with error statuses.

Technical explanation
The status heuristic keeps 28 true findings, compared with 33 for ML, while both produce zero false positives in this test. This supports a limited claim that the learned filter outperformed this particular simple heuristic on these fixtures. It does not prove that ML is necessary or better than every possible hand-written rule. An error-schema-aware analyzer is a useful future baseline.

## 24. Supplementary scenario holdout

Simple explanation
The primary split separates application configurations. The supplementary experiment instead separates scenario modes, asking whether the filter works on excluded modes within the same controlled fixture family.

Technical explanation
The stress model fits on 130 candidate findings and uses a separate validation threshold of 0.55. Rules produce TP40/TN40/FP10/FN10. ML produces TP40/TN50/FP0/FN10. The test composition differs from the primary test. These scores must not replace the primary result or be added as another independent dataset. Full case predictions are saved in scenario_holdout.json. Mode choice was specified before running this separate experiment.

## 25. What the benchmark cannot establish

Simple explanation
The project is stronger because it now has reproducible tests and visible failures. The larger dataset still shares much of its underlying behavior. It is not enough to claim general-purpose API security detection.

Technical explanation
The coarse feature representation creates extensive overlap even across group-separated splits. Labels are defined by automated fixture oracles without independent human adjudication. Rate limits use logical windows. The benchmark does not cover browser OAuth, arbitrary session management, business logic, or real network behavior. These caveats are part of the result, not an optional footnote.

## 26. Dashboard walkthrough

Simple explanation
The dashboard lets a reviewer move from a headline number to the case that caused it. It uses clear actions such as View results, Inspect evidence, Download evaluation, and Apply filters.

Technical explanation
The evaluation route reloads the configured JSON file on refresh, so generating it after starting the dashboard no longer requires a restart. The default file is artifacts/evaluation/evaluation.json. The table defaults to test cases. All splits displays all 600 cases. Case facts are escaped in Jinja, download data remains available, and human review submissions retain CSRF protection.

## 27. Setup and execution

Simple walkthrough
Open the repository folder in a terminal. Create a virtual environment, install the requirements, run benchmark, and start serve. Open the local evaluation URL. The benchmark creates the dataset, fits the model, evaluates it, and adds ten runs to the database.

Technical details
Using the virtual environment's Python executable avoids PowerShell activation-policy issues. On macOS/Linux replace the Windows executable path with .venv/bin/python. If using an already activated environment, python -m apiguard benchmark and python -m apiguard serve are sufficient. A custom output folder requires serve --evaluation PATH/evaluation.json. Do not launch the app from another folder because relative artifact paths depend on the working directory.

## 28. A five-minute demonstration

Presenter script
I will first show a saved run and the facts behind an individual finding. Next I will open the evaluation page. The model was trained on candidate findings from six configurations, its threshold was selected on two other configurations, and final metrics use two test configurations. The filter removes all eight false alarms, but it also removes one true finding. I can show that case directly. Finally, I can download the case-level results and reproduce the experiment using the benchmark command.

If the page is empty, check the working directory and evaluation path, run benchmark, and refresh. If the UI still looks old, stop the old Flask process and restart the new code.

## 29. What Compare runs does

Simple explanation
Compare runs helps answer whether the API changed after a fix or release. Evaluation helps answer how accurate our detection system is. Those are different tasks.

Technical explanation
comparison.py matches IDs and checks the expected policy under the same source group. It validates chronological order. A finding that disappears because a case was skipped should not be labeled resolved. Re-running the identical benchmark reuses stable snapshot IDs, so it does not create a meaningful before/after pair. Use the existing recorder/course comparison demo to create two distinct snapshots of the same group.

## 30. The next meaningful data extension

Simple explanation
The best next step is to collect evidence from independently developed APIs. More copies of the same case will not solve the generalization problem.

Technical explanation
Implement target-specific evidence adapters and deterministic fixtures. Keep related users, objects, and duplicate requests together when splitting. Preserve separate reports for generated fixtures and external targets. Count coverage by independently distinct authorization policies and endpoints, not merely by number of repeated HTTP requests. This deck does not claim crAPI or VAmPI experiments have been completed. Primary target sources are https://github.com/OWASP/crAPI and https://github.com/erev0s/VAmPI.

## 31. Safeguards and scope boundaries

Simple explanation
All current benchmark requests are made against local fixtures. A future live scanner needs stronger target and request controls because it will interact with actual applications.

Technical explanation
The fixture uses Flask's in-process client and a fixed route. The dashboard binds to loopback and restricts trusted hosts. Evidence is normalized to permitted typed facts. None of these should be represented as a completed generic target allowlist implementation; that is a required future live-scanner control. No third-party scanning or disclosure sending is part of this demonstration.

## 32. Defensible project conclusion

Closing script
My project now has a reproducible local benchmark and a transparent evaluation workflow. I can show exactly where each label came from, how the model was trained, and which cases were missed. The model improves precision and F1 on the primary controlled test, with a small reduction in recall. I do not claim that these results establish production API security performance. My next milestone is independent, versioned evidence from crAPI and VAmPI, including safe controls and reviewed labels.

## 33. Questions to prepare for

Detailed answers
The dataset is generated by executing owned local API fixtures. The primary model fits only the 126 training findings because its role is to filter candidate alerts. Configuration-based splits reduce one form of leakage, but shared templates remain and are explicitly audited. Perfect precision means every retained finding in this test is genuine; it says nothing about all the issues that were not retained. The simple heuristic gets 46.67% recall compared with ML's 55% at the same observed precision. Independent target experiments are needed before drawing a wider conclusion.

Code references
apiguard/benchmark.py defines fixtures and splits. apiguard/evaluation.py defines features, fitting, threshold selection, and metrics. docs/evaluation.md records the dataset card and limitations. The full per-case outputs are generated under artifacts/evaluation/.
