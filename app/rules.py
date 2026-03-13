from __future__ import annotations

import re
from collections import Counter
from datetime import date
from typing import Iterable, List

from app.config import PolicyConfig, stale_delta
from app.schemas import ItemResult, PublicationStatus, RiskLevel, SourceRecord

WEAK_DESCRIPTORS = {"city", "song", "actor", "singer", "author", "scientist"}
LOCATION_WORDS = {"city", "country", "capital", "region", "state", "village"}
ROLE_WORDS = {"actor", "singer", "author", "director", "role", "artist", "physicist"}
TITLE_WORDS = {"title", "book", "movie", "film", "song", "album", "work"}


def answer_pattern(policy: PolicyConfig) -> re.Pattern[str]:
    return re.compile(policy.allowed_chars_pattern)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def clue_token_set(clue: str) -> set[str]:
    return {t for t in re.findall(r"\b\w+\b", clue.lower()) if len(t) > 2}


def jaccard_similarity(a: str, b: str) -> float:
    ta = clue_token_set(a)
    tb = clue_token_set(b)
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def validate_source_record(record: SourceRecord, policy: PolicyConfig, categories: set[str]) -> List[str]:
    failures: List[str] = []
    if not record.source_id:
        failures.append("Missing source_id")
    if not record.approved_status:
        failures.append("Missing approved_status")
    if record.approved_status != "APPROVED":
        failures.append("Record is not approved in source-of-truth")
    if record.answer != record.answer.strip().upper():
        failures.append("Normalized answer equality failure")
    if record.answer_length != len(record.answer):
        failures.append("answer_length does not match normalized answer")
    if len(record.answer) < policy.min_answer_length or len(record.answer) > policy.max_answer_length:
        failures.append("Invalid answer length")
    if not answer_pattern(policy).match(record.answer):
        failures.append("Invalid characters in answer")
    if record.category not in categories:
        failures.append("Category mismatch against dataset taxonomy")
    if record.last_verified_date > date.today():
        failures.append("Invalid last_verified_date in future")
    if (date.today() - record.last_verified_date) > stale_delta(policy):
        failures.append("Stale source record")
    for variant in record.forbidden_variants:
        if variant.strip().upper() == record.answer:
            failures.append("Answer matches forbidden variant")
    if record.allowed_variants and record.answer not in {v.strip().upper() for v in record.allowed_variants}:
        failures.append("Answer not listed in allowed_variants")
    return failures


def detect_duplicate_answers(records: Iterable[SourceRecord]) -> set[str]:
    counts = Counter(r.answer for r in records)
    return {answer for answer, count in counts.items() if count > 1}


def detect_duplicate_clues(clues: Iterable[str]) -> set[str]:
    normalized = [normalize_text(c) for c in clues if c]
    counts = Counter(normalized)
    return {c for c, n in counts.items() if n > 1}


def validate_factual_support(clue: str, record: SourceRecord) -> List[str]:
    failures: List[str] = []
    clue_lower = clue.lower()
    fact_lower = record.source_fact.lower()

    years = re.findall(r"\b(1[0-9]{3}|20[0-9]{2})\b", clue)
    for year in years:
        if year not in fact_lower:
            failures.append(f"Unsupported year in clue: {year}")

    tokens = re.findall(r"\b[\w\-']+\b", clue)
    for idx, token in enumerate(tokens):
        suspect_named = token.isdigit() or (idx > 0 and token[:1].isupper())
        if suspect_named and token.lower() not in fact_lower and token.upper() != record.answer:
            failures.append(f"Unsupported named entity in clue: {token}")

    for keyword in LOCATION_WORDS:
        if keyword in clue_lower and keyword not in fact_lower:
            failures.append(f"Unsupported location claim in clue: {keyword}")
    for keyword in ROLE_WORDS:
        if keyword in clue_lower and keyword not in fact_lower and keyword not in record.category:
            failures.append(f"Unsupported role claim in clue: {keyword}")
    for keyword in TITLE_WORDS:
        if keyword in clue_lower and keyword not in fact_lower:
            failures.append(f"Unsupported title/work claim in clue: {keyword}")

    if record.answer.lower() in clue_lower:
        failures.append("Clue leaks the answer")

    return failures


def detect_ambiguity(clue: str, answer: str, all_records: list[SourceRecord]) -> List[str]:
    reasons: List[str] = []
    tokens = clue_token_set(clue)
    if len(tokens) < 4:
        reasons.append("Clue too broad/generic due to insufficient discriminators")
    if any(w in tokens for w in WEAK_DESCRIPTORS):
        reasons.append("Clue uses weak descriptor")

    for other in all_records:
        if other.answer == answer:
            continue
        fact_tokens = clue_token_set(other.source_fact)
        overlap = len(tokens & fact_tokens)
        if overlap >= 3:
            reasons.append(f"Clue could fit multiple entries including {other.answer}")
            break

    generic_phrase = f"{answer.lower()}"
    if generic_phrase in clue.lower():
        reasons.append("Clue includes answer token")

    return sorted(set(reasons))


def validate_clue_uniqueness(current_clue: str, seen_clues: list[str], policy: PolicyConfig) -> List[str]:
    failures: List[str] = []
    normalized = normalize_text(current_clue)
    if normalized in {normalize_text(c) for c in seen_clues}:
        failures.append("Duplicate clue detected")
    for existing in seen_clues:
        similarity = jaccard_similarity(current_clue, existing)
        if similarity >= policy.near_duplicate_jaccard:
            failures.append(f"Near-duplicate clue detected (jaccard={similarity:.2f})")
            break
    return failures


def group_failures(failures: List[str]) -> dict[str, List[str]]:
    groups: dict[str, List[str]] = {
        "source": [],
        "structural": [],
        "factual": [],
        "ambiguity": [],
        "ai": [],
    }
    for failure in failures:
        f = failure.lower()
        if "source" in f or "approved" in f or "stale" in f or "source_id" in f:
            groups["source"].append(failure)
        elif "duplicate clue" in f or "duplicate answer" in f or "length" in f or "characters" in f:
            groups["structural"].append(failure)
        elif "unsupported" in f or "leaks" in f:
            groups["factual"].append(failure)
        elif "ambig" in f or "broad" in f or "descriptor" in f:
            groups["ambiguity"].append(failure)
        else:
            groups["ai"].append(failure)
    return {k: v for k, v in groups.items() if v}


def apply_final_status(item: ItemResult, policy: PolicyConfig) -> ItemResult:
    item.grouped_errors = group_failures(item.failure_reasons)
    if item.failure_reasons:
        item.validator_status = PublicationStatus.REJECTED
        item.risk_level = RiskLevel.HIGH
        item.manual_signoff_required = True
        return item

    if item.ambiguity_detected:
        item.validator_status = PublicationStatus.MANUAL_REVIEW
        item.risk_level = RiskLevel.MEDIUM
        item.manual_signoff_required = policy.require_manual_signoff_for_medium_high
        return item

    item.validator_status = PublicationStatus.APPROVED
    item.risk_level = RiskLevel.LOW
    item.manual_signoff_required = False
    return item
