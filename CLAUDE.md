# CLAUDE.md

Guidance for Claude Code in this repository.

ATBU staff rules chatbot. **RAG** (our own search) finds the rules, a **fine-tuned** small model (Reader, Qwen3.5-2B) explains them, and
**LangGraph** runs the online steps with **DeepSeek** as the manager of the search. We also measure what each part adds.
Design, locked decisions, gates, release bar: `docs/PLAN.md` (picture: `docs/architecture.html`).
Current state, next steps, what is waiting on the owner: `docs/HANDOFF.md`. Update it when any of those change.

**Current stage: 9 (retraining Reader; first run `reader9-2B-3407` finished on 2027-01-01; two seeds with one pass done, the third put off; two AI judges passed 306 number examples and the 40 test questions; the run with them, `numbers-2B-3407`, got 28 of the 40 right against 25 for the best older run, where 31 was needed: **not kept**; the plan "code does the sums" in `docs/PLAN.md` is agreed, all six steps are done: the run `sums-2B-3407` got 16 of 30 new sums right where 21 were needed, **not kept**; the older setup stays, with `reader9-2B-3408-epochs1` as the Reader in use, and Reader does no sums; its compact version, `models/atbu-reader-1-Q4_K_M.gguf`, holds all its limits and is kept). Stage 8 passed its gate: DeepSeek as manager shows every needed rule for 961 of 1,000 practice questions, the fixed steps for 932.** The trained search, a small re-ranker picked by the owner for the phone, and everyday phrasings (word search only) are in use:
every needed rule in the first 5 for 88.5% and first 8 for 92.4% of 2,881 practice questions (untrained 69.3% and 76.2%; gate 95%, not met). Stages 1 to 6 are done but for the phone trial and the untrained 2B with real search. Done: 800 staff-rule clauses, 768 more from six documents, 150 + 100 locked test questions
(`eval/test_lock.json`, `eval/test_lock_2.json`), first Memory (weak) and Reader (strong when handed the rule) runs. Start from "Start here next time" in the handoff.
The Registry is not being asked (owner, 2026-12-26). Ten PDFs from the ATBU website are in `data/raw/` (`data/manifest.csv`). None is
confirmed as in force and permission is pending. Never use the two drafts as rules.

## Rules that must not break

1. **Nothing from ATBU goes public without written permission.** No commit, push, upload, Space or
   Hub model containing ATBU text, or a model trained on it, until permission is recorded in
   `data/manifest.csv` and `docs/permission/`. Public vs downloadable model are separate permissions.
   One exception (owner, 2026-12-27): rule text and practice questions may go to the DeepSeek API, to build and test the manager;
   and rule text, to write the everyday phrasings (owner, 2026-12-30); and the declines among Reader's examples with the rules shown, to check them (owner, 2026-12-31).
   **Not the locked test** (ask the owner before the final run), not marks, not the draft policies.
2. **Never train on this laptop.** Training runs on Google Colab only. Running a finished compact
   model here for checks is fine.
3. **Lock each test before writing training examples for it.** Two tests, both locked: staff rules (150) and new documents (100).
   Never read, tune on or paraphrase a locked test. Each is run once, at the end. Tuning uses the separate practice set.
4. **The release bar and the gates in `docs/PLAN.md` are fixed.** Do not adjust them after seeing results.
5. **Every number, date and section in an answer must appear in its clause.** AI judges do the checking (owner, 2026-12-27):
   record it in `checked_by_ai`, never in `checked_by_person`, and say in every published result that AI checked it.
6. **Say which version of the rules.** `in_force` stays `unconfirmed` until an office confirms it.
7. **Report the compact (Q4_K_M) version's scores**, because that is what staff use.
8. **Do not store users' questions**, on web, phone or server: no log, no saved LangGraph state, no LangSmith tracing. DeepSeek may keep what
   it is sent. The question box must ask to leave out names and private details. The owner took the notice about DeepSeek off both pages (2027-01-02); the architecture chart still shows it as an outside service. Ask the owner about a notice before anything goes online.
