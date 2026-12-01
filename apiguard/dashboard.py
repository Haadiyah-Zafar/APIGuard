"""Local dashboard for inspecting reports and recording human review labels."""
import os
import secrets

from flask import Flask, abort, redirect, render_template, request, session, url_for
from .comparison import compare_runs

from .reports import get_run, runs, set_review


def create_app(db_path, evaluation=None):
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
        return render_template("runs.html", runs=runs(db_path))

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
        return render_template("evaluation.html", evaluation=evaluation)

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
