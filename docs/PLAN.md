# Plan and locked decisions

First approved 2026-12-26. Rewritten 2026-12-27, when the owner approved the design below. The release bar and the first test did not
change. Change a locked item only by adding a dated note under "Changes".

## The design

**RAG finds the rules. The fine-tuned model explains them. LangGraph runs the online steps, with DeepSeek as the manager.**
Picture: `docs/architecture.html`.

```mermaid
flowchart TD
  U["Staff member asks<br>web, or phone with internet"] --> M
  subgraph LG["LangGraph runs these steps"]
    M["DeepSeek, the manager<br>understands the question and the chat"]
    M -->|unclear| Q["Asks back: senior or junior?"]
    subgraph RAG["RAG: finds the rules"]
      L[("Rule library")] --> S["Our search<br>by words and by meaning"]
      C["Source cards, shown first"]
    end
    M -->|searches| S
    S -->|rules found, may search again| M
    M -->|picks the rules| C
    C -->|same rules| R["Fine-tuned Reader<br>writes the explanation"]
    R --> K["Code check<br>is the named source one we showed?"]
  end
  Q --> U
  K -->|yes| Y["Explanation and sources"]
  K -->|no| N["Sources only, explanation hidden"]
```

Without internet the phone follows fixed steps with no DeepSeek and no LangGraph: question, search, source cards, Reader, code check.
The web page uses the same fixed steps when DeepSeek is down or slow.

| Part | What it does | What it must never do |
|---|---|---|
| **RAG** (`src/search.py`) | Word search and meaning search, merged by rank. Its rules appear as cards: exact words, document, section, page, status, link to ATBU's own PDF | Show a rule from a draft policy, or one still in doubt |
| **Fine-tuning** (Reader, Qwen3.5-2B) | Teaches the model to read the rules it is given, explain them, name the one it used, and decline when none answers | Answer from memory. An answer without a source is not shown |
| **DeepSeek** (manager, online only) | Turns the question and the chat into searches, searches again if needed, asks "senior or junior?", picks the rules | Write any part of the explanation, add a rule the search did not return, or use the internet |
| **LangGraph** (`src/graph.py`) | Holds the steps, the limits and the way back to the fixed steps | Store chats. State stays in memory and goes when the chat ends. Tracing to LangSmith stays off |
| **Code check** | Hides the explanation if its source was not shown. Marks a number found in neither the rule nor the question: "worked out by the assistant, check the rule" | Be skipped, online or offline |

Limits on the manager, enforced by code and not by asking it nicely:

- At most 3 searches a question. After 8 seconds, or on any error, the fixed steps take over.
- It answers with rule ids only. Ids that the search did not return are thrown away.
- Reader always gets 3 to 8 rules, topped up from the search if the manager picks fewer, because that is what it is trained on.
- Reader is given the staff member's own words. The manager's rewording is used for searching only.
- The key is read from `DEEPSEEK_API_KEY` on the server. It is never in the repository, a log, the web page or the phone app.

## Decisions

| Topic | Decision |
|---|---|
| Users | University staff; open to anyone |
| Method | RAG and fine-tuning together (Reader). Memory (answers from what it learned) stays only as a comparison, with no more training |
| Model | Qwen3.5-2B (Apache 2.0). Backup for weak phones: Qwen3.5-0.8B |
| Manager | DeepSeek (`deepseek-flash`) through LangGraph. Part of the final product online, not an optional extra (owner, 2026-12-27) |
| Delivery | Web page and Android app. A phone with internet goes through our server; without internet it runs everything on the phone |
| Training | Google Colab only |
| Documents | As many as possible: the two staff rules and six more (stage 5). The two draft policies stay out |
| Checking | AI judges instead of the owner from 2026-12-27. The owner is asked only when there is no other way |
| Money | No fixed budget. DeepSeek is paid for by use (see "Facts checked"); everything else is free |
| Assumed | English only, no fixed deadline |

### What may be sent to DeepSeek

| Material | Allowed? |
|---|---|
| ATBU rule text and practice questions, to build and test the manager | Yes (owner, 2026-12-27) |
| ATBU rule text, for DeepSeek to write the everyday phrasings | Yes (owner, 2026-12-30) |
| Questions, chats and the rules found, when staff use the finished product | Part of the approved design. The app must say so before the first question, and ask people not to type names or private details |
| The locked test questions | **Not asked yet.** The final test of the online version needs it. Ask the owner first |
| Anything else: marks, reviews, personal details, the draft policies | No |

This is not permission to publish. Putting ATBU text, or a model trained on it, where the public can reach it still needs the owner's order.

## Stages

1. **Set up.** Done, except the phone trial.
2. **Staff rules and first test.** Done: 800 clauses; 150 test questions locked.
3. **First training runs.** Done: Memory (weak) and Reader (strong when handed the rule). Both were trained before the search existed.
4. **Search on the staff rules.** `src/search.py`: BM25 over text, titles and `lead_in`, plus `BAAI/bge-small-en-v1.5` (MIT; our Android
   code already runs it), merged with reciprocal rank fusion. `google/embeddinggemma-2` and `Qwen3-Embedding-0.6B` are yardsticks; switch
   only for a gain of at least 3 points. `src/score_search.py` gives the share of questions with every needed rule shown at 3, 5 and 8 rules.
   Then the **untrained** 2B answers the practice questions with real search, to show early whether fine-tuning adds anything.
5. **More documents**, listed below.
6. **Second locked test, before any new training example.** 100 questions on the new documents: 40 direct, 20 on clauses kept out of training,
   15 situations, 5 follow-ups, 20 not covered. Two fresh AI judges, then the lock. The first 150 are not touched.
7. **Training examples and search tuning.** 1,000 to 1,500 new examples through the existing checker, judges and `drop.json`. bge-small is
   fine-tuned on Colab with question and rule pairs, and scored on rules it never trained on (5 parts, near-identical senior and junior rules in
   the same part). Kept only if it beats the original. If search is still short, in order: 8 rules instead of 5; everyday phrasings stored
   with each rule; a small re-ranking model.
8. **Manager.** `src/graph.py` (LangGraph) and `src/manager.py` (DeepSeek), on the practice questions, against the fixed steps.
   It comes before Reader is retrained, so Reader can be tried on the rules that the manager really picks.
   Ideas to reuse: `proto_agents/` on branch `proto/langgraph-mobile` of `D:\NGORAG`.
9. **Retrain Reader on what search really returns.** 3 to 8 rules in random order, for answers and declines alike, so the count gives nothing
   away. About 1 in 4 examples lacks the right rule and must decline; a near-identical rule from the other book does not count as "missing".
   `clarify` examples show the rules for both staff groups. Clauses kept out for either test never appear. Practice runs first (2 passes,
   seed 3407), then the chosen setup with 3 seeds. Export GGUF Q4_K_M.
10. **Final test, once.** Versions below.
11. **Web and phone.** `web/`: Gradio over the LangGraph steps, on this laptop only until the owner orders otherwise. `mobile/`: copied from
    `proto/langgraph-mobile`, plus a llama.cpp engine; talks to our server when online, runs the fixed steps in airplane mode.
12. **Release** with results, limits and a dated version, after the owner's order.

### Documents to add (stage 5)

| Document | Pages | Work | Label on every card |
|---|---|---|---|
| Postgraduate regulations 2025 | 79 | has text | mainly about students |
| AI policy | 15 | has text | Senate approval not shown |
| Research ethics 2022 | 40 | scan | none |
| Intellectual property 2022 | 62 | scan | date of Senate approval left blank |
| ICT policy 2021-2025 | 27 | mostly scan | printed period has ended |
| ATBU Act | 28 | scan | later amendments not checked |

Every card also says "not confirmed as in force". Scans are read twice, by RapidOCR and by Claude looking at the page image; a fresh judge
that sees the page settles differences. Clauses still in doubt are marked and never used for answers. New documents go to new files, so
the checks on the staff rules are not cleared. AI checks go in `checked_by_ai`; `checked_by_person` stays false.

### Versions compared in the final test

All use the compact (Q4_K_M) model, because that is what staff get.

| | Untrained | Fine-tuned |
|---|---|---|
| Answers from memory | A | B (Memory, 8 passes, overtrained; results must say so) |
| RAG, fixed steps | C | D (Reader): the phone without internet |
| RAG, with DeepSeek and LangGraph | not run | E (Reader): the web page, and the phone with internet |

C against D shows what fine-tuning adds. D against E shows what DeepSeek adds. C and D are also run with the right rule handed over, which
separates search mistakes from reading mistakes. The second test uses C, D and E only, since Memory never learned those documents.
Two AI judges mark the answers without knowing which version wrote them.

### First test set (150, locked 2026-12-26)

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

## Gates, fixed 2026-12-27 before any result

| Gate | Pass mark |
|---|---|
| Search, before Reader is retrained | every needed rule shown for at least 95% of practice questions. If all the steps in stage 7 fall short, go on and report the ceiling |
| AI judges | each catches at least 95% of planted mistakes, or its marks are thrown out |
| Items the two judges disagree on | training: dropped. Test: rewritten and judged again before locking |
| First test (150), searching the staff rules only | the release bar above, unchanged, for D and for E separately |
| Second test (100), searching everything | at least 72 of 80 answerable right, at most 2 wrong numbers, at least 18 of 20 declined, for D and for E separately |
| Effect of adding documents | the first test's 120 answerable questions, rerun with everything, lose at most 3 |
| Manager, on practice questions | shows every needed rule for no fewer questions than the fixed steps do, and the cards appear within 8 seconds for at least 90% |

- All documents ship only if the second test and the "adding documents" gate pass too. If only the first test passes, the staff-rules version ships.
- D and E are judged apart. If E fails and D passes, the owner is told before anything ships; DeepSeek is not quietly dropped or kept.
- If neither passes, the app shows the matching rules with no explanation, as before.