9. **Only Reader writes explanations, and only from rules the search returned.** DeepSeek never writes one. No source, no explanation.
10. Never invent ATBU rules. Test text must be labelled as invented (see `trial/requests/`).

## Environment

`.venv` in this folder (Python 3.12.13), called by path from the project root. Pins in `requirements.txt`.

**Everything heavy stays on drive D, inside this folder.** Drive C is the owner's personal drive
(decided 2026-12-26). `.claude/settings.json` points uv, pip, Hugging Face and Gradio at `.cache/`;
in a plain PowerShell window run `. .\env.ps1` first. Models go in `models/`, throwaway environments
and test copies in `.tmp/`, never in the C: scratchpad. WSL is stored on C:, so keep model copies out of it.
The Hugging Face login stays in the user's profile on C: (tiny, shared with other projects).
Never install into system Python, conda `base`, `ds-general` or `drlca-rag`.

```powershell
.venv\Scripts\python.exe -m pytest                               # all checks
.venv\Scripts\python.exe -m pytest -k good_run                   # one check
.venv\Scripts\python.exe trial\summarise.py trial\results\<run>  # trial table
.venv\Scripts\python.exe src\clauses.py                                      # PDFs to clauses, with checks
.venv\Scripts\python.exe src\review_page.py                                  # page for the number check
.venv\Scripts\python.exe src\merge_checks.py my_checks.json                  # owner's marks into the clauses
.venv\Scripts\python.exe src\search.py "a question"                          # the rules the search finds
.venv\Scripts\python.exe src\score_search.py                                 # how often the untrained search finds them
.venv\Scripts\python.exe src\tune_search.py make|score|finish <run> ...      # training the search on Colab
.venv\Scripts\python.exe src\rerank.py make|score|fewer|finish ...            # the second step, which puts the first rules in a new order
.venv\Scripts\python.exe src\more_clauses.py                                 # the other documents to clauses
.venv\Scripts\python.exe src\scan_clauses.py                                 # the scanned ones, from the settled text
.venv\Scripts\python.exe src\check_split.py policy-ai                        # sheet for an AI to check them against the page
.venv\Scripts\python.exe src\read_scans.py policy-ip                         # first reading of a scan
.venv\Scripts\python.exe src\lock_questions.py question_checks.json          # owner's marks on the questions
.venv\Scripts\python.exe src\reader.py ask "a question"                       # offline: rules and Reader's explanation (src\graph.py: with DeepSeek)
.venv\Scripts\python.exe web\app.py                                         # the web page, on this laptop only: http://127.0.0.1:8100
```

## Clauses (`src/clauses.py`)

- Output goes to `data/processed/` (never in git). Rerunning resets `checked_by_person` to false.
- It must keep every word exactly once, and `pdftotext` must agree letter for letter. A disagreement is a
  finding, not noise: that is how text past the page edge was found.
- Read pages with the unlimited clip area. PyMuPDF otherwise drops off-page text silently.
- Do not use `off_page` clauses (junior salary tables, pages 71-72) until the Registry confirms them.
- `lead_in` holds the wording an item depends on. Give it to the model with the item. Skip `kind: heading`.
- Labels are kept as printed, including the documents' own numbering slips (`data/processed/check.md`).
- The owner's checks arrive as `my_checks.json` from `review.html`. `src/merge_checks.py` copies them into
  the clauses; the file is never in git. Rerunning `src/clauses.py` clears the checks.
- Tests use invented rules. Never paste ATBU text into code, tests or commit messages: the repo is public.

## Search, manager and graph

