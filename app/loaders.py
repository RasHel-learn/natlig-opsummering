from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List

from app.schemas import SourceRecord


REQUIRED_SOURCE_FIELDS = {
    "answer",
    "category",
    "source_id",
    "approved_status",
    "last_verified_date",
}


def _parse_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    value = str(value).strip()
    if not value:
        return []
    return [part.strip() for part in value.split("|") if part.strip()]


def _normalize_row(row: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(row)
    if "source_fact" not in normalized and "source_text" in normalized:
        normalized["source_fact"] = normalized["source_text"]

    normalized["allowed_variants"] = _parse_list(normalized.get("allowed_variants"))
    normalized["forbidden_variants"] = _parse_list(normalized.get("forbidden_variants"))
    return normalized


def _validate_required_headers(rows: List[Dict[str, Any]]) -> None:
    if not rows:
        raise ValueError("Input file has no rows")
    headers = set(rows[0].keys())
    source_field_ok = "source_fact" in headers or "source_text" in headers
    if not source_field_ok:
        raise ValueError("Input rows must include source_fact or source_text")

    missing = REQUIRED_SOURCE_FIELDS - headers
    if missing:
        raise ValueError(f"Missing required fields in input: {sorted(missing)}")


def load_source_records(path: str) -> List[SourceRecord]:
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(path)

    rows: List[Dict[str, Any]]
    if file_path.suffix.lower() == ".csv":
        with file_path.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    elif file_path.suffix.lower() == ".json":
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("JSON input must be a list of objects")
        rows = data
    else:
        raise ValueError("Unsupported file format. Use CSV or JSON.")

    _validate_required_headers(rows)
    return [SourceRecord.from_dict(_normalize_row(row)) for row in rows]
