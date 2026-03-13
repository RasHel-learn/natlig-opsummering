from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List


AUDIT_DIR = Path("outputs/audit")


@dataclass
class ItemAudit:
    answer: str
    source_input: Dict[str, Any]
    normalized_record: Dict[str, Any]
    generator_prompt_input: Dict[str, Any] = field(default_factory=dict)
    generator_raw_output: str = ""
    validator_prompt_input: Dict[str, Any] = field(default_factory=dict)
    validator_raw_output: str = ""
    deterministic_rule_results: List[str] = field(default_factory=list)
    final_decision: Dict[str, Any] = field(default_factory=dict)


def write_item_audit(audit: ItemAudit) -> Path:
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    path = AUDIT_DIR / f"{audit.answer}.json"
    path.write_text(json.dumps(audit.__dict__, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path
