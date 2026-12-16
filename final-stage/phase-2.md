# SecureOps — Phase 2: Additional Backend Security Tools

**Parent specification:** [`prompt.md`](../prompt.md) — Section 1 (mandatory operating rules), Section 2 (required workflow for every step) and Section 4 (final reporting format) apply to every step below and are not repeated in full here. This file does not override the parent specification.

## Goal

Add safe API configuration analysis, passive token inspection, GraphQL checks, error-response checks, and source dependency/secret scanning.

## Phase-specific constraints

- Every backend HTTP check uses the shared scoped client (per-host rate limits, timeouts, response-size limits, request budget).
- GET/HEAD only. Any operation skipped for that reason must be visible in the report.
- No raw token, credential, or secret in findings, logs, or reports; use the repository's redaction utility.
- All tests run fully offline; no public internet or unapproved targets.
- Implement one step at a time, run the tests, report, then stop for approval.

## Steps

### Step 2.1 — Inspect existing backend architecture

Inspect:

- `tools/backend/blackbox.py`
- `tools/backend/whitebox.py`
- `tools/backend/http_client.py` or the actual shared HTTP client location
- finding models;
- scope configuration and request budget;
- existing backend tests.

Identify existing checks and avoid duplicate implementations.

**Exit:** Present the plan and wait for approval.

### Step 2.2 — OpenAPI schema analysis

Retrieve `/openapi.json` or a user-configured schema path through the shared scoped HTTP client.

Requirements:

- Accept only in-scope URLs.
- Enforce response-size and timeout limits.
- Parse the schema defensively.
- Inventory operations by HTTP method.
- Skip non-GET operations for active probing and list them in the report as skipped because they may change state.
- Do not automatically invoke every GET operation. GET semantics must still be reviewed; some GET endpoints perform actions or expose private data.
- Identify security declarations and missing/ambiguous authentication requirements in the schema.
- If testing a GET endpoint anonymously, use only explicitly approved, safe test endpoints.
- A 2xx response alone is insufficient. Confirm that the response is JSON and contains evidence relevant to the configured security policy.
- Classify results as potential/likely unless the authorization boundary is independently verified.

Tests must cover public GET documentation, declared security requirements, 401/403 responses, safe JSON responses, non-JSON responses, malformed schemas, out-of-scope schema URLs, and skipped state-changing operations.

### Step 2.3 — Passive JWT analyzer

Add `tools/backend/jwt_audit.py` or the repository-equivalent module.

Requirements:

- Accept only user-provided test tokens or tokens captured from an explicitly authorized test session.
- Never generate, guess, brute-force, or recover signing keys.
- Never log or report the raw token.
- Decode for inspection without treating unverified claims as trusted.
- Inspect algorithm metadata, `exp`, `iss`, `aud`, and potentially sensitive payload fields.
- Do not claim a token is exploitable solely because a claim is absent.
- Redact token fragments and sensitive claims in all evidence.
- Keep passive inspection separate from any active token-validation test.

### Token lifecycle and privacy

- Process tokens transiently wherever possible.
- Do not persist raw tokens in scan history, database records, application logs, traces, or reports.
- Do not include raw tokens in LLM prompts.
- Redact tokens before generating evidence or findings.
- Ensure temporary token material is not retained after analysis.
- Treat decoded JWT claims as untrusted input until independently verified.

Any active `alg: none` acceptance test is out of scope for this phase. It requires a separately approved design, a disposable authorized test environment, and explicit user approval.

Tests must verify safe decoding, malformed tokens, unsupported algorithms, missing claims, sensitive claim redaction, and that raw token values never appear in findings or logs.

### Step 2.4 — GraphQL introspection check

Detect a GraphQL endpoint from user configuration or an already discovered in-scope candidate.

For this phase:

- Prefer a documented read-only GET introspection check where the endpoint supports it.
- Do not send mutations.
- Do not send batched operations.
- Do not run depth, complexity, or resource-exhaustion tests.
- If a POST is required by the endpoint, skip it under the GET/HEAD-only policy and explain why.
- Report introspection availability as an information-disclosure/configuration finding with appropriately cautious severity and confidence.
- Do not dump an entire schema into findings. Store minimal evidence.