- `src/search.py` (BM25 plus our trained bge-small, `models/atbu-search-1`, merged by rank, meaning counting three times). It was trained on the practice
  questions, so never score it on them, nor run them through it to test the manager or Reader (use `first_found()` in `src/rerank.py`): its figure comes from `src/tune_search.py score search-2`. The re-ranker (`models/atbu-rerank-1`, reads the first 15 rules, about 1 second) learned from them too: its figure comes from
  `src/rerank.py fewer rerank-1`, and for trials on practice questions its fair scores are in `runs/rerank-1/scores-ettin-32m-trained.npz`, used with `first_few()`. `src/score_search.py --save <label>` scores the untrained one. Every change gets a before and after
  figure. Rule vectors are kept in `data/processed/vectors/`, named by a checksum of the model, its settings and the wording.
- A clause of the six new documents is searched only if `checked_by_ai` is true; any change to it, titles included, cancels the check. Run `check_split.py <doc> --few`.
- Everyday phrasings (`src/phrasings.py`, written by DeepSeek from the rule alone) are searched, never shown, never trained on. The figure of the whole search comes from `src/phrasings_full.py score phrasings-1`.
- Only `clause` and `table` records are shown. `heading`, `front`, `sample`, `off_page` and `doubtful` never are.
- For another embedding model, give `Embedder` its folder; check how that model pools and what it wants before a question.
- The laptop has 4 cores. Keep heavy work to 4 threads in all; more makes everything slower.
- `src/manager.py` calls DeepSeek; `src/graph.py` holds the LangGraph steps; `src/score_manager.py` judges them. The fixed steps (`src/steps.py`: search, cards, Reader, code check) must work
  alone: they are the offline phone app, and what the web uses when DeepSeek fails.
- `worked_out()` in `src/sums.py` finds dates and figures in an explanation that stand in neither the rules nor the question; `check()` in `src/steps.py` hides such an explanation. If the question holds a number or a date, it also leaves out "yes" or "no" (`no_verdict()`). Tune it on the training answers and the practice set only.
- `src/sums.py` does Reader's sums: (not in use since 2027-01-02, the run was not kept) Reader writes `{5 May + 4 weeks =`, code adds the result. It never guesses; a sum it cannot check hides the explanation. `write_answer()` for generating, `settle()` for what staff see. Any change needs its tests.
- The limits are in code, not in the prompt: at most 3 searches, 8 seconds, rule ids only, unknown ids thrown away, 3 to 8 rules to Reader.
- `src/reader.py` runs the compact Reader in llama.cpp (`.tools/`, fetched by `src/reader.py engine`), on this computer only, with the engine's log and prompt store off: keep them off. After any change to its prompt, settings or engine run
  `src/reader.py time compact-2B-3408` (13 minutes): it also compares the answers with those scored.
- `src/live_check.py run|sheets|mark` asks new questions through the whole system and has AI readers mark them blind; files in `data/processed/live_check/`. Its 60 questions have been used to choose: no fresh test, and never training examples.
- How the page looks and why: `docs/UI_DESIGN.md`; keep it in step. Names, photographs, the crest and pictures of ATBU pages stay in `web/private/`, never in git (`web/pictures.py` makes the pictures). The architecture figure is drawn by `web/chart.py`: change it there and run it; it writes the figure into `about.html` and makes the two PNG files.
- `web/app.py` serves the page in `web/static/` (plain HTML, CSS and JavaScript, nothing loaded from elsewhere). Keep it on 127.0.0.1 until the owner orders otherwise. Text from the server is put in as text, never as HTML. After a change look at it at phone width and run an accessibility check with an answer open.
- Reader gets the user's own words. The manager's rewording is for searching only.
- The key is in the user's environment as `DEEPSEEK_API_KEY`. Never print it, write it to a file, or put it in the web page or phone app.
- Never turn on DeepSeek's own web search. Record the model version with every result: the name `deepseek-flash` can move to a new model.
- Weekday mornings (07:00 to 11:00 in Nigeria) cost double. Run large batches at other times. Tests must not call the API.

## Test questions (`eval/private/`, never in git)

