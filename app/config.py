from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class PolicyConfig:
    max_answer_length: int = 30
    min_answer_length: int = 2
    max_clue_length: int = 220
    stale_after_days: int = 365
    ai_max_retries: int = 2
    near_duplicate_jaccard: float = 0.8
    require_manual_signoff_for_medium_high: bool = True
    dry_run: bool = True
    mock_mode: bool = False
    fail_closed_on_ai_error: bool = True
    allowed_chars_pattern: str = r"^[A-ZÆØÅÄÖÜÉÈÑ\- ]+$"


@dataclass(frozen=True)
class RuntimeConfig:
    openai_api_key: str
    openai_model: str


def load_policy_config() -> PolicyConfig:
    return PolicyConfig(
        max_answer_length=int(os.getenv("MAX_ANSWER_LENGTH", "30")),
        min_answer_length=int(os.getenv("MIN_ANSWER_LENGTH", "2")),
        max_clue_length=int(os.getenv("MAX_CLUE_LENGTH", "220")),
        stale_after_days=int(os.getenv("STALE_AFTER_DAYS", "365")),
        ai_max_retries=int(os.getenv("AI_MAX_RETRIES", "2")),
        near_duplicate_jaccard=float(os.getenv("NEAR_DUPLICATE_JACCARD", "0.8")),
        require_manual_signoff_for_medium_high=os.getenv("REQUIRE_SIGNOFF", "1") == "1",
        dry_run=os.getenv("DRY_RUN", "1") == "1",
        mock_mode=os.getenv("MOCK_AI", "0") == "1",
        fail_closed_on_ai_error=os.getenv("FAIL_CLOSED_ON_AI_ERROR", "1") == "1",
    )


def load_runtime_config() -> RuntimeConfig:
    return RuntimeConfig(
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
    )


def stale_delta(policy: PolicyConfig) -> timedelta:
    return timedelta(days=policy.stale_after_days)
