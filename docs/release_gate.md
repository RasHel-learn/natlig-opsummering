# Release Gate Policy

A batch is `READY_FOR_PUBLICATION` only when all of the following are true:

1. Every item is `APPROVED`.
2. No item is ambiguous.
3. Every item has non-empty `source_id` and source coverage.
4. No item is `MEDIUM`/`HIGH` risk pending manual signoff.
5. No deterministic critical rule failure exists.
6. Critical checks/tests are marked passed.

Any failure blocks release.
