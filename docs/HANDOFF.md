# Handoff

Last updated 2027-01-02. Read this first, then `CLAUDE.md` (rules) and `docs/PLAN.md` (design, gates and release bar).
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
| 3. First training runs | The setup is proven: 20 of 20 invented examples word for word on a free T4, also in the compact version (0 of 20 before). First Memory run done (2B, seed 3407, 8 passes): weak, see below. First Reader run done (3 passes): much stronger. A Memory run with 3 passes was started and is left unfinished on purpose: Memory gets no more training. These first runs were never compared with the untrained model; the stage 9 runs are |
| 4. Search (RAG) | **Built and trained; the gate is 95% and it is not met.** On 2,881 practice questions about all eight documents, every needed rule is in the first 5 for 88.5% and the first 8 for 92.4% (without the everyday phrasings 85.8% and 90.0%; without the re-ranker too 80.6% and 86.3%; before any training 69.3% and 76.2%). The untrained 2B has answered the 245 practice questions with the rules the search returns, needed rules put in where it missed them (stage 9); without that help it has not been run |
| 5. More documents | **Done.** Six documents give 768 new clauses (`src/more_clauses.py`, `src/scan_clauses.py`), all compared with their pages by AI checkers and all in the search. The four scans were read twice and an AI judge settled the differences. No person has checked them. `src/prompts.py` names all eight documents |
| 6. Second locked test | **Locked on 2026-12-27** (`eval/test_lock_2.json`): 100 questions on the six new documents, 98 rules used, 50 rules kept out of training. Two AI judges passed every question; no person has checked it. Nobody opens it again until the final run |
| 7. New examples and search tuning | **Done on 2026-12-30.** In use on the laptop: the trained search, the small re-ranker (`models/atbu-search-1`, `models/atbu-rerank-1`) and the everyday phrasings, in word search only. All 1,344 examples for the six new documents are judged by two AI judges: 3,032 of 3,196 examples are in use. |
| 8. DeepSeek manager and LangGraph | **Written and judged on 2026-12-30; it passes its gate** (961 of 1,000 against 932 for the fixed steps; 3.1 s typical): `src/steps.py` (fixed steps, cards, code check), `src/manager.py` (DeepSeek), `src/graph.py` (LangGraph), `src/score_manager.py` (the gate). **Reader is connected since 2027-01-02** (`src/reader.py`); `src/graph.py --cards` shows the cards alone |
| 9. Retrain Reader | **First run finished on 2027-01-01** (`runs/reader9-2B-3407`, 2B, 2 passes, seed 3407). Against the untrained model on 245 practice questions: right rule 171 against 145 of 206, declines when it should 32 against 9 of 39, every number 33 against 51 of 59. Practice error lower after the first pass (0.380) than after the second (0.396), so by the rule fixed beforehand the 3 seeds get **one pass**. Seeds 3407 and 3408 done and close together; 3409 put off. **2027-01-02: a run with 306 judged number examples (`numbers-2B-3407`) kept the practice limits but got 28 of the 40 number questions right, against 21 and 25 for the two older runs; 31 was needed, so it is not kept.** The older setup stays. **The run where code does the sums (`sums-2B-3407`) keeps the practice limits but got 16 of 30 new sums right, where 21 were needed and the best older run also has 16: not kept either.** **The compact version of `reader9-2B-3408-epochs1` is made and holds all its limits: it is the Reader in use, `models/atbu-reader-1-Q4_K_M.gguf`.** `src/reader_sets.py` built the sets: 3,186 examples for training, 245 for practice, 1 in 6 a decline |
| 10 to 12. Final test, web and phone, release | Not started |

On GitHub: the work since the combined design is on the branch `rag-langgraph`, last pushed on 2027-01-02 at the owner's order (with the plan for the missing numbers and its tool; the 24 examples themselves stay on the laptop) and not merged
into `main`. Every commit was checked first for ATBU text, test questions and keys: only document titles were found. Pushing needs the
owner's order each time.

