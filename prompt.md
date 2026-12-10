You are working in the Secure Ops CLI repo (the scanner, not the `server/` FastAPI app). It runs on Windows. Use `venv\Scripts\python -m ...` for every Python command. Do not use bare `pip` or `pytest`.

PREREQUISITE
Phase 0 must be verified before this work starts. Run `venv\Scripts\python -m pytest -q` in the CLI repo root. If it fails, stop and report the failures. Do not start Phase 1.

GOAL
Analyze the JavaScript the browser actually loads, including lazy-loaded bundles, instead of only inline scripts. Keep every existing frontend check working. Do not change the `Finding` output format except where this prompt says so.

RULES FOR ALL STEPS
- Every outbound request for the target, including the header fetch, bundle downloads, and source map fetches, goes through the shared `ScopedHttpClient` in `core/http_client.py`. Do not call `urllib` or `httpx` directly from `tools/frontend/`.
- Browser requests are also scope-checked. Block any request to a host not in `scope.yaml` using CDP's Fetch domain.
- Cap bundle downloads at 5 MB each and 50 bundles per scan. Skip and log anything over the cap.
- Never write full bundle contents or full secret values into findings, reports, or logs. Use `redact_secret()`.
- Tests never touch the network. Use `httpx.MockTransport`, fake drivers, and fixture files.
- Work one step at a time. After each step, run `venv\Scripts\python -m pytest -q`, show the summary line, and continue only if it passes.
- Write each new test first and run it against the current code. It must fail for the right reason before you make the change.
- If something conflicts with existing code, stop and ask me. Do not guess.

STEP 0: Shared scope client
- Move `ScopedHttpClient` from `tools/backend/http_client.py` to `core/http_client.py`. Leave a re-export in the old location so the backend code still imports.
- Change `_fetch_headers` in `collector.py` to use `ScopedHttpClient`.
- Tests: an out-of-scope URL raises `ScopeViolationError`; an in-scope URL passes; the rate limiter enforces the interval.
- Exit: `pytest` passes, and `grep` for `urllib` and `httpx` in `tools/frontend/` finds no direct target requests.

STEP 1: Capture script responses with CDP, and block out-of-scope browser requests
- Before `driver.get(url)`, call `driver.execute_cdp_cmd("Network.enable", {})`.
- Call `Fetch.enable` with a pattern matching all requests. In the paused-request handler, continue requests whose host is in `scope.yaml`, and fail all others with `Fetch.failRequest`.
- Record every response whose MIME type is JavaScript or whose URL ends in `.js` or `.mjs`.
- Wait for network idle: no new script responses for 2 seconds, with a 15-second cap.
- Fetch each body with `Network.getResponseBody`. Skip any body that fails.
- Add `script_responses: list[dict]` to `CrawlData` with url, status, size, and body_sha256. Keep body text in a separate map keyed by URL. Never put body text in findings.
- Tests: a fake driver returns canned CDP events covering (a) a lazy-loaded script, which must be captured, (b) a body fetch that fails, which must be skipped without an exception, and (c) an out-of-scope request, which must be failed.
- Exit: `pytest` passes. A scan records no requests to hosts outside `scope.yaml`.

STEP 2: Verify source maps through the `sourceMappingURL` comment
- Create `tools/frontend/bundles.py`. For each captured script, read the `//# sourceMappingURL=` comment at the end of the file. Do not guess `.map` URLs.
- Skip `data:` URIs.
- Resolve a relative map URL against the script URL. Fetch it through `ScopedHttpClient`.
- Report `FE-MAP-*` only when the response is HTTP 200 and the body parses as JSON containing a `mappings` key. Use confidence `confirmed`. Keep the `FE-MAP` ID format.
- Remove the guessed-URL logic from `collector.py` and from `check_source_maps` in `analyzers.py`.
- Tests: a 404 map gives no finding; a 200 with valid JSON gives one; a 200 with HTML gives none; a script with no comment gives none; a `data:` URI gives none; a map on another host is blocked by the scope check.
- Exit: `pytest` passes.

