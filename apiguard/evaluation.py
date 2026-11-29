"""Evaluate a candidate filter against independently reviewed, grouped records."""
import math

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
    tp = sum(a and b for a, b in pairs)
    tn = sum(not a and not b for a, b in pairs)
    fp = sum(not a and b for a, b in pairs)
    fn = sum(a and not b for a, b in pairs)

    def ratio(a, b):
        return round(a / b, 4) if b else None

    return {"tp": tp, "tn": tn, "fp": fp, "fn": fn, "precision": ratio(tp, tp + fp),
            "recall": ratio(tp, tp + fn), "false_positive_rate": ratio(fp, tn + fp)}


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


def evaluate(rows, holdout, threshold=0.5):
    from sklearn.linear_model import LogisticRegression

    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must lie between 0 and 1")
    if not isinstance(rows, list):
        raise ValueError("Dataset must contain an array of rows")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(key), str) and row[key]
                                                for key in ("group", "id", "review", "outcome", "check")):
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
    train = [r for r in rows if r["group"] != holdout and r["outcome"] == "finding"]
    test = [r for r in rows if r["group"] == holdout]
    if len({r["review"] for r in train}) != 2 or not test:
        raise ValueError("Provide both classes among training findings and a separate labeled holdout group")
    clf = LogisticRegression(max_iter=500, random_state=17)
    clf.fit([vector(r) for r in train], [int(r["review"] == "issue") for r in train])
    model = {"features": list(FEATURES), "weights": clf.coef_[0].tolist(),
             "intercept": float(clf.intercept_[0]), "threshold": threshold}
    truth = [r["review"] == "issue" for r in test]
    baseline = [r["outcome"] == "finding" for r in test]
    filtered = [candidate and score(model, r) >= threshold for candidate, r in zip(baseline, test)]
    return model, {"holdout": holdout, "training_findings": len(train), "test_cases": len(test),
                   "threshold": threshold, "baseline": metrics(truth, baseline), "filtered": metrics(truth, filtered),
                   "missed": [r["id"] for r, actual, kept in zip(test, truth, filtered) if actual and not kept]}
