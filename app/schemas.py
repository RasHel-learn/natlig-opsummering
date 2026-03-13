from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from enum import Enum
from typing import Any, Dict, List, Optional


class PublicationStatus(str, Enum):
    APPROVED = "APPROVED"
    MANUAL_REVIEW = "MANUAL_REVIEW"
    REJECTED = "REJECTED"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass
class SourceRecord:
    answer: str
    category: str
    source_id: str
    source_fact: str
    approved_status: str
    last_verified_date: date
    allowed_variants: List[str] = field(default_factory=list)
    forbidden_variants: List[str] = field(default_factory=list)
    answer_length: Optional[int] = None

    def __post_init__(self) -> None:
        self.answer = (self.answer or "").strip().upper()
        self.category = (self.category or "").strip().lower()
        self.source_id = (self.source_id or "").strip()
        self.source_fact = (self.source_fact or "").strip()
        self.approved_status = (self.approved_status or "").strip().upper()
        if isinstance(self.last_verified_date, str):
            self.last_verified_date = date.fromisoformat(self.last_verified_date)
        if self.answer_length is not None and isinstance(self.answer_length, str) and self.answer_length.strip():
            self.answer_length = int(self.answer_length)
        if self.answer_length is None:
            self.answer_length = len(self.answer)

        for field_value in [self.answer, self.category, self.source_id, self.source_fact, self.approved_status]:
            if not field_value:
                raise ValueError("value must not be empty")

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SourceRecord":
        return cls(**data)


@dataclass
class ValidatorResponse:
    status: str
    reasons: List[str]
    risk_level: str
    supported_source_fragment: str
    unsupported_claims: List[str]
    ambiguity_rationale: str
    publication_recommendation: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ValidatorResponse":
        required = {
            "status",
            "reasons",
            "risk_level",
            "supported_source_fragment",
            "unsupported_claims",
            "ambiguity_rationale",
            "publication_recommendation",
        }
        missing = required - set(data.keys())
        if missing:
            raise ValueError(f"Malformed validator response missing keys: {sorted(missing)}")

        status = str(data["status"]).upper()
        if status not in {"APPROVED", "MANUAL_REVIEW", "REJECTED"}:
            raise ValueError("Malformed validator response status")

        risk = str(data["risk_level"]).upper()
        if risk not in {"LOW", "MEDIUM", "HIGH"}:
            raise ValueError("Malformed validator response risk_level")

        reasons = data["reasons"]
        unsupported = data["unsupported_claims"]
        if not isinstance(reasons, list) or not isinstance(unsupported, list):
            raise ValueError("Malformed validator response list types")

        return cls(
            status=status,
            reasons=[str(x) for x in reasons],
            risk_level=risk,
            supported_source_fragment=str(data["supported_source_fragment"]),
            unsupported_claims=[str(x) for x in unsupported],
            ambiguity_rationale=str(data["ambiguity_rationale"]),
            publication_recommendation=str(data["publication_recommendation"]),
        )


@dataclass
class ItemResult:
    answer: str
    category: str
    source_id: str
    source_fact: str
    approved_status: str
    last_verified_date: date
    answer_length: int
    allowed_variants: List[str] = field(default_factory=list)
    forbidden_variants: List[str] = field(default_factory=list)
    generated_clue: Optional[str] = None
    validator_status: PublicationStatus = PublicationStatus.REJECTED
    risk_level: RiskLevel = RiskLevel.HIGH
    failure_reasons: List[str] = field(default_factory=list)
    manual_signoff_required: bool = False
    source_coverage_ok: bool = False
    ambiguity_detected: bool = False
    grouped_errors: Dict[str, List[str]] = field(default_factory=dict)
    stale_source_warning: bool = False

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["validator_status"] = self.validator_status.value
        d["risk_level"] = self.risk_level.value
        d["last_verified_date"] = self.last_verified_date.isoformat()
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ItemResult":
        payload = dict(data)
        payload["validator_status"] = PublicationStatus(payload.get("validator_status", "REJECTED"))
        payload["risk_level"] = RiskLevel(payload.get("risk_level", "HIGH"))
        if isinstance(payload.get("last_verified_date"), str):
            payload["last_verified_date"] = date.fromisoformat(payload["last_verified_date"])
        return cls(**payload)


@dataclass
class BatchReport:
    total_items: int
    approved_count: int
    manual_review_count: int
    rejected_count: int
    ready_for_publication: bool
    critical_failures: List[str]
    summary: str
    risk_summary: Dict[str, int] = field(default_factory=dict)
    release_gate_explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
