from __future__ import annotations

import argparse
import json

from app.config import load_policy_config, load_runtime_config
from app.pipeline import run_batch, run_preflight_from_generated, validate_sources_only
from app.reporting import write_items_json
from app.rules import apply_final_status
from app.validator import validate_clue_with_ai
from app.generator import generate_clue


def _configure_from_flags(args) -> tuple:
    policy = load_policy_config()
    runtime = load_runtime_config()
    if args.dry_run:
        policy = policy.__class__(**{**policy.__dict__, "dry_run": True})
    if args.mock_ai:
        policy = policy.__class__(**{**policy.__dict__, "mock_mode": True, "dry_run": True})
    return policy, runtime


def cmd_validate_sources(path: str, policy) -> int:
    _, failures = validate_sources_only(path, policy)
    if failures:
        print("SOURCE VALIDATION FAILED")
        for f in failures:
            print(f"- {f}")
        return 1
    print("SOURCE VALIDATION PASSED")
    return 0


def cmd_generate_clues(path: str, policy, runtime) -> int:
    records, failures = validate_sources_only(path, policy)
    items = []
    for record in records:
        clue, _, _ = generate_clue(record, policy, runtime)
        item, _, _ = validate_clue_with_ai(record, clue, records, policy, runtime)
        item.failure_reasons.extend([f for f in failures if f.startswith(f"{record.answer}:")])
        items.append(apply_final_status(item, policy))
    out = write_items_json(items)
    print(f"Generated clue items saved to {out}")
    return 0


def cmd_run_batch(path: str, policy, runtime) -> int:
    _, report = run_batch(path, policy=policy, runtime=runtime)
    print(json.dumps(report.to_dict(), indent=2))
    return 0 if report.ready_for_publication else 2


def cmd_preflight(path: str, policy) -> int:
    report = run_preflight_from_generated(path, policy=policy)
    print(json.dumps(report.to_dict(), indent=2))
    return 0 if report.ready_for_publication else 2


def cmd_report(path: str) -> int:
    with open(path, "r", encoding="utf-8") as f:
        report = json.load(f)
    print("Batch Report")
    for k, v in report.items():
        print(f"- {k}: {v}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Crossword zero-tolerance pipeline CLI")
    parser.add_argument("--dry-run", action="store_true", help="Run without API calls")
    parser.add_argument("--mock-ai", action="store_true", help="Use mock AI responses")

    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate-sources")
    p_validate.add_argument("input_path")

    p_generate = sub.add_parser("generate-clues")
    p_generate.add_argument("input_path")

    p_batch = sub.add_parser("run-batch")
    p_batch.add_argument("input_path")

    p_preflight = sub.add_parser("preflight")
    p_preflight.add_argument("input_path")

    p_report = sub.add_parser("report")
    p_report.add_argument("input_path")

    args = parser.parse_args()
    policy, runtime = _configure_from_flags(args)

    if args.command == "validate-sources":
        return cmd_validate_sources(args.input_path, policy)
    if args.command == "generate-clues":
        return cmd_generate_clues(args.input_path, policy, runtime)
    if args.command == "run-batch":
        return cmd_run_batch(args.input_path, policy, runtime)
    if args.command == "preflight":
        return cmd_preflight(args.input_path, policy)
    if args.command == "report":
        return cmd_report(args.input_path)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