- `src/check_questions.py` checks the draft; `src/question_page.py` makes the owner's checking page. Run both after any edit.
- `held_out.txt` lists clauses that must never reach training, in both rule books, because most rules appear in both.
- Editing any question changes the page's stamp and hides the owner's marks. Do not edit while they are checking.
- `src/lock_questions.py question_checks.json` records the marks; `--lock` freezes the test. A mark holds only for the exact
  wording of the question, answer and clauses. Edit `test_questions.jsonl` directly: rebuilding it loses the marks.
- `judged.json` lists what the AI judge passed and which 35 the owner checks. Rules for a failed sample: `docs/PLAN.md`, Changes.
- Second test: `eval/private/second/`, checked by two AI judges and locked with `src/judge_questions.py`. Its lock also covers the wording of the
  rules it rests on, so do not change the split of the new documents without need.
- Once locked, do not open either test again until the final run, which must call `lock_questions.verify()` and `judge_questions.verify_second()` first.

## Training (`notebooks/`, Colab only)

- `run_on_colab.sh <notebook>` (from WSL) runs a notebook part by part on a free T4 and copies each save to `runs/`. Run it again to go on
  after an interruption. Notebooks write to `saved/` through `once()` and `pack()`, and train with `resume_from_checkpoint`.
- `run_alone_on_colab.sh <notebook> <run>` does the same for a weak internet line: the notebook goes on when the line drops. Use it for `tune_search` and
  `finish_search`, `rerank` and `finish_rerank`. Three machines were taken back about 20 minutes after the last live connection closed, so the script keeps one open. `train.ipynb` works with it to the end (2027-01-01). A copy that hangs is given up after 20 minutes and tried again.
- Real runs: `src/build_training.py` makes the sets, `src/prepare_run.py memory|reader 2B <seed>` fills `runs/<name>/`, then
  `run_on_colab.sh train <name>`. Runs are never overwritten. Free Colab gives one machine at a time.
- The Colab access pass lasts an hour. The CLI (0.8.1 or later) renews it by itself; `renew_colab_pass.py` can take back a machine the CLI has dropped. Do that before
  retraining anything. Update the CLI only when no run is going on. `src/plot_curves.py <runs>` draws the learning curves; `src/score_practice.py` gives rough practice scores.
- Stage 9 sets: `src/reader_sets.py make` (7 minutes), `judge` (DeepSeek reads the declines), `sift` (seconds), `declines` (60 to read); then
  `src/prepare_run.py reader9 2B <seed>` and `run_alone_on_colab.sh train reader9-2B-<seed>`. The run also saves the untrained model's answers.
- New examples for dates, sums, tables and two-part answers: `src/number_examples.py free|check|page`, files in `data/processed/train_numbers/` (never in `train_draft/`, or the next rebuild moves the practice set). They must rest on no rule that a locked test or a practice question needs.
  `questions.jsonl` there holds the 40 number questions, a test: never train on it, nor tune on it. They rest only on rules Reader was never trained on.
- The number examples: `src/judge_numbers.py make|mark|page` (two AI judges, then 30 for the owner), `src/number_sets.py make|judge|join`, `src/prepare_run.py numbers 2B <seed>`, `run_alone_on_colab.sh train numbers-2B-<seed>`.
  The 40 questions: `src/number_answers.py prepare|sheet|mark` around the notebook `answer`. Never show a reader the key in `.tmp/`. With a run that does its sums by code it asks 65 questions on two sheets (`src/sum_sets.py questions` makes the new 40 as Reader sees them).
