"""Compare a policy with typed observations exported by an existing test suite."""
import re

RULES = {
    "ownership": ("high", "Enforce object ownership or an explicit sharing grant on the server."),
    "authentication": ("high", "Require valid credentials before returning protected data."),
    "response_fields": ("high", "Serialize only fields the caller may read."),
    "writable_fields": ("high", "Allowlist the fields the caller may update."),
    "rate_limit": ("medium", "Apply the documented request budget to the recorded identity and window."),
}
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]{0,79}$")
CASE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")


def object_keys(value, allowed, where):
    if not isinstance(value, dict) or set(value) - set(allowed):
        raise ValueError(f"Unexpected fields or object type in {where}")


def field_names(value):
    if not isinstance(value, list) or any(not isinstance(x, str) or not NAME.fullmatch(x) for x in value):
        raise ValueError("Field evidence must contain field names only")
    if len(value) != len(set(value)):
        raise ValueError("Duplicate field name")
    return sorted(value)


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def verify_expected(rule, expected):
    if rule in {"ownership", "authentication"} and expected == "deny":
        return
    if rule in {"response_fields", "writable_fields"}:
        field_names(expected)
        return
    if rule == "rate_limit":
        object_keys(expected, {"max_requests", "window_seconds"}, "rate limit policy")
        if integer(expected.get("max_requests"), 1) and integer(expected.get("window_seconds"), 1):
            return
    raise ValueError(f"Invalid policy for {rule}")


def validate_facts(rule, facts):
    """Validate a normalized observation before recording or evaluating it."""
    allowed = {
        "ownership": {"status", "protected_data", "relationship"},
        "authentication": {"status", "protected_data", "authenticated"},
        "response_fields": {"status", "returned_fields"},
        "writable_fields": {"status", "persisted_fields"},
        "rate_limit": {"window_seconds", "attempted", "accepted", "complete"},
    }
    if rule not in allowed:
        raise ValueError("Unknown check")
    object_keys(facts, allowed[rule], rule)
    status = facts.get("status")
    if "status" in facts and (not integer(status, 100) or status > 599):
        raise ValueError("Expected an HTTP status from 100 to 599")
    for key in ("protected_data", "authenticated", "complete"):
        if key in facts and type(facts[key]) is not bool:
            raise ValueError(f"Expected a boolean for {key}")
    if "relationship" in facts and facts["relationship"] not in ("unrelated", "owner", "shared"):
        raise ValueError("Unknown ownership relationship")
    for key in ("returned_fields", "persisted_fields"):
        if key in facts:
            field_names(facts[key])
    for key in ("window_seconds", "attempted", "accepted"):
        if key in facts and not integer(facts[key], 1 if key == "window_seconds" else 0):
            raise ValueError(f"Invalid rate observation {key}")
    if "attempted" in facts and "accepted" in facts and facts["accepted"] > facts["attempted"]:
        raise ValueError("Accepted count exceeds attempted count")


def decide(rule, expected, facts):
    """An observation can fail a policy, pass it, or leave it unresolved."""
    validate_facts(rule, facts)
    status = facts.get("status")
    if rule in {"ownership", "authentication"}:
        relevant = (facts.get("relationship") == "unrelated" if rule == "ownership"
                    else facts.get("authenticated") is False)
        if relevant and facts.get("protected_data") is True:
            return "finding"
        if relevant and facts.get("protected_data") is False and status in (401, 403, 404):
            return "pass"
    elif rule in {"response_fields", "writable_fields"}:
        key = "returned_fields" if rule == "response_fields" else "persisted_fields"
        if key in facts:
            names = facts[key]
            if set(names) - set(expected):
                return "finding"
            if status is not None and 200 <= status < 300:
                return "pass"
    else:
        attempted, accepted = facts.get("attempted"), facts.get("accepted")
        if (facts.get("window_seconds") == expected["window_seconds"] and facts.get("complete")
                and attempted is not None and accepted is not None and attempted > expected["max_requests"]):
            return "finding" if accepted > expected["max_requests"] else "pass"
    return "inconclusive"


def analyze(operations, cases, observations):
    if not isinstance(cases, list) or not isinstance(observations, list):
        raise ValueError("cases and observations must each contain an array")
    observed = {}
    for item in observations:
        object_keys(item, {"case", "facts"}, "observation")
        case = item.get("case")
        if not isinstance(case, str) or case in observed or not isinstance(item.get("facts"), dict):
            raise ValueError("Invalid or duplicate observation")
        observed[case] = item["facts"]
    results, seen = [], set()
    for policy in cases:
        object_keys(policy, {"id", "operation", "check", "expected"}, "policy case")
        case, op, rule = (policy.get(k) for k in ("id", "operation", "check"))
        if not isinstance(case, str) or not CASE_ID.fullmatch(case) or case in seen:
            raise ValueError("Invalid or duplicate case ID")
        if not isinstance(op, str) or op not in operations or not isinstance(rule, str) or rule not in RULES:
            raise ValueError(f"Unknown operation or rule for case {case}")
        seen.add(case)
        expected = policy.get("expected")
        verify_expected(rule, expected)
        facts = observed.get(case, {})
        outcome = decide(rule, expected, facts) if case in observed else "unobserved"
        severity, fix = RULES[rule]
        results.append({"id": case, "operation": op, "check": rule, "expected": expected,
                        "facts": facts, "outcome": outcome,
                        "severity": severity if outcome == "finding" else None,
                        "remediation": fix if outcome == "finding" else None})
    if observed.keys() - seen:
        raise ValueError("Observation references an unknown policy case")
    return results
