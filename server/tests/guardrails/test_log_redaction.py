"""Tests for log line redaction."""

from __future__ import annotations

import io
import logging

import main


def test_log_record_redacts_fake_key() -> None:
    fake_aws_key = "AKIA1234567890ABCDEF"
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    test_logger = logging.getLogger("test.guardrails.log_redaction")
    test_logger.handlers = [handler]
    test_logger.setLevel(logging.INFO)
    test_logger.propagate = False

    main.install_log_redaction(loggers=[test_logger])
    test_logger.info("Leaked key in log: %s", fake_aws_key)

    output = stream.getvalue()
    assert fake_aws_key not in output
    assert "[REDACTED:aws_access_key]" in output
