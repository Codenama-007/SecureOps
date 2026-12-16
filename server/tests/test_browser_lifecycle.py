"""Offline tests for browser login verification and action lifecycle (Step 3.3)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.browser.lifecycle import execute_action_with_lifecycle, verify_login_marker
from tools.browser.models import AgentAction, AgentMemory


class FakePage:
    def __init__(self, selectors: set[str] | None = None, html: str = "") -> None:
        self._selectors = selectors or set()
        self._html = html

    def query_selector(self, selector: str):
        return object() if selector in self._selectors else None

    def content(self) -> str:
        return self._html


def test_verify_login_marker_requires_selector_or_text():
    page_ok = FakePage(selectors={"#logout-btn"})
    assert verify_login_marker(page_ok, marker_selector="#logout-btn") is True

    page_missing = FakePage(selectors=set(), html="<html>200 OK</html>")
    assert verify_login_marker(page_missing, marker_selector="#logout-btn") is False


def test_approval_denied_marks_blocked_and_skips_dependent_checks():
    mem = AgentMemory()
    login_act = AgentAction(
        action_id="act-login",
        action_type="login",
        target="https://app.example.com/login",
        category="login",
        requires_approval=True,
    )
    status = execute_action_with_lifecycle(
        login_act,
        mem,
        scan_id="scan-1",
        requesting_user="tester",
        approval_checker=lambda _: False,
    )
    assert status == "blocked"
    assert mem.audit_trail[-1].approval_status == "denied"

    dep_act = AgentAction(
        action_id="act-idor",
        action_type="idor_check",
        target="https://app.example.com/api/orders/1",
    )
    dep_status = execute_action_with_lifecycle(
        dep_act,
        mem,
        scan_id="scan-1",
        requesting_user="tester",
        requires_auth_account="user_a",
    )
    assert dep_status == "skipped"


def test_verified_login_succeeds_and_records_audit_trail():
    mem = AgentMemory()
    login_act = AgentAction(
        action_id="act-login",
        action_type="login",
        target="https://app.example.com/login",
        category="login",
        requires_approval=True,
    )

    def _run_login(_act: AgentAction) -> bool:
        page = FakePage(html="Welcome, user_a")
        if verify_login_marker(page, marker_text="Welcome, user_a"):
            mem.authenticated_accounts.add("user_a")
            return True
        return False

    status = execute_action_with_lifecycle(
        login_act,
        mem,
        scan_id="scan-1",
        requesting_user="tester",
        approval_checker=lambda _: True,
        runner=_run_login,
    )
    assert status == "success"
    assert "user_a" in mem.authenticated_accounts
    assert mem.audit_trail[-1].execution_result == "success"
