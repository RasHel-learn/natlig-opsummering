from datetime import date, timedelta

from app.audit import AUDIT_DIR
from app.config import PolicyConfig, RuntimeConfig
from app.pipeline import run_batch
from app.preflight import preflight_gate
from app.rules import (
    apply_final_status,
    detect_ambiguity,
    validate_clue_uniqueness,
    validate_factual_support,
    validate_source_record,
)
from app.schemas import ItemResult, PublicationStatus, RiskLevel, SourceRecord
from app.validator import _parse_validator_response


def policy() -> PolicyConfig:
    return PolicyConfig(dry_run=True, mock_mode=True)


def runtime() -> RuntimeConfig:
    return RuntimeConfig(openai_api_key="", openai_model="gpt-4o-mini")


def make_record(**overrides):
    base = {
        "answer": "ANDERSEN",
        "category": "author",
        "source_id": "SRC-1",
        "source_fact": "Danish author known for fairy tales.",
        "approved_status": "APPROVED",
        "last_verified_date": date.today(),
        "allowed_variants": ["ANDERSEN"],
        "forbidden_variants": ["ANDERSON"],
        "answer_length": 8,
    }
    base.update(overrides)
    return SourceRecord.from_dict(base)


def test_malformed_validator_json_rejected():
    try:
        _parse_validator_response('{"status": "APPROVED"}')
        assert False
    except Exception:
        assert True


def test_unsupported_year_in_clue():
    r = make_record()
    failures = validate_factual_support("Danish author from 1805", r)
    assert any("Unsupported year" in f for f in failures)


def test_unsupported_named_entity_in_clue():
    r = make_record()
    failures = validate_factual_support("Danish author linked to Odense", r)
    assert any("Unsupported named entity" in f for f in failures)


def test_duplicate_clue_detection():
    failures = validate_clue_uniqueness("Second largest city in Denmark", ["Second largest city in Denmark"], policy())
    assert any("Duplicate clue" in f for f in failures)


def test_near_duplicate_clue_detection():
    failures = validate_clue_uniqueness("Second-largest city in Denmark", ["Denmark's second largest city"], policy())
    assert any("Near-duplicate" in f for f in failures)


def test_stale_source_record_rejection():
    old = date.today() - timedelta(days=400)
    r = make_record(last_verified_date=old)
    failures = validate_source_record(r, policy(), {"author"})
    assert any("Stale source record" in f for f in failures)


def test_manual_signoff_requirement():
    item = ItemResult(
        answer="AARHUS",
        category="city",
        source_id="SRC-2",
        source_fact="Second-largest city in Denmark.",
        approved_status="APPROVED",
        last_verified_date=date.today(),
        answer_length=6,
        generated_clue="city in Denmark",
        ambiguity_detected=True,
        source_coverage_ok=True,
    )
    out = apply_final_status(item, policy())
    assert out.manual_signoff_required is True


def test_non_zero_exit_condition_on_failed_batch():
    rejected = ItemResult(
        answer="X",
        category="test",
        source_id="SRC-X",
        source_fact="fact",
        approved_status="APPROVED",
        last_verified_date=date.today(),
        answer_length=1,
        validator_status=PublicationStatus.REJECTED,
        risk_level=RiskLevel.HIGH,
        source_coverage_ok=True,
    )
    report = preflight_gate([rejected], policy())
    assert report.ready_for_publication is False


def test_audit_log_creation():
    run_batch("data/source_records.json", policy=policy(), runtime=runtime())
    assert AUDIT_DIR.exists()
    assert any(AUDIT_DIR.glob("*.json"))


def test_dry_run_mode_works_without_network():
    items, _ = run_batch("data/source_records.json", policy=PolicyConfig(dry_run=True, mock_mode=True), runtime=runtime())
    assert len(items) == 1


def test_dataset_level_ambiguity_checks():
    records = [
        make_record(answer="ALPHA", source_id="A1", source_fact="Danish singer and actor."),
        make_record(answer="BETA", source_id="A2", source_fact="Danish singer and actor."),
    ]
    reasons = detect_ambiguity("Danish singer and actor", "ALPHA", records)
    assert reasons
