"""JavaScript bundle analysis and source map verification."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urljoin

import httpx
import jsbeautifier

from core.http_client import ScopeViolationError, ScopedHttpClient
from security.ssrf import SSRFProtectionError
from tools.frontend.analyzers import redact_secret
from tools.frontend.models import Finding

_SOURCE_MAP_RE = re.compile(r"//[#@]\s*sourceMappingURL=([^\s]+)\s*$")


def _extract_source_mapping_url(script_text: str) -> str | None:
    """Return the sourceMappingURL at the end of a script, if present."""
    for line in reversed(script_text.splitlines()):
        stripped = line.strip()
        if not stripped:
            continue
        m = _SOURCE_MAP_RE.search(stripped)
        if m:
            return m.group(1)
        break
    return None


_MAX_BUNDLE_BYTES = 5 * 1024 * 1024
_XSS_SINK_RE = re.compile(r"(?:\.(?:innerHTML|outerHTML)\s*=|\b(?:eval|document\.write)\s*\()")


def format_bundle(raw_text: str) -> str:
    """Format a JS bundle with jsbeautifier if within the 5 MB cap."""
    if len(raw_text.encode("utf-8", errors="replace")) > _MAX_BUNDLE_BYTES:
        return raw_text
    return jsbeautifier.beautify(raw_text)


def analyze_bundles(script_bodies: dict[str, str]) -> list[Finding]:
    """Format captured JS bundles and run pattern checks while preserving original hashes."""
    findings: list[Finding] = []
    idx = 0
    for script_url, raw_text in script_bodies.items():
        raw_bytes = raw_text.encode("utf-8", errors="replace")
        if len(raw_bytes) > _MAX_BUNDLE_BYTES:
            continue
        original_hash = hashlib.sha256(raw_bytes).hexdigest()
        formatted = format_bundle(raw_text)
        for match in _XSS_SINK_RE.finditer(formatted):
            idx += 1
            sink = match.group(0)
            findings.append(
                Finding(
                    id=f"FE-BUNDLE-XSS-{idx:03d}",
                    module="frontend",
                    category="A03:2021-Injection",
                    severity="medium",
                    confidence="potential",
                    location=script_url,
                    evidence=f"Potential DOM XSS sink '{sink}' in {script_url}",
                    description=f"DOM XSS sink '{sink}' detected in JavaScript bundle.",
                    remediation="Use safe DOM APIs such as textContent instead of innerHTML/eval.",
                    references=["https://owasp.org/Top10/A03_2021-Injection/"],
                    context=f"sha256:{original_hash}",
                )
            )
    return findings


def scan_bundle_secrets(
    script_bodies: dict[str, str],
    existing_keys: set[tuple[str, str]] | None = None,
) -> list[Finding]:
    """Scan formatted JS bundles with detect-secrets, deduplicated by (type, redacted)."""
    from detect_secrets.core.secrets_collection import SecretsCollection
    from detect_secrets.settings import default_settings

    findings: list[Finding] = []
    seen: set[tuple[str, str]] = set(existing_keys or set())
    idx = 0

    for script_url, raw_text in script_bodies.items():
        if len(raw_text.encode("utf-8", errors="replace")) > _MAX_BUNDLE_BYTES:
            continue
        formatted = format_bundle(raw_text)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                prefix="secops_bundle_",
                suffix=".js",
                delete=False,
            ) as tmp:
                tmp.write(formatted)
                tmp_path = Path(tmp.name)

            secrets = SecretsCollection()
            with default_settings():
                secrets.scan_file(str(tmp_path))

            for _filename, secret_set in secrets.data.items():
                for secret in secret_set:
                    raw_val = getattr(secret, "secret_value", None) or ""
                    redacted = redact_secret(raw_val) if raw_val else "***"
                    key = (secret.type, redacted)
                    if key in seen:
                        continue
                    seen.add(key)
                    idx += 1
                    findings.append(
                        Finding(
                            id=f"FE-SEC-DS-{idx:03d}",
                            module="frontend",
                            category="A02:2021-Cryptographic Failures",
                            severity="high",
                            confidence="likely",
                            location=f"{script_url}#L{secret.line_number}",
                            evidence=f"{secret.type}: {redacted}",
                            description=f"Potential hardcoded secret ({secret.type}) detected in JavaScript bundle.",
                            remediation="Remove secrets from frontend bundles and load them from secure server-side APIs.",
                            references=["https://owasp.org/Top10/A02_2021-Cryptographic_Failures/"],
                        )
                    )
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    return findings


def run_retire_js(script_bodies: dict[str, str]) -> tuple[list[Finding], str | None]:
    """Run retire.js on captured bundles if both node and retire are installed."""
    if not script_bodies:
        return [], None
    if not shutil.which("node") or not shutil.which("retire"):
        return [], "Node or retire.js not found; skipping retire.js library scan."

    findings: list[Finding] = []
    with tempfile.TemporaryDirectory(prefix="secops_retire_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        file_to_url: dict[str, str] = {}
        for idx, (script_url, raw_text) in enumerate(script_bodies.items()):
            fname = f"bundle_{idx}.js"
            (tmp_path / fname).write_text(raw_text, encoding="utf-8")
            file_to_url[fname] = script_url

        try:
            proc = subprocess.run(
                ["retire", "--path", str(tmp_path), "--outputformat", "json"],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if not proc.stdout.strip():
                return [], "retire.js produced no output; skipping."
            data = json.loads(proc.stdout)
        except Exception as exc:
            return [], f"retire.js execution failed ({exc}); skipping."

        idx = 0
        for entry in data.get("data", []):
            fname = Path(entry.get("file", "")).name
            script_url = file_to_url.get(fname, fname)
            for res in entry.get("results", []):
                comp = res.get("component", "unknown")
                ver = res.get("version", "")
                for vuln in res.get("vulnerabilities", []):
                    cves = (vuln.get("identifiers") or {}).get("CVE") or []
                    if not cves:
                        continue
                    idx += 1
                    sev = str(vuln.get("severity", "medium")).lower()
                    if sev not in {"critical", "high", "medium", "low", "info"}:
                        sev = "medium"
                    findings.append(
                        Finding(
                            id=f"FE-LIB-{idx:03d}",
                            module="frontend",
                            category="A06:2021-Vulnerable and Outdated Components",
                            severity=sev,  # type: ignore[arg-type]
                            confidence="confirmed",
                            location=script_url,
                            evidence=f"{comp} {ver}: {', '.join(cves)}",
                            description=f"Vulnerable JavaScript library {comp} {ver} ({', '.join(cves)}).",
                            remediation=f"Upgrade {comp} to a patched version.",
                            references=[str(u) for u in (vuln.get("info") or [])],
                        )
                    )

    return findings, None


def verify_source_maps(
    script_bodies: dict[str, str],
    allowed_host: str,
    transport: httpx.BaseTransport | None = None,
) -> list[Finding]:
    """Verify source maps referenced via //# sourceMappingURL= using ScopedHttpClient."""
    findings: list[Finding] = []
    idx = 0
    with ScopedHttpClient(allowed_host=allowed_host, requests_per_second=0, transport=transport) as client:
        for script_url, body in script_bodies.items():
            ref = _extract_source_mapping_url(body)
            if not ref or ref.startswith("data:"):
                continue
            map_url = urljoin(script_url, ref)
            try:
                resp = client.request("GET", map_url)
            except (ScopeViolationError, SSRFProtectionError) as exc:
                import logging

                logging.getLogger(__name__).warning("Source map fetch blocked: %s", exc)
                continue
            if resp.status_code != 200:
                continue
            try:
                parsed = json.loads(resp.text)
            except ValueError:
                continue
            if not isinstance(parsed, dict) or "mappings" not in parsed:
                continue
            idx += 1
            findings.append(
                Finding(
                    id=f"FE-MAP-{idx:03d}",
                    module="frontend",
                    category="A05:2021-Security Misconfiguration",
                    severity="low",
                    confidence="confirmed",
                    location=map_url,
                    evidence=f"Confirmed source map at {map_url} (contains 'mappings').",
                    description="Exposed source maps can reveal original unminified frontend source code.",
                    remediation="Disable source map generation or restrict .map access in production.",
                    references=["https://owasp.org/Top10/A05_2021-Security_Misconfiguration/"],
                )
            )
    return findings