Tests must cover enabled introspection, disabled introspection, unsupported GET behavior, malformed JSON, out-of-scope endpoints, and skipped POST-only behavior.

### Step 2.5 — Error-response disclosure check

Use only harmless, read-only GET requests to configured endpoints that accept query parameters.

- Test bounded malformed or unexpected query values only.
- Do not send malformed JSON bodies to GET endpoints.
- Reuse and improve existing stack-trace/debug-page patterns.
- Bound response size and redact secrets.
- Distinguish a normal validation error from a response that exposes stack traces, filesystem paths, framework internals, or debug details.
- Do not report generic 400/500 responses as information disclosure without supporting evidence.

Tests must cover stack traces, debug pages, normal 400 responses, generic 500 responses, redaction, and response-size limits.

### Step 2.6 — Source dependency and secret scanning

Extend the existing white-box pipeline when an authenticated user supplies an authorized source-code artifact through the existing web application upload or source-integration workflow.

Do not introduce a CLI-based source submission workflow.

The backend may use command-line security tools internally, but all user-facing source submission, scan initiation, progress tracking, and report retrieval must use the existing web application architecture.

Potential inputs:

- `requirements.txt`;
- `poetry.lock`;
- `package-lock.json`;
- other lockfiles supported by the chosen scanner;
- explicitly supplied Git history or commit diffs.

Potential tools:

- Bandit;
- pip-audit;
- OSV-Scanner;
- TruffleHog;
- other existing, approved scanners.

Requirements:

- Check tool availability and versions.
- If a tool is missing, skip it with a clear report note; do not crash the scan.
- Use safe subprocess argument lists, never shell string interpolation.
- Apply timeouts and bounded output.
- Never print raw secrets discovered by a scanner.
- Normalize results into the existing `Finding` model with `module="backend"` or the repository's established module naming.
- Do not scan parent directories or unrelated files outside the user-supplied source scope.

### Scanner execution isolation

Source code and repository contents must be treated as untrusted input.

Requirements:

- Run external scanners in an appropriately restricted worker or sandbox.
- Do not execute arbitrary repository scripts, build hooks, or package lifecycle scripts.
- Provide read-only access to uploaded source artifacts wherever possible.
- Restrict filesystem access to the authorized scan workspace.
- Restrict unnecessary outbound network access.
- Enforce CPU, memory, and execution-time limits.
- Use isolated temporary directories.
- Clean up temporary files after scan completion or failure.
- Prevent one user's source artifacts from being accessible to another user's scan.
- Never expose scanner environment variables or application secrets to scanned code.
- Do not allow scanner output to execute commands or modify application configuration.

### External advisory database access

Some dependency scanners may require access to external vulnerability databases.

Requirements:

- Identify which scanners require external advisory access.
- Use locally available advisory databases where supported.
- If external access is required, use explicitly configured and approved advisory services.
- Do not allow scanners to make unrestricted outbound requests.
- Apply network timeouts and bounded response handling.
- Record whether vulnerability data came from a local database or an external advisory source.
- Record the advisory database or feed version when available.
- If advisory data is unavailable, report the limitation instead of silently treating dependencies as secure.

Tests must use canned output fixtures, missing-tool simulation, malformed output, timeout behavior, and secret redaction.

## Phase 2 exit criteria

- All backend checks use the shared scoped client for network activity.
- GET/HEAD-only restrictions are respected.
- Skipped operations are visible in the report.
- No raw token or secret appears in findings, logs, or reports.
- All backend tests and the full suite pass.

Stop and wait for review.

## Start here

Begin with **Step 2.1 only**. Inspect the repository and report the actual backend module layout, existing checks, the shared HTTP client interface, scope/request-budget configuration, and existing test conventions. Do not modify any file yet. Then propose the smallest safe implementation plan for Phase 2 and wait for explicit approval.