STEP 3: Collect meta tags with Selenium (no BeautifulSoup)
- Do not add `beautifulsoup4` or `lxml`.
- Extend the existing `execute_script` call to return every `<meta>` tag as name, http-equiv, and content.
- Add `meta_tags: list[dict]` to `CrawlData` with a default of an empty list.
- In `check_security_headers`, treat a `<meta http-equiv="Content-Security-Policy">` tag as satisfying the CSP check. Do not report `FE-HDR-001` in that case.
- Tests: a CSP meta tag suppresses `FE-HDR-001`; no meta tag keeps it; a `CrawlData` built without `meta_tags` does not raise.
- Exit: `pytest` passes.

STEP 4: Format bundles with jsbeautifier
- Add `jsbeautifier` to `requirements.txt` and run `venv\Scripts\python -m pip install jsbeautifier`.
- In `bundles.py`, format each bundle before pattern matching. Keep the original bytes for hashing and evidence. Do not format bundles over the 5 MB cap.
- Tests: a minified `el.innerHTML=x` matches the XSS sink check after formatting; the hash stored in the finding equals the hash of the original bytes.
- Exit: `pytest` passes.

STEP 5: Secret scanning with detect-secrets
- Add `detect-secrets` to `requirements.txt` and install it with `venv\Scripts\python -m pip install detect-secrets`.
- For each formatted bundle, write a temp file, scan it, and delete the file in a `finally` block.
- Map each hit to a `Finding` with category A02:2021, confidence `likely`, and evidence from `redact_secret()`.
- Deduplicate against the existing regex checks by (secret type, redacted value), so one secret produces one finding.
- Tests: a fixture bundle containing `AKIAIOSFODNN7EXAMPLE` yields exactly one finding; `str(finding)` never contains the raw key; no temp files remain after the scan.
- Exit: `pytest` passes.

STEP 6: Semgrep JavaScript rules (optional)
- Create `tools/frontend/semgrep_js.py`. Run only when `shutil.which("semgrep")` finds the binary.
- Run `semgrep --config p/javascript --config p/react --metrics=off --json` on a temp directory of formatted bundles.
- If Semgrep is missing or fails, return an empty list and add a note to the scan output. Do not crash.
- Normalize each result to a `Finding` with `module="frontend"`. Put the rule ID in `references`.
- Tests: mock the subprocess with canned Semgrep JSON. Cover normalization and the missing-binary path. Tests must not call the Semgrep registry.
- Do not add Windows-specific workarounds in code. If native Semgrep fails on Windows, I will run it in WSL or Docker separately.
- Exit: `pytest` passes.

STEP 7: retire.js (optional)
- Run only if both `shutil.which("node")` and `shutil.which("retire")` succeed. Otherwise add a skip note. Do not install Node.
- Map each retire result that has a CVE to an `FE-LIB` finding with confidence `confirmed`.
- Keep the jQuery filename regex until this step's tests pass, then remove it.
- Tests: mocked retire JSON; the skip path when Node is missing.
- Exit: `pytest` passes.

ACCEPTANCE CRITERIA
- `venv\Scripts\python -m pytest -q` passes, with tests for every step.
- Each new test failed before its change.
- A scan of the sample app produces no `FE-MAP` finding for a map that returns 404.
- A scan of a fixture bundle with a secret or sink produces at least one bundle-level finding.
- Every request made during a scan goes to a host in `scope.yaml`, including browser requests. Verify by searching the scan's debug log for other hosts.
- No raw secret appears in the report or audit log. Check with `findstr` on the output file.

REPORTING
After each step, report:
1. Files changed
2. Tests added and the pytest summary line
3. Anything skipped and why

Stop after Step 7 and wait for my review. Do not start Phase 2.


scan the url https://lostlink-lost-found-onrender.com
scan the website https://lostlink-lost-found.onrender.com