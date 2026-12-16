"""Offline tests for whitebox dependency and secret scanning (Step 2.6)."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.backend.whitebox import _run_json_tool, run_bandit, run_pip_audit


def test_missing_tool_returns_skip_reason():
    with patch("tools.backend.whitebox.shutil.which", return_value=None):
        data, reason = _run_json_tool(["nonexistent-scanner", "--json"])
    assert data is None
    assert reason is not None and "skipped" in reason


def test_timeout_handled_safely():
    with (
        patch("tools.backend.whitebox.shutil.which", return_value="/usr/bin/bandit"),
        patch("tools.backend.whitebox.subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["bandit"], timeout=1)),
    ):
        data, reason = _run_json_tool(["bandit", "-r", "."], timeout=1)
    assert data is None
    assert reason is not None and "timed out" in reason


def test_malformed_json_handled_safely():
    fake_proc = subprocess.CompletedProcess(args=["bandit"], returncode=0, stdout="{bad json", stderr="")
    with (
        patch("tools.backend.whitebox.shutil.which", return_value="/usr/bin/bandit"),
        patch("tools.backend.whitebox.subprocess.run", return_value=fake_proc),
    ):
        data, reason = _run_json_tool(["bandit", "-r", "."])
    assert data is None
    assert reason is not None and "malformed" in reason


def test_bandit_canned_output_redacts_secrets(tmp_path: Path):
    secret = "super_secret_token_98765"
    canned = {
        "results": [
            {
                "test_id": "B105",
                "issue_severity": "MEDIUM",
                "filename": "app.py",
                "line_number": 10,
                "issue_text": f"Possible hardcoded password: password={secret}",
            }
        ]
    }
    with patch("tools.backend.whitebox._run_json_tool", return_value=(canned, None)):
        findings = run_bandit(tmp_path)

    assert len(findings) == 1
    assert secret not in findings[0].evidence
    assert "[REDACTED]" in findings[0].evidence


def test_pip_audit_canned_output(tmp_path: Path):
    (tmp_path / "requirements.txt").write_text("requests==2.25.0\n", encoding="utf-8")
    canned = {
        "dependencies": [
            {
                "name": "requests",
                "version": "2.25.0",
                "vulns": [{"id": "CVE-2023-32681", "description": "Proxy-Authorization leak", "fix_versions": ["2.31.0"]}],
            }
        ]
    }
    with patch("tools.backend.whitebox._run_json_tool", return_value=(canned, None)):
        findings = run_pip_audit(tmp_path)

    assert len(findings) == 1
    assert findings[0].id == "BE-AUDIT-001"
    assert "CVE-2023-32681" in findings[0].evidence
