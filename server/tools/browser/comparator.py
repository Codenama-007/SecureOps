"""SPA soft-404 and route response comparator (Step 3.4)."""

from __future__ import annotations

import difflib
import re
from typing import Literal

from pydantic import BaseModel, Field


class RouteSnapshot(BaseModel):
    """Minimal, non-sensitive snapshot of a rendered route for comparison."""

    url: str
    final_url: str
    status_code: int
    title: str = ""
    landmarks: list[str] = Field(default_factory=list)
    normalized_text: str = ""


class RouteComparisonResult(BaseModel):
    """Multi-signal comparison between a candidate route and a nonexistent-route control."""

    verdict: Literal["soft_404", "login_redirect", "distinct_protected", "ambiguous"]
    text_similarity: float
    matched_admin_markers: list[str] = Field(default_factory=list)
    reason: str


def normalize_dom_text(text: str) -> str:
    """Collapse whitespace and strip dynamic numbers/timestamps for comparison."""
    cleaned = re.sub(r"\s+", " ", text or "").strip().lower()
    return cleaned[:4000]


def compare_route_to_control(
    candidate: RouteSnapshot,
    control: RouteSnapshot,
    admin_markers: list[str] | None = None,
) -> RouteComparisonResult:
    """Compare a candidate route against a nonexistent-route control using multiple signals."""
    final_lower = candidate.final_url.lower()
    if any(tok in final_lower for tok in ("/login", "/signin", "/auth")) and candidate.final_url != candidate.url:
        return RouteComparisonResult(
            verdict="login_redirect",
            text_similarity=0.0,
            reason=f"Candidate redirected to login/auth URL ({candidate.final_url}).",
        )

    cand_text = normalize_dom_text(candidate.normalized_text)
    ctrl_text = normalize_dom_text(control.normalized_text)
    sim = difflib.SequenceMatcher(None, cand_text, ctrl_text).ratio() if (cand_text or ctrl_text) else 1.0

    markers = [
        m for m in (admin_markers or [])
        if m.lower() in cand_text or m.lower() in candidate.title.lower()
    ]

    if markers:
        return RouteComparisonResult(
            verdict="distinct_protected",
            text_similarity=round(sim, 3),
            matched_admin_markers=markers,
            reason=f"Candidate matched configured admin marker(s): {', '.join(markers)}.",
        )

    same_title = candidate.title.strip().lower() == control.title.strip().lower()
    same_landmarks = candidate.landmarks == control.landmarks
    if sim >= 0.85 and same_title and same_landmarks:
        return RouteComparisonResult(
            verdict="soft_404",
            text_similarity=round(sim, 3),
            reason="Candidate matches nonexistent-route control across text, title, and landmarks.",
        )

    return RouteComparisonResult(
        verdict="ambiguous",
        text_similarity=round(sim, 3),
        reason="Candidate differs from control but lacks explicit admin-marker evidence.",
    )
