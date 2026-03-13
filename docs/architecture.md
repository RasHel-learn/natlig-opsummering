# Zero-Tolerance Architecture Note

## Core architecture

1. **Source ingest & normalization** (`loaders.py`, `schemas.py`)
2. **Deterministic validation** (`rules.py`) before any release decision
3. **AI generation** (`generator.py`) constrained by prompt and policy
4. **AI validation** (`validator.py`) with strict JSON schema + retries + fail-closed fallback
5. **Batch gate** (`preflight.py`) with explicit publication criteria
6. **Audit and reporting** (`audit.py`, `reporting.py`)

## Fail-closed strategy

- Any malformed AI output => item rejected.
- Any unsupported claim/ambiguity => item blocked from publication.
- Any stale or missing source metadata => item rejected.
- Any unresolved medium/high risk => batch blocked.
