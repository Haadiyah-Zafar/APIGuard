"""Local dashboard for inspecting reports and recording human review labels."""
import os
import secrets
import csv
import io
import json
from pathlib import Path

from flask import Flask, Response, abort, redirect, render_template, request, session, url_for
from .comparison import compare_runs

from .reports import get_run, html_report, runs, set_review


def create_app(db_path, evaluation=None, evaluation_path=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.urandom(32), SESSION_COOKIE_SAMESITE="Strict",
                      TRUSTED_HOSTS=["localhost", "127.0.0.1", "[::1]"], MAX_CONTENT_LENGTH=8192)

    def load(run_id):
        try:
            return get_run(db_path, run_id)
        except KeyError:
            abort(404)

    @app.get("/")
    def index():
        reports = [get_run(db_path, r["id"]) for r in runs(db_path)]
        totals = {kind: sum(row["outcome"] == kind for report in reports for row in report["results"])
                  for kind in ("finding", "pass", "inconclusive", "unobserved")}
        return render_template("runs.html", runs=reports, totals=totals)

    @app.get("/runs/<run_id>")
    def detail(run_id):
        report = load(run_id)
        counts = {kind: sum(row["outcome"] == kind for row in report["results"])
                  for kind in ("finding", "pass", "inconclusive", "unobserved")}
        outcome = request.args.get("outcome", "")
        if outcome and outcome not in counts:
            abort(400)
        rows = [row for row in report["results"] if not outcome or row["outcome"] == outcome]
        return render_template("run.html", report=report, rows=rows, counts=counts, selected=outcome)

    @app.get("/runs/<run_id>/cases/<case_id>")
    def case_detail(run_id, case_id):
        row = next((r for r in load(run_id)["results"] if r["id"] == case_id), None)
        if row is None:
            abort(404)
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return render_template("case.html", row=row, run_id=run_id)

    @app.post("/runs/<run_id>/cases/<case_id>/review")
    def review(run_id, case_id):
        token = session.get("csrf")
        if not token or not secrets.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
            abort(403)
        try:
            set_review(db_path, run_id, case_id, request.form.get("label"))
        except KeyError:
            abort(404)
        except ValueError:
            abort(400)
        return redirect(url_for("case_detail", run_id=run_id, case_id=case_id), 303)

    @app.get("/evaluation")
    def metrics():
        data, error = read_evaluation()
        selected = {key: request.args.get(key, default) for key, default in
                    [("split", "test"), ("result", ""), ("check", ""), ("q", "")]}
        rows = data.get("cases", []) if data else []
        rows = [r for r in rows if all(not selected[k] or r.get(k) == selected[k]
                                      for k in ("split", "result", "check"))
                and selected["q"].lower() in (r["group"] + " " + r["id"] + " " + r.get("operation", "")).lower()]
        return render_template("evaluation.html", evaluation=data, error=error, rows=rows, selected=selected)

    def read_evaluation():
        if evaluation_path:
            try:
                data = json.loads(Path(evaluation_path).read_text(encoding="utf-8-sig"))
                if not isinstance(data, dict) or not all(k in data for k in ("baseline", "filtered", "test_cases")):
                    raise ValueError("Unexpected evaluation structure")
                return data, None
            except FileNotFoundError:
                return None, None
            except (OSError, ValueError) as exc:
                return None, f"Cannot read evaluation results. {exc}"
        return evaluation, None

    @app.get("/evaluation/download/<format>")
    def download_evaluation(format):
        data, error = read_evaluation()
        if not data:
            abort(404)
        if format == "json":
            body, mime = json.dumps(data, indent=2), "application/json"
        elif format == "csv":
            stream = io.StringIO(newline="")
            fields = ["split", "group", "id", "check", "truth", "outcome", "baseline_prediction",
                      "ml_probability", "filtered_prediction", "result", "elapsed_ms"]
            writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for row in data.get("cases", []):
                # Spreadsheet formula injection protection for externally supplied datasets.
                writer.writerow({k: "'" + str(v) if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v
                                 for k, v in row.items()})
            body, mime = stream.getvalue(), "text/csv"
        else:
            abort(404)
        return Response(body, mimetype=mime, headers={"Content-Disposition": f"attachment; filename=evaluation.{format}"})

    @app.get("/runs/<run_id>/download/<format>")
    def download_run(run_id, format):
        report = load(run_id)
        if format == "json":
            body, mime = json.dumps(report, indent=2), "application/json"
        elif format == "html":
            body, mime = html_report(report), "text/html"
        else:
            abort(404)
        return Response(body, mimetype=mime, headers={"Content-Disposition": f"attachment; filename=report.{format}"})

    @app.get("/compare")
    def compare():
        earlier, later = (request.args.get(key, "") for key in ("earlier", "later"))
        report, error, status = None, None, 200
        if earlier or later:
            try:
                if not (earlier and later):
                    raise ValueError("Choose both an earlier and a later run")
                report = compare_runs(db_path, earlier, later)
            except ValueError as exc:
                error, status = str(exc), 400
            except KeyError:
                error, status = "One of the selected runs could not be found", 404
        return render_template("compare.html", runs=runs(db_path), earlier=earlier, later=later,
                               report=report, error=error), status

    return app
