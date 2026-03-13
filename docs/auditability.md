# Auditability

The pipeline writes per-item audit logs to `outputs/audit/*.json` containing:
- source input snapshot
- normalized record
- generator prompt input
- generator raw output
- validator prompt input
- validator raw output
- deterministic rule results
- final decision payload

This supports postmortems and publication traceability.
