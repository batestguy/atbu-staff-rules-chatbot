# CLAUDE.md

Guidance for Claude Code in this repository.

ATBU staff rules chatbot: fine-tune a small model (Qwen3.5-2B) to explain university staff rules,
and measure what the fine-tuning adds. Plan, locked decisions, release bar: `docs/PLAN.md`.
Current state, next steps, what is waiting on the owner: `docs/HANDOFF.md`. Update it when any of those change.

**Current stage: 3 finished (owner checked 89 tables and a random 40 clauses, no mistakes). Stage 4 finished: the 150 test questions are locked (`eval/test_lock.json`); the training examples passed the owner's check. Now in stage 5: first Memory (weak) and Reader (strong) runs are done; start from "Start here next time" in the handoff. The Registry is not being asked (owner, 2026-12-26).** Ten PDFs from the ATBU website are in `data/raw/` (`data/manifest.csv`). None is confirmed
as in force and permission is pending, so work on them stays on this laptop. Never use the two drafts as rules.

## Rules that must not break

1. **Nothing from ATBU goes public without written permission.** No commit, push, upload, Space or
   Hub model containing ATBU text, or a model trained on it, until permission is recorded in
   `data/manifest.csv` and `docs/permission/`. Public vs downloadable model are separate permissions.
2. **Never train on this laptop.** Training runs on Google Colab only. Running a finished compact
   model here for checks is fine.
3. **Lock the test before writing training examples.** Never read, tune on or paraphrase the locked
   test. It is run once, at the end. Tuning uses the separate practice set.
4. **The release bar in `docs/PLAN.md` is fixed.** Do not adjust it after seeing results.
5. **Every number, date and section in an answer must appear in its clause.** Owner checks extracted
   numbers against the PDF; mark anything unchecked as unchecked.
6. **Say which version of the rules.** `in_force` stays `unconfirmed` until an office confirms it.
7. **Report the compact (Q4_K_M) version's scores**, because that is what staff use.
8. **Do not store users' questions**, on web or phone.
9. Never invent ATBU rules. Test text must be labelled as invented (see `trial/requests/`).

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
.venv\Scripts\python.exe src\lock_questions.py question_checks.json          # owner's marks on the questions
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

## Test questions (`eval/private/`, never in git)

- `src/check_questions.py` checks the draft; `src/question_page.py` makes the owner's checking page. Run both after any edit.
- `held_out.txt` lists clauses that must never reach training, in both rule books, because most rules appear in both.
- Editing any question changes the page's stamp and hides the owner's marks. Do not edit while they are checking.
- `src/lock_questions.py question_checks.json` records the marks; `--lock` freezes the test. A mark holds only for the exact
  wording of the question, answer and clauses. Edit `test_questions.jsonl` directly: rebuilding it loses the marks.
- `judged.json` lists what the AI judge passed and which 35 the owner checks. Rules for a failed sample: `docs/PLAN.md`, Changes.
- Once locked, do not open the file again until the final run, which must call `lock_questions.verify()` first.

## Training (`notebooks/`, Colab only)

- `run_on_colab.sh <notebook>` (from WSL) runs a notebook part by part on a free T4 and copies each save to `runs/`. Run it again to go on
  after an interruption. Notebooks write to `saved/` through `once()` and `pack()`, and train with `resume_from_checkpoint`.
- Real runs: `src/build_training.py` makes the sets, `src/prepare_run.py memory|reader 2B <seed>` fills `runs/<name>/`, then
  `run_on_colab.sh train <name>`. Runs are never overwritten. Free Colab gives one machine at a time.
- The Colab access pass dies after an hour; `renew_colab_pass.py` renews it and can take back a machine the CLI has dropped. Do that before
  retraining anything. `src/plot_curves.py <runs>` draws the learning curves; `src/score_practice.py` gives rough practice scores.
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

`scripts/ocrlib.py`, `src/load.py`, `src/chunk.py` on `main`; `mobile/` on branch
`proto/langgraph-mobile` (read with `git show`, do not switch that repo's branch). Its chunker is
tuned to the Constitution and the Disability Act, so adapt it to ATBU's layout; do not copy it blindly.

## Known facts that affect the design

- Qwen3.5 needs `transformers` v5. Do not train it in 4-bit. Thinking mode stays off (`enable_thinking: false`).
- A signed-out web visitor gets 2 minutes of ZeroGPU time a day.
- The compact file runs on the ZeroGPU Space's processor, faster than the full-size model on its GPU, and
  uses no GPU time (`docs/trial_web_2026-12-26.md`). Always pass `-t`: the default thread count nearly froze it.
- The same file can give different answers on different processors. Test on each device type.
- Test phone: owner said "Android Spark 10" (taken to be a Tecno; exact model and memory not confirmed).
