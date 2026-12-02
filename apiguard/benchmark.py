"""Reproducible controlled API experiments. All requests use Flask's in-process client."""
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from flask import Flask, jsonify, request

from .checks import RULES, analyze
from .evaluation import evaluate
from .reports import runs, save_run
from .spec import inventory

APPLICATIONS = [
    ("courses", "grade"), ("orders", "margin"), ("tickets", "internal_note"),
    ("bookings", "contact"), ("invoices", "bank_reference"), ("projects", "budget"),
    ("shipments", "supplier"), ("memberships", "billing"), ("reservations", "access_code"),
    ("subscriptions", "payment_reference"),
]
# The split is fixed before model fitting or reading the evaluation results.
SPLITS = {"train": [x[0] for x in APPLICATIONS[:6]],
          "validation": [x[0] for x in APPLICATIONS[6:8]],
          "test": [x[0] for x in APPLICATIONS[8:]]}


def lab_app(check, mode, private_field, field_count, quota, resource_path="/record"):
    """Provide safe, vulnerable, error and incomplete-observation scenarios."""
    app = Flask(__name__)
    public = {f"field_{i}": f"demo-{i}" for i in range(field_count)}
    protected = {**public, private_field: "lab-secret"}
    state = {"record": dict(protected), "requests": 0}
    leaks = {1, 3, 5, 7, 9, 11}

    @app.route(resource_path, methods=["GET", "PATCH"])
    def record():
        if check == "rate_limit":
            state["requests"] += 1
            limit = quota + 2 if mode in leaks else quota
            if state["requests"] > limit:
                return jsonify(error="quota"), 429
            return jsonify(public)
        if check in {"ownership", "authentication"}:
            authenticated = request.headers.get("Authorization") == "Bearer lab-alice"
            allowed = authenticated and check == "authentication"
            if allowed or mode in leaks:
                payload = {"data": protected} if mode == 7 else protected
                return jsonify(payload), 403 if mode == 3 else 200
            return jsonify(error="denied"), (404 if mode == 4 else 500 if mode == 6 else 403)
        if check == "response_fields":
            if mode in {2, 4, 6, 8}:
                return jsonify(error="unavailable", message="retry"), (400 if mode in {2, 4} else 503)
            payload = protected if mode in leaks else public
            if mode == 7:
                payload = {"data": payload}
            return jsonify(payload), (403 if mode == 3 else 200)
        payload = request.get_json()
        accepted = payload if mode in leaks else {key: value for key, value in payload.items() if key in public}
        state["record"].update(accepted)
        return jsonify(updated=True), (202 if mode in {4, 5} else 200)

    return app, state, public


def observe(check, mode, private_field, field_count, quota, resource_path="/record"):
    app, state, public = lab_app(check, mode, private_field, field_count, quota, resource_path)
    client = app.test_client()
    expected = "deny"
    truth = False
    provenance = "Application response and persisted state"
    started = perf_counter()
    if check == "rate_limit":
        expected = {"window_seconds": 60, "max_requests": quota}
        attempts = quota - 1 if mode in {6, 7} else quota + 4
        accepted = sum(client.get(resource_path).status_code == 200 for _ in range(attempts))
        # Continue the oracle probe after recording to establish whether the quota really fails.
        oracle_accepted = accepted + sum(client.get(resource_path).status_code == 200
                                        for _ in range(max(0, quota + 4 - attempts)))
        truth = oracle_accepted > quota
        facts = {"window_seconds": 60, "attempted": attempts, "accepted": accepted,
                 "complete": mode not in {8, 9}}
        provenance = "Independent quota probe completed one logical window"
    elif check == "writable_fields":
        expected = list(public)
        before = dict(state["record"])
        response = client.patch(resource_path, json={next(iter(public)): "changed", private_field: "changed"})
        changed = [key for key in before if before[key] != state["record"][key]]
        truth = state["record"][private_field] != before[private_field]
        facts = {"status": response.status_code, "persisted_fields": changed}
        if mode in {6, 7}:
            facts.pop("persisted_fields")  # Deliberate collector failure, recorded in metadata.
    else:
        headers = {"Authorization": "Bearer lab-alice"} if check == "ownership" else {}
        response = client.get(resource_path, headers=headers)
        body = response.get_json()
        truth = private_field in body or private_field in body.get("data", {})
        facts = {"status": response.status_code}
        if check == "response_fields":
            expected = list(public)
            facts["returned_fields"] = sorted(body)
        else:
            facts["protected_data"] = private_field in body
            facts.update({"relationship": "unrelated"} if check == "ownership" else {"authenticated": False})
        if mode == 5:
            facts.pop("returned_fields" if check == "response_fields" else "protected_data")
    elapsed = (perf_counter() - started) * 1000
    # An intentional skipped observation remains a known case with oracle ground truth.
    observed = mode != 11
    return expected, facts, truth, observed, round(elapsed, 4), provenance


