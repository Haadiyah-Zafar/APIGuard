# Preparing evidence

APIGuard reviews local files. Use normalized summaries from an existing, authorized integration-test suite. The included Course Records examples are fictional. Measurements on crAPI or VAmPI require independently obtained test records and labels from those applications.

## Input contract

Use the OpenAPI path template and uppercase HTTP method together as the operation key. The policy file defines a list named `cases`. Each case has a unique `id`, `operation`, `check`, and `expected`. The evidence file has a source `group` and an `observations` list. Each observation contains a matching `case` and a `facts` object. See [the policy](../examples/policy.json) and [the matching observations](../examples/evidence.json).

| Check | Expected policy | Observed facts |
| --- | --- | --- |
| ownership | `"deny"` for a caller with no ownership or sharing grant | Relationship (`unrelated`, `owner`, or `shared`), HTTP status, and whether protected data was present |
| authentication | `"deny"` for an anonymous caller | Boolean `authenticated`, HTTP status, and Boolean `protected_data` |
| response_fields | Array of readable field names for this caller and operation | HTTP status and the complete set of `returned_fields` in the observation |
| writable_fields | Array of writable field names for this caller and operation | HTTP status and the `persisted_fields` the application actually changed |
| rate_limit | `window_seconds` and `max_requests` for a single quota | Window length, attempted and accepted counts, and whether the observation covers the complete window |

Record only symbolic case IDs, route templates, Boolean flags, counts and field names. Keep personal values, tokens, headers and raw bodies out of the source files. Field observations may use dotted names for nested fields if the policy uses the same convention. A supplied field list represents the complete observed set. Omit an unavailable fact instead of substituting an empty list or zero. Accepted counts for the quota check must reflect quota decisions for the same principal, operation and quota window. A passing case describes one observation.

The CLI inventories OpenAPI 3.0–3.2 HTTP operations under `paths`, handles top-level and operation-level security, and resolves local JSON pointers for path items. It rejects external path references, ambiguous path-reference siblings, and custom methods in `additionalOperations`. It inventories ordinary path operations only. Callbacks, webhooks and full OpenAPI schema validation are outside this inventory.

## Interpreting the results

- **Finding** means the recorded facts contradict the supplied policy. The report includes the policy, the facts, severity and remediation.
- **Pass** means the recorded case satisfies the supplied rule.
- **Inconclusive** means the observation lacks enough context, including quota records that never reach the expected limit.
- **Unobserved** means a policy case exists but has no observation. Operations with no policy case appear separately under coverage.

Application policy is independent of the OpenAPI authentication declaration. Maintain the expected rules using application requirements. For example, the authenticated caller may legitimately see a shared record. A status code alone cannot establish ownership. These checks cover anonymous access and recorded field or quota behavior. They do not assess token cryptography or application-specific business logic.
