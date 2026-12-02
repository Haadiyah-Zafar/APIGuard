# APIGuard

APIGuard is a Python security evidence workbench for Haadiyah's Information Security project. It reads OpenAPI 3.x operations, checks recorded observations against explicit authorization policies, stores reports, and evaluates a machine learning filter.

## Run the complete demonstration

Use Python 3.11 or newer. Open a terminal in this repository.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m apiguard benchmark
.\.venv\Scripts\python.exe -m apiguard serve
```

Open **http://127.0.0.1:5050/evaluation**. The benchmark executes 600 controlled local API cases, generates all data and model files, and saves 10 runs. The dashboard automatically reloads the default evaluation file when you refresh. Stop the server with Ctrl+C before restarting an updated version.

On macOS/Linux use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

## What the dataset establishes

The benchmark contains 10 application configurations, five checks, and 12 scenario modes per check. It has 300 issue cases and 300 clear cases.

| Primary split | Cases | Groups | Purpose |
| --- | ---: | ---: | --- |
| Training | 360 | 6 | Fit the filter on the 126 candidate findings |
| Validation | 120 | 2 | Choose the threshold without test labels |
| Test | 120 | 2 | Report final metrics across all cases |

The primary test produced the following results with scikit-learn 1.7.2.

| Metric | Rules | Rules + ML |
| --- | ---: | ---: |
| Precision | 80.95% | 100% |
| Recall | 56.67% | 55% |
| F1 | 66.67% | 70.97% |
| False positives | 8 | 0 |
| False negatives | 26 | 27 |

The filter removes eight false alarms and one genuine finding. A perfect precision value here does **not** establish perfect security coverage.

These are executed Flask fixtures sharing one implementation and 60 scenario templates. All 120 primary test cases share feature profiles seen during training. The benchmark is useful for reproducible functional evaluation, but it does not establish performance on unrelated APIs. crAPI and VAmPI evaluation remains pending. A separate scenario holdout excludes modes 08 and 09 from fitting and validation; it reuses the same observations and is reported separately.

[Dataset, protocol, measured results, and limitations](docs/evaluation.md) · [Detailed demo instructions and presenter script](docs/expanded-walkthrough.md)

## Dashboard

- **Run history** shows all saved runs and their outcomes.
- **View results** lists every case with severity and human review state.
- **Inspect evidence** opens the expected policy, recorded facts, and suggested fix.
- **Evaluation** shows splits, confusion counts, metrics, validation choices, per-check/group results, and every prediction.
- **Download all cases** exports a CSV. **Download evaluation** exports the complete JSON.
- **Compare runs** compares two snapshots of the same source group.

The evaluation table defaults to test cases. Select **All splits** to see all 600 cases. A result of FN is a known issue that was not retained as a finding; it can arise from a rule miss or from the ML filter.

## Review your own recorded evidence

```sh
python -m apiguard inventory examples/openapi.yaml
python -m apiguard review --spec examples/openapi.yaml --policy examples/policy.json --evidence examples/evidence.json
python -m apiguard review --spec examples/openapi.yaml --policy examples/policy.json --evidence examples/evidence.json --model artifacts/evaluation/model.json
```

Review stores JSON/HTML under `artifacts/reports/<run_id>/`. Human decisions and run history are in `artifacts/history.sqlite`. ML scores rank findings; original evidence remains available. The six-row course example and nine-row `examples/labeled.json` are smoke tests only.

To evaluate an independently labeled dataset:

```sh
python -m apiguard evaluate --data my-labeled.json --validation validation-api --holdout test-api --out artifacts/evaluation
```

Use `--threshold 0.5` to specify a fixed threshold. Without validation groups, the default is 0.5. Multiple validation and test groups are supported. For another output folder, use `serve --evaluation PATH/evaluation.json`.

## Components and current scope

| Component | Role |
| --- | --- |
| Python CLI / PyYAML | Parse local OpenAPI and validate evidence |
| Flask test client | Execute controlled benchmark requests in process |
| Policy checks | Ownership, authentication, exposed fields, writable fields, quota |
| SQLite | Save snapshots and human review labels |
| Flask / Jinja / CSS | Local dashboard and portable exports |
| scikit-learn | Logistic regression with grouped evaluation |

The benchmark makes requests only through an in-process client. The general workbench consumes recorded evidence. A generic session manager and live scanner for arbitrary APIs are future work. The dashboard binds to loopback.

[Evidence format](docs/evidence.md) · [Recorder](docs/recorder.md) · [Original comparison demo](docs/demo-walkthrough.md)

## Tests

```sh
python -m unittest discover -s tests -v
```
