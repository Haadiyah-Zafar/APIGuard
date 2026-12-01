# APIGuard

APIGuard is a Python workbench for an Information Security course project. It reads an OpenAPI document and compares application policy with recorded test observations for ownership, authentication, readable and writable fields, and request quotas. Findings include the expected rule, observed facts, severity and a suggested fix.

## Run the course demo

Use Python 3.11 or newer in a virtual environment. From the repository root:

```sh
python -m pip install -r requirements.txt
python -m apiguard inventory examples/openapi.yaml
python -m apiguard review --spec examples/openapi.yaml --policy examples/policy.json --evidence examples/evidence.json
python -m apiguard serve
```

Open **http://127.0.0.1:5050**. Choose a run, open a case, inspect the evidence and record a review decision. The six synthetic cases produce **two findings, two passes, one inconclusive result and one unobserved case**. The calendar operation appears separately because it has no policy case.

Each review prints a run ID and writes `report.json` and `report.html` under `artifacts/reports/<run_id>/`. Run history and human labels are stored in `artifacts/history.sqlite`. To include later review decisions in a new export, run `python -m apiguard export RUN_ID --out artifacts/reviewed`, replacing `RUN_ID` with the value printed by the review command.

## Try the ML comparison

```sh
python -m apiguard evaluate --data examples/labeled.json --holdout synthetic-validation --out artifacts/evaluation
python -m apiguard review --spec examples/openapi.yaml --policy examples/policy.json --evidence examples/evidence.json --model artifacts/evaluation/model.json
python -m apiguard serve --evaluation artifacts/evaluation/evaluation.json
```

Stop the first dashboard with Ctrl+C before starting it again. On the Evaluation page, compare baseline and filtered confusion matrices, precision, recall, false-positive rate and missed cases. The model weights are stored as JSON. Human decisions and original evidence remain available for review.

## Components

| Component | Responsibility |
| --- | --- |
| Python CLI and PyYAML | Read local specifications, validate review inputs and run the workflow |
| Policy checks | Compare explicitly declared rules with typed facts from existing test records |
| SQLite and report writers | Store run history and labels and export portable HTML and JSON |
| Flask and Jinja | Browse run coverage, inspect a case and record a human decision |
| scikit-learn | Train logistic regression and evaluate held-out source groups |

The application operates on files and includes a loopback-only review dashboard. It does not log into target APIs, generate cross-account requests, or produce live scanner measurements. The included data is synthetic. Results for crAPI and VAmPI require separate, independently labeled observations from those targets. [Evidence format and coverage](docs/evidence.md) · [Evaluation methodology](docs/evaluation.md)

## Record and compare runs

To rehearse the evidence recorder and release comparison together, follow the [PowerShell demonstration and speaker guide](docs/demo-walkthrough.md). Use `python -m apiguard compare EARLIER_RUN_ID LATER_RUN_ID` or open **Compare runs** in the local dashboard.

## Test

```sh
python -m unittest discover -s tests -v
```