- Sums done by code: `src/sum_examples.py aside|check|sheets|mark`, files in `data/processed/train_sums/`. `questions.jsonl` there is a test (40 questions, judged, frozen): never train or tune on it, never edit it. No sum example may rest on a rule in `aside.json`.
  `src/mark_sums.py` (with `src/find_sums.py`) puts the sums of the judged and the older examples between braces and marks comparisons: the `unmarked` files hold what it could not do.
  `src/vary_sums.py` makes new examples out of those by changing numbers, `src/spoil_sums.py` the spoiled copies; `src/sum_examples.py check|sheets|mark|page examples` has all four files judged. Judged 2027-01-02: 224 of 227 may be used (`passed()`). A rerun that changes a wording cancels its verdict.
  `src/sum_sets.py make|join` puts them into Reader's training set (`data/processed/train_search_sums/`). Sentences added after the judging are in `mended.json` (`sheets|mark mended`).
  `src/sum_tokens.py` hides the results of sums from learning and goes on after them; `train.ipynb` gets it and `src/sums.py` inside the run's config. `src/rehearse_sums.py make|score` is the rehearsal on invented rules (passed 2027-01-02): run it again after any change to these.
- The compact version: `src/compact.py prepare|join|score <run>` around the notebook `compact`. Its limits are in `docs/PLAN.md` and in `limits()`. Run it with room for 8,192 tokens: one practice prompt has 4,135.
- Two test runs at the same time need their own `--basetemp=.tmp/<name>`, or they break each other.
- `src/judge_training.py` has two AI judges check the examples for the new documents; `src/build_training.py` leaves out what they have not passed.
- `src/tune_search.py make <run>`, `run_alone_on_colab.sh tune_search <run>`, `src/tune_search.py score <run>` train and score the search model in 5 parts;
  `finish <run> <training> <new run>` and the notebook `finish_search` train the chosen setting on everything. Rules kept out for a locked test, and their close
  relatives (`relatives()`: half the words shared, 15 words in a row the same, or one introduces the other), are never used in it, not even as wrong examples.
- `src/prompts.py` holds the instructions to the model. Training, testing, web and phone must use those exact words.
- Examples a judge rejects go in `data/processed/train_draft/drop.json` with the reason. Never tune on the locked test.
- `prove_setup.ipynb` holds invented rules only. It must reach 20 of 20 before any ATBU training.
- Load with `use_exact_model_name=True`, or Unsloth swaps the repository and ignores the pinned revision.
- Take bf16 or fp16 from the loaded model's own weights. The free T4 has no bf16.
- Build prompts with `enable_thinking=False`; the training text must equal prompt + answer exactly.

## Trial

- `trial/requests/*.json` are the exact request bodies. The phone script and the web page both use
  them, so change them there only.
- `trial/run_trial.sh` runs in Termux: keep it plain `sh` with `curl`, no Python or jq.
- `trial/README.md` holds the pass limits; `trial/summarise.py` applies them. Keep the two in step.
- Model revisions and checksums are pinned in `run_trial.sh` and `space/app.py`. Update both together.
- `trial/space/deploy.py --yes` updates the **public** Space. Run it only when the owner asks.
- The GitHub repository is **public**. `docs/registry_letter.docx` stays out of it.

## Reuse from `D:\NGORAG` (read-only from here)

`scripts/ocrlib.py`, `src/load.py`, `src/chunk.py` on `main`; `mobile/` and `proto_agents/` (LangGraph with DeepSeek) on branch
`proto/langgraph-mobile` (read with `git show`, do not switch that repo's branch). Its chunker is
tuned to the Constitution and the Disability Act, so adapt it to ATBU's layout; do not copy it blindly.

## Known facts that affect the design

- Qwen3.5 needs `transformers` v5. Do not train it in 4-bit. Thinking mode stays off (`enable_thinking: false`).
- A signed-out web visitor gets 2 minutes of ZeroGPU time a day.
- The compact file runs on the ZeroGPU Space's processor, faster than the full-size model on its GPU, and
  uses no GPU time (`docs/trial_web_2026-12-26.md`). Always pass `-t`: the default thread count nearly froze it.
- The same file can give different answers on different processors. Test on each device type.
- Test phone: owner said "Android Spark 10" (taken to be a Tecno; exact model and memory not confirmed).
