"""Compare rule outcomes for two saved runs of one source group."""
from collections import Counter
from datetime import datetime

from .reports import get_run


def policy_signature(row):
    expected = row["expected"]
    if row["check"] in {"response_fields", "writable_fields"}:
        expected = sorted(expected)
    return row["operation"], row["check"], expected


def change(old, new):
    if old and new and policy_signature(old) != policy_signature(new):
        return "Policy changed"
    prior = old["outcome"] if old else None
    current = new["outcome"] if new else None
    if prior == "finding":
        return {"finding": "Still present", "pass": "Resolved"}.get(current, "Fix unverified")
    if current == "finding":
        return "New finding" if prior == "pass" else "Newly observed finding"
    if old is None:
        return "Case added"
    if new is None:
        return "Case removed"
    return "Unchanged" if prior == current else "Evidence changed"


def compare_runs(db_path, earlier, later):
    if earlier == later:
        raise ValueError("Choose two different runs")
    before, after = (get_run(db_path, run_id) for run_id in (earlier, later))
    if before["group"] != after["group"]:
        raise ValueError("Choose two runs from the same source group")
    if datetime.fromisoformat(before["created"]) > datetime.fromisoformat(after["created"]):
        raise ValueError("Select the earlier run first")
    left = {row["id"]: row for row in before["results"]}
    right = {row["id"]: row for row in after["results"]}
    cases = []
    for case_id in sorted(left.keys() | right.keys()):
        old, new = left.get(case_id), right.get(case_id)
        cases.append({"id": case_id, "earlier": old["outcome"] if old else None,
                      "later": new["outcome"] if new else None, "change": change(old, new)})
    return {"group": before["group"], "earlier_run": earlier, "later_run": later, "cases": cases,
            "counts": dict(Counter(row["change"] for row in cases))}
