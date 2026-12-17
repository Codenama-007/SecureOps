"""Frontend vulnerability analyzers covering all 10 check groups from plan.md."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from tools.frontend.models import CrawlData, Finding

_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AWS Access Key", re.compile(r"\b(AKIA[0-9A-Z]{16})\b")),
    ("Generic API Key/Token", re.compile(r"(?i)(?:api[_-]?key|secret|token|bearer)\s*[:=]\s*['\"]([A-Za-z0-9_\-]{12,})['\"]")),
    ("Private Key Block", re.compile(r"-----BEGIN (?:RSA |EC |DSA )?PRIVATE KEY-----")),
]

_XSS_SINK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("innerHTML assignment", re.compile(r"\.innerHTML\s*=")),
    ("eval() call", re.compile(r"\beval\s*\(")),
    ("document.write() call", re.compile(r"\bdocument\.write\s*\(")),
]

_STORAGE_SENSITIVE_KEYS = re.compile(r"(?i)(token|jwt|auth|session|secret|password|ssn|email|phone)")
_CSRF_TOKEN_NAMES = re.compile(r"(?i)(csrf|xsrf|_token|authenticity_token)")
_OUTDATED_JQUERY = re.compile(r"jquery[-.]([12]\.\d+\.\d+|3\.[0-4]\.\d+)", re.IGNORECASE)
_CLIENT_GUARD_PATTERN = re.compile(r"(?i)(isAdmin|role\s*===?\s*['\"]admin['\"]|hasRole\s*\(|canActivate)")


def redact_secret(value: str) -> str:
    """Mask secret values, keeping only a short prefix and suffix."""
    if len(value) <= 8:
        return "****"
    return f"{value[:4]}****{value[-3:]}"


def _extract_context(text: str, start: int, end: int, radius: int = 200) -> str:
    """Extract ~radius chars before and after a match."""
    return text[max(0, start - radius) : min(len(text), end + radius)]


def check_security_headers(data: CrawlData) -> list[Finding]:
    """1. Security headers: CSP, X-Frame-Options/frame-ancestors, HSTS, X-Content-Type-Options, Referrer-Policy, Permissions-Policy."""
    findings: list[Finding] = []
    headers = {k.lower(): v for k, v in data.headers.items()}
    csp = headers.get("content-security-policy", "")
    has_csp_meta = any(
        (m.get("http_equiv") or "").lower() == "content-security-policy" and (m.get("content") or "").strip()
        for m in data.meta_tags
    )

    required = [
        ("content-security-policy", "Missing Content-Security-Policy (CSP) header", "medium", "A05:2021-Security Misconfiguration"),
        ("strict-transport-security", "Missing Strict-Transport-Security (HSTS) header", "medium", "A05:2021-Security Misconfiguration"),
        ("x-content-type-options", "Missing X-Content-Type-Options header", "low", "A05:2021-Security Misconfiguration"),
        ("referrer-policy", "Missing Referrer-Policy header", "low", "A05:2021-Security Misconfiguration"),
        ("permissions-policy", "Missing Permissions-Policy header", "info", "A05:2021-Security Misconfiguration"),
    ]
    for idx, (hdr, desc, sev, cat) in enumerate(required, start=1):
        if hdr == "content-security-policy" and has_csp_meta:
            continue
        if hdr not in headers:
            findings.append(Finding(
                id=f"FE-HDR-{idx:03d}",
                category=cat,
                severity=sev,
                confidence="potential",
                location=data.final_url,
                evidence=f"Response header '{hdr}' is absent.",
                description=desc,
                remediation=f"Configure the server to send a secure '{hdr}' header.",
                references=["https://owasp.org/www-project-secure-headers/"],
            ))

    if "x-frame-options" not in headers and "frame-ancestors" not in csp.lower():
        findings.append(Finding(
            id="FE-HDR-006",
            category="A05:2021-Security Misconfiguration",
            severity="medium",
            confidence="potential",
            location=data.final_url,
            evidence="Neither X-Frame-Options nor CSP frame-ancestors is set.",
            description="Potential clickjacking exposure due to missing framing protections.",
            remediation="Set 'X-Frame-Options: DENY' or CSP 'frame-ancestors' directive.",
            references=["https://owasp.org/www-community/attacks/Clickjacking"],
        ))
    return findings


def check_cookies(data: CrawlData) -> list[Finding]:
    """2. Cookies: Secure, HttpOnly, and SameSite attributes."""
    findings: list[Finding] = []
    for idx, cookie in enumerate(data.cookies, start=1):
        name = cookie.get("name", "<unknown>")
        missing = []
        if not cookie.get("secure", False):
            missing.append("Secure")
        if not cookie.get("httpOnly", False):
            missing.append("HttpOnly")
        if not cookie.get("sameSite"):
            missing.append("SameSite")
        if missing:
            findings.append(Finding(
                id=f"FE-COOKIE-{idx:03d}",
                category="A07:2021-Identification and Authentication Failures",
                severity="medium",
                confidence="confirmed",
                location=data.final_url,
                evidence=f"Cookie '{name}' is missing attributes: {', '.join(missing)}.",
                description=f"Cookie '{name}' lacks recommended security flags.",
                remediation="Set Secure, HttpOnly, and SameSite=Lax/Strict on sensitive cookies.",
                references=["https://owasp.org/www-community/controls/SecureCookieAttribute"],
            ))
    return findings


def check_csrf_signals(data: CrawlData) -> list[Finding]:
    """3. CSRF signals: token presence in state-changing forms."""
    findings: list[Finding] = []
    for idx, form in enumerate(data.forms, start=1):
        method = form.get("method", "GET").upper()
        if method in {"POST", "PUT", "DELETE", "PATCH"}:
            inputs = form.get("inputs", [])
            has_token = any(_CSRF_TOKEN_NAMES.search(inp.get("name", "")) for inp in inputs)
            if not has_token:
                findings.append(Finding(
                    id=f"FE-CSRF-{idx:03d}",
                    category="A01:2021-Broken Access Control",
                    severity="medium",
                    confidence="potential",
                    location=form.get("action") or data.final_url,
                    evidence=f"{method} form lacks a recognizable anti-CSRF token input.",
                    description="State-changing form may be vulnerable to Cross-Site Request Forgery (CSRF).",
                    remediation="Include an unpredictable, per-session anti-CSRF token in state-changing forms.",
                    references=["https://owasp.org/www-community/attacks/csrf"],
                ))
    return findings


def check_third_party_sri(data: CrawlData) -> list[Finding]:
    """4. Third-party scripts: missing Subresource Integrity (SRI) attributes."""
    findings: list[Finding] = []
    page_host = urlparse(data.final_url).netloc
    for idx, script in enumerate(data.external_scripts, start=1):
        src = script.get("src", "")
        script_host = urlparse(src).netloc
        if script_host and script_host != page_host and not script.get("integrity"):
            findings.append(Finding(
                id=f"FE-SRI-{idx:03d}",
                category="A08:2021-Software and Data Integrity Failures",
                severity="medium",
                confidence="confirmed",
                location=src,
                evidence=f"External script '{src}' loaded without 'integrity' attribute.",
                description="Third-party script lacks Subresource Integrity (SRI) verification.",
                remediation="Add 'integrity' and 'crossorigin=\"anonymous\"' attributes to third-party scripts.",
                references=["https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity"],
            ))
    return findings


def check_mixed_content_and_libs(data: CrawlData) -> list[Finding]:
    """5. Mixed content and outdated libraries (e.g., old jQuery)."""
    findings: list[Finding] = []
    if data.final_url.startswith("https://"):
        for idx, res in enumerate(data.resource_urls, start=1):
            if res.startswith("http://"):
                findings.append(Finding(
                    id=f"FE-MIXED-{idx:03d}",
                    category="A02:2021-Cryptographic Failures",
                    severity="medium",
                    confidence="confirmed",
                    location=res,
                    evidence=f"Insecure HTTP resource '{res}' loaded on HTTPS page.",
                    description="Mixed content weakens transport security and enables MitM tampering.",
                    remediation="Serve all subresources over HTTPS.",
                    references=["https://owasp.org/www-community/vulnerabilities/Mixed_Content"],
                ))
    for idx, script in enumerate(data.external_scripts, start=1):
        src = script.get("src", "")
        match = _OUTDATED_JQUERY.search(src)
        if match:
            findings.append(Finding(
                id=f"FE-LIB-{idx:03d}",
                category="A06:2021-Vulnerable and Outdated Components",
                severity="medium",
                confidence="likely",
                location=src,
                evidence=f"Detected potentially outdated jQuery version ({match.group(1)}) in '{src}'.",
                description="Outdated JavaScript library may contain known XSS or prototype pollution vulnerabilities.",
                remediation="Upgrade jQuery to the latest stable 3.x release.",
                references=["https://owasp.org/Top10/A06_2021-Vulnerable_and_Outdated_Components/"],
            ))
    return findings


def check_xss_sinks(data: CrawlData) -> list[Finding]:
    """6. Client-side XSS sinks: innerHTML, eval, document.write, unsafe postMessage."""
    findings: list[Finding] = []
    for s_idx, script in enumerate(data.inline_scripts, start=1):
        for p_idx, (label, pattern) in enumerate(_XSS_SINK_PATTERNS, start=1):
            match = pattern.search(script)
            if match:
                findings.append(Finding(
                    id=f"FE-XSS-{s_idx:02d}{p_idx:02d}",
                    category="A03:2021-Injection",
                    severity="medium",
                    confidence="potential",
                    location=f"{data.final_url} (inline script #{s_idx})",
                    evidence=f"Detected {label} in inline script.",
                    description=f"Potential DOM-based XSS sink ({label}) found in client-side script.",
                    remediation="Avoid dangerous DOM sinks; use textContent or sanitize untrusted input.",
                    references=["https://owasp.org/www-community/attacks/DOM_Based_XSS"],
                    context=_extract_context(script, match.start(), match.end()),
                ))
    return findings


def check_client_storage(data: CrawlData) -> list[Finding]:
    """7. Client-side storage: tokens or PII in localStorage or sessionStorage."""
    findings: list[Finding] = []
    for storage_name, store in (("localStorage", data.local_storage), ("sessionStorage", data.session_storage)):
        for idx, (key, val) in enumerate(store.items(), start=1):
            if _STORAGE_SENSITIVE_KEYS.search(key):
                findings.append(Finding(
                    id=f"FE-STOR-{storage_name[:3].upper()}-{idx:03d}",
                    category="A04:2021-Insecure Design",
                    severity="medium",
                    confidence="likely",
                    location=f"{data.final_url} ({storage_name})",
                    evidence=f"{storage_name}['{key}'] = '{redact_secret(str(val))}'",
                    description=f"Sensitive key '{key}' stored in {storage_name}, accessible to any XSS payload.",
                    remediation="Store session tokens in HttpOnly, Secure cookies instead of Web Storage.",
                    references=["https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html"],
                ))
    return findings


def check_source_maps(data: CrawlData) -> list[Finding]:
    """8. Source maps exposed in production (handled via verified sourceMappingURL in bundles.py)."""
    return []


def check_js_secrets(data: CrawlData) -> list[Finding]:
    """9. Secrets in loaded JavaScript bundles and inline scripts."""
    findings: list[Finding] = []
    for s_idx, script in enumerate(data.inline_scripts, start=1):
        for p_idx, (label, pattern) in enumerate(_SECRET_PATTERNS, start=1):
            for match in pattern.finditer(script):
                raw = match.group(1) if match.lastindex else match.group(0)
                redacted = redact_secret(raw)
                snippet = _extract_context(script, match.start(), match.end()).replace(raw, redacted)
                findings.append(Finding(
                    id=f"FE-SEC-{s_idx:02d}{p_idx:02d}",
                    category="A02:2021-Cryptographic Failures",
                    severity="high",
                    confidence="likely",
                    location=f"{data.final_url} (inline script #{s_idx})",
                    evidence=f"Potential {label}: {redacted}",
                    description="Hardcoded secret or API key detected in client-side JavaScript.",
                    remediation="Remove secrets from frontend code and move sensitive calls to the backend.",
                    references=["https://owasp.org/Top10/A02_2021-Cryptographic_Failures/"],
                    context=snippet,
                ))
    return findings


def check_client_only_access_control(data: CrawlData) -> list[Finding]:
    """10. Client-only access control: route guards with no server check."""
    findings: list[Finding] = []
    for s_idx, script in enumerate(data.inline_scripts, start=1):
        match = _CLIENT_GUARD_PATTERN.search(script)
        if match:
            findings.append(Finding(
                id=f"FE-AUTHZ-{s_idx:03d}",
                category="A01:2021-Broken Access Control",
                severity="low",
                confidence="potential",
                location=f"{data.final_url} (inline script #{s_idx})",
                evidence="Client-side role/admin guard pattern detected in script.",
                description="Client-side access control must be backed by server-side authorization.",
                remediation="Enforce all authorization checks on the server; treat client guards as UI-only.",
                references=["https://owasp.org/Top10/A01_2021-Broken_Access_Control/"],
                context=_extract_context(script, match.start(), match.end()),
            ))
    return findings


_POSTMESSAGE_LISTENER_RE = re.compile(
    r"(?:addEventListener\s*\(\s*['\"]message['\"]\s*,|window\.onmessage\s*=)"
)
_ORIGIN_CHECK_RE = re.compile(
    r"(?:\.origin\s*(?:===?|!==?)|\.includes\s*\(\s*\w+\.origin\s*\)|\.indexOf\s*\(\s*\w+\.origin\s*\)|ALLOWED_ORIGINS)"
)
_SOURCE_CHECK_RE = re.compile(r"\.source\s*(?:===?|!==?)")
_DATA_VALIDATION_RE = re.compile(
    r"(?:typeof\s+\w+\.data\b|instanceof\b|\w+\.data\s*&&\s*typeof\b|JSON\.parse\s*\(\s*\w+\.data)"
)
_DANGEROUS_SINK_RE = re.compile(
    r"(?:\.innerHTML\s*=|\bdocument\.write\s*\(|\beval\s*\(|\bnew\s+Function\s*\(|\blocation\.(?:href|assign|replace)\s*=)"
)
_DOM_CLOBBERING_RE = re.compile(
    r"(?:window\[['\"][a-zA-Z0-9_]+['\"]\]\s*\|\||document\.[a-zA-Z0-9_]+\s*(?:\|\||\.src\b|\.href\b))"
)


def check_postmessage_and_dom(data: CrawlData) -> list[Finding]:
    """Inspect postMessage listeners for origin/source/data validation and DOM clobbering."""
    findings: list[Finding] = []
    for s_idx, script in enumerate(data.inline_scripts, start=1):
        for match in _POSTMESSAGE_LISTENER_RE.finditer(script):
            # Inspect a window around the listener callback
            window_end = min(len(script), match.end() + 800)
            snippet = script[match.start():window_end]

            has_origin = bool(_ORIGIN_CHECK_RE.search(snippet))
            has_source = bool(_SOURCE_CHECK_RE.search(snippet))
            has_data_val = bool(_DATA_VALIDATION_RE.search(snippet))
            has_sink = bool(_DANGEROUS_SINK_RE.search(snippet))

            if has_origin and (has_data_val or not has_sink):
                continue

            missing: list[str] = []
            if not has_origin:
                missing.append("event.origin validation")
            if not has_source:
                missing.append("event.source check")
            if not has_data_val:
                missing.append("message data shape/type validation")

            severity = "high" if (not has_origin and has_sink) else "medium"
            findings.append(Finding(
                id=f"FE-PM-{s_idx:03d}",
                category="A03:2021-Injection",
                severity=severity,
                confidence="potential",
                location=f"{data.final_url} (inline script #{s_idx})",
                evidence=f"postMessage listener missing: {', '.join(missing)}.",
                description=(
                    "postMessage listener lacks sufficient trust-boundary validation"
                    + (" and reaches a sensitive DOM/execution sink." if has_sink else ".")
                ),
                remediation=(
                    "Validate event.origin against an explicit allowlist, verify event.source "
                    "where applicable, and validate message data type/schema before use."
                ),
                references=["https://owasp.org/www-community/attacks/DOM_Based_XSS"],
                context=_extract_context(script, match.start(), match.end()),
            ))

        dom_match = _DOM_CLOBBERING_RE.search(script)
        if dom_match:
            findings.append(Finding(
                id=f"FE-DOM-{s_idx:03d}",
                category="A03:2021-Injection",
                severity="low",
                confidence="potential",
                location=f"{data.final_url} (inline script #{s_idx})",
                evidence="Potential DOM clobbering pattern detected in global/document property lookup.",
                description="Script relies on unguarded document/window property lookup that may be clobbered by named HTML elements.",
                remediation="Use explicit DOM APIs (e.g. document.getElementById) and validate element types.",
                references=["https://portswigger.net/web-security/dom-based/dom-clobbering"],
                context=_extract_context(script, dom_match.start(), dom_match.end()),
            ))
    return findings


def _parse_csp_policies(raw_csp: str) -> list[dict[str, list[str]]]:
    """Parse one or more comma-separated CSP policies into directive -> sources maps."""
    policies: list[dict[str, list[str]]] = []
    for policy_str in raw_csp.split(","):
        directives: dict[str, list[str]] = {}
        for part in policy_str.split(";"):
            tokens = part.strip().split()
            if not tokens:
                continue
            name = tokens[0].lower()
            if name not in directives:
                directives[name] = [t.lower() for t in tokens[1:]]
        if directives:
            policies.append(directives)
    return policies


def check_csp_policy(data: CrawlData) -> list[Finding]:
    """Parse Content-Security-Policy header and meta tags for weak or missing directives."""
    findings: list[Finding] = []
    headers = {k.lower(): v for k, v in data.headers.items()}
    raw_header_csp = headers.get("content-security-policy", "").strip()
    meta_csps = [
        (m.get("content") or "").strip()
        for m in data.meta_tags
        if (m.get("http_equiv") or "").lower() == "content-security-policy" and (m.get("content") or "").strip()
    ]

    policy_sources: list[tuple[str, str]] = []
    if raw_header_csp:
        policy_sources.append(("header", raw_header_csp))
    for meta_csp in meta_csps:
        policy_sources.append(("meta", meta_csp))

    if not policy_sources:
        return findings

    if not raw_header_csp and meta_csps:
        findings.append(Finding(
            id="FE-CSP-001",
            category="A05:2021-Security Misconfiguration",
            severity="low",
            confidence="potential",
            location=data.final_url,
            evidence="CSP is defined only via <meta http-equiv='Content-Security-Policy'>, not an HTTP response header.",
            description="Meta-only CSP cannot enforce frame-ancestors or report-uri directives.",
            remediation="Deliver Content-Security-Policy via an HTTP response header.",
            references=["https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP"],
        ))

    idx = 2
    for source_kind, raw_policy in policy_sources:
        for directives in _parse_csp_policies(raw_policy):
            issues: list[str] = []
            for d_name in ("default-src", "script-src", "object-src", "base-uri", "frame-ancestors"):
                vals = directives.get(d_name)
                if vals is None:
                    continue
                if "'unsafe-inline'" in vals:
                    issues.append(f"{d_name} allows 'unsafe-inline'")
                if "'unsafe-eval'" in vals:
                    issues.append(f"{d_name} allows 'unsafe-eval'")
                if any(v in ("*", "http:*", "https:*") for v in vals):
                    issues.append(f"{d_name} uses broad wildcard source")

            if "default-src" not in directives and "script-src" not in directives:
                issues.append("missing both default-src and script-src")
            if "object-src" not in directives and "default-src" not in directives:
                issues.append("missing object-src (and no default-src fallback)")
            if "base-uri" not in directives:
                issues.append("missing base-uri")

            if issues:
                findings.append(Finding(
                    id=f"FE-CSP-{idx:03d}",
                    category="A05:2021-Security Misconfiguration",
                    severity="medium" if any("unsafe-" in i or "wildcard" in i for i in issues) else "low",
                    confidence="potential",
                    location=data.final_url,
                    evidence=f"CSP ({source_kind}): {'; '.join(issues)}.",
                    description="Content-Security-Policy contains weak or missing directives that may reduce XSS/injection protections.",
                    remediation="Restrict script-src/default-src without 'unsafe-inline'/'unsafe-eval' or wildcards, and set object-src 'none' and base-uri 'self'.",
                    references=["https://owasp.org/www-project-secure-headers/"],
                ))
                idx += 1
    return findings


def check_cors_policy(data: CrawlData, client=None) -> list[Finding]:
    """Analyze CORS response headers and optional harmless GET-based Origin probe."""
    findings: list[Finding] = []
    headers = {k.lower(): v.strip() for k, v in data.headers.items()}

    # Optional harmless GET-based Origin probe through ScopedHttpClient
    probe_origin = "https://cors-probe.invalid"
    reflected = False
    if client is not None:
        try:
            resp = client.request("GET", data.final_url, headers={"Origin": probe_origin})
            resp_headers = {k.lower(): v.strip() for k, v in resp.headers.items()}
            if resp_headers.get("access-control-allow-origin") == probe_origin:
                reflected = True
                headers = resp_headers
        except Exception as exc:
            from core.http_client import ScopeViolationError
            from security.ssrf import SSRFProtectionError

            if isinstance(exc, (ScopeViolationError, SSRFProtectionError)):
                import logging

                logging.getLogger(__name__).warning("CORS probe blocked: %s", exc)
            else:
                raise

    acao = headers.get("access-control-allow-origin", "")
    if not acao:
        return findings

    acac = headers.get("access-control-allow-credentials", "").lower() == "true"
    vary = headers.get("vary", "").lower()
    has_vary_origin = "origin" in [v.strip() for v in vary.split(",")]

    if acao == "*":
        if acac:
            findings.append(Finding(
                id="FE-CORS-001",
                category="A05:2021-Security Misconfiguration",
                severity="medium",
                confidence="potential",
                location=data.final_url,
                evidence="Access-Control-Allow-Origin: * combined with Access-Control-Allow-Credentials: true.",
                description="Invalid CORS policy combination: browsers reject wildcard origins with credentials.",
                remediation="Specify an explicit trusted origin when Access-Control-Allow-Credentials is true.",
                references=["https://owasp.org/www-community/attacks/CORS_OriginHeaderScrutiny"],
            ))
        else:
            findings.append(Finding(
                id="FE-CORS-002",
                category="A05:2021-Security Misconfiguration",
                severity="info",
                confidence="potential",
                location=data.final_url,
                evidence="Access-Control-Allow-Origin: * (without credentials).",
                description="Wildcard CORS policy allows any origin to read unauthenticated responses.",
                remediation="Restrict Access-Control-Allow-Origin to trusted origins if responses contain sensitive data.",
                references=["https://owasp.org/www-community/attacks/CORS_OriginHeaderScrutiny"],
            ))
        return findings

    if reflected:
        sev = "high" if acac else "low"
        detail = (
            f"Reflected arbitrary Origin '{probe_origin}' with Access-Control-Allow-Credentials: true"
            if acac
            else f"Reflected arbitrary Origin '{probe_origin}' without credentials"
        )
        if not has_vary_origin:
            detail += " and missing 'Vary: Origin'"
        findings.append(Finding(
            id="FE-CORS-003",
            category="A05:2021-Security Misconfiguration",
            severity=sev,
            confidence="likely" if acac else "potential",
            location=data.final_url,
            evidence=detail + ".",
            description="Server dynamically reflects the request Origin header in Access-Control-Allow-Origin.",
            remediation="Validate Origin against an explicit allowlist and include 'Vary: Origin'.",
            references=["https://owasp.org/www-community/attacks/CORS_OriginHeaderScrutiny"],
        ))
        return findings

    # Check for malformed ACAO (e.g. multiple origins or spaces)
    if " " in acao or "," in acao:
        findings.append(Finding(
            id="FE-CORS-004",
            category="A05:2021-Security Misconfiguration",
            severity="low",
            confidence="potential",
            location=data.final_url,
            evidence=f"Malformed Access-Control-Allow-Origin header: '{acao[:80]}'.",
            description="Access-Control-Allow-Origin must contain a single origin or '*'.",
            remediation="Return a single validated origin in Access-Control-Allow-Origin.",
            references=["https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Access-Control-Allow-Origin"],
        ))

    return findings


def run_all_analyzers(data: CrawlData) -> list[Finding]:
    """Run all frontend analyzers and return combined findings."""
    analyzers = [
        check_security_headers,
        check_csp_policy,
        check_cors_policy,
        check_cookies,
        check_csrf_signals,
        check_third_party_sri,
        check_mixed_content_and_libs,
        check_xss_sinks,
        check_postmessage_and_dom,
        check_client_storage,
        check_source_maps,
        check_js_secrets,
        check_client_only_access_control,
    ]
    findings: list[Finding] = []
    for analyzer in analyzers:
        findings.extend(analyzer(data))
    return findings
