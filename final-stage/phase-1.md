# SecureOps — Phase 1: Additional Frontend Security Tools

**Parent specification:** [`prompt.md`](../prompt.md) — Section 1 (mandatory operating rules), Section 2 (required workflow for every step) and Section 4 (final reporting format) apply to every step below and are not repeated in full here. This file does not override the parent specification.

## Goal

Extend the existing frontend analysis pipeline with endpoint discovery, stronger postMessage analysis, and policy-aware CSP/CORS analysis.

Do not treat discovered routes or static patterns as confirmed vulnerabilities.

## Phase-specific constraints

- Every HTTP request goes through the existing shared `ScopedHttpClient` (or the repository's established equivalent).
- Discovered endpoints and routes are **candidates**, never authorization and never vulnerabilities.
- Findings use the existing `Finding` model and must be redacted and deduplicated.
- All tests run fully offline (no public internet, no unapproved targets).
- Implement one step at a time, run the tests, report, then stop for approval.

## Steps

### Step 1.1 — Inspect existing frontend architecture

Inspect the existing frontend modules, including (where present):

- `tools/frontend/analyzers.py`
- `tools/frontend/bundles.py`
- `tools/frontend/collector.py`
- `tools/frontend/models.py`
- shared finding models and scope utilities
- existing frontend tests

Identify how JavaScript bundles are collected, normalized, analyzed, and converted into findings.

Do not edit files during inspection.

**Exit:** Present a concise implementation plan and wait for approval.

### Step 1.2 — Client-side endpoint and route extractor

Add `tools/frontend/endpoints.py` or the equivalent location that matches the repository.

Discover candidate endpoints from collected, in-scope JavaScript and manifest files, including:

- REST-style `/api/...` paths;
- GraphQL endpoint references;
- API base URLs;
- Next.js build route manifests when present;
- relevant `fetch`, `XMLHttpRequest`, and client-library URL references.

Requirements:

- Prefer a JavaScript parser/AST approach if a compatible parser is already available. If using regex as a fallback, document its limitations.
- Normalize relative and absolute URLs against the authorized base URL.
- Deduplicate candidates.
- Preserve the source bundle and line/offset information when available.
- Do not fetch every discovered endpoint automatically.
- Mark results as `endpoint_candidate` or equivalent, not as vulnerabilities.
- Any candidate passed to another planner must be revalidated against scope immediately before use.
- Do not expose internal endpoints or sensitive query values in public-facing output without authorization and redaction.

### Endpoint authorization boundary

Endpoint discovery and endpoint execution must remain separate operations.

The workflow must follow this sequence:

1. Extract candidate endpoints from authorized source material.
2. Normalize and deduplicate candidates.
3. Pass candidates to the authorization layer.
4. Revalidate scope and permissions immediately before execution.
5. Allow the planner to propose only checks permitted by the authorization layer.
6. Reject unsupported or unauthorized requests.

The LLM or endpoint planner must never be able to authorize a discovered endpoint by itself.

An endpoint candidate must never be treated as proof of a vulnerability.

Offline tests must cover relative paths, absolute in-scope paths, out-of-scope hosts, duplicates, malformed URLs, GraphQL references, and manifest parsing.

### Step 1.3 — postMessage and DOM security analysis

Upgrade the existing postMessage analysis.

Inspect listener callbacks for:

- whether `event.origin` is checked against an explicit trusted-origin policy;
- whether `event.source` is checked where relevant;
- whether message data is validated for expected shape and type;
- whether untrusted message data reaches sensitive DOM or execution sinks.

Also inspect relevant DOM clobbering patterns where practical.

Requirements:

- Do not report every message listener as vulnerable.
- Explain exactly which validation is missing or insufficient.
- Treat heuristic-only results as potential findings.
- Avoid claiming exploitability without evidence of a relevant trust-boundary failure and unsafe use.

Tests must include validated-origin, missing-origin-validation, allowlist comparison, malformed listener, and safe message handling fixtures.

### Step 1.4 — CSP policy linter

Parse the actual `Content-Security-Policy` response header. Distinguish it from a CSP `meta` element and report the source of the policy.

Inspect relevant directives, including:

- `default-src`
- `script-src`
- `object-src`
- `base-uri`
- `frame-ancestors`

Identify risky configurations such as:

- `unsafe-inline`;
- `unsafe-eval`;
- overly broad wildcard sources;
- missing or weak fallback directives where relevant.

Requirements:

- Parse directives rather than using substring checks alone.
- Handle multiple policies and malformed directives safely.
- Do not claim that one directive alone proves exploitability.
- Include concise policy evidence, not unnecessarily large header dumps.

Tests must cover secure policies, unsafe directives, wildcard sources, absent headers, meta-only CSP, multiple policies, and malformed values.

### Step 1.5 — CORS policy analyzer

Analyze CORS response headers and policy combinations.

Inspect:

- `Access-Control-Allow-Origin`;
- `Access-Control-Allow-Credentials`;
- allowed methods and headers where relevant;
- wildcard origins;
- reflected origins;
- `Vary: Origin` response header, particularly when the server dynamically reflects origins;
- whether the response policy is compatible with credentialed browser requests;
- whether the response contains sensitive data that could be exposed cross-origin;
- whether intermediary caching could serve an origin-specific response to another origin.

If a harmless GET-based Origin test is used, it must:

- use a clearly designated test origin;
- go through the shared scoped client;
- remain within the request budget;
- avoid sending credentials or private user data;
- record only the minimum response headers needed.

Do not report a vulnerability solely because an origin is reflected. Evaluate the complete policy and whether credentials or sensitive responses are exposed.

Requirements:

- Evaluate `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, and `Vary: Origin` together.
- Distinguish origin reflection from an exploitable cross-origin data exposure.
- Do not classify wildcard origins as automatically exploitable without considering credentials and response sensitivity.
- Record only the minimum evidence required to explain the policy weakness.
- Do not claim that browser-based exploitation is possible unless the relevant browser policy conditions are established.

Tests must cover wildcard origin, reflected origin, credentials combinations, fixed trusted origin, absent CORS headers, and malformed headers.

## Phase 1 exit criteria

- All new frontend tests pass offline.
- Existing frontend behavior remains covered.
- Endpoint candidates cannot bypass scope enforcement.
- Static indicators are not mislabeled as confirmed vulnerabilities.
- Findings are redacted and deduplicated.
- Full pytest suite passes.

Stop and wait for review.

## Start here

Begin with **Step 1.1 only**. Inspect the repository and report:

- the actual frontend directory structure;
- existing frontend analyzers and data models;
- how JavaScript bundles are collected;
- existing tests and test conventions;
- the location and interface of the shared scope enforcement;
- any conflicts between this phase and the current implementation.

Do not modify any file yet. Then propose the smallest safe implementation plan for Phase 1 and wait for explicit approval.
