"""Write portable review reports and store run history and human labels."""
import json
import sqlite3
from contextlib import closing, contextmanager
from html import escape
from pathlib import Path


@contextmanager
def database(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, created TEXT NOT NULL, payload TEXT NOT NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS reviews (
            run_id TEXT NOT NULL REFERENCES runs(id), case_id TEXT NOT NULL,
            label TEXT NOT NULL CHECK(label IN ('issue', 'clear')), PRIMARY KEY (run_id, case_id))""")
        yield db


def save_run(path, report):
    with database(path) as db:
        db.execute("INSERT INTO runs VALUES (?, ?, ?)",
                   (report["id"], report["created"], json.dumps(report, allow_nan=False)))


def runs(path):
    with database(path) as db:
        return [{"id": row[0], "created": row[1]} for row in db.execute(
            "SELECT id, created FROM runs ORDER BY created DESC, id DESC")]


def get_run(path, run_id):
    with database(path) as db:
        row = db.execute("SELECT payload FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(run_id)
        report = json.loads(row[0])
        labels = dict(db.execute("SELECT case_id, label FROM reviews WHERE run_id=?", (run_id,)))
    for result in report["results"]:
        result["review"] = labels.get(result["id"])
    return report


def set_review(path, run_id, case_id, label):
    if label not in {"issue", "clear", "unreviewed"}:
        raise ValueError("Unknown review label")
    report = get_run(path, run_id)
    if case_id not in {r["id"] for r in report["results"]}:
        raise KeyError(case_id)
    with database(path) as db:
        if label == "unreviewed":
            db.execute("DELETE FROM reviews WHERE run_id=? AND case_id=?", (run_id, case_id))
        else:
            db.execute("""INSERT INTO reviews VALUES (?, ?, ?) ON CONFLICT (run_id, case_id)
                          DO UPDATE SET label=excluded.label""", (run_id, case_id, label))


def html_report(report):
    def cell(value):
        return escape(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))
    records = []
    for result in report["results"]:
        records.append("<article><h2>" + cell(result["id"]) + "</h2><dl>" + "".join(
            f"<dt>{cell(title)}</dt><dd>{cell(result.get(key))}</dd>" for title, key in (
                ("Operation", "operation"), ("Check", "check"), ("Outcome", "outcome"),
                ("Severity", "severity"), ("Expected", "expected"), ("Recorded facts", "facts"),
                ("Suggested fix", "remediation"), ("Review", "review"), ("ML score", "ml_score"))
            if result.get(key) is not None) + "</dl></article>")
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>APIGuard report</title>'
            '<style>body{max-width:55rem;margin:3rem auto;padding:0 1rem;color:#192f35;font:16px/1.5 system-ui}'
            'article{border-top:1px solid #bccbc6}dt{font-weight:bold}dd{margin:0 0 .5rem;overflow-wrap:anywhere}</style>'
            '<h1>APIGuard evidence review</h1><p>Source group · ' + cell(report["group"]) +
            '</p><p>Created · ' + cell(report["created"]) + '</p><p>Operations without policy cases · ' +
            cell(report["uncovered"]) + '</p>' + "".join(records) + '</html>')


def export(path, report):
    folder = Path(path)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (folder / "report.html").write_text(html_report(report), encoding="utf-8")
