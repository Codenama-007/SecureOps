"""Browser action lifecycle, approval enforcement, and login verification (Step 3.3)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from tools.browser.models import (
    ActionStatus,
    AgentAction,
    AgentMemory,
    ApprovalAuditEntry,
)


def verify_login_marker(
    page: Any,
    marker_selector: str | None = None,
    marker_text: str | None = None,
) -> bool:
    """Verify login using a configured logged-in DOM selector or marker text.

    Never treats form submission or HTTP 2xx alone as proof of login.
    """
    if marker_selector and hasattr(page, "query_selector"):
        try:
            if page.query_selector(marker_selector) is not None:
                return True
        except Exception:
            return False

    if marker_text and hasattr(page, "content"):
        try:
            if marker_text in page.content():
                return True
        except Exception:
            return False

    return False


def execute_action_with_lifecycle(
    action: AgentAction,
    memory: AgentMemory,
    *,
    scan_id: str,
    requesting_user: str,
    approval_checker: Callable[[AgentAction], bool] | None = None,
    runner: Callable[[AgentAction], bool] | None = None,
    requires_auth_account: str | None = None,
) -> ActionStatus:
    """Execute a browser action with category-based approval, auth gating, and audit trail."""
    now = datetime.now(timezone.utc).isoformat()

    if action.category == "prohibited_sensitive":
        action.status = "blocked"
        memory.audit_trail.append(ApprovalAuditEntry(
            action_id=action.action_id,
            scan_id=scan_id,
            requesting_user=requesting_user,
            target=action.target,
            requested_action=action.action_type,
            approval_status="prohibited",
            approval_timestamp=now,
            execution_result="blocked",
        ))
        return action.status

    if requires_auth_account and requires_auth_account not in memory.authenticated_accounts:
        action.status = "skipped"
        memory.audit_trail.append(ApprovalAuditEntry(
            action_id=action.action_id,
            scan_id=scan_id,
            requesting_user=requesting_user,
            target=action.target,
            requested_action=action.action_type,
            approval_status="not_required",
            approval_timestamp=now,
            execution_result="skipped",
        ))
        return action.status

    needs_approval = action.requires_approval or action.category in ("login", "state_changing_form")
    approval_status: str = "not_required"
    if needs_approval:
        approved = approval_checker(action) if approval_checker is not None else False
        if not approved:
            action.status = "blocked"
            memory.audit_trail.append(ApprovalAuditEntry(
                action_id=action.action_id,
                scan_id=scan_id,
                requesting_user=requesting_user,
                target=action.target,
                requested_action=action.action_type,
                approval_status="denied",
                approval_timestamp=now,
                execution_result="blocked",
            ))
            return action.status
        approval_status = "approved"

    action.status = "running"
    ok = runner(action) if runner is not None else True
    action.status = "success" if ok else "failed"
    if ok:
        memory.mark_completed(action.action_id)

    memory.audit_trail.append(ApprovalAuditEntry(
        action_id=action.action_id,
        scan_id=scan_id,
        requesting_user=requesting_user,
        target=action.target,
        requested_action=action.action_type,
        approval_status=approval_status,  # type: ignore[arg-type]
        approval_timestamp=now,
        execution_result=action.status,
    ))
    return action.status
