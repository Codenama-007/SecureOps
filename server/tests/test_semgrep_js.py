"""Tests for Step 6: Optional Semgrep JavaScript rules."""

from __future__ import annotations

import json
import subprocess
from unittest.mock import patch

from tools.frontend.semgrep_js import run_semgrep_js


def test_semgrep_missing_binary_returns_empty_with_note() -> None:
    with patch("tools.frontend.semgrep_js.shutil.which", return_value=None):
        findings, note = run_semgrep_js({"https://example.com/app.js": "console.log(1);"})
    assert findings == []
    assert note is not None and "semgrep" in note.lower()


def test_semgrep_normalizes_canned_json() -> None:
    canned = {
        "results": [
            {
                "check_id": "javascript.browser.security.eval-detected",
                "path": "bundle_0.js",
                "start": {"line": 3},
                "extra": {
                    "message": "Detected use of eval()",
                    "severity": "WARNING",
                    "lines": "eval(userInput);",
                },
            }
        ]
    }
    proc = subprocess.CompletedProcess(args=["semgrep"], returncode=1, stdout=json.dumps(canned), stderr="")
    with patch("tools.frontend.semgrep_js.shutil.which", return_value="semgrep"), patch(
        "tools.frontend.semgrep_js.subprocess.run", return_value=proc
    ):
        findings, note = run_semgrep_js({"https://example.com/app.js": "eval(userInput);"})

    assert note is None
    assert len(findings) == 1
    f = findings[0]
    assert f.module == "frontend"
    assert "javascript.browser.security.eval-detected" in f.references
    assert f.severity == "medium"
