# Data

`raw/` (PDFs as received) and `processed/` (extracted clauses) are ignored by git.
Nothing from ATBU is committed until written permission is on file. The owner allowed rule text and practice questions to be sent to
DeepSeek to build and test the manager (2026-12-27, `docs/PLAN.md`); that does not change the `permission` column.

As of 2026-12-26: 10 PDFs from the ATBU website, all `unconfirmed` and `pending`. The two staff rules
(`cos-senior-2017`, `cos-junior-2017`) were split first. `src/clauses.py` writes `processed/clauses.jsonl` and
`processed/check.md`; `src/review_page.py` writes `processed/review.html`, the page for checking numbers by eye.

Stage 5 of the plan adds six more documents, in new files, so the checks on the staff rules stay. `src/more_clauses.py` writes
`processed/more/<document>.jsonl` for `guidelines-pg-2025` and `policy-ai`, which hold real text. `policy-research-ethics`, `policy-ip`,
`policy-ict` and `laws-establishment` are scans: `src/read_scans.py` writes a first reading and the page pictures to `processed/scans/`, an AI
writes a second to `processed/scans_second/`, `src/compare_readings.py` lists the differences for a judge, and `src/scan_clauses.py` splits the
settled text. `src/check_split.py` records which clauses an AI compared with the page. The two drafts are never used.

Who checked a clause: `checked_by_person` is true only where the owner compared it with the PDF. From 2026-12-27 AI checks are recorded
in `checked_by_ai` (new documents only: 766 of 766 on 2026-12-27).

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
