"""Tests for Step 7: Optional retire.js CVE scanning."""

from __future__ import annotations

import json
import subprocess
from unittest.mock import patch

from tools.frontend.bundles import run_retire_js


def test_retire_missing_node_returns_empty_with_note() -> None:
    with patch("tools.frontend.bundles.shutil.which", return_value=None):
        findings, note = run_retire_js({"https://example.com/jquery.js": "/*! jQuery v1.12.4 */"})
    assert findings == []
    assert note is not None and "retire" in note.lower()


def test_retire_maps_cve_to_confirmed_fe_lib_finding() -> None:
    canned = {
        "data": [
            {
                "file": "bundle_0.js",
                "results": [
                    {
                        "component": "jquery",
                        "version": "1.12.4",
                        "vulnerabilities": [
                            {
                                "severity": "medium",
                                "identifiers": {"CVE": ["CVE-2019-11358"]},
                                "info": ["https://nvd.nist.gov/vuln/detail/CVE-2019-11358"],
                            }
                        ],
                    }
                ],
            }
        ]
    }
    proc = subprocess.CompletedProcess(args=["retire"], returncode=13, stdout=json.dumps(canned), stderr="")
    with patch("tools.frontend.bundles.shutil.which", return_value="bin"), patch(
        "tools.frontend.bundles.subprocess.run", return_value=proc
    ):
        findings, note = run_retire_js({"https://example.com/jquery.js": "/*! jQuery v1.12.4 */"})

    assert note is None
    assert len(findings) == 1
    f = findings[0]
    assert f.id.startswith("FE-LIB-")
    assert f.confidence == "confirmed"
    assert "CVE-2019-11358" in f.evidence