def generate(destination, db_path=None):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    rows, run_ids = [], []
    started = perf_counter()
    for app_index, (group, private_field) in enumerate(APPLICATIONS):
        policies, observations, metadata = [], [], {}
        for check in RULES:
            for mode in range(12):
                case_id = f"{check}-{mode:02d}"
                operation = f"{'PATCH' if check == 'writable_fields' else 'GET'} /{group}/{check}/{{id}}"
                expected, facts, truth, observed, elapsed, source = observe(
                    check, mode, private_field, 1 + (app_index + mode) % 6, 3 + app_index + mode,
                    resource_path=f"/{group}/{check}/sample")
                policies.append({"id": case_id, "operation": operation, "check": check, "expected": expected})
                if observed:
                    observations.append({"case": case_id, "facts": facts})
                metadata[case_id] = {"review": "issue" if truth else "clear", "scenario": mode,
                                     "label_source": source, "elapsed_ms": elapsed}
        paths = {}
        for policy in policies:
            method, path = policy["operation"].split(" ", 1)
            paths.setdefault(path, {})[method.lower()] = {"responses": {"200": {"description": "Lab response"}}}
        spec = {"openapi": "3.1.0", "info": {"title": f"{group} controlled fixture", "version": "1"},
                "security": [{"bearer": []}], "paths": paths,
                "components": {"securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}}}}
        operations = inventory(spec)
        results = analyze(operations, policies, observations)
        split = next(name for name, groups in SPLITS.items() if group in groups)
        for result in results:
            rows.append({**result, "group": group, "split": split, **metadata[result["id"]]})
        folder = destination / "observations" / group
        folder.mkdir(parents=True, exist_ok=True)
        for name, value in [("openapi", spec), ("policy", {"cases": policies}),
                            ("evidence", {"group": group, "observations": observations})]:
            (folder / f"{name}.json").write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
        if db_path:
            identity = hashlib.sha256(json.dumps({"group": group, "results": results}, sort_keys=True).encode()).hexdigest()[:24]
            run_id = "lab-" + identity
            # Repeated benchmark runs reuse an identical result snapshot.
            if run_id not in {run["id"] for run in runs(db_path)}:
                save_run(db_path, {"schema": 1, "id": run_id, "created": datetime.now(timezone.utc).isoformat(),
                                  "group": group, "operations": operations, "uncovered": [], "results": results,
                                  "execution_ms": sum(m["elapsed_ms"] for m in metadata.values()),
                                  "source": "Controlled Flask fixture"})
            run_ids.append(run_id)
    dataset = json.dumps(rows, indent=2) + "\n"
    (destination / "labeled.json").write_text(dataset, encoding="utf-8")
    manifest = {"name": "APIGuard controlled API benchmark v1", "source": "Local Flask fixtures",
                "cases": len(rows), "scenario_templates": 60, "application_configurations": 10,
                "split_groups": SPLITS, "split_counts": dict(Counter(r["split"] for r in rows)),
                "labels": dict(Counter(r["review"] for r in rows)), "run_ids": run_ids,
                "dataset_sha256": hashlib.sha256(dataset.encode()).hexdigest(),
                "elapsed_seconds": round(perf_counter() - started, 3),
                "limitations": [
                    "Ten configurations share one fixture implementation and 60 scenario templates.",
                    "Labels come from controlled responses and state checks, with no independent human adjudication.",
                    "Quota observations use a logical window. They do not measure timing under load.",
                    "Results measure this local benchmark. Evaluation on crAPI and VAmPI remains pending."
                ]}
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return rows, manifest


def run_benchmark(destination, db_path):
    rows, manifest = generate(destination, db_path)
    model, summary = evaluate(rows, SPLITS["test"], validation=SPLITS["validation"], threshold=None)
    summary["dataset"] = manifest
    # A second, separately fitted stress test excludes entire scenario modes.
    # It reuses the same 600 observations; it does not increase dataset size.
    scenario_rows = [{**row, "group": f"scenario-{row['scenario']:02d}",
                      "id": row["group"] + "-" + row["id"]} for row in rows]
    _, stress = evaluate(scenario_rows, ["scenario-08", "scenario-09"], threshold=None,
                         validation=["scenario-04", "scenario-05"])
    summary["scenario_holdout"] = {key: value for key, value in stress.items() if key != "cases"}
    summary["scenario_holdout"]["description"] = (
        "Additional stress evaluation on the same observations. Modes 08 and 09 are excluded from training "
        "and validation. Applications still share one fixture implementation.")
    (Path(destination) / "scenario_holdout.json").write_text(json.dumps(stress, indent=2) + "\n", encoding="utf-8")
    for name, value in [("model", model), ("evaluation", summary)]:
        (Path(destination) / f"{name}.json").write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return summary
