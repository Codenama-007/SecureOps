"""Optional Semgrep JavaScript/React static analysis for formatted bundles."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from tools.frontend.bundles import format_bundle
from tools.frontend.models import Finding, Severity

_SEMGREP_SEVERITY: dict[str, Severity] = {
    "ERROR": "high",
    "WARNING": "medium",
    "INFO": "info",
}


def run_semgrep_js(script_bodies: dict[str, str]) -> tuple[list[Finding], str | None]:
    """Run Semgrep p/javascript and p/react on formatted bundles if semgrep is installed."""
    if not script_bodies:
        return [], None
    if not shutil.which("semgrep"):
        return [], "Semgrep binary not found; skipping JavaScript Semgrep scan."

    findings: list[Finding] = []
    with tempfile.TemporaryDirectory(prefix="secops_semgrep_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        file_to_url: dict[str, str] = {}
        for idx, (script_url, raw_text) in enumerate(script_bodies.items()):
            fname = f"bundle_{idx}.js"
            (tmp_path / fname).write_text(format_bundle(raw_text), encoding="utf-8")
            file_to_url[fname] = script_url

        try:
            proc = subprocess.run(
                [
                    "semgrep",
                    "--config",
                    "p/javascript",
                    "--config",
                    "p/react",
                    "--metrics=off",
                    "--json",
                    str(tmp_path),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if not proc.stdout.strip():
                return [], "Semgrep produced no output; skipping JavaScript Semgrep scan."
            data = json.loads(proc.stdout)
        except Exception as exc:
            return [], f"Semgrep execution failed ({exc}); skipping JavaScript Semgrep scan."

        for idx, res in enumerate(data.get("results", []), start=1):
            rule_id = res.get("check_id", "semgrep-js")
            extra = res.get("extra") or {}
            sev = _SEMGREP_SEVERITY.get(str(extra.get("severity", "WARNING")).upper(), "medium")
            path_name = Path(res.get("path", "")).name
            script_url = file_to_url.get(path_name, path_name)
            line = (res.get("start") or {}).get("line", 0)
            findings.append(
                Finding(
                    id=f"FE-SEM-{idx:03d}",
                    module="frontend",
                    category="A03:2021-Injection",
                    severity=sev,
                    confidence="likely",
                    location=f"{script_url}#L{line}" if line else script_url,
                    evidence=str(extra.get("lines") or rule_id)[:200],
                    description=str(extra.get("message") or f"Semgrep rule {rule_id} matched."),
                    remediation="Review and remediate the flagged JavaScript pattern.",
                    references=[rule_id],
                )
            )

    return findings, None
