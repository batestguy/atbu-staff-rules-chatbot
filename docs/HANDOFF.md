# Handoff

Last updated 2026-12-26. Read this first, then `CLAUDE.md` (rules) and `docs/PLAN.md` (plan and release bar).
This file is public: no ATBU text, no personal details.

## Where things stand

| Stage | State |
|---|---|
| 1. Set up | Done, except the phone trial, which has not been run |
| 2. Documents | Ten PDFs collected from the ATBU website. **Permission not given; none confirmed as in force.** The owner decided not to ask the Registry; the drafted letter is not being sent |
| 3. Clauses | The two staff rules are split into clauses. The owner compared all 91 tables with the PDF number by number (confirmed 2026-12-26) and found no mistakes; 2 of them stay unchecked because the page is cut off. All 40 randomly chosen ordinary clauses also matched. **The number check is finished**: the other 314 clauses with numbers were not looked at, and up to 24 of the 354 could still hold a mistake (95% limit from the sample) |
| 4. Questions | **The 150 test questions were locked on 2026-12-26** (`eval/test_lock.json`; the questions are on the laptop only). An AI judge checked all 150, the owner 35, including a random 20 with none wrong. **1,852 training examples drafted by AI, 1,777 kept.** The owner checked a random 100: all right (97 marked on the page, 3 confirmed in chat), so it passes (limit 5 wrong) |
| 5. Train | The setup is proven: 20 of 20 invented examples word for word on a free T4, also in the compact version (0 of 20 before). First Memory run done (2B, seed 3407, 8 passes): weak, see below. First Reader run done (3 passes): much stronger. Memory with 3 passes was running when work paused. **No comparison with the untrained model yet**, so nothing shows that training helped |
| 6 to 8 | Not started |

