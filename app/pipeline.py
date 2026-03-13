from __future__ import annotations

from dataclasses import asdict
from typing import List, Tuple

from app.audit import ItemAudit, write_item_audit
from app.config import PolicyConfig, RuntimeConfig, load_policy_config, load_runtime_config
from app.generator import generate_clue
from app.loaders import load_source_records
from app.preflight import preflight_gate
from app.reporting import (
    write_batch_report,
    write_items_json,
    write_partitioned_csv,
    write_validation_summary,
)
from app.rules import (
    apply_final_status,
    detect_duplicate_answers,
    detect_duplicate_clues,
    jaccard_similarity,
    validate_clue_uniqueness,
    validate_source_record,
)
from app.schemas import BatchReport, ItemResult, SourceRecord
from app.validator import validate_clue_with_ai


def validate_sources_only(input_path: str, policy: PolicyConfig) -> Tuple[List[SourceRecord], List[str]]:
    records = load_source_records(input_path)
    duplicates = detect_duplicate_answers(records)
    categories = {r.category for r in records}
    failures: List[str] = []
    for record in records:
        failures.extend([f"{record.answer}: {f}" for f in validate_source_record(record, policy, categories)])
        if record.answer in duplicates:
            failures.append(f"{record.answer}: Duplicate answer")
    return records, failures


def run_batch(
    input_path: str,
    policy: PolicyConfig | None = None,
    runtime: RuntimeConfig | None = None,
    critical_test_ok: bool = True,
) -> tuple[List[ItemResult], BatchReport]:
    policy = policy or load_policy_config()
    runtime = runtime or load_runtime_config()

    records, source_failures = validate_sources_only(input_path, policy)
    items: List[ItemResult] = []
    seen_clues: list[str] = []

    for record in records:
        clue, generator_raw, generator_input = generate_clue(record, policy, runtime)
        item, validator_raw, validator_input = validate_clue_with_ai(record, clue, records, policy, runtime)

        item.failure_reasons.extend([f for f in source_failures if f.startswith(f"{record.answer}:")])
        item.failure_reasons.extend(validate_clue_uniqueness(clue, seen_clues, policy))

        for old in seen_clues:
            if jaccard_similarity(clue, old) >= policy.near_duplicate_jaccard:
                item.failure_reasons.append("Dataset-level ambiguity from near-duplicate clue phrasing")
                break

        if "Stale source record" in " | ".join(item.failure_reasons):
            item.stale_source_warning = True

        item = apply_final_status(item, policy)
        items.append(item)
        seen_clues.append(clue)

        audit = ItemAudit(
            answer=record.answer,
            source_input=asdict(record),
            normalized_record=asdict(record),
            generator_prompt_input=generator_input,
            generator_raw_output=generator_raw,
            validator_prompt_input=validator_input,
            validator_raw_output=validator_raw,
            deterministic_rule_results=item.failure_reasons,
            final_decision=item.to_dict(),
        )
        write_item_audit(audit)

    duplicate_normalized = detect_duplicate_clues(seen_clues)
    if duplicate_normalized:
        for item in items:
            if item.generated_clue and item.generated_clue.strip().lower() in duplicate_normalized:
                item.failure_reasons.append("Duplicate clue detected at dataset pass")
                apply_final_status(item, policy)

    report = preflight_gate(items, policy, critical_test_ok=critical_test_ok)

    write_items_json(items)
    write_partitioned_csv(items)
    write_batch_report(report)
    write_validation_summary(report)

    return items, report


def run_preflight_from_generated(input_json: str, policy: PolicyConfig | None = None) -> BatchReport:
    from app.preflight import load_items_from_json

    policy = policy or load_policy_config()
    items = load_items_from_json(input_json)
    report = preflight_gate(items, policy)
    write_batch_report(report)
    write_validation_summary(report)
    return report
