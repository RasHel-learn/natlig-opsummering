from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional
from urllib import request

from app.config import PolicyConfig, RuntimeConfig
from app.rules import detect_ambiguity, validate_factual_support
from app.schemas import (
    ItemResult,
    PublicationStatus,
    RiskLevel,
    SourceRecord,
    ValidatorResponse,
)


def load_prompt(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _openai_validate(prompt: str, payload: dict, runtime: RuntimeConfig) -> Optional[str]:
    if not runtime.openai_api_key:
        return None

    body = {
        "model": runtime.openai_model,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }

    req = request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {runtime.openai_api_key}",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def _mock_validator_json(record: SourceRecord, clue: str) -> str:
    payload = {
        "status": "REJECTED" if record.answer.lower() in clue.lower() else "APPROVED",
        "reasons": ["Mock mode validator used"],
        "risk_level": "HIGH" if record.answer.lower() in clue.lower() else "LOW",
        "supported_source_fragment": record.source_fact[:80],
        "unsupported_claims": [],
        "ambiguity_rationale": "none",
        "publication_recommendation": "DO_NOT_PUBLISH" if record.answer.lower() in clue.lower() else "PUBLISH",
    }
    return json.dumps(payload)


def _parse_validator_response(raw: str) -> ValidatorResponse:
    data: Dict[str, Any] = json.loads(raw)
    return ValidatorResponse.from_dict(data)


def validate_clue_with_ai(
    record: SourceRecord,
    clue: str,
    all_records: list[SourceRecord],
    policy: PolicyConfig,
    runtime: RuntimeConfig,
    prompt_path: str = "prompts/validator_prompt.txt",
) -> tuple[ItemResult, str, dict]:
    result = ItemResult(
        answer=record.answer,
        category=record.category,
        source_id=record.source_id,
        source_fact=record.source_fact,
        approved_status=record.approved_status,
        last_verified_date=record.last_verified_date,
        allowed_variants=record.allowed_variants,
        forbidden_variants=record.forbidden_variants,
        answer_length=record.answer_length or len(record.answer),
        generated_clue=clue,
        source_coverage_ok=bool(record.source_fact.strip() and record.source_id.strip()),
        stale_source_warning=False,
    )

    deterministic_failures = validate_factual_support(clue, record)
    if deterministic_failures:
        result.failure_reasons.extend(deterministic_failures)

    ambiguity_reasons = detect_ambiguity(clue, record.answer, all_records)
    if ambiguity_reasons:
        result.ambiguity_detected = True
        result.failure_reasons.extend(ambiguity_reasons)

    prompt_input = {
        "answer": record.answer,
        "source_id": record.source_id,
        "source_fact": record.source_fact,
        "clue": clue,
        "required_output_schema": {
            "status": "APPROVED|MANUAL_REVIEW|REJECTED",
            "reasons": ["string"],
            "risk_level": "LOW|MEDIUM|HIGH",
            "supported_source_fragment": "string",
            "unsupported_claims": ["string"],
            "ambiguity_rationale": "string",
            "publication_recommendation": "PUBLISH|DO_NOT_PUBLISH",
        },
    }

    raw_response = ""
    parsed: Optional[ValidatorResponse] = None

    for _ in range(policy.ai_max_retries + 1):
        try:
            if policy.mock_mode:
                raw_response = _mock_validator_json(record, clue)
            elif policy.dry_run:
                raw_response = _mock_validator_json(record, clue)
            else:
                maybe = _openai_validate(load_prompt(prompt_path), prompt_input, runtime)
                raw_response = maybe or ""
            parsed = _parse_validator_response(raw_response)
            break
        except Exception as exc:
            raw_response = f"VALIDATOR_ERROR: {exc}"
            parsed = None

    if not parsed:
        result.failure_reasons.append("Malformed or unavailable validator response")
        if policy.fail_closed_on_ai_error:
            result.validator_status = PublicationStatus.REJECTED
            result.risk_level = RiskLevel.HIGH
            result.manual_signoff_required = True
        return result, raw_response, prompt_input

    if parsed.supported_source_fragment.strip() and parsed.supported_source_fragment.lower() not in record.source_fact.lower():
        result.failure_reasons.append("Validator cited unsupported source fragment")

    result.failure_reasons.extend(parsed.unsupported_claims)
    result.failure_reasons.extend(parsed.reasons)
    if parsed.ambiguity_rationale.strip().lower() not in {"", "none", "no ambiguity"}:
        result.ambiguity_detected = True
        result.failure_reasons.append(f"Validator ambiguity rationale: {parsed.ambiguity_rationale}")

    if parsed.publication_recommendation.upper() == "DO_NOT_PUBLISH":
        result.failure_reasons.append("Validator publication recommendation is DO_NOT_PUBLISH")

    if parsed.status == "REJECTED":
        result.validator_status = PublicationStatus.REJECTED
        result.risk_level = RiskLevel.HIGH
        result.manual_signoff_required = True
    elif parsed.status == "MANUAL_REVIEW":
        result.validator_status = PublicationStatus.MANUAL_REVIEW
        result.risk_level = RiskLevel.MEDIUM
        result.manual_signoff_required = True
    else:
        result.validator_status = PublicationStatus.APPROVED
        result.risk_level = RiskLevel.LOW

    return result, raw_response, prompt_input
