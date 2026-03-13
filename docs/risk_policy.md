# Risk Policy

- `LOW`: no deterministic failures, no ambiguity, validator aligned.
- `MEDIUM`: ambiguity or uncertain uniqueness; requires manual signoff.
- `HIGH`: unsupported fact risk, malformed validator output, source issues, or explicit rejection.

Policy is fail-closed: uncertainty defaults to reject/block.
