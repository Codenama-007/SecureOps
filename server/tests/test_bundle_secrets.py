"""Tests for Step 5: Secret scanning with detect-secrets on formatted bundles."""

from __future__ import annotations

from pathlib import Path
import tempfile

from tools.frontend.bundles import scan_bundle_secrets


def test_detect_secrets_finds_aws_key_redacted_and_cleans_temp_files() -> None:
    raw_key = "AKIAIOSFODNN7EXAMPLE"
    bundle = f'const cfg = {{ awsKey: "{raw_key}" }};'
    before_tmp = set(Path(tempfile.gettempdir()).glob("secops_bundle_*"))

    findings = scan_bundle_secrets({"https://example.com/app.js": bundle})

    after_tmp = set(Path(tempfile.gettempdir()).glob("secops_bundle_*"))
    assert before_tmp == after_tmp
    assert len(findings) == 1
    assert findings[0].category.startswith("A02:2021")
    assert findings[0].confidence == "likely"
    assert raw_key not in str(findings[0])
