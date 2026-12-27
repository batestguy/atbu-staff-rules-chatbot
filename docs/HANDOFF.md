# Handoff

Last updated 2026-12-27. Read this first, then `CLAUDE.md` (rules) and `docs/PLAN.md` (design, gates and release bar).
This file is public: no ATBU text, no personal details.

## The design in four lines

RAG (our search) finds the rules and shows them as sources. The fine-tuned model (Reader) explains them. Online, LangGraph runs the steps
with DeepSeek as manager of the search. Offline, the phone runs the same search and Reader in a fixed order.
Approved by the owner on 2026-12-27. Picture: `docs/architecture.html`.

## Where things stand

| Stage | State |
|---|---|
| 1. Set up | Done, except the phone trial, which has not been run. DeepSeek key works from this laptop (checked 2026-12-27) |
| 2. Documents (staff rules and first test) | Ten PDFs collected from the ATBU website. **Permission not given; none confirmed as in force.** The owner decided not to ask the Registry; the drafted letter is not being sent |
| 2. Clauses | The two staff rules are split into clauses. The owner compared all 91 tables with the PDF number by number (confirmed 2026-12-26) and found no mistakes; 2 of them stay unchecked because the page is cut off. All 40 randomly chosen ordinary clauses also matched. **The number check is finished**: the other 314 clauses with numbers were not looked at, and up to 24 of the 354 could still hold a mistake (95% limit from the sample) |
| 2. Questions | **The 150 test questions were locked on 2026-12-26** (`eval/test_lock.json`; the questions are on the laptop only). An AI judge checked all 150, the owner 35, including a random 20 with none wrong. **1,852 training examples drafted by AI, 1,777 kept.** The owner checked a random 100: all right (97 marked on the page, 3 confirmed in chat), so it passes (limit 5 wrong) |
| 3. First training runs | The setup is proven: 20 of 20 invented examples word for word on a free T4, also in the compact version (0 of 20 before). First Memory run done (2B, seed 3407, 8 passes): weak, see below. First Reader run done (3 passes): much stronger. A Memory run with 3 passes was started and is left unfinished on purpose: Memory gets no more training. **No comparison with the untrained model yet**, so nothing shows that training helped |
| 4. Search (RAG) | **Built and measured: with the staff rules alone 79.1% at 5 rules, 84.5% at 8; with all eight documents 77.1% at 5, 82.7% at 8. The gate is 95%.** The yardstick models and the untrained 2B with real search have not been run |
| 5. More documents | **Done.** Six documents give 768 new clauses (`src/more_clauses.py`, `src/scan_clauses.py`), all compared with their pages by AI checkers and all in the search. The four scans were read twice and an AI judge settled the differences. No person has checked them. `src/prompts.py` names all eight documents |
| 6. Second locked test | **Locked on 2026-12-27** (`eval/test_lock_2.json`): 100 questions on the six new documents, 98 rules used, 50 rules kept out of training. Two AI judges passed every question; no person has checked it. Nobody opens it again until the final run |
| 7. New examples and search tuning | Not started |
| 8. DeepSeek manager and LangGraph | Design only. A working prototype for other documents is in `D:\NGORAG`, branch `proto/langgraph-mobile`, `proto_agents/` |
| 9 to 12. Retrain Reader, final test, web and phone, release | Not started |

On GitHub: the work since the combined design is on the branch `rag-langgraph`, pushed on 2026-12-27 at the owner's order and not merged
into `main`. Every commit was checked first for ATBU text, test questions and keys: only document titles were found. Pushing needs the
owner's order each time.

