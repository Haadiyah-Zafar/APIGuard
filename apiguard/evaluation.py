"""Grouped evaluation of a filter that only ranks rule findings."""
import math
from collections import Counter

CHECKS = ("ownership", "authentication", "response_fields", "writable_fields", "rate_limit")
FEATURES = (*CHECKS, "has_status", "success", "client_error", "fact_count_scaled", "field_count_scaled")


def vector(row):
    facts, check = row["facts"], row["check"]
    if check not in CHECKS or not isinstance(facts, dict):
        raise ValueError("Unknown case features")
    status = facts.get("status", 0)
    if type(status) is not int:
        raise ValueError("Invalid status feature")
    fields = facts.get("returned_fields", facts.get("persisted_fields", []))
    if not isinstance(fields, list):
        raise ValueError("Field feature must be an array")
    return [*(int(check == key) for key in CHECKS), int(bool(status)), int(200 <= status < 300),
            int(400 <= status < 500), min(len(facts), 8) / 8, min(len(fields), 10) / 10]


def metrics(truth, predictions):
    pairs = list(zip(truth, predictions, strict=True))
    tp = sum(bool(a and b) for a, b in pairs)
    tn = sum(bool(not a and not b) for a, b in pairs)
    fp = sum(bool(not a and b) for a, b in pairs)
    fn = sum(bool(a and not b) for a, b in pairs)
    def ratio(a, b):
        return round(a / b, 4) if b else None
    return {"tp": tp, "tn": tn, "fp": fp, "fn": fn, "precision": ratio(tp, tp + fp),
            "recall": ratio(tp, tp + fn), "false_positive_rate": ratio(fp, tn + fp),
            "f1": ratio(2 * tp, 2 * tp + fp + fn), "accuracy": ratio(tp + tn, len(pairs)),
            "support": len(pairs)}


def score(model, row):
    if not isinstance(model, dict) or model.get("features") != list(FEATURES):
        raise ValueError("Unrecognized model feature schema")
    weights = model.get("weights")
    if not isinstance(weights, list) or len(weights) != len(FEATURES):
        raise ValueError("Incorrect model dimensions")
    if not all(type(x) in (float, int) and math.isfinite(x) for x in [*weights, model.get("intercept")]):
        raise ValueError("Invalid model coefficients")
    linear = sum(w * x for w, x in zip(weights, vector(row))) + model["intercept"]
    return 1 / (1 + math.exp(-max(-700, min(700, linear))))


def evaluate(rows, holdout, threshold=0.5, validation=None):
    from sklearn.linear_model import LogisticRegression
    test_groups = [holdout] if isinstance(holdout, str) else list(holdout)
    val_groups = [validation] if isinstance(validation, str) else list(validation or [])
    if not test_groups or set(test_groups) & set(val_groups):
        raise ValueError("Test and validation groups must be nonempty and disjoint")
    if threshold is not None and (not math.isfinite(threshold) or not 0 <= threshold <= 1):
        raise ValueError("Threshold must lie between 0 and 1")
    if threshold is None and not val_groups:
        raise ValueError("Automatic threshold selection requires separate validation groups")
    if not isinstance(rows, list):
        raise ValueError("Dataset must contain an array of rows")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k]
                                                for k in ("group", "id", "review", "outcome", "check")):
            raise ValueError("Each labeled case needs a group, ID, review, outcome and check")
        if row["review"] not in ("issue", "clear") or row["outcome"] not in ("finding", "pass", "inconclusive", "unobserved"):
            raise ValueError("Invalid review or outcome")
        key = row["group"], row["id"]
        if key in seen:
            raise ValueError("Repeated group/case pair; select a single run per group")
        seen.add(key)
        if not isinstance(row.get("facts"), dict):
            raise ValueError("Each case needs typed facts")
        vector(row)
    present = {r["group"] for r in rows}
    if (set(test_groups) | set(val_groups)) - present:
        raise ValueError("Requested split group is missing from the dataset")
    train_groups = sorted(present - set(test_groups) - set(val_groups))
    splits = {name: [r for r in rows if r["group"] in groups]
              for name, groups in [("train", train_groups), ("validation", val_groups), ("test", test_groups)]}
    train = [r for r in splits["train"] if r["outcome"] == "finding"]
    if len({r["review"] for r in train}) != 2:
        raise ValueError("Provide both classes among training findings and a separate labeled holdout group")
    clf = LogisticRegression(max_iter=500, random_state=17)
    clf.fit([vector(r) for r in train], [int(r["review"] == "issue") for r in train])
    model = {"features": list(FEATURES), "weights": clf.coef_[0].tolist(),
             "intercept": float(clf.intercept_[0]), "threshold": threshold}
    selection = []
    if threshold is None:
        for candidate in [i / 20 for i in range(1, 20)]:
            truth = [r["review"] == "issue" for r in splits["validation"]]
            kept = [r["outcome"] == "finding" and score(model, r) >= candidate for r in splits["validation"]]
            selection.append({"threshold": candidate, **metrics(truth, kept)})
        # Prespecified grid. Prefer recall, then lower threshold when F1 ties.
        winner = max(selection, key=lambda m: (m["f1"] or 0, m["recall"] or 0, -m["threshold"]))
        threshold = winner["threshold"]
    model["threshold"] = threshold
    details = []
    for split, records in splits.items():
        for r in records:
            candidate = r["outcome"] == "finding"
            probability = score(model, r) if candidate else None
            kept = candidate and probability >= threshold
            actual = r["review"] == "issue"
            result = "TP" if actual and kept else "FN" if actual else "FP" if kept else "TN"
            details.append({"group": r["group"], "id": r["id"], "check": r["check"],
                            "operation": r.get("operation", ""), "split": split, "truth": r["review"],
                            "outcome": r["outcome"], "baseline_prediction": candidate,
                            "ml_probability": probability, "filtered_prediction": kept, "result": result,
                            "facts": r["facts"], "elapsed_ms": r.get("elapsed_ms")})
    test = [r for r in details if r["split"] == "test"]
    def compare(records):
        truth = [r["truth"] == "issue" for r in records]
        return {"baseline": metrics(truth, [r["baseline_prediction"] for r in records]),
                "filtered": metrics(truth, [r["filtered_prediction"] for r in records])}
    profiles = {tuple(vector(r)) for r in splits["train"]}
    summary = {"schema": 2, "holdout": holdout, "training_findings": len(train), "test_cases": len(test),
               "threshold": threshold, **compare(test),
               "missed": [r["id"] for r in test if r["result"] == "FN"],
               "splits": {name: {"groups": sorted({r["group"] for r in records}), "cases": len(records),
                                 "labels": dict(Counter(r["review"] for r in records)),
                                 "outcomes": dict(Counter(r["outcome"] for r in records))}
                          for name, records in splits.items()},
               "selection": {"method": "validation F1, recall, lower threshold" if selection else "fixed threshold",
                             "candidates": selection},
               "by_check": {check: compare([r for r in test if r["check"] == check]) for check in CHECKS},
               "by_group": {group: compare([r for r in test if r["group"] == group]) for group in test_groups},
               "feature_audit": {"train_unique_profiles": len(profiles),
                                 "test_profiles_seen_in_train": sum(tuple(vector(r)) in profiles for r in splits["test"]),
                                 "note": "Group separation does not eliminate shared templates or feature profiles."},
               "cases": details}
    summary["status_filter"] = metrics([r["truth"] == "issue" for r in test],
        [r["baseline_prediction"] and ("status" not in r["facts"] or 200 <= r["facts"]["status"] < 300)
         for r in test])
    return model, summary