Online: this repository, and a [speed trial](https://huggingface.co/spaces/JBZABC/small-model-speed-trial) of the
untrained models with invented rules. Neither holds ATBU text.

## Waiting on the project owner

1. Run the phone trial (`trial/README.md`) and report the phone's exact model and memory.
2. **Undecided: whether to keep the rule that nothing goes public without ATBU's written permission.** The owner pointed out on
   2026-12-26 that the PDFs are already free to download from ATBU's website, so they are not secret. Still open: free to download may
   not mean free to republish, and wrong answers or outdated rules could harm staff. Claude suggested linking to ATBU's own PDFs and
   releasing only after the final test is passed. **The owner has not changed the rule, so it stands.** Ask again before any release.

## Start here next time

Paused by the owner on 2026-12-26 at 13:47.

1. **A run was still going at the pause:** `memory-2B-3407-epochs3` (Memory, 3 passes instead of 8), started 13:38. At 13:47 it was
   still installing on Colab (part 01 of 00 to 04); no training step done and nothing saved yet. It is finished if
   `runs/memory-2B-3407-epochs3/practice_answers.json` exists. If not, run in WSL, from the project folder:
   `bash notebooks/run_on_colab.sh train memory-2B-3407-epochs3`. It goes on from the last save, or starts again if there is none.
   Then see that no machine is left on: `colab sessions`, and `colab stop -s <name>`.
2. Score it and redraw the curves: `src/score_practice.py runs/memory-2B-3407-epochs3 runs/memory-2B-3407`, then
   `src/plot_curves.py memory-2B-3407 memory-2B-3407-epochs3 reader-2B-3407`.
3. **Run the untrained 2B on the same practice questions**, with and without the rules (A and C in the plan). No notebook does this yet:
   it is `train.ipynb` without the training part. `src/score_practice.py` looks for our "Source:" line, which an untrained model
   will not write, so its scores there would be unfairly low. Use the AI judge, or name the rule by its section.
4. **Fix the needless questions back.** Reader asked "senior or junior?" in 4 of 109 cases where it should have answered. A likely cause,
   not tested: the `clarify` examples show Reader the rule for one staff group and still teach it to ask. Give those examples rules
   for both groups in `src/build_training.py`, or leave their first turn out of the Reader set.
5. Rebuild the sets, then train Reader with 2 passes: `src/prepare_run.py reader 2B 3407 epochs=2`. Rebuilding with changed examples
   can change which are kept for practice, so compare only runs with the same practice file (`data_sha256` in `config.json`).

## After that

1. Choose the settings on the practice set only, repeat the chosen setup with 3 seeds, export the compact versions (the export step is
   in `prove_setup.ipynb`, not yet in `train.ipynb`), then run the locked test once on A, B, C and D.
2. Build the search that finds the rule for Reader. Its scores so far come from being handed the rule.
3. Record the phone result in `docs/` and settle the model size using the limits in `trial/README.md`.
4. Before anything with ATBU text goes public, ask the owner: the Registry is not being asked (decision of 2026-12-26 in `docs/PLAN.md`).

## Good to know

- Training runs: `src/build_training.py`, `src/prepare_run.py memory|reader 2B <seed>`, then in WSL
  `bash notebooks/run_on_colab.sh train <name>`. Every save is copied to `runs/<name>/`. After an interruption, run the same line again.
  Free Colab gives one machine at a time.
- Setting up a machine takes about 8 minutes. Training took 40 minutes for Memory (8 passes) and 59 for Reader (3 passes).
- A training longer than an hour used to lose its machine, and one frozen copy cost 25 minutes. Both are fixed in `run_on_colab.sh`;
  neither fix has been through a run longer than an hour. If the CLI drops a machine that `colab sessions` still lists, take it back
  with `notebooks/renew_colab_pass.py` instead of training again. "Nothing copied after part 00" is normal: there is nothing to copy yet.
- **Only on this laptop, with no backup:** `runs/` (trained models), `data/processed/` (clauses, examples and the owner's marks) and
  `eval/private/` (the locked test). They hold ATBU text, so they cannot go on GitHub.
- Do not rerun `src/clauses.py` without need: it clears the checks. To put them back, run
  `src/merge_checks.py data/processed/my_checks.json`; it refuses if any wording changed.

Splitting the other documents has not been scheduled. Four are scans and need text recognition; two are drafts and must not be used.

## What has been checked

| Check | Result |
|---|---|
| `pytest`, 2026-12-26 | 60 passed |
| `prove_setup.ipynb` on Colab, 2B, free T4, 2026-12-26 | 0 of 20 before, 20 of 20 word for word after 300 steps (about 3 minutes), and 20 of 20 in the compact version (1.32 GB). Peak GPU memory 7.4 GB. Resuming on a new machine from a save was needed on 2026-12-26 (Reader, from its last step) and worked |
| First Memory run on the 120 practice questions (`src/score_practice.py runs/memory-2B-3407`, 2B at full size, not the compact version) | Named the right rule in 36 of 109, gave every number in 17 of 58, declined 6 of 11 it should decline. Practice error was lowest after pass 2 (0.99) and rose to 1.82 by pass 8, so it was overtrained. Rough automatic marks; the locked test was not used |
| First Reader run on 134 practice questions, given the right rule (or, on purpose, wrong ones) (`src/score_practice.py runs/reader-2B-3407`, full size) | Named the right rule in 103 of 109, gave every number in 35 of 58 (many of the rest are right but shorter), declined 24 of 25. Practice error 0.36, 0.35, 0.42, lowest after pass 2. Known faults: asks "senior or junior?" when the rule already says; slips on ages and tables. It was handed the rule, so a real search will do worse |
| AI judges on the training examples (Sonnet 5.6, three fresh runs, not told of the planted mistakes) | Caught 20 of 20 planted mistakes. Of 300 random real examples 289 right, 6 wrong, 5 unsure; of all 128 "not covered" ones checked against both full rule books, 119 right, 1 wrong, 8 unsure. All flagged ones were taken out, with 2 sharing the same gaps, and 6 more were corrected for a missing promotion exam. **About 1,370 kept examples were not judged**, so perhaps 2 to 6 in 100 of those are still wrong or doubtful. Same model family as the writers |
| Reading the marks, on a copy of the 150 questions with made-up marks | Works; it refuses to lock while any question is unchecked |
| `src/check_questions.py` | No problems: counts match the plan, every number in an answer is in its clause, no kept-out clause is used elsewhere |
| AI judge on the 150 drafted answers, 2026-12-26 (Sonnet 5.6, three fresh runs, not told who wrote them) | Caught all 28 planted mistakes. Of the 150 real answers: 136 right, 3 wrong, 11 unsure. At the owner's request 14 were corrected (13 of those flagged, plus one from a side note; the other flagged one agrees with the rule and was left). A fresh run caught 8 of 8 new planted mistakes, passed 12 of the 14 and was unsure of 2 (held_out-28, not_covered-14). Those two were reworded twice; the last wording was checked against the rules by the drafter only. Same model family as the drafter, so not an independent audit. Records in `eval/private/judge_2026-12-26/` |
| Every word kept once, both staff rules | Yes (`src/clauses.py` stops if not) |
| Second program reads the same letters | All 213 pages but 3: senior 115, junior 71 and 72, where text runs past the page edge |
| A second AI judge on the owner's 35, 2026-12-26 | Caught 10 of 10 planted mistakes; passed all 35, as the owner did |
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
