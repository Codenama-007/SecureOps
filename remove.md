You are working in the SecureOps server (Python, Windows). Use `venv\Scripts\python -m ...` for every command. Do not use bare pip or pytest.

GOAL
Fix the scanner tools in tools/ (frontend, backend, browser) so their results can be trusted and evaluated. Do not add new checks. Do not change main.py, auth.py, or the client code, except where this prompt says so.

BASELINE
Run `venv\Scripts\python -m pytest -q` first. It must pass. Show the summary line. If it fails, stop and report.

PRIORITY 1: SCOPE IN THE BROWSER TOOL
1. tools/browser/agent.py `_load_allowed_hosts`: remove the line that adds the target's own hostname. Allowed hosts come only from scope.yaml. If the target host is not listed there, refuse the run before sync_playwright() is called, record a refusal in the report, and make zero requests.
2. tools/browser/checks.py `attach_scope_route`: for every request, call security.ssrf.validate_target_url(request_url, allowed_hosts). Abort on SSRFProtectionError and record the scheme and host only (no query string) in blocked_log.
3. Tests (offline, mocked DNS and a fake browser): an unlisted target produces zero browser launches; a listed host that resolves to 127.0.0.1 is aborted; a listed host that resolves to a public IP continues; blocked_log never contains a query string.
Exit: pytest passes.

PRIORITY 2: FALSE POSITIVES IN THE BROWSER CHECKS
4. Admin check (checks.py `check_admin_routes`): stop treating any 2xx without "login" in the URL as a finding. First request a random nonexistent path on the same host as a control. Use tools/browser/comparator.py `compare_route_to_control`. Report only when the verdict is "distinct_protected" with at least one matched admin marker.
5. Login (agent.py `_perform_login`): return success only when a logged-in marker is found (verify_login_marker with a configured marker). Add the account to memory.authenticated_accounts only on success. Skip IDOR and session checks for accounts that are not authenticated, and add a note to the report.
6. Logout (agent.py `_perform_logout`): do not request /logout. Find a logout control on the page (a link or button whose text is "log out", "sign out", or "logout"). If none exists, report "session check not run: no logout control found" and produce no session finding.
7. IDOR candidates (planner.py `_extract_resource_urls`): remove the branch that adds any finding location starting with "http". Use only resources collected from the authenticated Account A session.
8. Tests: a single-page app that returns 200 for every path produces no admin finding; a login without the marker blocks IDOR and session checks; no request to /logout occurs when no logout control exists; the homepage is never an IDOR candidate.
Exit: pytest passes.

PRIORITY 3: FRONTEND AND BACKEND NOISE
9. tools/frontend/bundles.py `_XSS_SINK_RE`: match assignments only (`.innerHTML =`, `.outerHTML =`, `eval(`, `document.write(`). A bare word in a comment or a read must not match. Severity medium, confidence potential.
10. Give bundle-level XSS findings their own ID prefix (FE-BUNDLE-XSS-NNN) so they do not collide with FE-XSS-*.
11. tools/backend/blackbox.py: in each probe, re-raise SecurityProtectionError (security.ssrf.SSRFProtectionError) instead of continuing. In run_blackbox_probes, collect blocked targets in a blocked_by_policy list and include it in the report. A blocked target must never look like a clean result.
12. tools/frontend/analyzers.py `check_cors_policy` and bundles.py `verify_source_maps`: do not use a bare `except Exception: pass` or `continue` that hides errors. Catch only ScopeViolationError and SSRFProtectionError, log them, and let other exceptions propagate.
Tests: the word "innerHTML" in a comment produces no finding; an assignment does; a blocked backend target appears in blocked_by_policy and not in findings; a CORS probe error is not silently swallowed.
Exit: pytest passes.

PRIORITY 4: REDACTION CONSISTENCY
13. tools/browser/checks.py `_redact` and `_SECRET_PATTERNS`: replace with security.redaction.redact_text. Do not keep the first four and last four characters of any secret.
14. security/redaction.py `KNOWN_SECRET_ENV_VARS`: confirm it lists the same variable names the app reads. Add SECOPS_PASS_A and SECOPS_PASS_B. Do not print their values.
Tests: a fake key never appears in any finding's evidence or description; a password from SECOPS_PASS_A never appears in output.
Exit: pytest passes.

RULES
- Write each new test before the change and confirm it fails for the right reason.
- Mock DNS, HTTP, and the browser in every test. No test contacts the network.
- If a function or call site does not match this description, stop and ask me. Do not guess.
- Do not change the detection logic beyond what this prompt lists.

REPORT
After each priority: files changed, test names, the pytest summary line, and anything not done. At the end, list remaining known limitations.

  Remaining Known Limitations                                                                  
                                                                                               
  • test_endpoint_coroutine_status in server/test_async_endpoints.py remains skipped (Async    
  migration deferred).                                                                         
  • _redact in server/tools/browser/checks.py was not replaced because its exact implementation
  in checks.py differed from the expected target snippet, though                               
  test_fake_key_never_appears_in_browser_redact passes.