Online: this repository, and a [speed trial](https://huggingface.co/spaces/JBZABC/small-model-speed-trial) of the
untrained models with invented rules. Neither holds ATBU text.

## Waiting on the project owner

1. **Online or on the phone?** On 2027-01-02 the owner asked about a free web host beside the phone app. Advice given: online as the main way in, the phone alone for those without internet. A longer speed test with invented rules on the public test page was offered; not ordered yet. **Done on 2027-01-02:** the owner read the 30 examples with sums and marked all right.
2. Reading the 30 examples (`data/processed/train_numbers/thirty.html`) is **no longer urgent**: the run that used them is not kept. It is needed again only if the examples are used in another run.

On 2027-01-02 the owner said to go on with all steps: the AI judges, the training, and a report and a commit after each stage. Pushing to GitHub still needs the owner's order.

On 2026-12-31 the owner allowed DeepSeek to check the roughly 950 declines among Reader's examples, with the rules shown beside them.

On 2026-12-29 the owner picked the smaller re-ranker, because the phone app is the final product, and left the larger one out. The plan allows going on to
stage 8 under 95% once the everyday phrasings have been tried too, or if the owner decides to skip them.

Later:

1. **Phone trial** (`trial/README.md`), with the phone's exact model and memory. Nobody else can run it.
2. **Before the final test:** may the locked test questions be sent to DeepSeek? The online version cannot be tested on them otherwise.
3. **Before the web page is used by anyone else:** where the server runs. Phones with internet need it too.
4. **Before anything with ATBU text goes public:** the owner's order. The rule about written permission stands. The owner pointed out on
   2026-12-26 that the PDFs are already free to download; free to download may not mean free to republish, and wrong or outdated answers
   could harm staff. Approving the design did not change this.
5. **Colab sign-in**, only if it has expired.

## Start here next time

State on 2027-01-01: stages 7 and 8 are finished and pushed; Reader was connected to the graph on 2027-01-02. **Reader's first stage 9 run is finished**; every file is whole on the laptop (checksums compared) and the Colab machine is released.
**Where step 3 stands on 2027-01-02: 224 examples with sums are judged and ready** (`marked.jsonl` 96, `older_marked.jsonl` 41, `new_sums.jsonl` 58 of 60, `new_none.jsonl` 29 of 30; `passed()` in `src/sum_examples.py` gives them). All were made by program: `src/mark_sums.py` with `src/find_sums.py`, then `src/vary_sums.py`. **Do not run these again without need:** the verdicts hold for the exact wording. The two `unmarked` files hold 5 and 6 that could not be marked, `older_out.json` the 5 that had to leave the training set. What was found out before:
- Of the 130 judged sums, 29 rest on rules set aside for the new test and drop out; 101 are left. None of the 101 rests on a close relative of those rules either.
- Older examples and the number examples of the other two sorts: a rough search (a number or a month in the answer that stands in neither the question nor its rules, or a note of the writer's own sum) flags 144 of 3,300. 14 are practice questions: leave those alone. Many of the other 130 are false alarms ("one", a roman numeral); a guess from one reading is about 60 real sums, not counted.
- About 9 of these older sums rest on the rules set aside or their close relatives. They should leave the training set, or the new test is less fair. The step that joins the sets has to take them out, and has to put the rewritten ones in the place of the old.
- There are enough free rules for about 60 new sums, but few speak of a majority: only one names it, a few more have "two thirds" or "more than 50%".
- For the training notebook (steps 4 and 5), a thought not tested: cut the text into tokens at the "=" and the closing brace, as happens when Reader stops for a sum. Otherwise a token such as "}," may join what code writes and what Reader writes. The result and the closing brace are the part that is shown and not learned.
- Helpers, not in git and not needed: `.tmp/step3/` (`cache.py` saves the rules and their relatives in 18 seconds, `look.py` lists the 101, `older.py` the flagged ones, `rules.py` and `full.py` show free rules).

**First thing to do:** the speed of Reader where staff will use it: the phone trial (`trial/README.md`; its room of 4,096 tokens is too small for Reader, 8,192 is needed), and a web host with long prompts and several users, if the owner orders it. On the laptop it is connected and timed. "Code does the sums" is finished and **not kept** (2027-01-02, `docs/PLAN.md`): do not train it again.
1. **Done:** an explanation with a worked-out figure is hidden and the cards are shown with a fixed line (`worked_out()` in `src/sums.py`, `check()` in `src/steps.py`). It helps a little: of the sum answers still shown 10 of 17 are right, against 16 of 30 without it.
2. **Done:** when the question holds a number or a date, "yes" or "no" and what is concluded from it are left out, and a line asks the person to compare with the rule (`no_verdict()` in `src/steps.py`). On the 30 sums a plain wrong answer is now shown for 1 instead of 14, and a plain right one for 2 instead of 16.
3. Both sets of number questions (40 and 40) have been used to choose. A new choice between models needs new questions.
4. **Done:** the compact version is made and kept (`docs/PLAN.md`, last entry; `src/compact.py prepare|join|score`, `notebooks/compact.ipynb`). It points to the right rule for 173 of 206 against 176 for the full one, and declines 6 that it should answer against 2. Give the engine room for 8,192 tokens: the longest practice prompt has 4,135.
5. **Speed.** Laptop: typical 17 seconds on practice questions, about 22 with 8 rules, longest 46 (Colab's 2 processor cores: 41, longest 111). Reading the rules takes most of it. Fewer or shorter rules for Reader would help; that changes its answers, so it needs a new score. Seed 3409 is still put off.

Before starting: plug the laptop in, and close programs that are not needed. On 2026-12-31 Claude Code stopped the copying job because the laptop was low on memory, while the training itself went on. Started from an ordinary WSL window, the job does not depend on Claude Code.

**The checkpoints of a Reader run.** `reader9-2B-3407` is finished. For the one-pass runs, look in `runs/<run>/` to see how far each got:

| File there | What is done | What the same line does next |
|---|---|---|
| Only `config.json`, `train.jsonl`, `practice.jsonl` | Sets checked and sent | Starts from the beginning |
| `untrained_answers.json` | The untrained model has answered the 245 practice questions | Skips that and trains |
| `checkpoint.tar` | Part of the training; replaced every 100 steps. `tar tf` shows the step in the folder's name | Goes on from that step, on a new machine if need be |
| `history.json`, `adapter.tar` | Training is finished | Only the practice answers are left |
| `practice_answers.json` | Everything | Nothing: compare the two sets of answers, then release the machine |

To go on, in WSL from the project folder: `bash notebooks/run_alone_on_colab.sh train <run>`. Do not run `src/prepare_run.py` again and do not change files in that folder. The script finds the old machine if it still runs, or
takes a new one and sends the saves back. A file ending in `.new` is a copy that was cut off: ignore it. `run-*.log` can lag behind: on 2026-12-31 it stood still for minutes while the GPU was at work (`nvidia-smi` through `colab console`).
At the end: `colab stop -s atbu-<run in small letters>` (the script prints the line), and see that `colab sessions` is empty.

1. **The next phase: stage 9, retraining Reader.**
   1. **Stage 7 is finished.** The phrasings are in `data/processed/phrasings/` and used by word search (`PHRASINGS` in `src/search.py`; False turns them off). If a rule or the writer's instructions change, the search stops and says so: run
      `src/phrasings.py make` and `check` again.
   2. **Stage 9, Reader on what the search really returns** (`docs/PLAN.md`, Changes, 2026-12-30). The declines are filtered and read. The first run (2 passes, 2 examples at a time, up to 3,072 tokens: longer examples left out) is finished and compared with the untrained model. One pass with seeds 3407 and 3408 is finished too; 3409 is put off. Seed 3407 with one pass, against the same seed with two: practice error 0.377 (0.396); right rule 172 (171) of 206; declines when it should 31 (32) of 39; declines when it should not 6 (5) of 206; every number 33 (33) of 59; a number the rules lack 5 (6) of 245. No real difference. For each of the others: `src/prepare_run.py reader9 2B <seed> epochs=1`, copy `untrained_answers.json` from `runs/reader9-2B-3407/` into the new folder (same model, same questions, no chance in the answers, so it is not made again), then `run_alone_on_colab.sh train reader9-2B-<seed>-epochs1`. Mark each with `src/score_practice.py runs/<run>`. Read points 5 and 6 and the known faults below first. Rules for its training sets come from `final_orders()` in `src/phrasings_full.py` (run `phrasings-1`, setting `words`),
      never from the live search, which has seen the questions. The manager's own choices for 1,000 questions are in `runs/manager/`. Do not run `src/score_manager.py gate` again: it was run once. `second` was not needed.
   3. **The phone trial** also has to time the re-ranker: 15 readings a question, typically about 1 second on the laptop, 2.2 at the slowest seen (over the limit of 2), unknown on a phone. The number (`READ_AGAIN` in `src/search.py`) can change, with a new score from
      `src/rerank.py fewer rerank-1`. The makers' compact version (32 MB) was no faster here and changed the order (least agreement 0.84 on 5 questions), so it is not used; other compact versions were not tried.
2. **The search in use:** `src/search.py` with `models/atbu-search-1` and meaning search counting three times. The way back is one line, written there. Its honest figure
   is the 5-part one from `src/tune_search.py score search-2`, and with the re-ranker from `src/rerank.py fewer rerank-1`. The re-ranker reads the first 15 rules; `RERANKER = None` turns it off. `src/score_search.py` scores the untrained model on purpose, because the one in use learned from those questions.
3. **To train the search again** (new rules or new questions): `src/tune_search.py make <run>`, `run_alone_on_colab.sh tune_search <run>`, `score <run>`,
   `finish <run> <training> <new run>`, `run_alone_on_colab.sh finish_search <new run>`. Unpack `search_model.tar` into a new folder in `models/`, check it against
   its `sample.npz`, then change `MODEL` in `src/search.py`. Release the machine and see that `colab sessions` is empty: a stop can fail on a weak line.
4. **Do not rerun `src/judge_training.py make`:** it would deal new sheets, and it refuses while verdicts exist. The answer keys are only in
   `.tmp/train_judge_key_*.json`: do not clear `.tmp/`, and never show the keys to a judge.
5. **Before Reader is retrained (stage 9):** the Memory and Reader sets have not been checked for close relatives of locked-test rules in the stricter sense now used
   for the search (`relatives()` in `src/tune_search.py`).
   **And the search and the re-ranker in use have seen the practice questions:** without the re-ranker, on those it learned from it finds every needed rule in the first 8 for 93.6%, against an honest 86.3%. Any trial that
   runs practice or training questions through the search (the untrained 2B, the manager, Reader's new training sets) must take the rules from `first_found()` in
   `src/rerank.py`, which uses the model that left out each question's part, then `first_few()` with the scores in `runs/rerank-1/scores-ettin-32m-trained.npz` (made the same way), or from the untrained model.
6. **Still open from stage 4:** the untrained 2B on the practice questions with real search (version C) without the needed rules put in: `train.ipynb` without the training part. With them put in it is done (`untrained_answers.json`).
   Do it once the search is settled. It writes no "Source:" line; `even_marks` in `src/score_practice.py` marks it all the same.

Known faults to fix when Reader is retrained (stage 9): it asks "senior or junior?" when the rule already says (4 of 109), probably because
`clarify` examples show the rule for one staff group only; all its declining examples showed exactly 2 rules, so it may have learned
"2 rules means decline". Compare runs only when they share the same practice file (`data_sha256` in `config.json`).

## Good to know

- Training runs: `src/build_training.py`, `src/prepare_run.py memory|reader 2B <seed>`, then in WSL
  `bash notebooks/run_on_colab.sh train <name>`. Every save is copied to `runs/<name>/`. After an interruption, run the same line again.
  Free Colab gives one machine at a time.
- **If `run_alone_on_colab.sh` stops saving, look at drive D before blaming the internet.** On 2026-12-29 WSL lost sight of it half way ("No such device") for at least 15 minutes, while the
  machine worked on. The files were fetched into WSL's own `/tmp` and copied over; checksums matched. Later the same evening WSL saw the drive again without help. The script now stops
  and says so; that new check has not met a real case yet.
- **On a weak internet line use `run_alone_on_colab.sh`.** The notebook goes on without us and the laptop looks in with short calls. On 2026-12-29 the old script hung for an
  hour when the line dropped, and Colab took back three machines, each about 20 minutes after the last live connection to the notebook had closed, even while it was
  training and the CLI's keep-alive was working. The cause is not confirmed: it fits all three losses. The script now keeps a connection open, and the next long run
  (31 minutes) ended well; another went on for about an hour with its machine.
- Setting up a machine takes about 8 minutes. Training took 40 minutes for Memory (8 passes) and 59 for Reader (3 passes).
- A training longer than an hour used to lose its machine, and one frozen copy cost 25 minutes. Both are fixed in `run_on_colab.sh`;
  neither fix has been through a run longer than an hour. If the CLI drops a machine that `colab sessions` still lists, take it back
  with `notebooks/renew_colab_pass.py` instead of training again. "Nothing copied after part 00" is normal: there is nothing to copy yet.
- **The Colab CLI is 0.8.1 since 2027-01-02** (0.6.0 before; the list of packages from before is in WSL, `~/.config/colab-cli/packages-before-0.8.1.txt`). It renews the pass by itself. It warns at each command that there is no OS keyring: harmless, it uses the old login file. **Do not point it at keyring's "null" backend to silence that: it would then delete the login file.**
  It no longer sends a keep-alive signal to Colab, so the open connection of `run_alone_on_colab.sh` is all there is: whether that holds a machine for hours is not known yet, so watch the next long run.
  Tried on a T4 with an invented notebook the same day: start, send, run, fetch and release work; a spoiled, expired pass was renewed by the CLI; `renew_colab_pass.py` took back a dropped machine with its files. `run_on_colab.sh` was not tried with it.
- **Copying is the slow part on a weak line.** The 40 pieces of the compact file (32 MB each) landed between 13:47 and 15:44. A piece that is not through in 4 minutes starts again from nothing; smaller pieces would lose less.
- **Only on this laptop, with no backup:** `runs/` (trained models), `models/atbu-reader-1-Q4_K_M.gguf`, `models/atbu-search-1` and `models/atbu-rerank-1` (the two in use; also in `runs/search-2-final` and `runs/rerank-1-final`), `data/processed/` (clauses, examples and the owner's marks) and
  `eval/private/` (both locked tests, with the judges' sheets and answers). They hold ATBU text, so they cannot go on GitHub.
- The new examples are `d` (postgraduate, AI), `e` (Act, ICT) and `f` (intellectual property, ethics) in `data/processed/train_draft/`. The sets as they were
  before, with 1,777 examples, are in `data/processed/train_staff_only_2026-12-26/`; the older search figures (79.1%, 77.1%) belong to those.
  The first runs keep their own copies. The writers' lists of rules that contradict each other are summed up under "Not known".
- Do not rerun `src/clauses.py` without need: it clears the checks. To put them back, run
  `src/merge_checks.py data/processed/my_checks.json`; it refuses if any wording changed.

If a new document's text or split changes, its AI check no longer counts and `src/search.py` leaves the clause out until `src/check_split.py`
has been run again. `src/more_clauses.py` and `src/scan_clauses.py` can be rerun freely. The two drafts must not be used.

## What has been checked

| Check | Result |
|---|---|
| DeepSeek connection, 2026-12-27 (list of models only; no ATBU text sent) | Key accepted; a deliberately wrong key refused. Model behind `deepseek-flash`: DeepSeek-V4.1-Flash-1214 |
| `pytest`, 2027-01-02 | 469 passed, in two halves side by side. On 2027-01-01: 186 passed, run in four parts (parts run side by side each need their own `--basetemp`, or they delete each other's files). `tests/test_lock.py` fails if it runs after `tests/test_training.py` in the same command: `src/sample_page.py` changes a list that `src/question_page.py` shares. An old fault, not fixed |
| **Reader's first stage 9 run, 2027-01-01** (`src/score_practice.py runs/reader9-2B-3407`; 245 practice questions, rules as the search returns them, needed rules put in if missed; full-size model, not the compact one) | Untrained / trained: points to the right rule 145 / 171 of 206 (gained 43, lost 17); gives every number 51 / 33 of 59; a number the rules lack 17 / 6 of 245; declines when it should 9 / 32 of 39; declines when it should not 6 / 5 of 206; cut off at 256 tokens 89 / 0. The 26 answers without every number, read by the assistant only: 7 are false alarms of the marking ("one" or "two" in our wording), 8 right but leaving something out, 11 with a wrong fact, wrong reasoning or a wrong decline. Weak spots seen: sums and dates, promotion tables (wrong table or wrong line), leaving out the second half of an answer. It never asked back; no practice question wants that, so asking is untested. Whether the explanations are right has not been judged. One seed |
| **Reader on the laptop, 2027-01-02** (`src/reader.py time compact-2B-3408`; 49 practice questions, `runs/compact-2B-3408/laptop_cpu.json`) | Typical 17 s, nine in ten within 28, longest 46, on battery. The same rules, or a decline too, as Colab's processor for 47 of 49, as the graphics card for 48 of 49 |
| **The compact Reader, 2027-01-02** (`src/compact.py score compact-2B-3408`; 245 practice questions; limits fixed before the file was made) | All eight limits kept. Full / compact: right rule 176 / 173 of 206; declines when it should 30 / 30 of 39, when it should not 2 / 6 of 206; a number the rules lack 6 / 4 of 245; every number 32 / 31 of 59; cut off 0 / 0. Processor against graphics card: the same rules, or a decline too, for 48 of 49. Practice questions, one seed, marks by program |
| **The 40 number questions, 2027-01-02** (`src/number_answers.py mark numbers-answers-1`; two blind AI readers, full-size models, not the compact ones) | Right by both readers: one pass seed 3407 21, seed 3408 25, with the number examples 28 of 40. Sums 5, 5, 7 of 15; tables 6, 9, 9 of 10; two parts 10, 11, 12 of 15. Each reader caught 20 of 20 spoiled answers; they agree on all 130. No person has read them |
| Two AI judges on the 309 number examples and the 40 questions, 2027-01-02 (`src/judge_numbers.py`; six new Sonnet 5.6 agents) | 20 of 20 spoiled copies caught on every sheet; 3 examples taken out, no question. Same model family as the writer |
| `pytest`, 2027-01-02 | 341 passed, in four parts |
| The calculator, 2027-01-02 (`tests/test_sums.py`; `.tmp/sums_vs_judged.py` and `.tmp/sums_by_hand.py`, not kept in git) | Agrees with all 130 judged answers that hold a sum and with a second date library on 20,000 random dates |
| **Reader with one pass, seeds 3407 and 3408, 2027-01-01** (`src/score_practice.py runs/reader9-2B-3407-epochs1 runs/reader9-2B-3408-epochs1`; same questions and cautions as above) | Untrained / 3407 / 3408: points to the right rule 145 / 172 / 176 of 206; gives every number 51 / 33 / 32 of 59; a number the rules lack 17 / 5 / 6 of 245; declines when it should 9 / 31 / 30 of 39; declines when it should not 6 / 6 / 2 of 206. Practice error 0.377 and 0.376 |
| **Search trained on our questions, 2026-12-29** (`src/tune_search.py score search-2`; 2,881 questions, 1,533 rules, 5 parts) | Every needed rule in the first 5 / first 8: untrained 69.3% / 76.2%, **chosen setting 80.6% / 86.3%** (one wrong rule beside each right one, 3 passes, meaning counting three times). At 8 by document: staff rules 89.1%, postgraduate 87.6%, ICT 85.0%, ethics 82.4%, Act 81.8%, AI 80.6%, intellectual property 73.8%. Untrained larger models at best 83.1% (Qwen3-Embedding-0.6B). Chosen from 12 settings by a rule fixed beforehand, on the same questions, which flatters it a little. About 1 of the 10 points at 8 comes from the new merge alone (untrained with it: 77.3%). Gain at 8: 10.1 points, 95% interval 8.6 to 11.6 (questions resampled by rule; `.tmp/noise.py`, not kept in git). One seed; AI wrote the questions from the rules and AI judges checked them. Close relatives of a question's rules were kept out of the training that scored it (`relatives()`); within one batch a near copy can still act as a wrong example |
| **Re-ranker trial, 2026-12-29** (`src/rerank.py score rerank-1`; same 2,881 questions and 5 parts, first 50 rules put in a new order) | Every needed rule in the first 5 / first 8, against 80.6% / 86.3% for the search alone. New order alone, then merged with the search's: small as it is 79.5% / 83.7%, 83.3% / 88.2%; **small trained by us 86.2% / 90.0%, 87.2% / 91.3%**; larger as it is 85.8% / 89.4%, 85.6% / 90.7%; larger trained: not run, left out by the owner. At 8 by document for the best so far: staff rules 93.4%, postgraduate 93.0%, Act 88.8%, ICT 88.2%, AI 88.0%, ethics 85.5%, intellectual property 81.9%. No order can pass 97.2%. One seed; same questions and cautions as above. A `reviewer` agent recomputed the four untrained rows and the search alone, and found no training list with a rule, or a close relative of one, from the part it was scored on; the trained rows came later and were only counted a second way by the assistant. It advised a review by another model family before publishing the code; that has not been done |
| **Fewer rules for the re-ranker, 2026-12-29** (`src/rerank.py fewer rerank-1`; small trained model, merged; rule fixed beforehand) | At 5 / 8: none 80.6% / 86.3%; 10 rules 85.0% / 88.3%; **15 rules 85.8% / 90.0% (in use)**; 20 86.5% / 90.6%; 30 86.8% / 91.0%; 50 87.2% / 91.3%. Typical time on the laptop with 2 threads, one rule at a time: 15 rules 0.9 s (16 questions), 20 1.1 s, 30 1.4 s, 40 2.2 s, 50 2.75 s (`.tmp/speed3.py`, `.tmp/speed2.py`, not kept in git; timed with the untrained file, the same size). The number was chosen on the same questions, which flatters it a little. A `reviewer` agent recomputed all the shares and found the live search gives the same order as the scored one on 12 questions |
| The re-ranker in use, 2026-12-29 (`runs/rerank-1-final`) | Trained on all 2,862 questions allowed in training. The exported file agrees with the model on 40 questions of 15 rules (largest gap in a score 0.00001), and the laptop with Colab on the same 40: same order in all. There, typical 1.07 s, slowest 2.17 s. 129 MB. No honest score of its own: it has seen the practice questions |
| The eight everyday questions again, with the re-ranker, 2026-12-29 | Judged by the assistant only: for being watched on the campus network a monitoring rule is now 5th (10th without the re-ranker); the five that worked still do; still nothing for paternity leave or changing a supervisor. 0.4 to 1.1 s each. **Corrected on 2026-12-30:** the search did have the rule on changing a supervisor (postgraduate 59(b)(iv)), in 2nd place; it was overlooked. With the phrasings it is 1st, and the monitoring rule is 1st too |
| **Everyday phrasings, full run, 2026-12-30** (`src/phrasings_full.py score phrasings-1`; search and re-ranker trained again in the 5 parts; 2,881 questions; the rule was fixed beforehand) | Every needed rule in the first 5 / first 8: without 85.8% / 90.0%, **word search only 88.5% / 92.4% (in use)**, meaning search only 87.6% / 91.4%, both 89.2% / 92.2%. Gain at 8 for the one in use 2.40 points, 95% interval 1.67 to 3.16. At 8 by document: staff rules 94.1%, postgraduate 94.2%, AI 90.7%, ethics 90.6%, ICT 88.9%, Act 88.8%, intellectual property 86.2%. The laptop gives the same order as Colab for every question checked, and the live word search the same as the scored one for all 2,881. One seed. No independent review of this run |
| **Manager's gate, 2026-12-30** (`src/score_manager.py gate`, run once with frozen instructions; `deepseek-flash`, by DeepSeek's price page DeepSeek-V4.1-Flash-1214) | 1,000 practice questions, none resting on a rule, or a close relative of one, used for the 200 the instructions were worked on. Every needed rule in the first 8: **manager 961, fixed steps 932**; in the first 5: 955 against 889. 29 won, 0 lost; +2.9 points, 95% interval 1.9 to 4.1. Staff rules 446 against 442 of 456, the others 515 against 490 of 544. It picks 2 rules on average; its picks alone hold every needed rule for 933. Searched again 10 times, asked "senior or junior?" 34 times, fell back to the fixed steps 9 times (7 too slow, 2 no line). Its own searches used the untrained model. Counted twice by the assistant, not reviewed by anyone else |
| Manager's time and cost, 2026-12-30 (`src/score_manager.py time`, 50 questions one by one, laptop) | Cards after 3.1 s typically, 7.2 s at the slowest; within 8 s for 50 of 50. About $0.44 for 1,000 questions at the low price, worked out from the tokens, not from a bill |
| Manager and graph, first live try, 2026-12-30 (`src/graph.py`, six everyday questions, real search) | Judged by the assistant only. 1.9 to 4.6 s each, one call each, no fallback. It picked the rule on changes to a registration for changing a supervisor (the search alone has it 2nd); picked nothing for paternity leave; asked "senior or junior?" for casual leave, but also, without need, for who owns an app. No figure yet on practice questions |
| **Everyday phrasings, first look, 2026-12-30** (`src/phrasings.py look`; search alone, no re-ranker; the bar was 1 point more among the first 15) | DeepSeek (`deepseek-flash`) wrote 7,665 for 1,533 rules, 7,589 kept (76 had a number that is not in the rule), about $0.30. The assistant read 50 at random: none clearly not answered by its rule, 3 or 4 loose; no second reader. Every needed rule in the first 8 / 15: trained search 86.3% / 92.6%, with phrasings in the word search 89.8% / 94.6%. Untrained 77.3% / 84.7%; words 81.7% / 88.0%, meaning 82.6% / 90.2%, both 84.1% / 90.8%. So all three settings go on to the full run |
| Where the questions still missed fail, 2026-12-30 (counted from `runs/rerank-1`, the search in use, 15 rules read again; a one-off count, not kept as a script) | 287 of 2,881 missed at 8. All needed rules among the 15 the re-ranker reads: 74. All by place 50 but not by 15: 132. Not all by 50: 81. Questions needing one rule 93.1% right at 8, two or more 73.1% |
| What is still missed, search without the re-ranker | All needed rules in the first 20 for 94.3%, 50 for 97.2%, 100 for 98.4%. At 8: questions needing one rule 89.8% (2,435), two rules 69.8% (414), three or more 34.4% (32) |
| The model in use, 2026-12-29 (`runs/search-2-final`) | Trained on all 2,862 questions allowed in training. The exported file agrees with the model on 4,414 texts (least agreement 0.9999998); the laptop agrees with Colab on all 442 sample texts (least agreement 0.9999999, checked by the reviewer). 134 MB. No honest score of its own: it has seen the practice questions |
| Eight everyday questions typed into the new search, 2026-12-29 | Judged by the assistant only: a right rule among the first 4 for casual leave, who owns an app, ChatGPT, the Vice-Chancellor and research on patients; not for paternity leave (no rule found with that word), changing a supervisor, or being watched on the campus network. 20 to 150 ms each on the laptop |
| Judges on the Act, ICT, intellectual property and ethics examples, 2026-12-29 (four new Sonnet 5.6 judges, same instructions) | None was stopped by the safety filter this time. Caught 21, 21, 22 and 22 of 22 spoiled copies. With sheet d, 16 examples were taken out. Same model family as the writers |
| Search on 1,443 single questions from the training examples, 2026-12-27 (`src/score_search.py --save bge-small-plurals`) | Every needed rule in the top 5: words 73.6%, meaning 75.3%, both 79.1%. AI wrote the questions from the rules and they need only 618 of 765 rules, so real staff may do worse. A reviewer re-ran the first version (79.5%) and got the same figures |
| Postgraduate regulations and AI policy, 2026-12-27 (`src/more_clauses.py`) | Every word kept once; a second program reads the same letters and numbers on all 94 pages. Not in the text: the organogram picture on page 7 and two blank mark sheets on pages 35 and 36, whose percentages repeat section 41 |
| Search on 2,091 practice questions, all eight documents, 2026-12-27 (`src/score_search.py --all --save all-documents-judged-d`) | Every needed rule in the first 5: all 74.6%; single questions on the staff rules 77.0% (1,440), the postgraduate regulations 74.0% (296), the AI policy 51.5% (97, so a rough figure). AI wrote the questions, told to avoid the rule's own words in at least 4 of 10 |
| Search models compared, 2026-12-27 (`src/tune_search.py score search-pilot`; 1,658 staff questions, all eight documents searched, word search merged in) | Every needed rule in the first 5: bge-small as it was 76.5%, EmbeddingGemma 2 76.8%, Qwen3-Embedding-0.6B 80.8%. **bge-small trained by us 81.8%, and 83.1% with one wrong rule given beside each right one** (88.2% in the first 8, 94.9% in the first 20; meaning alone 84.0% in the first 5). Each question was scored by a model that trained on neither its rules nor near copies of them. One seed; trained and tested on questions by the same kind of writer |
| Two AI judges on the postgraduate and AI examples, 2026-12-27 (`src/judge_training.py`; Sonnet 5.6; sheet d, 521 real items) | Each caught 21 of 22 spoiled copies; both missed the same one, a covered question shown as not covered. Each rejected 4 real items; the 6 rejected by either were taken out. A judge on sheet f caught 20 of 22 and was thrown out. Writers Opus 5.6, so the same model family |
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

- What a reviewer from another model family would say of the search code and its figures. The `reviewer` agent advises one before results are published; not done.
- How fast the search and the re-ranker are on a phone, and whether they fit beside Reader.
- How the second test does with a judge from another model family. The reviewer advises that before results are published; it would mean sending
  the locked test to an outside service, so ask the owner. One held-out question may be easier than it looks, because a rule that may be
  used in training says much the same (`eval/private/second/review_note.txt`; read it only with the final results).

- Whether any answer suffers from this: 30 staff-rule items stand under a text too long to repeat, so their record lacks it. Only 5 of
  those texts end by bringing in a list (senior 14.B(l)(b)). They were left alone, because the owner's marks and the locked test hold only for the
  exact wording. The other documents do not have the fault.
- Whether the intellectual property policy was ever approved: the date of Senate approval is blank in the printed text, and editor's notes were
  left in it. One definition (4.3) is marked for deletion, so it is set aside. The card label says the date is blank.
- Whether older "not covered" examples still hold now that six documents were added. `src/build_training.py` leaves out each one that two judges have
  not passed again, so 151 are in use.
- Which rule holds where the Act and the senior staff rules disagree. They differ on who appoints the Vice-Chancellor (Act, First Schedule 3(5);
  senior 16.A(b)(v)), on who appoints a dean and the vote that removes one (Act, Third Schedule 8(1) and 8(7); senior 15.A(b) and 15.A(f)). The Act
  on the website may be an older text. Reader must show both and say so, not choose.
- Which rule applies where the postgraduate regulations disagree with themselves: length of the abstract (60(h), 65) and its copies (44, 65), copies for
  examination (39.1, 62), bound copies (42, 64), students for each supervisor (24(g), 55), a final average under 3.00 (46, 52(e)), who approves a
  change between full and part time (51, 59(b)), oral for the project report (26(a), 36(a)), pass mark for Ph.D. courses (23(a)), start date after an
  upgrade to Ph.D. (16(f), 17(m), 17(o)). In the intellectual property policy, who decides on spin-offs (10.23, 12.9). The examples give both rules.
  Staff inventions also have two systems: senior 11.A to 11.F and the intellectual property policy.
- Whether the 2017 staff rules, in effect from 2 January 2018, are still in force.
- The cut-off salary figures on junior pages 71 and 72 (2 clauses flagged `off_page`; do not use them).
- Whether any phone can run the 2B model. On the laptop it peaked at about 2 GB, so by our limit a phone needs more than 4 GB.
- Which limit applies where the rules disagree with themselves: senior 4.S and 9.C(g), 9.A(c) and 9.C(e);
  junior 4.P(b) and 9.C(g), 2.D(e) and 2.I(b); notice on probation, senior 17.A(b) and 2.L(b), junior 12.A(b) and 2.M(b);
  sleeping on duty, senior 3.F(i)(c) and 3.D(i)(iv)(6)(ii), junior 3.F(b) and 3.C(i)(vii). All five are in the drafted letter.
- Some correct salary figures: the senior salary tables (pages 96 to 101) have misprints in the PDF itself. No question uses them.
- How the web host copes with several visitors at once.
- Whether fine-tuning helps at all, and whether the manager's better choice of rules gives better answers. The final test answers both.

## Keep this file current

Update it whenever a stage changes, a check is run or the owner decides something. Replace old text; git keeps the history.
