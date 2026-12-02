"""CLI entry point for the offline APIGuard workbench."""
import argparse
import json
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import yaml

from .checks import CASE_ID, analyze, object_keys
from .comparison import compare_runs
from .evaluation import evaluate, score
from .reports import export, get_run, save_run
from .spec import inventory, read_document

DB = "artifacts/history.sqlite"


def read_json(path):
    with Path(path).open(encoding="utf-8-sig") as stream:
        return json.load(stream)


def write_json(path, data):
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def review(args):
    started = perf_counter()
    ops = inventory(read_document(args.spec))
    policy, evidence = read_json(args.policy), read_json(args.evidence)
    object_keys(policy, {"cases"}, "policy document")
    object_keys(evidence, {"group", "observations"}, "evidence document")
    group = evidence.get("group")
    if not isinstance(group, str) or not CASE_ID.fullmatch(group):
        raise ValueError("Supply a short source group ID in the evidence document")
    results = analyze(ops, policy.get("cases"), evidence.get("observations"))
    if args.model:
        model = read_json(args.model)
        for result in results:
            if result["outcome"] == "finding":
                result["ml_score"] = score(model, result)
        results.sort(key=lambda row: row.get("ml_score", -1), reverse=True)
    elapsed = 1000 * (perf_counter() - started)
    covered = {r["operation"] for r in results}
    report = {"schema": 1, "id": uuid.uuid4().hex, "created": datetime.now(timezone.utc).isoformat(),
              "group": group, "operations": ops, "uncovered": sorted(ops.keys() - covered), "results": results,
              "analysis_ms": round(elapsed, 3),
              "mean_analysis_ms_per_declared_operation": round(elapsed / len(ops), 3) if ops else None}
    save_run(args.db, report)
    folder = Path(args.out) / report["id"]
    export(folder, report)
    print(json.dumps({"run_id": report["id"], "reports": str(folder), "database": str(args.db),
                      "findings": sum(r["outcome"] == "finding" for r in results)}))


def dataset(args):
    rows = []
    for run_id in args.runs:
        report = get_run(args.db, run_id)
        for result in report["results"]:
            if result["review"]:
                rows.append({"group": report["group"], **{k: result[k] for k in
                            ("id", "check", "outcome", "facts", "review")}})
    if not rows:
        raise ValueError("The selected runs have no human-reviewed cases")
    write_json(args.out, rows)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="apiguard", description="Review documented policies and recorded REST API evidence.")
    commands = parser.add_subparsers(dest="command", required=True)
    inv = commands.add_parser("inventory", help="List operations and declared authentication from a local spec")
    inv.add_argument("spec")
    run = commands.add_parser("review", help="Analyze normalized evidence and store JSON and HTML reports")
    run.add_argument("--spec", required=True)
    run.add_argument("--policy", required=True)
    run.add_argument("--evidence", required=True)
    run.add_argument("--model", help="Optional JSON weights produced by evaluate")
    run.add_argument("--db", default=DB)
    run.add_argument("--out", default="artifacts/reports")
    show = commands.add_parser("serve", help="Open a loopback-only dashboard")
    show.add_argument("--db", default=DB)
    show.add_argument("--port", type=int, default=5050)
    show.add_argument("--evaluation", default="artifacts/evaluation/evaluation.json", help="Evaluation JSON to display (reloaded on refresh)")
    data = commands.add_parser("dataset", help="Export human-reviewed cases from selected runs")
    data.add_argument("--runs", required=True, nargs="+")
    data.add_argument("--db", default=DB)
    data.add_argument("--out", required=True)
    ev = commands.add_parser("evaluate", help="Fit a candidate filter and evaluate a held-out source group")
    ev.add_argument("--data", required=True)
    ev.add_argument("--holdout", required=True, nargs="+")
    ev.add_argument("--validation", nargs="+", help="Separate groups for automatic threshold selection")
    ev.add_argument("--threshold", type=float, help="Fixed threshold; otherwise tune on validation, or use 0.5")
    ev.add_argument("--out", default="artifacts/evaluation")
    bench = commands.add_parser("benchmark", help="Execute 600 controlled local API cases and evaluate the filter")
    bench.add_argument("--out", default="artifacts/evaluation")
    bench.add_argument("--db", default=DB)
    report = commands.add_parser("export", help="Export an existing run with current human labels")
    report.add_argument("run_id")
    report.add_argument("--db", default=DB)
    report.add_argument("--out", required=True)
    compare = commands.add_parser("compare", help="Compare two saved runs for the same source group")
    compare.add_argument("earlier")
    compare.add_argument("later")
    compare.add_argument("--db", default=DB)
    args = parser.parse_args(argv)
    try:
        if args.command == "inventory":
            print(json.dumps(inventory(read_document(args.spec)), indent=2))
        elif args.command == "review":
            review(args)
        elif args.command == "export":
            export(args.out, get_run(args.db, args.run_id))
        elif args.command == "compare":
            print(json.dumps(compare_runs(args.db, args.earlier, args.later), indent=2))
        elif args.command == "dataset":
            dataset(args)
        elif args.command == "evaluate":
            threshold = args.threshold if args.threshold is not None else (None if args.validation else 0.5)
            model, summary = evaluate(read_json(args.data), args.holdout, threshold, validation=args.validation)
            write_json(Path(args.out) / "model.json", model)
            write_json(Path(args.out) / "evaluation.json", summary)
            print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, indent=2))
        elif args.command == "benchmark":
            from .benchmark import run_benchmark
            summary = run_benchmark(args.out, args.db)
            print(json.dumps({"cases": summary["dataset"]["cases"], "splits": summary["dataset"]["split_counts"],
                              "training_findings": summary["training_findings"], "threshold": summary["threshold"],
                              "baseline": summary["baseline"], "filtered": summary["filtered"], "output": args.out}, indent=2))
        else:
            from .dashboard import create_app

            if not 1 <= args.port <= 65535:
                raise ValueError("Port must be between 1 and 65535")
            create_app(args.db, evaluation_path=args.evaluation).run(host="127.0.0.1", port=args.port, debug=False)
    except (ValueError, OSError, sqlite3.Error, yaml.YAMLError, KeyError) as exc:
        print(f"APIGuard: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
