# Editor Workflow

1. Run source validation.
2. Run batch in dry-run/mock mode first.
3. Inspect `manual_review.csv` and `rejected_items.csv`.
4. Review per-item audits in `outputs/audit/`.
5. Fix source records, rerun batch.
6. Only publish when batch report is `READY_FOR_PUBLICATION`.
