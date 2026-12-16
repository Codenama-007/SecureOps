"""Offline tests for SPA soft-404 and response comparator (Step 3.4)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.browser.comparator import RouteSnapshot, compare_route_to_control


def test_soft_404_equivalence():
    control = RouteSnapshot(
        url="https://app.example.com/nonexistent-xyz",
        final_url="https://app.example.com/nonexistent-xyz",
        status_code=200,
        title="App",
        landmarks=["nav", "main"],
        normalized_text="Page not found. Return home.",
    )
    candidate = RouteSnapshot(
        url="https://app.example.com/admin",
        final_url="https://app.example.com/admin",
        status_code=200,
        title="App",
        landmarks=["nav", "main"],
        normalized_text="Page not found. Return home.",
    )
    res = compare_route_to_control(candidate, control, admin_markers=["user management"])
    assert res.verdict == "soft_404"


def test_login_redirect_detected():
    control = RouteSnapshot(url="https://app.example.com/404", final_url="https://app.example.com/404", status_code=200)
    candidate = RouteSnapshot(
        url="https://app.example.com/admin",
        final_url="https://app.example.com/login?next=/admin",
        status_code=200,
    )
    res = compare_route_to_control(candidate, control)
    assert res.verdict == "login_redirect"


def test_distinct_protected_requires_admin_markers():
    control = RouteSnapshot(
        url="https://app.example.com/404",
        final_url="https://app.example.com/404",
        status_code=200,
        title="Not Found",
        normalized_text="Nothing here",
    )
    candidate = RouteSnapshot(
        url="https://app.example.com/admin",
        final_url="https://app.example.com/admin",
        status_code=200,
        title="Admin Console",
        normalized_text="User Management | Role Settings",
    )
    res = compare_route_to_control(candidate, control, admin_markers=["User Management"])
    assert res.verdict == "distinct_protected"
    assert res.matched_admin_markers == ["User Management"]


def test_ambiguous_when_different_without_admin_markers():
    control = RouteSnapshot(
        url="https://app.example.com/404",
        final_url="https://app.example.com/404",
        status_code=200,
        title="Not Found",
        normalized_text="Nothing here",
    )
    candidate = RouteSnapshot(
        url="https://app.example.com/admin",
        final_url="https://app.example.com/admin",
        status_code=200,
        title="Dashboard",
        normalized_text="Loading...",
    )
    res = compare_route_to_control(candidate, control, admin_markers=["User Management"])
    assert res.verdict == "ambiguous"
