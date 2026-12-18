# SecureOps: Backend Scanner Refactoring — Safety First

## Objective

Review and refactor the existing backend scanning implementation in SecureOps to make it reliable, endpoint-aware, controlled, and safe.

The priority is NOT to add more vulnerability checks. The priority is to ensure that the scanning agent cannot accidentally damage the target application, modify production data, or perform unauthorized actions.

## 1. First: Audit the Existing Implementation

Before modifying anything, inspect:

- `server/tools/backend/blackbox.py`
- `server/tools/backend/openapi_audit.py`
- `server/tools/backend/graphql_audit.py`
- `server/tools/backend/jwt_audit.py`
- `server/tools/backend/whitebox.py`
- `server/tools/backend/http_client.py`
- `core/http_client.py`
- Backend scanner tool registration.
- LangGraph orchestration and tool invocation.
- Existing scope enforcement and permission mechanisms.

Identify:
- Incorrect tool argument handling.
- Missing endpoint discovery.
- Incorrect HTTP method assumptions.
- False positives.
- Missing error reporting.
- Unsafe request generation.
- Missing authorization checks.
- Incomplete integration between scanner modules.

Do not assume that the current implementation is safe without verifying its dependencies.

## 2. Implement a Three-Level Permission Model

### Level 1 — Passive Scanning (Default)

Allowed:
- OpenAPI schema discovery.
- Endpoint enumeration.
- HTTP security header inspection.
- TLS configuration inspection.
- JWT metadata inspection.
- Dependency vulnerability analysis.
- Static source-code analysis.

No state-changing requests.

### Level 2 — Controlled Active Scanning

Requires explicit authorization and an approved target.

Allowed only through controlled, documented test procedures:
- Input validation checks.
- Non-destructive injection testing.
- Authentication and authorization checks.
- Error-handling tests.
- Rate-limited endpoint probing.

Use test accounts and staging environments wherever possible.

### Level 3 — Destructive Testing

Disabled by default.

The autonomous agent must NEVER:
- Execute database deletion or modification commands.
- Delete user accounts or application records.
- Trigger destructive business operations.
- Execute arbitrary shell commands against the target.
- Run destructive payloads autonomously.

Do not implement an autonomous destructive-testing mode.

## 3. Add Defense-in-Depth Safety Controls

Implement:

- Strict target allowlisting.
- Host and port validation.
- Redirect destination validation.
- DNS/IP scope validation to prevent out-of-scope requests.
- Private-network restrictions and explicit local-development exceptions.
- Request count limits.
- Concurrency limits.
- Connection and response timeouts.
- Maximum response size.
- Per-scan execution budgets.
- Audit logs for every request.
- Explicit authorization checks before active testing.

Do not rely on HTTP methods alone to determine whether an operation is safe. A GET endpoint can still modify application state.

The safety layer must be enforced in code, independently of LLM instructions.

## 4. Improve Endpoint Discovery

The scanner should not repeatedly ask users to manually provide endpoints when automatic discovery is possible.

Use OpenAPI discovery where available.

Extract:
- HTTP methods.
- Endpoint paths.
- Parameters.
- Request body schemas.
- Authentication requirements.
- Response schemas.
- Operation descriptions.

Generate a structured endpoint inventory.

If OpenAPI is unavailable, ask the user for endpoint information rather than inventing endpoints.

Never assume that `/users`, `/login`, `/register`, or `/admin` exist.

## 5. Make Probes Endpoint-Aware

The current implementation uses generic GET query parameters for several checks.

Refactor it to understand endpoint methods, parameters, and schemas.

Do not send arbitrary payloads to endpoints without understanding their expected request structure.

Separate:
- Passive checks.
- Safe active checks.
- Authentication checks.
- Checks requiring special authorization.

Ensure that every test has a clear purpose and a documented safety classification.

## 6. Improve Finding Accuracy

Every finding must contain:

- Vulnerability category.
- Affected endpoint.
- HTTP method.
- Severity.
- Confidence.
- Evidence.
- Reproduction information.
- Potential impact.
- Remediation recommendation.
- Verification status.

Use these verification statuses:

- Confirmed
- Likely
- Potential
- Informational
- Not verified

Do not report SQL error messages as confirmed SQL injection.

Do not report reflected command-injection markers as confirmed command execution.

Do not treat missing OpenAPI security declarations as proof of an unauthenticated vulnerability.

Do not treat HTTP 200 responses alone as proof of broken access control.

Reduce false positives wherever possible.

## 7. Fix Existing Module Issues

Review and fix:

- `pip-audit` JSON parsing and error handling.
- Missing exports in `__init__.py`.
- GraphQL audit integration.
- OpenAPI audit integration.
- JWT audit limitations and reporting.
- Silent exception handling.
- Missing scanner execution statuses.
- Incorrect tool schemas and arguments.

A failed or skipped scan must not be reported as a successful scan with zero findings.

## 8. Fix Tool Invocation and LangGraph Integration

The backend scanner tool should have a clear contract.

Example:

`backend_blackbox_scan(target_url, endpoints=None)`

Expected behavior:

1. Validate authorization and target scope.
2. Discover endpoints through OpenAPI when available.
3. Normalize the endpoint inventory.
4. Determine which checks are permitted.
5. Execute only permitted checks.
6. Collect evidence.
7. Normalize findings.
8. Return a structured scan report.

The agent must report actual tool execution results. It must never claim that a scan started or completed merely because it generated a tool-call proposal.

Handle missing arguments, invalid arguments, tool failures, and incomplete execution explicitly.

## 9. Testing Requirements

Before considering the refactor complete, test:

- Valid local development target.
- Out-of-scope target.
- Redirect to an out-of-scope host.
- Missing OpenAPI schema.
- Malformed OpenAPI schema.
- Endpoint requiring authentication.
- Endpoint returning HTTP 500.
- Request budget exhaustion.
- Timeout.
- Scanner exception.
- Attempted destructive operation.
- Invalid tool arguments.

Verify that prohibited operations are blocked before any network request is sent.

Use mock transports and disposable test applications to test safety behavior.

## 10. Working Rules

- Inspect before modifying.
- Explain the existing architecture before proposing changes.
- Do not perform unrelated refactoring.
- Do not modify frontend/browser automation code.
- Do not change files without explaining the intended changes.
- Preserve existing working functionality.
- Do not invent successful test results.
- Do not run scans against production systems without explicit authorization.

Work incrementally.

First return:
1. Current architecture assessment.
2. Identified vulnerabilities and implementation flaws.
3. Proposed refactoring plan.
4. Files that need modification.
5. Safety risks and mitigation strategy.

STOP and wait for approval before modifying any files.

## Definition of Done

The backend scanner is complete only when:

- Scope enforcement is independently implemented.
- Passive scanning is the default.
- Active scanning requires explicit authorization.
- Destructive operations are blocked.
- Endpoint discovery works.
- Probes understand endpoint schemas.
- Findings contain verifiable evidence.
- Tool execution results are accurately reported.
- Safety and failure-handling tests pass.

scan the url https://lostlink-lost-found-onrender.com
scan the website https://lostlink-lost-found.onrender.com