## Facts checked at the source, 2026-12-26

| Fact | Source |
|---|---|
| 2B Q4_K_M is 1,280,835,840 bytes; 0.8B is 532,517,120 bytes; both Apache 2.0 | Hugging Face API, `unsloth/Qwen3.5-2B-GGUF` and `-0.8B-GGUF`; revisions pinned in `trial/run_trial.sh` |
| 4-bit training not recommended; needs transformers v5; 16-bit LoRA uses about 5 GB (2B) or 3 GB (0.8B), vendor's figures | <https://unsloth.ai/docs/models/qwen3.5/fine-tune> |
| The compact file runs on the free web host without its GPU | `docs/trial_web_2026-12-26.md` |
| Visitors get 2 minutes of GPU a day signed out, 5 with a free account | <https://huggingface.co/docs/hub/spaces-zerogpu> |

## Facts checked at the source, 2026-12-27

| Fact | Source |
|---|---|
| The DeepSeek key works from this laptop; a deliberately wrong key is refused (401) | `GET https://api.deepseek.com/models` |
| `deepseek-flash` is served by DeepSeek-V4.1-Flash-1214. Per million tokens (word pieces): input $0.15, output $0.60; double at peak hours, 01:00-04:00 and 06:00-10:00 UTC on weekdays (07:00 to 11:00 is a working morning in Nigeria) | <https://api-docs.deepseek.com/quick_start/pricing> |
| Our estimate, not measured: about $1 for 1,000 questions, $2 at peak, taking 2 calls of 2,500 tokens in and 150 out per question | The prices above |
| DeepSeek stores personal data in China, keeps it "as long as necessary", and may use it to train its models; users have a right to opt out | [Privacy policy](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html), 10 February 2026. Whether paid API traffic is treated differently was not established |

## What the design rests on

- Measured 2026-12-27 (`src/score_search.py --save bge-small-plurals`; figures in `data/processed/search_scores/`, not in git), on all 1,443
  single questions among the kept training examples, not only the 120 set aside for practice. Every needed rule in the top 5: words alone
  73.6%, meaning alone 75.3%, both merged 79.1%; both at 8 rules 84.5%, at 20 rules 92.3%. For 215 follow-up chats, both merged: 21.4%
  from the last message, 76.7% from all of them. A first version that did not match plurals gave 73.8% for words (the planning figure,
  reproduced) and 79.5% merged. AI wrote these questions from the rules, so they flatter the search, and they need only 618 of the 765 rules.
