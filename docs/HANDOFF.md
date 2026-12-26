# Handoff

Last updated 2026-12-26. Read this first, then `CLAUDE.md` (rules) and `docs/PLAN.md` (plan and release bar).
This file is public: no ATBU text, no personal details.

## Where things stand

| Stage | State |
|---|---|
| 1. Set up | Done, except the phone trial, which has not been run |
| 2. Documents | Ten PDFs collected from the ATBU website. **Permission not given; none confirmed as in force.** The owner decided not to ask the Registry; the drafted letter is not being sent |
| 3. Clauses | The two staff rules are split into clauses. The owner compared all 91 tables with the PDF number by number (confirmed 2026-12-26) and found no mistakes; 2 of them stay unchecked because the page is cut off. All 40 randomly chosen ordinary clauses also matched. **The number check is finished**: the other 314 clauses with numbers were not looked at, and up to 24 of the 354 could still hold a mistake (95% limit from the sample) |
| 4. Questions | The 150 test questions are drafted, on the laptop only. An AI judge has checked them and 14 were corrected. **The owner has not checked them and they are not locked.** No training example written |
| 5. Train | Nothing trained. Notebook that proves the setup on 20 invented examples is written, **not yet run on Colab** |
| 6 to 8 | Not started |

Online: this repository, and a [speed trial](https://huggingface.co/spaces/JBZABC/small-model-speed-trial) of the
untrained models with invented rules. Neither holds ATBU text.

## Waiting on the project owner

1. Run `notebooks/prove_setup.ipynb` on Colab (invented rules, no ATBU text) and give back `prove_setup_result.json`.
2. Check the 35 answers in `eval/private/questions.html` and press "Save my checks". Refresh the page first: since
   2026-12-26 it also shows the wording a list item depends on (60 questions). Earlier marks are kept.
3. Run the phone trial (`trial/README.md`) and report the phone's exact model and memory.

## Next work, in order

1. Do not rerun `src/clauses.py` without need: it clears the checks. To put them back, run
   `src/merge_checks.py data/processed/my_checks.json`; it refuses if any wording changed.
2. Record the phone result in `docs/` and settle the model size using the limits in `trial/README.md`.
3. When `question_checks.json` arrives: run `src/lock_questions.py question_checks.json` (it lists what the owner marked),
   fix those in `eval/private/test_questions.jsonl`, run `src/question_page.py` (the page then shows only what is still
   to be checked), repeat, then `src/lock_questions.py --lock` and commit `eval/test_lock.json` (checksums only).
   **No training example before that.** Clauses in `eval/private/held_out.txt` never go into training.
4. After the lock: draft the training examples, then the two training notebooks, reusing `encode()` from `prove_setup.ipynb`.
   The 20-example proof must reach 20 of 20 first.
5. Before anything with ATBU text goes public, ask the owner: the Registry is not being asked (decision of 2026-12-26 in `docs/PLAN.md`).

Splitting the other documents has not been scheduled. Four are scans and need text recognition; two are drafts and must not be used.

## What has been checked

| Check | Result |
|---|---|
| `pytest`, 2026-12-26 | 40 passed |
| `prove_setup.ipynb`, on the laptop without training | Code is valid; the 20 examples match the chat format of both sizes; its questions work on the untrained compact 0.8B. Loading, training and export are untested until Colab |
| Reading the marks, on a copy of the 150 questions with made-up marks | Works; it refuses to lock while any question is unchecked |
| `src/check_questions.py` | No problems: counts match the plan, every number in an answer is in its clause, no kept-out clause is used elsewhere |
| AI judge on the 150 drafted answers, 2026-12-26 (Sonnet 5.6, three fresh runs, not told who wrote them) | Caught all 28 planted mistakes. Of the 150 real answers: 136 right, 3 wrong, 11 unsure. At the owner's request 14 were corrected (13 of those flagged, plus one from a side note; the other flagged one agrees with the rule and was left). A fresh run caught 8 of 8 new planted mistakes, passed 12 of the 14 and was unsure of 2 (held_out-28, not_covered-14). Those two were reworded twice; the last wording was checked against the rules by the drafter only. Same model family as the drafter, so not an independent audit. Records in `eval/private/judge_2026-12-26/` |
| Every word kept once, both staff rules | Yes (`src/clauses.py` stops if not) |
| Second program reads the same letters | All 213 pages but 3: senior 115, junior 71 and 72, where text runs past the page edge |
| Trial script on the laptop | Both sizes ran ([figures](trial_laptop_2026-12-26.md)). Not a phone result |
| Trial on the web host | Both sizes ran both ways ([figures](trial_web_2026-12-26.md)) |

## Not known

- Whether the 2017 staff rules, in effect from 2 January 2018, are still in force.
- The cut-off salary figures on junior pages 71 and 72 (2 clauses flagged `off_page`; do not use them).
- Whether any phone can run the 2B model. On the laptop it peaked at about 2 GB, so by our limit a phone needs more than 4 GB.
- Which limit applies where the rules disagree with themselves: senior 4.S and 9.C(g), 9.A(c) and 9.C(e);
  junior 4.P(b) and 9.C(g), 2.D(e) and 2.I(b); notice on probation, senior 17.A(b) and 2.L(b), junior 12.A(b) and 2.M(b);
  sleeping on duty, senior 3.F(i)(c) and 3.D(i)(iv)(6)(ii), junior 3.F(b) and 3.C(i)(vii). All five are in the drafted letter.
- Some correct salary figures: the senior salary tables (pages 96 to 101) have misprints in the PDF itself. No question uses them.
- How the web host copes with several visitors at once.
- Whether fine-tuning helps at all. That is the question the project exists to answer.

## Keep this file current

Update it whenever a stage changes, a check is run or the owner decides something. Replace old text; git keeps the history.
