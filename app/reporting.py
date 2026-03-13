from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterable, List

from app.schemas import BatchReport, ItemResult, PublicationStatus, RiskLevel


OUTPUT_DIR = Path("outputs")


def _ensure_output_dir() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def write_items_json(items: Iterable[ItemResult], filename: str = "generated_items.json") -> Path:
    _ensure_output_dir()
    path = OUTPUT_DIR / filename
    path.write_text(json.dumps([i.to_dict() for i in items], indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _row(item: ItemResult) -> dict:
    row = item.to_dict()
    row["failure_reasons"] = " | ".join(item.failure_reasons)
    row["grouped_errors"] = json.dumps(item.grouped_errors, ensure_ascii=False)
    return row


def write_partitioned_csv(items: List[ItemResult]) -> dict[str, Path]:
    _ensure_output_dir()
    fields = [
        "answer", "category", "source_id", "source_fact", "answer_length", "generated_clue",
        "validator_status", "risk_level", "manual_signoff_required", "source_coverage_ok",
        "ambiguity_detected", "stale_source_warning", "failure_reasons", "grouped_errors",
    ]

    manual_sorted = sorted(
        [i for i in items if i.validator_status == PublicationStatus.MANUAL_REVIEW],
        key=lambda i: {RiskLevel.HIGH: 0, RiskLevel.MEDIUM: 1, RiskLevel.LOW: 2}[i.risk_level],
    )
    partitions = {
        "approved_items.csv": [i for i in items if i.validator_status == PublicationStatus.APPROVED],
        "manual_review.csv": manual_sorted,
        "rejected_items.csv": [i for i in items if i.validator_status == PublicationStatus.REJECTED],
    }

    written: dict[str, Path] = {}
    for filename, subset in partitions.items():
        path = OUTPUT_DIR / filename
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for item in subset:
                writer.writerow({k: _row(item).get(k) for k in fields})
        written[filename] = path
    return written


def write_batch_report(report: BatchReport, filename: str = "batch_report.json") -> Path:
    _ensure_output_dir()
    path = OUTPUT_DIR / filename
    path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    return path


def write_validation_summary(report: BatchReport, filename: str = "validation_summary.md") -> Path:
    _ensure_output_dir()
    path = OUTPUT_DIR / filename
    lines = [
        "# Validation Summary",
        "",
        f"- Total items: {report.total_items}",
        f"- Approved: {report.approved_count}",
        f"- Manual review: {report.manual_review_count}",
        f"- Rejected: {report.rejected_count}",
        f"- Ready for publication: {report.ready_for_publication}",
        f"- Risk summary: {report.risk_summary}",
        "",
        "## Release Gate",
        report.release_gate_explanation,
        "",
        "## Critical Failures",
    ]
    lines.extend([f"- {failure}" for failure in report.critical_failures] or ["- None"])
    lines.extend(["", f"Final status: **{report.summary}**"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
