# Plan and locked decisions

Approved 2026-12-26. Change a locked item only by adding a dated note under "Changes".

## Decisions

| Topic | Decision |
|---|---|
| Users | University staff; open to anyone |
| Method | Fine-tune and compare **Memory** (answers from what it learned) and **Reader** (is handed the clause) |
| Model | Qwen3.5-2B (Apache 2.0). Backup for weak phones: Qwen3.5-0.8B |
| Delivery | Web page and offline Android app, both from the start |
| Training | Google Colab only |
| Answer checking | ~~The project owner alone~~ An AI judge checks all 150; the owner checks 35 (see Changes) |
| Assumed | $0 budget, English only, no fixed deadline |

## Stages

1. **Set up.** Project, environment, early trial, letter to the Registry.
2. **Documents.** Owner obtains PDFs, the version in force, and written permission.
3. **Clauses.** One record per clause: document, version, staff group, chapter, section, page, exact text. Owner checks every number, date and amount against the PDF. Reuse `scripts/ocrlib.py`, `src/load.py`, `src/chunk.py` from `D:\NGORAG`.
4. **Questions.** Test set of 150, checked and locked **before** the 1,500 to 3,000 training examples are written.
5. **Train.** `notebooks/train_memory.ipynb`, `notebooks/train_reader.ipynb`; Unsloth LoRA in 16-bit, not 4-bit. Learn 20 examples perfectly first. Final setup repeated with 3 seeds. Export GGUF Q4_K_M.
6. **Compare** A, B, C, D using the compact phone version. Interpretations marked blind.
7. **Apps.** Gradio on ZeroGPU; Android from `mobile/` on branch `proto/langgraph-mobile` of `D:\NGORAG`, plus a llama.cpp engine.
8. **Release** with results, limits and a dated version.

### Test set (locked before training)

| Type | Count |
|---|---|
| Direct facts from clauses used in training, in new wording | 50 |
| Clauses deliberately kept out of training | 30 |
| Real-life situations needing interpretation | 30 |
| Not covered: it should say so | 30 |
| Follow-up conversations | 10 |

## Release bar (fixed before any result)

- At least 90% of the answerable questions correct
- At most 3 wrong numbers, amounts or section references in the whole test
- At least 27 of 30 "not covered" questions correctly declined
- Written permission on file; no accessibility errors (WCAG 2.2 AA, axe)

If D does not beat C, publish that and ship whichever passes. If none passes, the app only shows matching clauses.

## Facts checked at the source, 2026-12-26

| Fact | Source |
|---|---|
| 2B Q4_K_M is 1,280,835,840 bytes; 0.8B is 532,517,120 bytes; both Apache 2.0 | Hugging Face API, `unsloth/Qwen3.5-2B-GGUF` and `-0.8B-GGUF`; revisions pinned in `trial/run_trial.sh` |
| 4-bit training not recommended; needs transformers v5; 16-bit LoRA uses about 5 GB (2B) or 3 GB (0.8B), vendor's figures | <https://unsloth.ai/docs/models/qwen3.5/fine-tune> |
| The compact file runs on the free web host without its GPU | `docs/trial_web_2026-12-26.md` |
| Visitors get 2 minutes of GPU a day signed out, 5 with a free account | <https://huggingface.co/docs/hub/spaces-zerogpu> |

## Not confirmed

- Whether the staff rules on the ATBU website are still in force. Both say they took effect on 2 January 2018 (`data/manifest.csv`, downloaded 2026-12-26). Only the Registry can confirm this and any later changes.
- Whether the AI policy was approved, and what replaced the 2021-2025 ICT policy. The Advancement and Commercialization policies are marked as drafts.
- No sexual harassment, or training and staff development, policy was found on the website's policy pages. Its "Research and Innovation Policy" button had no file of its own.
- Whether the ATBU Act was amended in 2019. The page refused access (403).

## Changes

- 2026-12-26: Stage 2 documents came from the ATBU website (10 PDFs), not from the Registry. Written permission and the version in force are still needed.
- 2026-12-26: The two staff rules were split into 800 clauses (537 senior, 263 junior; `src/clauses.py`, 213 pages). Every word is kept once. A second program read the same letters on every page but three; on those, the PDF has text past the page edge. The owner's check against the PDF has not been done. The other documents are not split yet.
- 2026-12-26: The letter to the Registry now also asks for the salary figures cut off in the junior rules (pages 71 and 72) and the salary tables now in use. Current state is kept in `docs/HANDOFF.md`.
- 2026-12-26: The owner checked numbers against the PDF: 91 tables (2 cut off at the page edge, so not confirmed) and a random 40 of the 354 ordinary clauses that hold numbers. No mistakes found. This replaces "checks every number" in stage 3; the other 314 rest on the sample and on the second program's reading.
- 2026-12-26: The 150 test questions were drafted from the two staff rules (counts as planned; 98 of the 800 clauses are kept out of training). They stay on the laptop. The owner has not checked them and they are not locked. The letter to the Registry now also asks about three places where the rules disagree with themselves and about misprints in the senior salary tables.
- 2026-12-26: **Who checks the test answers.** At the owner's decision an AI judge (a different model from the drafter, same maker) checked all 150. It caught 36 of 36 planted mistakes. The owner checks 35: 15 that were corrected or flagged and 20 drawn at random from the other 135. If any of those 20 turns out wrong, the owner checks 40 more; if any of those is wrong too, all the rest. With 20 of 20 right, up to 14% of the 135 could still be wrong (95% limit). Published results must say who checked what.
- 2026-12-26: **The Registry is not being asked.** The owner decided not to send the letter. Training does not wait for it. The documents stay marked `unconfirmed` and `pending`, so every answer must still give the version of the rules and say it is not official. Making ATBU text or a model trained on it public needs the owner's explicit order at that time; the release bar's "written permission on file" has not been changed.
- 2026-12-26: The owner chose to keep this repository and the speed trial page public.
- 2026-12-26: The owner marked all 35 correct, so the random 20 passed. A second AI judge agreed on all 35. The test was then locked, before any training example was written.
