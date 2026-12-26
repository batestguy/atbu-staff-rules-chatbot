# Handoff

Last updated 2026-12-26. Read this first, then `CLAUDE.md` (rules) and `docs/PLAN.md` (plan and release bar).
This file is public: no ATBU text, no personal details.

## Where things stand

| Stage | State |
|---|---|
| 1. Set up | Done, except the phone trial, which has not been run |
| 2. Documents | Ten PDFs collected from the ATBU website. **Permission not given; none confirmed as in force.** Letter to the Registry drafted, not recorded as sent |
| 3. Clauses | The two staff rules are split into clauses. **No clause has been checked by a person** (0 of 800) |
| 4 to 8 | Not started. No question written, nothing trained |

Online: this repository, and a [speed trial](https://huggingface.co/spaces/JBZABC/small-model-speed-trial) of the
untrained models with invented rules. Neither holds ATBU text.

## Waiting on the project owner

1. Fill in, sign and send the letter to the Registry (`docs/registry_letter.docx`, on the laptop only).
2. Check numbers against the PDF in `data/processed/review.html`: all 91 tables, then about 40 of the 354 ordinary
   clauses that hold a number. If one of the 40 is wrong, check all 354. Press "Save my checks".
3. Run the phone trial (`trial/README.md`) and report the phone's exact model and memory.

## Next work, in order

1. When `my_checks.json` arrives, write the step that copies its results into `clauses.jsonl`. **It does not exist yet.**
   Do not rerun `src/clauses.py` or `src/review_page.py` while the owner is checking.
2. Fix any clause marked wrong, and add a test for the cause.
3. Record the phone result in `docs/` and settle the model size using the limits in `trial/README.md`.
4. Stage 4, once the owner asks: draft the 150 test questions, have the owner check them, and lock them
   **before** any training example is written.
5. When the Registry replies, record the permission and the version in force in `data/manifest.csv`.

Splitting the other documents has not been scheduled. Four are scans and need text recognition; two are drafts and must not be used.

## What has been checked

| Check | Result |
|---|---|
| `pytest`, 2026-12-26 | 17 passed |
| Every word kept once, both staff rules | Yes (`src/clauses.py` stops if not) |
| Second program reads the same letters | All 213 pages but 3: senior 115, junior 71 and 72, where text runs past the page edge |
| Trial script on the laptop | Both sizes ran ([figures](trial_laptop_2026-12-26.md)). Not a phone result |
| Trial on the web host | Both sizes ran both ways ([figures](trial_web_2026-12-26.md)) |

## Not known

- Whether the 2017 staff rules, in effect from 2 January 2018, are still in force.
- The cut-off salary figures on junior pages 71 and 72 (2 clauses flagged `off_page`; do not use them).
- Whether any phone can run the 2B model. On the laptop it peaked at about 2 GB, so by our limit a phone needs more than 4 GB.
- How the web host copes with several visitors at once.
- Whether fine-tuning helps at all. That is the question the project exists to answer.

## Keep this file current

Update it whenever a stage changes, a check is run or the owner decides something. Replace old text; git keeps the history.
