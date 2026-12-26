# ATBU staff rules chatbot

A small language model, fine-tuned to explain Abubakar Tafawa Balewa University's staff
Conditions of Service and policies, with the exact clause shown beside every explanation.

**Status (2026-12-26): Stage 5, training. The two staff rules are split into 800 clauses; the owner compared the tables and a random 40 other clauses with the PDF and found no mistakes. The 150 test questions are locked: an AI judge checked all of them and the owner 35. They are kept private until the final run. Two first models are trained and kept private: Memory answers weakly on practice questions, Reader much better when handed the rule. The untrained model has not been compared yet, so this does not show that training helped. Permission not yet given. Nothing released.**
Next steps: [docs/HANDOFF.md](docs/HANDOFF.md).
This repository contains no ATBU text. The only thing online is a speed trial of the untrained models:
<https://huggingface.co/spaces/JBZABC/small-model-speed-trial>

## The question this project answers

What does fine-tuning add? Four versions of the same small model are compared on one locked test:

| | Untrained | Fine-tuned |
|---|---|---|
| Answers from memory | A | B (Memory) |
| Is given the clause | C | D (Reader) |

The plan, the locked decisions and the release bar are in [docs/PLAN.md](docs/PLAN.md).

## Folders

| Folder | Holds |
|---|---|
| `trial/` | Early speed trial of the untrained models on a phone and a free web host |
| `data/` | Document manifest. PDFs and extracted text stay on the laptop |
| `src/` | `clauses.py` splits the PDFs into clauses; `review_page.py` makes the page for checking them by eye; `merge_checks.py` records the checks; `check_questions.py`, `question_page.py` and `lock_questions.py` do the same for the test questions and lock them; `check_training.py`, `build_training.py` and `sample_page.py` check, build and sample the training examples; `prepare_run.py` sets up one training run |
| `tests/` | Tests of the splitter and the checks, on invented rules |
| `notebooks/` | Colab training notebooks (Stage 5) |
| `eval/` | Locked test, saved answers, scoring (Stage 4 onwards) |
| `web/`, `mobile/` | Web page and Android app (Stage 7) |
| `docs/` | Plan, handoff and trial figures |
| `.venv/`, `.tools/`, `.cache/`, `.tmp/`, `models/` | Python, downloads, temporary files and models. On this drive only, never in git |

## Set up

```powershell
. .\env.ps1    # optional: keeps downloads in this folder; edit the paths in .claude\settings.json first
uv python install 3.12.13 --no-bin --no-registry
uv venv --managed-python --python 3.12.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python.exe -m pytest
```

## Limits

- Not an official ATBU service and not legal advice. Confirm every rule with the Registry.
- Answers will be checked by one person who is not a Registry expert, unless a reviewer is named.
- ATBU's documents belong to the University. They are not included here.
