# SecureOps — Phase 3: Additional Browser Automation Tools

**Parent specification:** [`prompt.md`](../prompt.md) — Section 1 (mandatory operating rules), Section 2 (required workflow for every step) and Section 4 (final reporting format) apply to every step below and are not repeated in full here. This file does not override the parent specification.

## Goal

Improve browser scope enforcement, session verification, API discovery, response comparison, and safe storage inspection.

Use the existing Playwright architecture. Do not introduce Selenium or another browser framework unless the user explicitly approves it.

## Phase-specific constraints

- Every browser request — navigation, redirects, subresources, XHR/Fetch, popups, WebSockets where supported — is constrained by the configured scope, deny-by-default.
- No credentials, tokens, cookies, or private records are logged, stored, or reported.
- Sensitive browser actions and form submissions require explicit approval through the authenticated web UI/API, never a terminal prompt. Default to no.
- Tests use fake browser objects or mocks; no real browser launch and no network access.
- Implement one step at a time, run the tests, report, then stop for approval.

## Steps

### Step 3.1 — Inspect existing browser architecture

Inspect:

- `tools/browser/agent.py`
- `tools/browser/checks.py`
- `tools/browser/models.py`
- `tools/browser/planner.py`
- browser tests;
- current approval mechanism and scope configuration.

Identify how contexts, accounts, requests, responses, and action statuses are managed.

**Exit:** Present the plan and wait for approval.

### Step 3.2 — Browser network scope enforcement

Enforce scope for every browser request, including:

- top-level navigation;
- redirects;
- scripts and stylesheets;
- images and other subresources;
- XHR and Fetch;
- popups and new pages;
- WebSockets where supported by the current architecture.

Use a deny-by-default routing policy such as Playwright `context.route("**/*", handler)` where appropriate.

Requirements:

- Block unsupported URL schemes.
- Block out-of-scope hosts and log only safe, redacted host information.
- Do not allow redirects or subrequests to bypass the policy.
- Ensure new pages/popups inherit equivalent restrictions.
- Do not leak cookies or credentials across origins.
- Avoid logging complete URLs if query strings may contain secrets.

### Network interception limitations

Do not assume that one Playwright routing handler automatically covers every browser network mechanism.

Inspect the installed Playwright version and verify the actual interception behavior.

Requirements:

- Verify how service workers interact with request interception.
- Disable service workers where necessary to preserve reliable scope enforcement.
- Validate every redirect destination.
- Ensure popup and newly created pages inherit equivalent restrictions.
- Verify WebSocket interception support in the installed Playwright version.
- Block unsupported URL schemes.
- Block request types that cannot be reliably scope-controlled.
- Fail closed when the scope enforcement mechanism cannot determine whether a request is authorized.
- Do not allow browser network activity to bypass the centralized scope policy.

Tests must use fake browser objects or mocks and must not launch a real browser or contact the network.

### Step 3.3 — Login verification and action lifecycle

Use only test accounts explicitly supplied by the user through environment variables or an approved local secret mechanism.

- Never print credentials.
- Verify login using a configured logged-in marker, logout control, or user-specific element.
- Do not treat form submission or a 2xx response as proof of login.
- If authentication cannot be verified, mark the account unauthenticated and skip dependent checks.
- Use explicit action states such as `pending`, `running`, `success`, `failed`, `skipped`, and `blocked`.
- Mark an action successful only after its postconditions are verified.

### Browser action approval policy

The following action categories must be distinguished:

1. Read-only navigation:
   - May proceed without additional approval when the target is already authorized and in scope.

2. Login using user-provided test credentials:
   - Requires explicit approval through the authenticated web UI/API.
   - Credentials must never be logged or displayed.

3. Form submissions that may change server state:
   - Require explicit approval.
   - The agent must explain the intended action and its potential effect before requesting approval.

4. Sensitive operations:
   - Create, edit, delete, purchase, account modification, and similar operations are prohibited during ordinary scanning.
   - A separately designed and explicitly approved test workflow is required before such operations can be performed.

5. Approval denial:
   - The action must be marked `blocked`.
   - Dependent checks must be skipped where appropriate.

Approval must be associated with the specific action, target, and scan context. Approval for one action must not authorize unrelated actions.

### Approval audit trail

Record:

- action identifier;
- scan identifier;
- requesting user;
- target identifier;
- requested action;
- approval status;
- approval timestamp;
- execution result.

Do not record passwords, tokens, session cookies, or other secret material.

The backend must independently validate approval before executing a sensitive action. A frontend-only approval check is insufficient.

Tests must cover verified login, failed login, missing marker, approval denied, and dependent checks skipped.

### Step 3.4 — SPA soft-404 and response comparator

Add a reusable comparator for route checks.

Compare a candidate route against a nonexistent-route control using suitable signals:

- status and redirect chain;
- normalized DOM text;
- page structure;
- title and relevant landmarks;
- configured admin-specific markers.

Requirements:

- Do not use a single text-similarity threshold as proof.
- Avoid collecting sensitive page contents.
- Do not report an admin exposure merely because a route returns HTTP 200.
- Require evidence that a low-privilege or anonymous session actually sees protected admin content.

Tests must cover soft-404 equivalence, login redirects, genuinely distinct content, and ambiguous results.

### Step 3.5 — Dynamic API capture

Use Playwright response events to capture relevant XHR/Fetch metadata during authorized navigation.

Capture only what is needed:

- URL after redaction;
- method;
- status;
- resource type;
- content type;
- timing if available.

Requirements:

- Do not automatically retain full response bodies.
- Do not store tokens, cookies, or personal records.
- Deduplicate captured endpoints.
- Treat captured URLs as candidates, not authorization.
- Revalidate scope before any follow-up request.
- Do not automatically replay state-changing methods.

Tests must cover XHR/Fetch capture, duplicate events, ignored resource types, sensitive URL redaction, and scope rejection.

### Step 3.6 — Authorization and session checks

Retain and improve the existing checks:

- logout/session invalidation;
- two-account access comparison;
- admin route checks;
- localStorage and sessionStorage secret detection.

Requirements:

- Use only user-owned test accounts.
- Do not create or modify data.
- For IDOR-style checks, use only resource URLs demonstrably owned by Account A.
- Compare Account B and anonymous access.
- Do not treat HTTP 200 alone as evidence.
- If there are no known owned resources, report that the check was not run.
- Do not replay a session after logout unless this exact test is separately approved and scoped to a disposable environment; prefer validating logout invalidation without exposing or persisting raw session material.
- Redact all storage values and never include raw tokens in reports.

## Phase 3 exit criteria

- Every browser request is scope-controlled.
- Read-only navigation is restricted to authorized targets.
- Login using test credentials requires explicit approval.
- State-changing form submissions require explicit approval.
- Prohibited operations cannot be executed through ordinary scanning.
- Approval is verified by the backend before sensitive execution.
- Failed login prevents dependent checks from running.
- Browser findings require evidence, not status codes alone.
- No credentials, tokens, or private records are retained.
- All browser tests and the full suite pass.

Stop and wait for review.

## Start here

Begin with **Step 3.1 only**. Inspect the repository and report the actual browser module layout, context/account/request handling, the current approval mechanism, scope configuration, and existing test conventions. Do not modify any file yet. Then propose the smallest safe implementation plan for Phase 3 and wait for explicit approval.
