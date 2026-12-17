"""LangChain tool wrappers for SecureOps frontend, backend, and browser scanners."""

from __future__ import annotations

import json
from langchain_core.tools import tool

from security.redaction import redact_text

from tools.backend import run_blackbox_probes, run_whitebox_scans
from tools.browser import run_browser_agent
from tools.frontend import collect_frontend_data, run_all_analyzers


@tool
def frontend_scan(url: str) -> str:
    """Run Selenium-based frontend security checks on a target URL and return findings as JSON."""
    crawl_data = collect_frontend_data(url)
    findings = run_all_analyzers(crawl_data)
    return redact_text(json.dumps([f.model_dump() for f in findings], indent=2))


@tool
def backend_blackbox_scan(target_url: str, endpoints: list[str] | None = None) -> str:
    """Run non-destructive black-box HTTP probes against target_url and optional endpoints."""
    findings = run_blackbox_probes(target_url=target_url, endpoints=endpoints or [target_url])
    return redact_text(json.dumps([f.model_dump() for f in findings], indent=2))


@tool
def backend_whitebox_scan(source_path: str) -> str:
    """Run white-box static and dependency security scans on a local source_path."""
    findings = run_whitebox_scans(source_path=source_path)
    return json.dumps([f.model_dump() for f in findings], indent=2)


@tool
def browser_automation_scan(url: str) -> str:
    """Run Playwright browser automation security checks (runtime secrets, admin routes) on url."""
    findings = run_browser_agent(url=url, approval_callback=lambda _action: False)
    return redact_text(json.dumps([f.model_dump() for f in findings], indent=2))


TOOLS = [
    frontend_scan,
    backend_blackbox_scan,
    backend_whitebox_scan,
    browser_automation_scan,
]

__all__ = [
    "TOOLS",
    "backend_blackbox_scan",
    "backend_whitebox_scan",
    "browser_automation_scan",
    "frontend_scan",
]