Online: this repository, and a [speed trial](https://huggingface.co/spaces/JBZABC/small-model-speed-trial) of the
untrained models with invented rules. Neither holds ATBU text.

## Waiting on the project owner

Nothing blocks stages 4 and 7. Later:

1. **Phone trial** (`trial/README.md`), with the phone's exact model and memory. Nobody else can run it.
2. **Before the final test:** may the locked test questions be sent to DeepSeek? The online version cannot be tested on them otherwise.
3. **Before the web page is used by anyone else:** where the server runs. Phones with internet need it too.
4. **Before anything with ATBU text goes public:** the owner's order. The rule about written permission stands. The owner pointed out on
   2026-12-26 that the PDFs are already free to download; free to download may not mean free to republish, and wrong or outdated answers
   could harm staff. Approving the design did not change this.
5. **Colab sign-in**, only if it has expired.

## Start here next time

1. **Before writing examples for the new documents,** make `src/check_training.py` and `src/build_training.py` load all eight documents. They
   load the staff rules only, so they would reject every new example. Both already keep out the questions and held-out rules of both tests.
   **Rerunning `build_training.py` changes the practice set:** 30 staff examples fall out (1,777 becomes 1,747) because they come too close to the
   second test, at least four of them on common phrases only. The search figures here use the 1,777, so score again before comparing.
2. **Then practice questions for the new documents**, so the search can be scored on them. Nothing measures that yet: today's figures only
   show what the new documents cost the staff questions.
3. **Finish stage 4.** Try the two yardstick models with `src/score_search.py`. Run the untrained 2B on the practice questions with real
   search (version C): `train.ipynb` without the training part. It will not write our "Source:" line, so mark it with the AI judge.
4. **Raise the search.** `src/score_search.py` prints what was shown instead: of 302 single questions missed at 5 rules, 169 got another rule
   from the right chapter, 40 the near copy from the other rule book, 93 something else. A throwaway trial on the first version found that
   putting the named staff group first added under 1 point, and showing near copies together did no better than showing more rules, so
   neither was added. The right rules are in the top 20 for 92.3%, so better sorting is the way: tuning
   (stage 7), then a re-ranker, and DeepSeek choosing from a longer list (stage 8, not tried).

Known faults to fix when Reader is retrained (stage 9): it asks "senior or junior?" when the rule already says (4 of 109), probably because
`clarify` examples show the rule for one staff group only; all its declining examples showed exactly 2 rules, so it may have learned
"2 rules means decline". Compare runs only when they share the same practice file (`data_sha256` in `config.json`).

## Good to know

- Training runs: `src/build_training.py`, `src/prepare_run.py memory|reader 2B <seed>`, then in WSL
  `bash notebooks/run_on_colab.sh train <name>`. Every save is copied to `runs/<name>/`. After an interruption, run the same line again.
  Free Colab gives one machine at a time.
- Setting up a machine takes about 8 minutes. Training took 40 minutes for Memory (8 passes) and 59 for Reader (3 passes).
- A training longer than an hour used to lose its machine, and one frozen copy cost 25 minutes. Both are fixed in `run_on_colab.sh`;
  neither fix has been through a run longer than an hour. If the CLI drops a machine that `colab sessions` still lists, take it back
  with `notebooks/renew_colab_pass.py` instead of training again. "Nothing copied after part 00" is normal: there is nothing to copy yet.
- **Only on this laptop, with no backup:** `runs/` (trained models), `data/processed/` (clauses, examples and the owner's marks) and
  `eval/private/` (both locked tests, with the judges' sheets and answers). They hold ATBU text, so they cannot go on GitHub.
- Do not rerun `src/clauses.py` without need: it clears the checks. To put them back, run
  `src/merge_checks.py data/processed/my_checks.json`; it refuses if any wording changed.

If a new document's text or split changes, its AI check no longer counts and `src/search.py` leaves the clause out until `src/check_split.py`
has been run again. `src/more_clauses.py` and `src/scan_clauses.py` can be rerun freely. The two drafts must not be used.

## What has been checked

| Check | Result |
|---|---|
| DeepSeek connection, 2026-12-27 (list of models only; no ATBU text sent) | Key accepted; a deliberately wrong key refused. Model behind `deepseek-flash`: DeepSeek-V4.1-Flash-1214 |
| `pytest`, 2026-12-27 | 119 passed (search, scoring, splitting the other documents, the two readings of a scan, the page check, the judging of the second test). The manager and LangGraph are not written |
| Search on 1,443 single questions from the training examples, 2026-12-27 (`src/score_search.py --save bge-small-plurals`) | Every needed rule in the top 5: words 73.6%, meaning 75.3%, both 79.1%. AI wrote the questions from the rules and they need only 618 of 765 rules, so real staff may do worse. A reviewer re-ran the first version (79.5%) and got the same figures |
| Postgraduate regulations and AI policy, 2026-12-27 (`src/more_clauses.py`) | Every word kept once; a second program reads the same letters and numbers on all 94 pages. Not in the text: the organogram picture on page 7 and two blank mark sheets on pages 35 and 36, whose percentages repeat section 41 |
| Staff questions with all eight documents in the search, 2026-12-27 (`src/score_search.py --all --save all-documents-4`, after the fixes below; the same as before them) | Every needed rule in the top 5 for 77.1% (79.1% with the staff rules alone), top 20 for 91.6%; chats, all messages, top 5 73.0% (76.7%). Same questions and cautions as above |
| Two readings of the four scans, 2026-12-27 (`src/compare_readings.py`, `src/scan_judge.py`; Sonnet 5.6 judges, one per document, not told of planted mistakes) | 466 differences judged from the page pictures; the judges caught 79 of 80 planted mistakes (20, 20, 19, 20). One word of the 466 left unsure, in a page foot. One judge said it suspected that some items were planted |
| Every new clause compared with its page, 2026-12-27 (`src/check_split.py`; Sonnet 5.6 checkers) | 768 of 768 passed. In the first checks the ones that count caught 118 of 120 planted mistakes, at least 19 of 20 in each document; one of the AI policy caught 18 of 20 and was thrown out, and one was not blind and was not counted. **Those planted only changed words, labels and pages, so they say nothing about joined rules or missing lines.** Same model family as the readers, so not an independent audit |
| Review of the six documents, 2026-12-27 (`reviewer` agent), and what followed | Figures and counts reproduced; no wrong word in the clauses it compared with their pages. It found three ethics rules stored as one, and an extension rule that did not say whom it was for. Both fixed, with similar cases found by a search of all six documents. The page check now also plants missing lines, joined rules and wrong introducing words, and a fault found later cancels an earlier pass. With it, all the postgraduate regulations and the 3 ethics rules were checked again: 60 of 60 planted mistakes caught over three sheets, one more joined rule and two cut-off titles found and fixed. Later the same day a question writer noticed two more joined pairs of ethics rules, which that search had missed; they were separated. A judge then saw that the one table of the AI policy was read across its columns; it is now read cell by cell. The search figures did not change |
| Stricter page check of the ethics, AI, ICT and intellectual property policies and the Act, 2026-12-27 (Opus 5.6 checkers, one per document) | 100 of 100 planted mistakes caught (20 in each), no real fault. The 100 clauses that carried a planted mistake passed only the earlier, simpler check. With the postgraduate regulations above, all six documents have now had the stricter check |
| Second test, 2026-12-27 (`src/judge_questions.py`; writers and judge a Opus 5.6, judge b Sonnet 5.6, new agents each round) | Three rounds, two judges: each caught 20 of 20 planted mistakes in every round. Judge b failed 7 questions, all because the words a right answer must contain were too narrow; these were widened and judged again. One "not covered" question was replaced because it repeated another. **No judge failed a real question for being wrong, and judge a failed none.** Between rounds the judges were told to fail an item for its required words only if plainly unfair, as the final marking goes by meaning. A `reviewer` agent then read all 100 and found no wrong answer. All are the same model family, so this is not an independent audit |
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

- How the second test does with a judge from another model family. The reviewer advises that before results are published; it would mean sending
  the locked test to an outside service, so ask the owner. One held-out question may be easier than it looks, because a rule that may be
  used in training says much the same (`eval/private/second/review_note.txt`; read it only with the final results).

- Whether any answer suffers from this: 30 staff-rule items stand under a text too long to repeat, so their record lacks it. Only 5 of
  those texts end by bringing in a list (senior 14.B(l)(b)). They were left alone, because the owner's marks and the locked test hold only for the
  exact wording. The other documents do not have the fault.
- Whether the intellectual property policy was ever approved: the date of Senate approval is blank in the printed text, and editor's notes were
  left in it. One definition (4.3) is marked for deletion, so it is set aside. The card label says the date is blank.
- Whether the search finds the rules of the new documents: the only questions on them are in the locked test, which must not be used for that.
- Which rule holds where the Act and the senior staff rules disagree. They differ on who appoints the Vice-Chancellor (Act, First Schedule 3(5);
  senior 16.A(b)(v)), on who appoints a dean and the vote that removes one (Act, Third Schedule 8(1) and 8(7); senior 15.A(b) and 15.A(f)). The Act
  on the website may be an older text. Reader must show both and say so, not choose.
- Which limit applies where the postgraduate regulations disagree with themselves: length of the abstract (60(h), 65), copies for examination
  (39.1, 62), students for each supervisor (24(g), 55). Staff inventions also have two systems: senior 11.A to 11.F and the intellectual property policy.
- Whether the 2017 staff rules, in effect from 2 January 2018, are still in force.
- The cut-off salary figures on junior pages 71 and 72 (2 clauses flagged `off_page`; do not use them).
- Whether any phone can run the 2B model. On the laptop it peaked at about 2 GB, so by our limit a phone needs more than 4 GB.
- Which limit applies where the rules disagree with themselves: senior 4.S and 9.C(g), 9.A(c) and 9.C(e);
  junior 4.P(b) and 9.C(g), 2.D(e) and 2.I(b); notice on probation, senior 17.A(b) and 2.L(b), junior 12.A(b) and 2.M(b);
  sleeping on duty, senior 3.F(i)(c) and 3.D(i)(iv)(6)(ii), junior 3.F(b) and 3.C(i)(vii). All five are in the drafted letter.
- Some correct salary figures: the senior salary tables (pages 96 to 101) have misprints in the PDF itself. No question uses them.
- How the web host copes with several visitors at once.
- Whether fine-tuning helps at all, and whether DeepSeek as manager helps the search. The final test answers both.

## Keep this file current

Update it whenever a stage changes, a check is run or the owner decides something. Replace old text; git keeps the history.
