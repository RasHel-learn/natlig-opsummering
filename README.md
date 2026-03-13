# Crossword Zero-Tolerance Validation Pipeline

Production-grade local pipeline for validating crossword entries and generating publication-safe clues from approved source data.

## Hardened capabilities

- Fail-closed source validation (required fields, stale dates, normalization)
- Deterministic structural/factual/ambiguity checks
- Strict AI validator JSON schema enforcement with bounded retries
- Dry-run and mock-AI modes for offline testing
- Per-item audit trail JSON outputs
- Conservative release gate requiring explicit success conditions

## Project tree

```text
.
├── app/
│   ├── audit.py
│   ├── cli.py
│   ├── config.py
│   ├── generator.py
│   ├── loaders.py
│   ├── pipeline.py
│   ├── preflight.py
│   ├── reporting.py
│   ├── rules.py
│   ├── schemas.py
│   └── validator.py
├── data/
├── docs/
│   ├── architecture.md
│   ├── auditability.md
│   ├── editor_workflow.md
│   ├── release_gate.md
│   └── risk_policy.md
├── outputs/
│   └── audit/
├── prompts/
├── tests/
├── .env.example
├── pyproject.toml
└── README.md
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
```

## CLI commands

```bash
python -m app.cli --dry-run validate-sources data/source_records.csv
python -m app.cli --dry-run --mock-ai generate-clues data/source_records.csv
python -m app.cli --dry-run --mock-ai run-batch data/source_records.csv
python -m app.cli --dry-run preflight outputs/generated_items.json
python -m app.cli report outputs/batch_report.json
```

## Outputs

- `outputs/approved_items.csv`
- `outputs/manual_review.csv`
- `outputs/rejected_items.csv`
- `outputs/generated_items.json`
- `outputs/batch_report.json`
- `outputs/validation_summary.md`
- `outputs/audit/*.json`

## Known remaining risks

- Named-entity support checks are lexical and conservative; false positives are expected.
- Near-duplicate similarity uses token Jaccard and may need domain tuning.
- Real AI reliability depends on model behavior and network conditions.

## Recommended next production steps

1. Add signed source bundles and integrity verification.
2. Add immutable audit event stream with operator identity.
3. Add stricter entity parser for person/work/location assertions.
4. Integrate CI gate requiring tests + schema checks + static analysis.
