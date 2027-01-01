# ATBU staff rules chatbot

A chatbot that explains Abubakar Tafawa Balewa University's staff Conditions of Service and policies, and shows the exact rule beside
every explanation. Three parts work together:

- **RAG**: our own search finds the real rules and shows them as sources.
- **Fine-tuning**: a small model trained to explain those rules, name the one it used, and say when they do not answer.
- **LangGraph with DeepSeek**: runs the online steps. DeepSeek decides what to search for; it never writes the explanation.

Without internet, the phone app uses the search and the fine-tuned model alone.

**Status (2027-01-01): search and explaining model trained, neither ready to release.** For 92.4% of 2,881 practice questions that AI wrote from the eight documents, the search finds every needed
rule in its first 8 (88.5% in its first 5); untrained it was 76.2%. The goal is 95%. Real questions may be harder. Two small models do this: one finds the rules, the other
puts the first 15 in a better order. Neither has been tried on a phone.
Eight documents are in the search. The six added last give 768 clauses (rules, definitions and some examples), checked against their pages by AI, not by a person.
Done: the two staff rules are split into 800 clauses, 150 test questions on them
and 100 on the other documents are locked, and two first models are trained and kept private. The one that is handed the rule (Reader) did much better on practice questions
than the one that answers from memory. Trained again on what the search returns, Reader has now
been compared with the same model untrained, on 245 practice questions (two runs): it points to the right rule for 172 and 176 of 206, against 145; it says the rules do not answer for
31 and 30 of the 39 questions where it should, against 9; but it gives every number of the right answer for only 33 and 32 of 59, against 51 for the untrained model, whose answers are about nine times longer.
These are automatic marks for the full-size model on questions AI wrote, with the needed rule put in when the search missed it. Nobody has judged whether the explanations are right.
Next: more training examples with dates, sums, tables and two-part answers. The plan is written; the training has not started.
Built: the DeepSeek and LangGraph part. With DeepSeek choosing, every needed rule is among the 8 shown for 961 of 1,000 practice questions, against 932 without it. It is not joined to the fine-tuned model yet. Not built: the web page and the phone app. Permission not given. Nothing released.
Next steps: [docs/HANDOFF.md](docs/HANDOFF.md).
This repository contains no ATBU text. The only thing online is a speed trial of the untrained models:
<https://huggingface.co/spaces/JBZABC/small-model-speed-trial>

## The question this project answers

What does each part add? Five versions are compared on locked tests:

| | Untrained | Fine-tuned |
|---|---|---|
| Answers from memory | A | B (Memory) |
| RAG, fixed steps | C | D (Reader): the phone without internet |
| RAG, with DeepSeek and LangGraph | not run | E (Reader): the web page, and the phone with internet |

The design, the locked decisions, the gates and the release bar are in [docs/PLAN.md](docs/PLAN.md); the picture is `docs/architecture.html`.

## Folders

| Folder | Holds |
|---|---|
| `trial/` | Early speed trial of the untrained models on a phone and a free web host |
| `data/` | Document manifest. PDFs and extracted text stay on the laptop |
| `src/` | `clauses.py` splits the PDFs into clauses; `review_page.py` makes the page for checking them by eye; `merge_checks.py` records the checks; `check_questions.py`, `question_page.py` and `lock_questions.py` do the same for the test questions and lock them; `check_training.py`, `build_training.py` and `sample_page.py` check, build and sample the training examples; `prepare_run.py` sets up one training run. `search.py` and `score_search.py` are the RAG part; `more_clauses.py`, `read_scans.py`, `compare_readings.py`, `scan_judge.py`, `scan_clauses.py` and `check_split.py` prepare the other documents. `phrasings.py` and `phrasings_full.py` make and judge the everyday phrasings. `steps.py` holds the fixed steps, `manager.py` calls DeepSeek, `graph.py` runs the online steps in LangGraph, `score_manager.py` judges them |
| `tests/` | Tests of the splitter and the checks, on invented rules |
| `notebooks/` | Colab training notebooks |
| `eval/` | Locked tests, saved answers, scoring |
| `web/`, `mobile/` | Web page and Android app (stage 11, empty for now) |
| `docs/` | Plan, picture of the design, handoff and trial figures |
| `.venv/`, `.tools/`, `.cache/`, `.tmp/`, `models/` | Python, downloads, temporary files and models. On this drive only, never in git |

## Set up

```powershell
. .\env.ps1    # optional: keeps downloads in this folder; edit the paths in .claude\settings.json first
uv python install 3.12.13 --no-bin --no-registry
uv venv --managed-python --python 3.12.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python.exe -m pytest
.venv\Scripts\hf.exe download BAAI/bge-small-en-v1.5 onnx/model.onnx tokenizer.json --revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a --local-dir models/bge-small-en-v1.5    # for the search
```

The search now uses two models trained on questions about ATBU's rules, which are kept private. Without them, set `MODEL = PLAIN_MODEL`, `WEIGHTS = (1, 1)` and `RERANKER = None` in `src/search.py`
to use the public model downloaded above.

The online version will need a DeepSeek key in the environment variable `DEEPSEEK_API_KEY`. DeepSeek charges by use. Never put the key in a file here.

## Limits

- Not an official ATBU service and not legal advice. Confirm every rule with the Registry.
- AI judges check the questions, examples and answers. The owner, who is not a Registry expert, checked part of the early work. No expert has.
- Online, the question, the chat and the rules found go to DeepSeek, which stores data in China and may keep it. We do not store questions.
- ATBU's documents belong to the University. They are not included here.
