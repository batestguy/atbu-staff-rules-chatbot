# Data

`raw/` (PDFs as received) and `processed/` (extracted clauses) are ignored by git.
Nothing from ATBU is committed until written permission is on file.

As of 2026-12-26: 10 PDFs from the ATBU website, all `unconfirmed` and `pending`. Only the two staff rules
(`cos-senior-2017`, `cos-junior-2017`) are split into clauses. `src/clauses.py` writes `processed/clauses.jsonl` and
`processed/check.md`; `src/review_page.py` writes `processed/review.html`, the page for checking numbers by eye.

## Manifest: `data/manifest.csv` (committed; metadata only)

One row per file received. A file with no row is not usable.

| Column | Meaning |
|---|---|
| `doc_id` | Short stable name, e.g. `cos-senior-2017` |
| `title` | Title exactly as printed |
| `staff_group` | `senior`, `junior` or `all` |
| `version` | Edition or approval date as printed |
| `in_force` | `yes`, `no` or `unconfirmed`. `yes` needs `confirmed_by` |
| `confirmed_by` | Office and date that confirmed it is in force |
| `source` | Who supplied it, or the URL |
| `date_received` | YYYY-MM-DD |
| `pages` | Page count |
| `sha256` | Checksum of the file as received |
| `permission` | `granted`, `pending` or `refused` |
| `notes` | Missing pages, scans, known errors |
