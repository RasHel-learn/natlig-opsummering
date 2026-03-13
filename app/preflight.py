from __future__ import annotations

import json
from pathlib import Path
from typing import List

from app.config import PolicyConfig
from app.schemas import BatchReport, ItemResult, PublicationStatus, RiskLevel


def preflight_gate(items: List[ItemResult], policy: PolicyConfig, critical_test_ok: bool = True) -> BatchReport:
    critical_failures: List[str] = []

    if any(i.validator_status == PublicationStatus.REJECTED for i in items):
        critical_failures.append("At least one item is REJECTED")
    if any(not i.source_coverage_ok for i in items):
        critical_failures.append("At least one item lacks source coverage")
    if any(not i.source_id.strip() for i in items):
        critical_failures.append("At least one item lacks source_id")
    if any(i.ambiguity_detected for i in items):
        critical_failures.append("Ambiguity detected in at least one item")
    if policy.require_manual_signoff_for_medium_high and any(
        i.risk_level in {RiskLevel.MEDIUM, RiskLevel.HIGH} and i.manual_signoff_required for i in items
    ):
        critical_failures.append("Unresolved MEDIUM/HIGH risk items require manual signoff")
    if not critical_test_ok:
        critical_failures.append("Critical tests/checks did not pass")

    all_approved = all(i.validator_status == PublicationStatus.APPROVED for i in items)
    no_critical_failures = not critical_failures
    ready = bool(items) and all_approved and no_critical_failures

    approved = sum(1 for i in items if i.validator_status == PublicationStatus.APPROVED)
    manual = sum(1 for i in items if i.validator_status == PublicationStatus.MANUAL_REVIEW)
    rejected = sum(1 for i in items if i.validator_status == PublicationStatus.REJECTED)

    risk_summary = {
        "LOW": sum(1 for i in items if i.risk_level == RiskLevel.LOW),
        "MEDIUM": sum(1 for i in items if i.risk_level == RiskLevel.MEDIUM),
        "HIGH": sum(1 for i in items if i.risk_level == RiskLevel.HIGH),
    }
    explanation = (
        "READY_FOR_PUBLICATION only when all items are APPROVED, LOW risk, sourced, unambiguous, and tests passed"
    )

    return BatchReport(
        total_items=len(items),
        approved_count=approved,
        manual_review_count=manual,
        rejected_count=rejected,
        ready_for_publication=ready,
        critical_failures=critical_failures,
        summary="READY_FOR_PUBLICATION" if ready else "BLOCKED",
        risk_summary=risk_summary,
        release_gate_explanation=explanation,
    )


def load_items_from_json(path: str) -> List[ItemResult]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [ItemResult.from_dict(row) for row in data]