- Reader names the right rule in 103 of 109 practice questions when handed it (`src/score_practice.py runs/reader-2B-3407`).
- [RAFT](https://arxiv.org/html/2403.10131v2): training a 7B model to answer from retrieved text mixed with wrong text beat fine-tuning plus
  search on all 5 datasets, though not significantly on PubMed.
- [Ovadia et al.](https://arxiv.org/html/2312.05934v3): training facts into a model and then adding search did not beat search alone on new
  facts. So search is not added to Memory.
- Not tested: whether DeepSeek as manager improves the search at all. Stage 8 measures it.

## Not confirmed

- Whether the staff rules on the ATBU website are still in force. Both say they took effect on 2 January 2018 (`data/manifest.csv`, downloaded 2026-12-26). Only the Registry can confirm this and any later changes.
- Whether the AI policy was approved, and what replaced the 2021-2025 ICT policy. The Advancement and Commercialization policies are marked as drafts.
- No sexual harassment, or training and staff development, policy was found on the website's policy pages. Its "Research and Innovation Policy" button had no file of its own.
- Whether the ATBU Act was amended in 2019. The page refused access (403).
- Where the server for the web page and for phones with internet will run, and how it copes with several people at once.
- Whether DeepSeek will change the model behind the name `deepseek-flash`. Results hold only for the version noted with them.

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
- 2026-12-27: **RAG and fine-tuning are combined, with DeepSeek and LangGraph built in.** The owner approved the design at the top of this file. DeepSeek manages the search online; the fine-tuned Reader writes every explanation. It replaces "Method", "Delivery" and "Stages" as first written, and adds version E. Notes dated before today use the old stage numbers.
- 2026-12-27: **Sending text to DeepSeek.** The owner allowed ATBU rule text and practice questions to be sent, to build and test the manager. This is an exception to "nothing from ATBU is uploaded". It does not cover the locked test, and it is not permission to publish.
- 2026-12-27: **AI checks replace the owner's checks** from now on, at the owner's decision. Judges from one maker can share blind spots, so every published result must say that AI did the checking. Checks the owner already did stay recorded as theirs.
- 2026-12-27: The owner asked for as many documents as possible. Six are added; the two marked as drafts stay out. The gates above and the second test were fixed before any new result.
- 2026-12-27: Memory gets no more training. The paused run `memory-2B-3407-epochs3` is left unfinished; no Colab machine was on.
- 2026-12-27: The project is no longer free to run: DeepSeek is charged by use.
- 2026-12-27: Work on stage 5 began while stage 4 was still open, at the owner's request to add the remaining documents. Stage 6 still comes before any new training example.
- 2026-12-27: What the search gate is measured on, made exact before any tuning: all the kept training examples that need a rule, singles and chats (searched with all the user's messages), at the number of rules Reader will be shown. Once the search is trained on such questions, each one is scored by a version that did not train on it or on a near copy of its rules (the 5 parts in stage 7). The 95% is unchanged.
- 2026-12-27: The intellectual property policy gets a label, "date of Senate approval left blank", because its printed text still has a blank there. A clause of a new document is shown only after an AI checker that caught at least 95% of planted mistakes has compared it with its page.
- 2026-12-27: The second test (100 questions, new documents) was locked before any training example for those documents was written. Two AI judges passed every question; no person checked it. In rounds 2 and 3 the judges were told that the words a right answer must contain are an aid to the final marking, which goes by meaning. The lock also covers the wording of the rules, so a later change to a rule in the test is noticed.
- 2026-12-27: **Practice questions for the new documents count only when two AI judges have passed them** (`src/judge_training.py`). The older "not covered" examples need this again, because a new document may cover them. The set for the search gate is therefore 2,091 questions today and grows as sheets are judged; every figure must name its set.
- 2026-12-27: Qwen3-Embedding-0.6B beat bge-small by more than the 3 points set for a switch (80.8% against 76.5%), but bge-small trained by us did better (83.1%) and is far smaller, so bge-small stays. First trials, staff questions only.
- 2026-12-29: **How the search setting will be chosen, fixed before the run that counts was scored.** Three trainings (3 passes; 3 passes with one near wrong rule beside each right one; 6 passes with one) times four ways to merge (word and meaning search equal; meaning counting twice; meaning counting three times; meaning alone) make 12 settings. The highest share of questions with every needed rule in the first 8 wins; the figure at 5 is reported beside it. If several are within 1 point of the best, the simplest of them is taken: fewer passes first, then no wrong rules, then the equal merge, then meaning alone, then counting twice, then three times. The setting is chosen on the same questions it is scored on, which flatters the winner a little; every report must say so. The gate stays 95%.
- 2026-12-29: The judging of the Act, ICT, intellectual property and ethics questions is started again once, with the same instructions, at the owner's decision. If the safety filter stops the judges again, those questions are left out and the search goes on without them.
- 2026-12-29: **"Near copy" made stricter, before the run that counts.** A review found that 15% of the practice questions had a close relative of their rule in the training of the model that scored them (it saw no sign that this raised the figures). Two rules now stay in the same part if they share half their words (was 60%), have 15 words in a row the same, or one introduces the other. The same meaning decides which rules may be used as wrong examples. Questions whose rule is that close to a rule kept out for a locked test are scored but no longer trained on.
- 2026-12-29: **Search setting chosen by that rule: 3 passes with one wrong rule beside each right one, meaning search counting three times.** 86.3% at 8 rules and 80.6% at 5 on 2,881 practice questions (untrained 76.2% and 69.3%). The best of the 12 was 6 passes with the same merge, 86.6%, so within 1 point. The gate of 95% is not met and is not changed. The trained model is in use on the laptop.
- 2026-12-29: **The re-ranker is tried before the everyday phrasings, at the owner's order.** Stage 7 lists them the other way round; the reason is that every needed rule is already among the first 50 for 97.2% of the practice questions. Stage 7 is not finished until both have been tried, unless the owner decides otherwise.
- 2026-12-29: **How the re-ranker will be judged, fixed before it was run.** Two models (Ettin reranker, 32 and 150 million parameters, Apache 2.0), each as it is and trained by us, each with its order alone or merged equally with the search's order: 8 settings. Same 2,881 questions, same 5 parts, the 50 rules coming from the search model that left out the question's part. A setting must add at least 3 points at 8 rules to the 86.3% of the search alone, because it is a second model to carry; of those within 1 point of the best, the simplest is taken (smaller, then untrained, then its order alone). Time on the laptop is measured before anything is put in use; over 2 seconds a question it is for the online version only. The gate stays 95%. Choosing on the same questions flatters the winner a little.
- 2026-12-29: **The re-ranker trial is paused at the owner's order, with 6 of its 8 settings scored.** Only the training of the larger model is missing. The rule above stands as written, and no setting is chosen until all 8 are scored or the owner decides to leave the larger model out.
- 2026-12-29: **The owner picked the smaller re-ranker and left the larger one out, because the phone app is the final product.** By the rule above, applied to the 6 settings scored, that is the small
  model, trained, merged equally with the search's order (91.3% at 8 rules). The larger model's training is not run.
- 2026-12-29: **It is too slow with 50 rules, so fewer are tried; how that is judged, fixed before looking at the scores.** On the laptop (2 threads, one rule at a time, 5 questions) 50 rules take 2.75 seconds
  a question, over the limit of 2. The small trained model, merged with the search's order, is therefore scored re-ordering only the first 10, 15, 20, 30 or 40 rules, the rest staying where the search put them.
  Taken is the smallest number that is within 1 point at 8 rules of the best among those that stay under 2 seconds on the laptop, and that still adds at least 3 points to the search alone. If none does,
  the re-ranker is for the online version only. A phone has not been timed; the number may have to come down after the phone trial, and any such change is scored again.
- 2026-12-29: **By that rule the re-ranker reads the first 15 rules.** Every needed rule in the first 8 for 90.04% of the 2,881 practice questions with 15 rules, 90.63% with 20, 91.01% with 30, 91.25% with 50, 86.32%
  without it. So 15 is inside the 1 point only just (0.97 below the 30 rules). Typical time on the laptop 0.9 to 1.1 seconds, slowest seen 2.2. The same number comes out whether 30 rules count as under 2 seconds (typical 1.4, slowest 2.2) or not.
  The model was then trained on all 2,862 allowed questions and is in use on the laptop. The gate of 95% is not met and is not changed.
  To be read with it: the rule did not say whether the 2 seconds meant the typical or the slowest question; it was read as the typical one, and with 15 rules the slowest go a little over. When the rule was written, the
  share with 50 rules (91.3%) and a first, slower timing of 50 and 20 rules were known; the shares with fewer than 50 were not. 15 passes the 1 point by less than one question, so it is not
  really different from 20. It is the third choice made on the same questions, and each flatters the figure a little.
- 2026-12-30: **Everyday phrasings: how they are made and judged, fixed before any was written.** Why they may help: of the 287 practice questions still missed at 8 rules, 213 have a needed rule that the
  search does not put among the 15 the re-ranker reads (132 have them all by place 50, 81 do not). Reaching 95% would mean mending 143 of the 287, so it is not expected from this alone.
  - **Making them.** Five for each of the 1,533 rules shown, each a question a member of staff might type who has never seen the rule book: plain words, not the rule's own terms where an everyday word exists. The writer sees
    one rule at a time with its titles and introducing words, and nothing else: no practice question, no test question, no example taken from either. Rules kept out for the locked tests get them in the same way, because
    phrasings are only searched and nothing is trained on them. Code throws out a phrasing with a number that is not in its rule, an empty one, and a repeat within the rule. The assistant reads 50 drawn at random: if more than 5 are not
    answered by their rule, the instructions are corrected once and all are written again.
  - **Who writes them: DeepSeek.** The owner allowed the text of all 1,533 rules to be sent for this on 2026-12-30. The reason: Claude wrote the practice questions, and phrasings by the same writer would flatter the figure. The
    permission of 2026-12-27 covered the manager only.
  - **Three settings,** simplest first: joined to the rule's text for word search only; each with its own vector in meaning search, a rule counting by the best of its own text and its phrasings (the model reads a phrasing as a question, with bge's words before it); both. The merge (1 to 3), the 15 rules
    and the re-ranker stay as they are. The re-ranker, Reader and the source cards never see a phrasing.
  - **First look, on the laptop.** Every needed rule in the first 15 of the search alone: word search only with the vectors of `runs/search-2`; the other two with the untrained model, against the untrained model without phrasings. If no
    setting adds 1 point, the idea is dropped there and the full run is not made.
  - **Full run, on Colab.** The models of the 5 parts were not kept, so they are trained again with the same settings and seed, search and re-ranker both. Search with and without phrasings is scored in that same run, on the same
    2,881 questions, after the re-ranker.
  - **Kept only if** a setting adds at least 1 point at 8 rules to the figure without phrasings from that run, and the 95% interval of the gain (questions resampled by rule) stays above zero. The bar is lower than the re-ranker's 3 points
    because no second model has to be carried. Of the settings within half a point of the best, the simplest is taken.
  - **Reported beside it, not used to choose:** the figure at 5; each document; the gain without the practice questions that share at least 80% of their words with a phrasing of a needed rule; the eight everyday questions before
    and after; the added size and time.
  - The gate stays 95%. After this stage 7 is finished either way: go on to stage 8 and report the ceiling. It is the fourth choice made on the same questions.
- 2026-12-30: **Stage 8 begins while the full run for the phrasings is still going, at the owner's order.** Nothing in it depends on how that run ends: the manager works on whatever the search returns.
- 2026-12-30: **How the manager works and is judged, fixed before it was run on any practice question.**
  - **The steps.** The user's own words are searched first, as in the fixed steps, so their result is always in hand if DeepSeek fails. DeepSeek is shown the first 20 rules, numbered, and answers with numbers only: the rules it picks, or up to two
    new searches, after which it must pick. The new searches skip the re-ranker, since DeepSeek itself reads what they find. That makes at most 3 searches and 2 calls. Numbers it was not shown are thrown away. Rules are shown in its order, topped up to 8 from the
    fixed steps' own order.
  - **Asking "senior or junior?"** The words of that question are ours, not DeepSeek's. The cards are shown with it, so nobody is left with nothing.
  - **The set.** Practice questions only, drawn with a fixed seed and kept apart by the rules they rest on: 200 to work on the instructions, and 1,000 others for the gate, run once with the instructions frozen. If the gate is failed, the instructions may be
    changed once more on the 200 and judged on 1,000 not used before; no third time.
  - **The first search** comes from the models that left out each question's part. The parts' models are not kept, so the manager's own searches use word search and the **untrained** meaning search in the trial. That holds the manager back a
    little and never flatters it.
  - **The gate** stays as fixed on 2026-12-27: every needed rule among the 8 for no fewer questions than the fixed steps, and the cards within 8 seconds for at least 90%, timed on this laptop with its internet line. Reported beside it: how often it searched
    again, asked back or fell back to the fixed steps; questions won and lost; the cost; the model's name and version.
- 2026-12-30: **The everyday phrasings are kept, for word search only, by the rule fixed that morning.** Every needed rule in the first 8, after the re-ranker, in one run (`src/phrasings_full.py score phrasings-1`): 90.04% without, 92.43% with them in word
  search (+2.40 points, 95% interval 1.67 to 3.16), 91.39% in meaning search (+1.35, 0.35 to 2.33), 92.19% in both (+2.15, 1.03 to 3.30). All three pass; word search only is the best at 8 and the simplest. At 5 rules both together do a little better (89.2% against 88.5%).
  Without the 43 questions that are nearly a phrasing the gain is 2.36. Stage 7 is finished: every idea in it has been tried. **The gate of 95% is not met and is not changed; the ceiling reported is 92.4%.** One seed, AI-written questions, and the fourth
  choice made on them.
- 2026-12-30: **The manager's instructions are frozen before the gate** (stamp `13f7ea9d0eef221d` in `src/score_manager.py`). On the 200 questions for working on them, two versions were tried; both show every needed rule for 192, the fixed steps for 185. The second was
  taken because its own picks hold every needed rule for 192 against 190. It searches again for 2 of the 200 only; that was left so, because more searching would slow every answer to mend a few.
- 2026-12-30: **The manager passes its gate.** On the 1,000 practice questions kept for it, run once: every needed rule among the 8 shown for 961, the fixed steps 932 (29 won, none lost; +2.9 points, 95% interval 1.9 to 4.1). Cards within 8 seconds for 50 of 50 questions asked one
  at a time with the real search (typical 3.1 s, slowest 7.2 s). The 95% of the search gate was fixed for the search itself, so it is still reported as not met by the fixed steps, which are what the phone uses offline.
- 2026-12-30: **Reader's new training sets, fixed before they were built** (`src/reader_sets.py`; stage 9 above says why).
  - **Rules shown.** What the search returned for that question, by the models that left out its part (run `phrasings-1`, word phrasings), with every needed rule put in if the search missed it. 3 to 8 rules, the number drawn at random in the same way for answers and
    declines, in random order. For a question that needs senior or junior but does not say which (22 examples), the other book's twin is left out, because the answer written for it covers one book only. `clarify` examples show both books' rules.
  - **Declines are about 1 in 4.** The "not covered" examples with what the search finds for them, and other questions shown again without their needed rules and without any close relative of one, so that what is left looks right but is not.
  - **Never shown:** rules kept out for a locked test and their close relatives (155 rules), nor any example that needs one (19).
  - **Practice set:** about 200 questions and as many declines as their share, whose rules and close relatives are in no training example as needed rules.
  - **Check on the declines:** another rule left in may answer after all. The assistant reads 60 at random; if more than 5 can be answered from the rules shown, they are filtered and read again before any training.
  - **First run:** 2B, 2 passes, seed 3407. The untrained model answers the same practice questions in the same run (version C against D, on practice questions and with real search). Reported: names the right rule; gives every number; has a number the rules lack; declines
    when it should; declines when it should not. If the error on the practice set is lower after the first pass than after the second, one pass is used for the 3 seeds. Nothing else is tuned unless a fault is found, and then it is written here first.
- 2026-12-30: **The first set of declines failed its check, before any training.** Of 60 read at random (`src/reader_sets.py declines`), 7 can be answered from a rule left in and 2 more arguably; the limit was 5. Close relatives are found by shared words, and these rules say the same in
  other words (a definition, a general rule, a second rule on the same point). So all declines must be filtered, and 60 fresh ones read, before training.
- 2026-12-31: **How the declines are filtered, fixed before any verdict.** The owner allowed DeepSeek to read the roughly 950 declines with the rules shown beside them, for this check only. It says for each whether the rules shown answer the question fully, in part or not at all
  (`src/reader_sets.py judge`, thinking on). Only "not at all" stays; the others are dropped, not replaced. Then the assistant reads 60 fresh ones, and the limit is the same: if more than 5 can be answered, no training. DeepSeek's verdicts are an AI's, not a person's.
- 2026-12-31: **The declines pass their check.** DeepSeek judged all 954: 571 not answered by the rules shown, 197 answered in part, 186 fully; the last two kinds are out. Of 60 fresh ones read by the assistant (an AI), none can clearly be answered and 2 arguably (limit 5).
  The filter is strict and may have thrown out good declines. **Declines are now 1 in 6 (532 of 3,186 for training, 39 of 245 for practice), not the 1 in 4 planned**, because they were dropped and not replaced. If Reader answers when it should decline, look here first.
- 2027-01-01: **How the untrained and the trained Reader are marked alike, fixed before any trained answer was seen** (`even_marks` in `src/score_practice.py`). The untrained model writes no "Source:" line, so it cannot be marked by that. For both models: points to the right rule
  (the needed section numbers stand anywhere in the answer; a part of the section named instead does not count, naming other rules as well is not punished); gives every number; has a number found neither in the rules shown nor in the question (a correct sum counts too: 5 of our own 245
  answers have one); declines when it should and when it should not (words such as "the rules do not say" in the first 300 characters, without our source line). Our own answers get full marks. The untrained model, marked before the trained one was finished: right rule 145 of 206, every number 51 of 59,
  a number the rules lack 17 of 245, declines 9 of the 39 it should and 6 of the 206 it should not. **89 of its 245 answers were cut off at 256 tokens**, which can hide a rule or a number from the marks. The marks do not say whether an answer is right: that needs a judge.
- 2027-01-01: **First stage 9 run finished; one pass for the 3 seeds**, by the rule of 2026-12-30: the practice error is 0.380 after the first pass and 0.396 after the second. Against the untrained model: right rule 171 against 145 of 206, declines when it should 32 against 9 of 39, every number 33 against 51 of 59. The last is partly
  the marking (7 of 26 misses are false alarms) and partly real (8 leave something out, 11 are wrong or declined). Nothing else is changed.
- 2027-01-01: **The untrained answers are made once and reused for the one-pass runs.** They come from the same model, revision and practice file, and the model always takes its likeliest word, so the seed plays no part. The file in each run is a copy of the one in `reader9-2B-3407`.
- 2027-01-01: **Whether the third one-pass run (seed 3409) is put off, fixed before any answer of seed 3408 was seen** (the owner left the choice to the assistant). It is put off if seed 3408 lies close to seed 3407, both with one pass: points to the right rule within 8 of 206, gives every number within 4 of 59, a number the rules lack within 4 of 245, declines when it should within 4 of 39, declines when it should not within 4 of 206, practice error within 0.01. If any one is further apart, seed 3409 is run. Put off, not dropped: the missing numbers are looked at first, and the setup finally chosen still gets its 3 seeds. The limits are a judgement, not a statistical test.
- 2027-01-01: **Seed 3409 is put off.** Seeds 3407 and 3408, one pass each: right rule 172 and 176 of 206; every number 33 and 32 of 59; a number the rules lack 5 and 6 of 245; declines when it should 31 and 30 of 39; declines when it should not 6 and 2 of 206 (a gap of 4, just on the limit); practice error 0.377 and 0.376. All within the limits fixed above.
- 2027-01-01: **Mending the missing numbers: what will be done, fixed before any new example is trained on.** The fault: of the 23 practice answers that miss a number with both seeds, 11 leave out something that matters or are wrong or too vague in at least one run (an AI's reading): dates to work out, a line of a table, half of an answer. The owner said yes to the plan and the first batch; **no training until the owner says so.**
  - **About 300 new examples** (`src/number_examples.py`): some 130 with a date or a sum to work out, 80 on one line of a table and what tells it from the lines beside it, 90 that need two rules or both halves of one. All eight documents. The assistant (an AI) writes them.
  - **A sum is answered in this order: the rule's limit, the sum, then the answer.** A small model that says "yes" or "no" first has to guess before it has worked anything out. Whether this helps is an assumption; the run tests it together with the examples, not apart.
  - **Rules they may rest on:** none that a locked test or a practice question needs, nor a close relative of one. The practice questions that were missed are not copied or reworded. The checker refuses both.
  - **Checks:** the code check on every number; the owner looks at the first 24; two AI judges, each new to the sheet, read every example beside its rule with spoiled copies mixed in, as before (under 95% of the spoiled copies caught: that judge's sheet does not count). What either judge rejects is dropped. Then the owner reads 30 drawn at random from the rest: more than 2 wrong, and the writing is mended and 30 fresh ones are read.
  - **In training only.** They join the 3,186 examples; the practice set stays exactly as it is, so runs can be compared. The rules shown are what the search in use returns, needed ones put in if missed, 3 to 8 in random order. About 60 declines are made from the new questions in the same way, and DeepSeek judges them as it did the others (allowed by the owner on 2026-12-31), so that declines stay at 1 in 6.
  - **A new measure: 40 number questions** (15 sums, 10 tables, 15 in two parts) on the 119 rules that Reader has never been trained on because practice needs them or a relative of theirs. Only 21 of those rules hold a number with a unit, so some carry up to three questions. Written and judged before training, never trained on. The two one-pass models
    (seeds 3407 and 3408) and the new one answer them in the same way; two AI readers who do not know which model wrote an answer call it right, incomplete or wrong. "Gives every number" is still reported but decides nothing: it asks for numbers nobody asked about and rewards long answers.
  - **One run:** 2B, one pass, seed 3407, nothing else changed. **It is kept if** it is right on at least 6 more of the 40 than the better of the two older models, **and** on the 245 practice questions it points to the right rule for at least 168 of 206, declines at least 28 of the 39 it should and at most 8 of the 206 it should not, and has at most 8 answers with a
    number the rules lack (a correct sum, read by hand, does not count). Then seeds 3408 and 3409 are trained the same way. If it is not kept, the older setup stays, the result is published as it is, and the next idea is to let code, not the model, do sums with dates. The limits are a judgement; 40 questions can only show a large gain.
- 2027-01-01: **The first 24 examples are written** (10 sums, 7 tables, 7 in two parts; on the staff rules, the postgraduate regulations and the Act). The checker refused two as too close to a locked test, without showing it, and they were replaced. They wait for the owner's look.
- 2027-01-01: **All the examples and the 40 questions are written, by an AI; no judge and no person has read them yet.** 309 examples: 133 sums, 81 tables, 95 in two parts (the plan said about 130, 80 and 90), on 236 rules of all eight documents. Few come from the ICT policy (3 rules), the ethics policy (4), the AI policy (1) and the IP policy, because those hold few numbers. The 40 questions: 15, 10 and 15, on rules Reader never saw, at most three to a rule; none shares a rule with an example or comes close to one. The code check finds 0 problems; before that it refused 28 drafts as too close to a locked test or a practice question, without showing which, and all were dropped. The dates and sums were also worked out by code while writing. The writer read the 184 sums and tables of the first batch beside their rules; the two-part answers and the 40 questions were written with the rules open but not read back one by one. Changed on the way: 26 sums answered "so no" and 8 "so yes", which could teach Reader to lean to no; now 17 and 17.
- 2027-01-02: **The owner said to go on with all steps** (judges, training, a report after each stage). Two changes of order follow from that, written before any training: the owner's look at the first 24 examples and at 30 drawn at random has not happened yet, so it comes after the run has started instead of before.
  It is still needed: the new Reader is not taken into use until the owner has read the 30, and if more than 2 are wrong the examples are mended and the training is done again.
- 2027-01-02: **Two AI judges have read the 309 examples and the 40 questions** (`src/judge_numbers.py`; Sonnet 5.6, six new agents, the writer being Opus 5.6, so the same model family). Each caught 20 of 20 spoiled copies on each of its three sheets. 3 examples were taken out, 2 of them by both judges, 1 by one; all 40 questions passed. 306 examples are left: 130 sums, 81 tables, 95 in two parts.
  The judges were not shown the writer's own sums. They did these themselves.
- 2027-01-02: **The training set for the run** (`src/number_sets.py`): the 3,186 examples as they were, the 306 new ones and 61 new declines, 3,553 in all. DeepSeek read 120 new declines and threw out 50 that the rules shown answer in full or in part; the first 61 of the other 70, in the order drawn, are used. The practice set is byte for byte the same.
- 2027-01-02: **How the 40 questions are marked, fixed before any model has answered one** (`notebooks/answer.ipynb`, `src/number_answers.py`). The three models answer on one machine with the code of the training notebook. Each model also answers 16 practice questions again, to see that it was loaded as it should be. Two AI readers, new agents, get one sheet: the question, its rules, our answer, and the
  models' answers in random order without names and without the source line; the same answer from two models stands once. Spoiled answers are mixed in, 20 of them; a reader who catches under 95% does not count. The verdict is right, incomplete or wrong, and **an answer counts as right only if both readers call it right**.
- 2027-01-02: **The run with the number examples is finished** (`runs/numbers-2B-3407`; one pass, seed 3407, 489 steps). On the 245 practice questions, against the same seed without them: right rule 178 (172) of 206, limit 168; declines when it should 29 (31) of 39, limit 28; declines when it should not 5 (6) of 206, limit 8; a number the rules lack 6 (5) of 245, limit 8; every number 35 (33) of 59; practice error 0.376 (0.377).
  **All four limits are kept.** Of the 6 answers with a number the rules lack, an AI's reading: 2 plainly wrong (168 makes up "2 weeks left", 243 says 12 votes of 25 where 13 are needed), 1 that takes the later of two dates where the earlier counts (179), 3 right sums. Whether it is kept now rests on the 40 number questions.
- 2027-01-02: **The run with the number examples is not kept: it misses the limit fixed beforehand.** On the 40 number questions (`runs/numbers-answers-1`, `src/number_answers.py mark`), right by both readers: seed 3407 without the examples 21, seed 3408 without them 25, **the new one 28**. It needed 31, 6 more than the better of the two older ones.
  By sort, in the same order: sums 5, 5 and 7 of 15; tables 6, 9 and 9 of 10; answers in two parts 10, 11 and 12 of 15. Against the same seed it is right on 9 that the older one misses, and loses 2; against seed 3408 it gains 5 and loses 2. The two older ones, which differ by seed only, are 4 apart, so a lead of 3 is no proof of a gain.
  **What it shows:** the new Reader does use the order that was taught (limit, sum, answer) and then gets the sum itself wrong: four weeks from 5 May became 15 May, half of 40 was called a majority, five months became "1.5 months". More examples of this kind are not expected to mend that; this is a judgement from 12 misses.
  **Checks:** both readers (new Sonnet 5.6 agents) caught 20 of 20 spoiled answers and agree on all 130 verdicts; their logs show that neither opened the other's file or the key. The models were loaded as they should be: 16, 15 and 16 of 16 practice answers came out word for word as before. Both readers find two of our own 40 questions weak (when research is "first" judged; when an ethics case goes up); leaving both out does not change the decision.
  One seed of the new setup; no person has read the answers. As fixed beforehand: the older setup stays, seeds 3408 and 3409 are not trained with the examples, and the next idea is that code, not the model, does the sums with dates.
- 2027-01-02: **Plan: code does the sums. PROPOSED, waits for the owner's yes; nothing is built.** The limits below are fixed before anything is written or trained.
  - **Why.** In `numbers-2B-3407` 8 of the 12 misses on the 40 questions are sums. About 5 of the 8 are of a kind code can mend (two dates, a majority, a date the model did not count on to, months times meetings); the other 3 are a wrong rule, two dates not placed in the right year, and "at least" for "not earlier than". So this cannot mend everything.
  - **How it works.** Reader still finds the rule and explains it. Where a sum is due it writes the sum, not the result: `{5 May + 4 weeks =`. There the writing is stopped, code adds the result and the closing brace (`2 June}`), and Reader goes on from it, so its "yes" or "no" is written after the right figure. Staff see only "2 June". No rule and none of our answers holds a brace today.
    The same small piece of code runs on the web page and on the phone; no DeepSeek, no internet. DeepSeek still writes no explanation (rule 9).
  - **Which sums** (`src/sums.py`, to be written; counted in the 130 sums we have): a date or a year plus or minus a period (83), a share or an equal split (21), plain sums and limits (19), the length between two dates (7). Also "majority of", and a comparison that answers "more", "less" or "the same". Nothing else: what the code cannot read, it does not guess.
  - **Fixed meanings:** a month added keeps the day, or takes the month's last day if there is none; the last day of a period that starts on the 1st is the day before; the length between two dates counts both; a majority is more than half. Each is written out in the tests with invented cases.
  - **Safety.** Every number and date in a sum must stand in the question, in a rule shown or in an earlier result. If one does not, or the code cannot read the sum, the explanation is hidden and the rule cards are shown, as now when no rule is named. The note "Worked out by the assistant, check the rule" stays. Reader can still take the wrong number from the right rule; code cannot see that.
  - **Examples.** The sums among the number examples are rewritten with the braces by code, and the result is compared with the answer two judges passed; any that differ are read. The older examples that hold a worked-out number (about 43) are rewritten the same way, with "yes" or "no" after the sum: 957 older answers open with yes or no, which may be why Reader still does so. About 60 new ones are written, more of them on majorities, comparisons and counts,
    and about 30 where a number stands in the question and no sum is due. In training the results are shown but not learned, so that Reader is not taught to guess them. Two AI judges read all new and changed answers with spoiled copies, as before; the owner reads 30.
  - **A fresh test, because the 40 questions have been used to choose and their misses were read:** 40 new questions, 30 with a sum and 10 with numbers but no sum. The 130 sums rest on 111 rules in 86 families of close relatives; about 25 families are drawn at random and set aside first, and no example with a sum may rest on them. All the models have seen these rules in ordinary examples, so it tests the sum, not the rule. Written and judged before training, never trained on.
  - **Order of work:** 1. the code for sums, with tests. 2. set the rules aside, write the 40 questions, judge them. 3. rewrite and write the examples, judge them. 4. a rehearsal on Colab with invented rules: the stop, the result and the going on must work in 20 of 20. 5. one run (2B, one pass, seed 3407, the same settings). 6. the answers of the two older runs, `numbers-2B-3407` and the new one, read blind by two AI readers as on 2027-01-02. A report and a commit after each.
  - **It is kept if** all of these hold. On the new test: right on at least 21 of the 30 sums **and** at least 6 more than the best of the three other models; right on at least 8 of the 10 without a sum. On the 25 older questions on tables and two-part answers: at least 18 (the best older run has 20). On the 245 practice questions, the limits of 2027-01-01 (right rule at least 168 of 206; declines at least 28 of 39; at most 8 wrong declines; at most 8 answers with a number the rules lack, sums done by code not counted).
    And no sum that the code did is wrong for the numbers it was given: one such case is mended and tested before anything else. Then seeds 3408 and 3409 follow, and the compact version is tested before anyone uses it.
  - **If it is not kept:** Reader does no sums. It gives the rule's limit, and a fixed line asks the staff member to work out the date or amount from it. That is less helpful, but not wrong.
  - **What it does not show:** one seed first; the questions, examples and judges are all AI; 30 sums can only show a large gain; sums staff really ask may differ. Stopping and going on in the phone's engine has not been tried: the rehearsal covers Colab and the laptop, the phone trial is still to come.
- 2027-01-02: **The owner said yes to the plan "code does the sums"; step 1, the calculator, is done** (`src/sums.py`, `tests/test_sums.py`). It reads the sums named in the plan and a few more found to be needed: renewed periods (`1 May 2024 for 2 years + 2 years`, so that each number comes from the rule), "smaller of" and "larger of", months to years, weeks and hours to days. `check` in `src/steps.py` does every sum of an answer again and hides the explanation if one cannot be checked.
  **Checks:** all 130 judged answers with a sum come out the same (94 read out of the answers by a script, the 41 it could not read or whose numbers were not given as they stood by hand-written sums, 56 of 56); 20,000 random dates agree with a second date library; 200,000 random scraps of text gave a result or a refusal, never another error. Two faults found that way and mended: renewed periods, and "from 14 to 30 September", where the first date was not recognised.
  **Two meanings settled while writing:** whole months or years between two dates are given only if counting the last day too would not change them; a date without a year is refused where a leap year would change the result (20 February + 3 weeks), so a few fair questions will show the rule without an explanation.
  **Not shown by this:** whether Reader will write the right sum. Sums with a time of day give the day only. The phone needs the same code in its own language, with the same tests.
- 2027-01-02: **Step 2 of "code does the sums" is done: the new test is written and judged** (`src/sum_examples.py aside|check|sheets|mark questions`; files in `data/processed/train_sums/`, never in git). Before anything was written, 25 families (28 of the 111 rules under the 130 sums) were drawn with seed 20270103 and set aside (`aside.json`; the script refuses to draw again).
  40 questions rest on them: 30 with a sum, 10 with a number and no sum. Every sum was done by the calculator, its numbers come from the question, the rule or an earlier result, and every result stands in the answer. None is close to an example, a practice question or a locked test question (checked by code, without showing the locked ones; of the examples only those with numbers were checked, see the correction in the last entry of this day).
  **Judging:** two sheets of 60, each read by two AI judges: 20 real questions, 20 spoiled copies of the questions on the other sheet, 20 examples passed earlier. Each judge caught 20 of 20 spoiled copies and called no other item wrong; **40 of 40 questions passed** (`judge/questions_report.json`). The judges' logs show that each opened only their own sheet.
  The file is frozen from here: sha256 `87cd4e34484f26097ea2ef96d2c9bfdd4369af56d62239fe3c397637920dcdb2`.
  **Limits of this check:** the questions, the spoiled copies and the judges are all AI, and the writer and the judges are models of one maker, so they may share a blind spot. Most spoiled copies were plain mistakes, easier to catch than a subtle one. No person has read the questions.
  For step 3: no example with a sum may rest on a rule set aside or a close relative. Of the 130 judged sum examples, those on the 28 rules drop out.
- 2027-01-02: **Step 3, first part: 80 of the 101 judged sums that may be used are in the new form, done by a program** (`src/mark_sums.py`; `marked.jsonl` and `unmarked.jsonl` in `data/processed/train_sums/`, never in git). 29 of the 130 rest on the rules set aside or a close relative and are left out.
  The program marks a sum only where the calculator gives the very result the two judges passed, and does not change the wording: 78 of the 80 answers read word for word as they were judged, the other 2 say "2 days" and "3 days" for "two days" and "three days". They hold 87 sums. 21 are not ready, because a sum in them is told in words ("one short"), rests on a number that stands nowhere, or is put in a way the program does not know; they need a writer.
  **Not solved by this:** about 31 of the 80 (a rough count) still weigh a result against a limit ("so yes, 1 June is in time") without a marked comparison, so Reader would still do that part itself. To mark those, the wording has to change, and they would have to be judged again. Nobody has decided that yet.
- 2027-01-02: **Step 3, second part: 96 of the 101 judged sums and 41 older examples are in the new form, again by program only** (`src/find_sums.py`, used by `src/mark_sums.py`; 190 sums in all). The assistant recommended marking the comparisons too; the owner answered "push and continue".
  **Finding the sum:** where an answer only states a result ("you are 2 years short"), the program tries every sum of two things from the question, the rules and earlier results, and marks the result only if exactly one sum of the likeliest kind gives it. A rule's number counts only if the question or the answer names it too. All 190 were read by the assistant and seemed to rest on the right numbers; while it was being built, four or so did not (right result, wrong numbers), which is why those limits are there.
  **Changed wording:** 42 of the 137. A comparison with a fixed phrase before the "so yes" or "so no" (23 judged, 3 older), and in the older ones an opening "Yes." or "No." moved behind the sum, as the plan says. The old answer is kept beside the new one (`was`, `changed`). **None of the 137 has been judged in the new form yet.**
  **Left over:** 5 judged and 6 older (`unmarked.jsonl`, `older_unmarked.jsonl`; one of the 6 holds no sum at all). 5 older ones rest on rules of the new test and must leave the training set (`older_out.json`). About 43 older ones were expected in the plan; 52 were found, practice questions left out.
  **Not solved by this:** in 3 older answers the last step is still left to Reader, as the rule or the question does not name what to hold the result against. The about 60 new sums and 30 questions without a sum are not written. The join step has to put the new forms in place of the old ones and take out the 5.
- 2027-01-02: **Step 3, third part: 90 new examples made by program, and all 227 examples with sums judged; 224 may be used** (`src/vary_sums.py`, `src/spoil_sums.py`, `src/sum_examples.py check|sheets|mark|page examples`; files in `data/processed/train_sums/`, never in git). The owner said yes ("proceed") to making the new ones by program out of those we have.
  **60 new sums** (`new_sums.jsonl`): a question we have with other numbers and dates, every sum done again by the calculator. In 26 the number falls on the other side of the limit, so the yes or no turns; what followed the old yes or no is then cut. Of the 60, 27 say yes, 24 no, 9 neither. **30 with a number and no sum** (`new_none.jsonl`): the facts of a sum question, then another question on the same rule with the answer it already had.
  The program leaves a question alone if a number in it could also be the rule's, or if a word outside the sums hangs on a number. The assistant read the 90 and found faults no calculator sees (23 votes of 21 members, a degree class taken for a number, a start before the term opens, a question filed as "no sum" where one is due). The program was mended for each, not the examples; three more were thrown out (`new_drop.json`).
  **Judging:** three sheets, each read by two AI judges, with 60 spoiled copies in which every sum is right but rests on a wrong limit, a wrong fact, or wrong numbers that give the right result, or the yes or no is turned. The judges caught 119 of 120. **Both rejected 1 of 227**, a question that takes a failed vote for a passed one. The assistant took out 2 more that a judge had called close: with only months given, 29 months could be 30, and 30 is enough (`judge/examples_out.json`).
  **What it does not show:** the new ones ask what we already ask, so they add numbers and not ways of asking; none is about a majority, though the plan wanted more of those, as no example we may use is. Examples, spoiled copies and judges are all AI of one maker. No person has read them yet: 30 at random are in `thirty.html` for the owner.
  **Found on the way:** the calculator counts months between two months given without a day as whole months. On the very edge of a limit that can turn an answer. Not changed. Also, 394 older examples have a number in the question and no sum, so that kind was not as rare as the plan assumed; some of them weigh a number against a limit in plain words, without braces. Reader will learn both ways.
  **Left in step 3:** the owner's reading, and the join: the new forms in place of the old ones, without the 5 in `older_out.json`, with a decision on the 11 that could not be marked.
- 2027-01-02: **Step 3, last part: the training set with the sums in braces is joined** (`src/sum_sets.py make|join`; `data/processed/train_search_sums/`, never in git; `src/prepare_run.py sums 2B <seed>` would use it). The owner said "push and start". It starts from the very file the run `numbers-2B-3407` was given (the join checks its checksum).
  **3,553 examples before, 3,596 after:** 137 have their new form in the same place with the same rules shown; 44 left (33 with a sum on a rule of the new test, 11 whose sums could not be marked); 87 new ones came in (58 with a sum, 29 without). The other 3,372 are untouched, and so is the practice set. 195 examples now hold 300 sums. Each was done once more from the question and all the rules Reader is shown with it. No sum rests on a rule of the new test. Declines are 593 as before, 16.5% instead of 16.7%.
  **A correction:** the entry on step 2 says that none of the 40 new test questions is close to an example. That was checked against the number examples and the practice questions only, not against the ordinary older examples. 9 of those are worded close to 6 of the 40. None of the 9 holds a sum, and all three trained models we compare learned from them, so they favour none of these; they may flatter all three against the untrained model. They stay in, so that the runs differ in the sums only.
  **Not done:** the owner has not read the 30 yet; a mistake found there means joining again (seconds). The training notebook does not know the braces: it must hide the results from learning and, when it writes, stop at "=". That is step 4, with the rehearsal on invented rules. Nothing is to be trained on this set before that.
- 2027-01-02: **Step 4, the rehearsal: limits written down before the run** (the owner said "push and start the practice run"). The real training notebook is used (`notebooks/train.ipynb`, run `rehearsal-2B-3407`), not a copy, so that what passes is what trains. `src/sum_tokens.py` cuts an answer at the "=" and behind the closing brace, hides the results from learning, and goes on after a sum; it travels with the run, as does `src/sums.py`.
  24 invented examples (`src/rehearse_sums.py`), 20 with a sum and 4 with a number and none, are learned by heart in about 300 steps and asked again, by the full model and by the compact one in the engine of the phone trial.
  **It passes if:** the full model gives all 24 word for word, with every sum stopped at, filled in by code and gone on from; the compact version does the same for every sum it writes, writes a sum in the 20 and none in the 4, and has at least 19 of the 20 word for word (as in the first proof of 2026-12-26). **Only reported, no limit:** the same 24 with other numbers. 24 examples are too few to ask that of it.
  **Checked on the laptop first,** with the model's own tokenizer on all 3,962 answers of the real training set: each comes back letter for letter, exactly the results of the 300 sums are hidden (1,490 tokens), answers without a sum are encoded as before. 156 answers would have been cut into other tokens without this, so the worry in the handoff was justified.
  **What it does not show:** whether Reader will write the right sum for a real question; that is step 5. The engine on the laptop and on the phone still has to be tried.
- 2027-01-02: **Step 4: the rehearsal passes** (`runs/rehearsal-2B-3407`; `src/rehearse_sums.py score rehearsal-2B-3407`). By the limits fixed before it: the full model gave all 24 word for word, and all 32 sums were stopped at, filled in by code and gone on from. The compact version did the same for every sum and had 19 of the 20 word for word, **exactly the limit**; the twentieth says the same with a comma in place of "which is". 300 steps in 9.2 minutes, peak memory 6.6 GB, nothing interrupted.
  **With other numbers (reported, no limit), full and compact alike:** all 32 sums right and done, but in **3 of the 20 the final yes or no was wrong**: it kept the one learned by heart although the comparison before it said the opposite. Code makes the sum right, not the conclusion. Examples in the real set come with both outcomes, so this may be better there; it is the thing to look at in step 6.
- 2027-01-02: **Step 3, the last of it: the owner has read the 30 and marked all of them right** (`thirty_checks.json`, on the laptop only; its stamp is that of the page). None wrong in 30 leaves room for up to about 10% wrong in the rest (95% limit). The assistant read the same 30 and found none wrong (`thirty_ai_review.json`; an AI check, and by the maker of the examples).
  **Two answers changed after that reading, at the owner's order:** a rule gives promotion to staff who served long enough before leave of absence, and lists promotion among what they do not get. Two examples told only the first. They now end with the sentence an older example already has for it, which sends the person to the Registry. The sentence is in `mended.json`; the files stay as they were judged. Two AI judges read both again among 20 passed examples and 20 spoiled copies (`src/sum_examples.py sheets|mark mended`): 20 of 20 caught each, both answers passed, nothing else called wrong. The owner marked their old wording.
  **Joined again:** 3,596 examples, 195 with a sum, as before; only those two rows differ. `reader_train.jsonl` is now sha256 `277ba8ca...`. Nothing stands in the way of step 5.
- 2027-01-02: **Step 5: the real run is finished and keeps all the limits on the 245 practice questions** (`runs/sums-2B-3407`; one pass, seed 3407, 494 steps in 78 minutes, peak memory 12.0 GB, nothing interrupted; all five files whole by checksum; `src/score_practice.py`'s `even_marks`). In brackets seed 3407 without sums, seed 3408 without sums, and `numbers-2B-3407`:
  right rule **171** (172, 176, 178) of 206, limit 168; declines when it should **30** (31, 30, 29) of 39, limit 28; declines when it should not **7** (6, 2, 5) of 206, limit 8; a number the rules lack **3** (5, 6, 6) of 245, and all 3 are results put in by code, so **0** by the rule fixed beforehand, limit 8. Practice error 0.374 (0.377, 0.376, 0.376). Every number (no limit) **29** (33, 32, 35) of 59.
  So on ordinary questions it is no better than the older runs, and at the lower edge on two marks. One seed; rough marks by program.
  **The sums:** 6 answers hold one. 4 were done and the figure is right for what was asked of the calculator; one of these takes the later of two dates where the rule takes the earlier, as the older runs did. **2 were refused and the answer ends there:** a quarter where the question only says how many people share, and a half where the rule only says "majority". The calculator takes a share only if it is written in the question or a rule. In use the explanation is then hidden and the rule cards are shown: safe, but no answer. Outside the braces Reader wrote no number that the rules lack.
  **The final yes or no:** of the 90 answers that should open with yes or no, 84 do so rightly (84, 85, 84), 3 say the opposite (3, 3, 4) and 3 open with neither. None of the 3 opposite ones holds a sum, and only two answers with a sum open with yes or no (both rightly, one of them cut short), so the worry from the rehearsal is not settled here.
  **Of the 5 answers that lost a number against the same seed,** by an AI's reading: one is a refused sum, one leaves out half of a definition, three say the same with less detail.
  **Not shown by this:** whether the run is kept. That rests on step 6, the blind reading.
- 2027-01-02: **The calculator accepts two kinds of share it refused in practice, at the owner's order, before the new test is answered** (`follows()` in `src/sums.py`). `1/4 of` passes if the question or a rule names four people (or "we are four") and speaks of sharing or of equal parts; `1/2 of` passes if a plain majority is named, not one of two thirds or of a percentage. It was made from the 245 practice questions only; the 40 new questions were not looked at for it.
  Checked: 15 invented cases for and against; all 300 sums of the training set give the same results as before; both refused practice sums now work; over the 245 practice prompts and the shares from 1/2 to 1/10, 5 more are allowed than the 27 before. The model is not trained again. The rehearsal runs again with the changed calculator (`runs/rehearsal-2B-3407-again1`), with the limits of step 4.
  **How step 6 is marked, fixed before any answer exists** (`src/number_answers.py`): 65 questions, the 40 new ones and the 25 older ones on tables and two parts, for all four models. Two sheets of 33 and 32 questions, both kinds mixed, 20 spoiled answers in each; two new AI readers for each sheet; a reader who misses more than 1 of the 20 does not count. An answer is right only if both readers say so.
  An answer that the calculator refuses is on no sheet, because it would give the model away, and **counts as not right**. All limits are applied by the program (`limits()`), as they stand above. The rules shown come from the search in use, which had every needed rule in its first 8 for all 40 new questions.
- 2027-01-02: **The rehearsal passes again with the changed calculator** (`runs/rehearsal-2B-3407-again1`, all files whole). The full model and the compact one both gave all 24 word for word, and every sum was stopped at, filled in and gone on from (the compact one had 19 of 20 with a sum the first time). **With other numbers (no limit)** the same 3 of 20 end in the wrong yes or no in both, although every sum is right. The two new kinds of share are not among these 24 examples; the two practice questions that need them are asked again in step 6.
- 2027-01-02: **Step 6: the run where code does the sums is NOT kept. It misses all four limits of the questions** (`runs/sums-answers-1`; `src/number_answers.py mark sums-answers-1`). Right by both readers:

  | | `reader9` seed 3407 | `reader9` seed 3408 | `numbers-2B-3407` | `sums-2B-3407` | needed |
  |---|---|---|---|---|---|
  | 30 sums | 14 | 16 | 13 | **16** | 21, and 22 (6 more than the best) |
  | 10 numbers without a sum | 6 | 7 | 7 | **7** | 8 |
  | 25 older, tables and two parts | 16 | 20 | 21 | **17** | 18 |
  | all 65 | 36 | 43 | 41 | **40** | |

  Against the same seed without sums it gains 11 and loses 7; against seed 3408 it gains 7 and loses 10. So no gain can be claimed.
  **The calculator was not the trouble.** It did 36 sums in these answers, all right for what it was given (read one by one), refused 2, and no answer depended on the two shares allowed this morning.
  **Why 14 of the 30 sums are not right** (an AI's reading of the misses): 4 have every sum right and then the opposite yes or no, or compare with only one of two limits; 2 end a period a day late, because Reader wrote "+ 2 years" where it was taught "for 2 years"; 1 leaves out the second term; 3 start from a wrong rule or a made-up number; 2 write no sum at all; 2 are refused. So the weakness is choosing what to work out and what follows from it, not the arithmetic. The rehearsal had shown the first kind (3 of 20).
  If the two that end a day late were called right, and the refused ones too, it would still be 20 of 30.
  **Checks:** four new Sonnet 5.6 readers, two for each sheet, caught 20 of 20 spoiled answers each and agree on right or not right for all 260; their logs show that none opened the key or another's marks. The models were loaded as they should be: 21, 20 and 21 of 21 practice answers word for word as before, and 19 for the new one, whose other two are the two refused sums that now come out right. Readers, questions and comparison answers are all of one model family; no person has read them. Two comparison answers are called thin or partly mistaken by both readers of that sheet, without effect on a verdict.
  **What follows, as fixed beforehand:** the older setup stays; seeds 3408 and 3409 are not trained with sums; Reader does no sums. It gives the rule's limit, and a fixed line asks the staff member to work out the date or the amount. How to hold Reader to that is not decided: the older Readers do work sums out, and about half of their answers to the 30 sums are not right. Both sets of number questions have now been used to choose and cannot serve as a fresh test again.
- 2027-01-02: **Worked-out figures are hidden; Older B, `reader9-2B-3408-epochs1`, is the Reader to go on with** (both by the owner; no new training). `worked_out()` in `src/sums.py` lists the dates, periods, shares and amounts of an explanation that stand in neither the rules shown nor the question; `check()` in `src/steps.py` then hides the explanation and shows the rule cards with a fixed line. Until now such a figure was only pointed out. Only a sum between braces is still shown, and this Reader writes none.
  **On the answers of the training set** (made by us, so the worked-out figures are known): it finds 175 of 190, and stops 14 of 3,079 without a marked sum, about half of which do hold a small one. What it misses are figures that also stand in the rules by chance.
  **On this Reader's 245 practice answers:** 7 of 213 explanations are hidden, each with a worked-out figure. Only 1 of the 7 is plainly wrong, so here it hides mostly right answers.
  **On the 65 questions already read blind** (used to choose before, so no fresh test): of the 30 sums, 7 of the 14 that are not right are hidden, and 6 of the 16 that are right. Of those still shown 10 of 17 are right, against 16 of 30 without the check: **a small gain only.** None of the other 35 is hidden.
  **What gets through:** the 7 wrong ones still shown hold no figure to find. Most quote the limit rightly behind a "yes" or "no" that is wrong. When the question holds a figure and the answer opens with yes or no, the opening agrees with ours in 7 of 9 practice answers, and 10 of 18 such answers are right among the 65.
  **Proposed, and agreed by the owner the same day (next entry):** in such an answer leave out the "yes" or "no", keep the sentence with the limit, and add the fixed line. That is what the plan meant by "gives the rule's limit".
- 2027-01-02: **"Yes" or "no" is left out when the question holds a number or a date** (the owner's order; `no_verdict()` and `check()` in `src/steps.py`, `has_figure()` in `src/sums.py`). The opening goes, and with it what is concluded from it ("so you are too late", "and you have only 2"); if the verdict is part of the first sentence, or a sentence is about the person and ends in a conclusion, the whole sentence goes. The sentence with the rule stays, with a line that asks the person to compare. If nothing is left, only the rule cards are shown.
  **On the Reader's 245 practice answers:** 8 are shortened, all still read well and state a rule. **On 210 training answers that would be shortened:** no verdict word is left and none begins or ends oddly; 9 have nothing left.
  **On the 65 questions already read blind, both checks together** (not a fresh test; one rule about sentences on the person was added after seeing them, and a training answer has the same form): of the 30 sums, 14 explanations are hidden (7 had been right), 13 are shortened (7 had been right) and 3 are shown whole (2 right). So a plain wrong answer is shown for 1 of 30 instead of 14, **and a plain right one for 2 instead of 16**. Of the 6 wrong ones that were shortened, 5 now give the right limit and 1 still speaks of the wrong rule (an AI's reading). Of the other 35, 25 of the 27 right ones are shown whole, 2 are shortened, none is hidden.
  **What this means:** for questions that need a sum the assistant now mostly points to the limit and leaves the rest to the person. Safer, and less helpful. It also shortens right answers to questions that merely mention a number.
- 2027-01-02: **The compact version of Older B, `reader9-2B-3408-epochs1`: how it is made and when it is kept. Fixed before the file was made** (ordered by the owner; `src/compact.py`, `notebooks/compact.ipynb`, run `compact-2B-3408`). Nothing is trained. The finished adapter goes back into the pinned base model on a free Colab T4, and the file is made as in the rehearsal (Q4_K_M). First the full model answers 21 practice questions again: at least 70% must be word for word as before, or the run stops.
  Then the compact version answers all 245 practice questions, one by one, with the same tokens the full model got. This is done on the graphics card, because there it takes minutes. Staff use an ordinary processor, and the same file can answer otherwise there, so every fifth question (49) is asked there too, in the engine of the phone trial.
  **It is kept if** all of these hold, by `even_marks()` of `src/score_practice.py` (full model in brackets): points to the right rule for at least 168 of 206 and for at most 6 fewer than the full one (176), so at least 170; declines at least 28 of the 39 it should (30); at most 8 of the 206 it should not (2); at most 8 of 245 with a number the rules lack (6); every number for at most 4 fewer than the full one (32 of 59), so at least 28; at most 2 cut off (0); and on the processor the same rules named, or a decline too, for at least 46 of the 49.
  The first, third, fourth and fifth are the limits every Reader run had to keep. The others are the assistant's choice. What staff would see after both code checks is reported, without a limit, and so are the answers that differ.
  **If it is not kept,** a less compressed file is tried next, at the owner's order; the limits stay. If only the processor differs too often, all 245 are asked there and that result counts.
- 2027-01-02: **The compact version is kept: it holds all eight limits** (`runs/compact-2B-3408`; `src/compact.py score compact-2B-3408`; the file is `models/atbu-reader-1-Q4_K_M.gguf`, 1,322,981,728 bytes, sha256 `5775e73c...`, the same on the laptop as on the machine that made it). The full model first gave 21 of 21 practice answers word for word as before.

  | On the 245 practice questions | Full | Compact | Limit |
  |---|---|---|---|
  | points to the right rule | 176 of 206 | **173** | 168, and 170 |
  | declines when it should | 30 of 39 | **30** | 28 |
  | declines when it should not | 2 of 206 | **6** | at most 8 |
  | a number the rules lack | 6 of 245 | **4** | at most 8 |
  | gives every number | 32 of 59 | **31** | 28 |
  | cut off | 0 | **0** | at most 2 |
  | on the processor the same rules, or a decline too | | **48 of 49** | 46 |

  **What is worse:** it declines 4 questions that the full one answers. 95 of 245 answers are word for word the same. In 29 the rule, the decline or a number differs; read by the assistant only, not blind, about six of these are newly wrong or misleading and about six are better.
  **What staff would see after both code checks** (full, compact): whole 196 and 194, shortened 8 and 9, hidden 9 and 6, declined 32 and 36.
  **Speed, without a limit:** on Colab's 2 processor cores an answer typically takes 41 seconds, the longest 111 (it reads about 27 tokens a second and writes 5.6). That may be too slow for the phone without internet. Neither the laptop nor a phone has been timed.
  **One slip on the way, without effect on the answers:** the engine was first started with room for 4,096 tokens, and one practice prompt has 4,135, so it refused. It was raised to 8,192 and the questions were asked again; the file was not made again. The phone and the web need more room than 4,096 too.
  One seed, practice questions, marks by program; no person has read these answers. The locked tests have not been touched.
- 2027-01-02: **Reader is connected, and timed on the laptop** (the owner's order; `src/reader.py`, used by `src/graph.py` and `answer()` in `src/steps.py`). It is the compact version in llama.cpp `b13368`, the engine of the trials, listening on this computer only, with its log, its store of earlier prompts and its pages off. The prompt is the one of the training: all 245 practice prompts have exactly as many tokens as on Colab. In a follow-up the rules stand before the first question and the earlier answers are given back to it. If the rules are too long for its room, the last ones are left out for Reader, not for the staff member. If it fails, is cut off or needs more than 120 seconds, the rules are shown without an explanation.
  **Speed on the owner's laptop** (4 cores, on battery the whole time; `src/reader.py time compact-2B-3408`, every fifth practice question, 49 in all, with their own rules, so without the search): typical 17 seconds, nine in ten within 28, longest 46. The same 49 typically took 41 on Colab's processor. It reads 70 tokens a second and writes 10.4, so most of the time goes into reading the rules. In real use Reader always gets 8 rules: the 11 questions here with 8 took 14 to 46 seconds, typically 22.
  **The same answers?** Against Colab's processor: 38 word for word, 47 of 49 with the same rules named or a decline too. Against the graphics card, where the limits were scored: 48 of 49. In both cases that differ from Colab's processor the laptop's answer is the one that fits ours (the assistant's reading). No limit had been fixed for the laptop.
  **The whole chain, single tries:** offline 16 and 18 seconds from the question to the explanation; with DeepSeek the cards after 4 seconds and the explanation after 32. One of the three answers names the right rule but leaves out what matters in it.
  **Not shown by this:** the speed on a phone, or on a web host with several users; the quality of answers through the live search, which only the final test may show.
- 2027-01-02: **The owner prefers a server as the main way in; the first version of the web page is built, on the laptop only** (`web/app.py`, `web/static/`). The offline phone app stays for later. The page is our own, served by FastAPI, the part Gradio itself runs on, and not made of Gradio's ready pieces as planned: it is lighter for weak phones, and the rules appear before the explanation. Whether it runs on the free host in this form has not been tried.
  It says before the first question that the question goes to DeepSeek and asks people to leave out names. Nothing is stored: the chat is in the visitor's page only, and the server writes the kind of a fault, never its text. One explanation at a time, at most 5 questions under way. Without DeepSeek the fixed steps choose the rules (seen for real: the internet dropped during a check).
  **Checked in a browser** at 320, 390 and 1,280 points wide and with text at 200%: nothing runs off the page, and the accessibility check of Lighthouse gives 100 with the answers open. No person has tried it with a screen reader, nor on a real phone.
  **Seen on the way: Reader gives wrong answers through the live search.** Of 6 questions of the assistant's own, asked through the page (its own reading), 2 got a plain "Yes" that the rule does not support: paid work outside (it cited travel allowances) and carrying annual leave over (it cited the leave year, while the rule that unused leave lapses stood among the rules shown). Two more were right but left out a limit. Six questions are far too few for a rate, but the code checks cannot catch this kind: the rule named is real and no figure is wrong. To be measured before anyone else uses the page.
- 2027-01-02: **60 new questions through the whole system: how they are marked, fixed before any answer exists** (ordered by the owner; `src/live_check.py`; the questions are on the laptop only, sha256 `7d7401ec...`). They are to show how often Reader says "yes" or "no" without support from the rules when the live search and DeepSeek choose the rules.
  **The questions,** written by the assistant from rules drawn at random, 26 that Reader was trained on and 26 that it was not: 26 whose right answer is no, 14 yes, 12 open, and 8 that the documents do not cover. No rule that a locked test needs, nor its close relatives; by program none shares half its words with a locked question. None holds a number or a date, because in those "yes" and "no" are left out already. More "no" than real staff may meet, on purpose, because the two faults seen were a wrong "yes".
  **The marking:** two sheets of 30 questions, two new AI readers each. They see the question, all rules shown and the one it rests on, and the answers in random order: what staff would see, the same without its "yes" or "no", 20 spoiled answers and 8 right ones of ours. What we expect is not told. Right, incomplete (true, but a limit or condition that matters is left out) or wrong. A reader who misses more than 1 of the 20 does not count. Right or wrong only if both say so; if one says wrong, doubtful.
  **What follows:** if of the answers that open with yes or no fewer than one in ten is wrong, it stays as it is. If one in ten or more, "yes" and "no" are to be left out everywhere, provided that at most half of these answers are still wrong or doubtful without it; otherwise another remedy is needed. The owner decides.
  **What it cannot show:** the questions, readers and writer are AI of one maker, and 60 questions give a rough share only. Once used to choose, they are no fresh test.
- 2027-01-02: **The 60 new questions: result** (`src/live_check.py mark`; answers, sheets and verdicts in `data/processed/live_check/`, on the laptop only). By the rule fixed beforehand: **"look for another remedy"**. Leaving out "yes" and "no" everywhere is not enough.
  **The readers counted:** all four caught 20 of 20 spoiled answers; of our 16 right ones one was called wrong, by one reader. The two on a sheet agreed on 151 of 153 verdicts. Their records show that each opened its own sheet only.
  **Search and manager:** the rule a question rests on was among the 8 shown for 52 of 52. DeepSeek chose every time, no failures. Typical 20 seconds for the whole answer, nine in ten within 30, longest 38, on battery.
  **Answers:** 45 of 60 right, 4 incomplete, 1 doubtful, 10 wrong. Of the 52 with an answer in the documents 37 are right (rules trained on 19 of 26, not trained on 18 of 26); all 8 not covered were declined. By the right answer: no 16 of 26, yes 11 of 14, open 10 of 12. This is no measure against the release bar: the questions have more "no" than staff may ask.
  **The 10 wrong ones:** 2 declined although the right rule was there. 4 said "Yes" where the right answer is no, all four on rules not trained on; in three of them the sentence after the "Yes" states the rule correctly and contradicts it. 2 explained another rule than the one that answers (one the rule of another policy). 1 gave the right "No" with the wrong rule as its reason. 1 gave the right "Yes" with a punishment that the rules shown do not give.
  **"Yes" and "no":** 37 answers open so; 7 wrong by both readers (19%, limit 10%), 1 doubtful. The word itself is wrong in 4, always "Yes" for "no": none of the 19 that said "No" should have said yes.
  **Without the word:** 3 of the 7 become right, 4 stay wrong (at most 3 allowed), and 2 right ones become incomplete. One of the 4 stays wrong because `no_verdict()` cuts the condition together with the "Yes" ("Yes, if ..." or "Yes, in ... cases."); seen after the result, so it does not change it. The other 3 have a wrong reason, which no removal of a word can mend.
  **Proposed, not ordered:** DeepSeek reads question, rules and Reader's explanation before it is shown and says only whether the rules support it; if not, the explanation is hidden and staff see the rules. It writes nothing that staff see, so rule 9 holds. It needs the owner's word, because Reader's explanations would go to DeepSeek, and it adds a few seconds. Try it on these 60 first (it should stop most of the 8 wrong explanations and few of the right ones), then on new questions, with limits fixed beforehand. Offline there is no such check.
  **What it cannot show:** writer, readers and questions are AI of one maker; 60 questions give a rough share only. They have now been used to choose and are no fresh test.
- 2027-01-02: **The page has a new design and an About page** (ordered by the owner; `docs/UI_DESIGN.md`). Purple, red and gold after the crest; the name of the Directorate of Academic Planning and Quality Assurance; the 8 searched documents to download as PDF; inner pages as watermarks; the question box stays in reach for follow-ups. The notice that DeepSeek is in China and may keep what it is sent moved to the About page; the question box names DeepSeek, asks to leave out names and private details, and links there. Names, photographs, crest and page pictures are kept out of git. Before it goes online the directorate must agree to carry its name and its people's names and photographs; that comes on top of the written permission.
- 2027-01-02: **The page is called ATBU Rules Companion** (owner), with the Postgraduate School and the Senate Building at the top and pages of all eight documents round the talk. The owner took the results of the 60 questions off the About page; that explanations can be wrong is still said on both pages.
- 2027-01-02: **The notice about DeepSeek is off both pages** (owner). The question box still asks to leave out names and private details, and the new architecture chart shows DeepSeek as an outside service. This changes what was decided on 2026-12-27, that the page says before the first question that DeepSeek may keep what it is sent. Open before going online: whether and where visitors are told.
