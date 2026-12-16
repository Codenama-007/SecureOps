"""White-box static analysis wrappers and config checks for Phase 2."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess

from tools.frontend.analyzers import redact_secret
from tools.frontend.models import Finding

_CONFIG_SECRET_PATTERN = re.compile(
    r"(?i)(DATABASE_URL|DB_PASSWORD|POSTGRES_PASSWORD|MYSQL_ROOT_PASSWORD|SECRET_KEY|API_KEY|PASSWORD)\s*[:=]\s*['\"]?([^\s'\"#]+)"
)


_EXCLUDED_DIRS = {"venv", ".venv", "node_modules", ".git", "__pycache__"}


def check_config_files(source_path: Path) -> list[Finding]:
    """Scan .env and Docker files for hardcoded database URLs or passwords."""
    findings: list[Finding] = []
    target_names = {".env", ".env.local", ".env.production", "Dockerfile", "docker-compose.yml", "docker-compose.yaml"}
    idx = 0
    for path in source_path.rglob("*"):
        if any(part in _EXCLUDED_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.name not in target_names:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for match in _CONFIG_SECRET_PATTERN.finditer(content):
            idx += 1
            key, val = match.group(1), match.group(2)
            findings.append(Finding(
                id=f"BE-CFG-{idx:03d}",
                module="backend",
                category="A05:2021-Security Misconfiguration",
                severity="high",
                confidence="likely",
                location=str(path),
                evidence=f"{key}={redact_secret(val)}",
                description=f"Hardcoded credential or connection string '{key}' in {path.name}.",
                remediation="Move secrets to a secrets manager or runtime environment variables.",
                references=["https://owasp.org/Top10/A05_2021-Security_Misconfiguration/"],
            ))
    return findings


_MAX_TOOL_OUTPUT_BYTES = 2_000_000
_SECRET_LEAK_RE = re.compile(
    r"(?i)\b(?:api[_-]?key|secret|token|password|passwd)\s*=\s*['\"]?([A-Za-z0-9_\-]{8,})['\"]?"
)


def _redact_secret_text(text: str) -> str:
    return _SECRET_LEAK_RE.sub(lambda m: m.group(0).replace(m.group(1), "[REDACTED]"), text)


def _run_json_tool(cmd: list[str], timeout: int = 120) -> tuple[dict | list | None, str | None]:
    """Run a CLI tool safely with arg list, timeout, and bounded output.

    Returns (parsed_json, skip_or_error_reason).
    """
    if not shutil.which(cmd[0]):
        return None, f"{cmd[0]} not installed; skipped"
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False)
        out = proc.stdout[:_MAX_TOOL_OUTPUT_BYTES].strip()
        if not out:
            return None, None
        return json.loads(out), None
    except subprocess.TimeoutExpired:
        return None, f"{cmd[0]} timed out after {timeout}s"
    except (json.JSONDecodeError, ValueError):
        return None, f"{cmd[0]} produced malformed JSON output"
    except Exception:
        return None, f"{cmd[0]} execution failed"


def run_bandit(source_path: Path) -> list[Finding]:
    """Run Bandit on Python source and normalize findings."""
    data, _ = _run_json_tool(["bandit", "-r", str(source_path), "-f", "json", "-q"])
    if not isinstance(data, dict):
        return []
    findings: list[Finding] = []
    for idx, item in enumerate(data.get("results", []), start=1):
        sev = str(item.get("issue_severity", "MEDIUM")).lower()
        if sev not in {"critical", "high", "medium", "low", "info"}:
            sev = "medium"
        findings.append(Finding(
            id=f"BE-BANDIT-{idx:03d}",
            module="backend",
            category="A03:2021-Injection",
            severity=sev,  # type: ignore[arg-type]
            confidence="likely",
            location=f"{item.get('filename', '')}:{item.get('line_number', 0)}",
            evidence=_redact_secret_text(str(item.get("test_id", "")) + ": " + str(item.get("issue_text", ""))),
            description=str(item.get("issue_text", "Bandit security issue")),
            remediation="Review and remediate the flagged Python pattern.",
            references=[str(item.get("more_info", "https://bandit.readthedocs.io/"))],
        ))
    return findings


def run_pip_audit(source_path: Path) -> list[Finding]:
    """Run pip-audit on requirements.txt if present."""
    req_file = source_path / "requirements.txt"
    if not req_file.exists():
        return []
    data, _ = _run_json_tool(["pip-audit", "-r", str(req_file), "-f", "json"])
    if not isinstance(data, dict):
        return []
    findings: list[Finding] = []
    idx = 0
    for dep in data.get("dependencies", []):
        for vuln in dep.get("vulns", []):
            idx += 1
            findings.append(Finding(
                id=f"BE-AUDIT-{idx:03d}",
                module="backend",
                category="A06:2021-Vulnerable and Outdated Components",
                severity="high",
                confidence="confirmed",
                location=f"{req_file} ({dep.get('name')}=={dep.get('version')})",
                evidence=f"{vuln.get('id')}: {vuln.get('description', '')[:120]}",
                description=f"Vulnerable dependency {dep.get('name')}=={dep.get('version')}.",
                remediation=f"Upgrade {dep.get('name')} to a patched version: {vuln.get('fix_versions', [])}.",
                references=["https://osv.dev/"],
            ))
    return findings


def run_whitebox_scans(source_path: str | Path) -> list[Finding]:
    """Run all available white-box checks on `source_path`."""
    root = Path(source_path)
    if not root.exists():
        return []
    findings: list[Finding] = []
    findings.extend(check_config_files(root))
    findings.extend(run_bandit(root))
    findings.extend(run_pip_audit(root))
    return findings
