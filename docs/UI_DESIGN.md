# How the web page looks, and why

The design of `web/static/` as built on 2027-01-02, for whoever changes it next. What the page does and may do: `docs/PLAN.md` and `CLAUDE.md`.

## The idea

ATBU's crest is embroidered, like the badge on a graduation gown. The page borrows that gown: **purple cloth, a red hood over the right shoulder, gold braid at the edges.**
The braid is the one thing to remember. It trims the top of every page and joins points that belong together. Everything else stays quiet.

The name is **ATBU Rules Companion**, "Directorate of Academic Planning, Office of the Vice-Chancellor".

The owner asked for (2027-01-02): purple and red with bright colours in ATBU's style; the crest and the directorate's name; pictures of the Postgraduate School, where the directorate is, and the Senate Building,
cropped, at the top; a sliding row of the documents, in colour, to download; the chat in the middle with pages of the documents scattered round it; a clear sign that the chat can go on; an About page with the
idea, the people, the system, why it is better than asking an AI model directly, and whom it helps; the architecture as a chart to download, with the tools below it.

## Colours

| Name | Value | Where |
|---|---|---|
| gown | `#3b1a8f` | header, headings, the visitor's own questions, borders. A deeper, more purple form of the `#2f2d94` on atbu.edu.ng |
| night | `#210b57` | footer |
| hood | `#c8102e` | the one main button, the menu, small headings in an answer, faults |
| gold | `#f9d361` | ATBU's own gold: braid, crest ring, and on a rule only "used in the explanation" |
| bronze | `#b27a12` | the dark thread of the braid, never text |
| lilac, mist | `#f5f0ff`, `#e4d8ff` | page ground; the shelf and soft edges |
| ink, soft | `#1d1038`, `#55467a` | text; side notes |

Every document has one colour, the same on the shelf and on its rules, always under white text:

| Senior | Junior | Postgraduate | AI | Research ethics | Intellectual property | ICT | Act |
|---|---|---|---|---|---|---|---|
| `#3f35b5` | `#0d7068` | `#7b2cbf` | `#b5179e` | `#1b7a43` | `#b8420a` | `#1a62c4` | `#a3122f` |

Colour never stands alone: each card also carries its name.

## Letters

- **Marcellus** for headings: it has the cut of the lettering in the university's name. One weight, never for long text.
- **Atkinson Hyperlegible Next** for everything the assistant says: made for readers with low vision.
- **Charter, or the device's own serif,** for the words of a rule. So the rule and the explanation never look alike.
- Body 18 pixels, nothing under 16. Lines of at most 62 letters. Both fonts are served by us (open licence, beside the files).

## The chat page

```
purple: crest | name, university, directorate   / PG School / Senate /   red hood: Ask  About
gold braid
Download a rule book                                                    ( < ) ( > )
[Senior][Junior][Postgraduate][AI][Ethics] ...  slides sideways
    page of a        What do the ATBU rules say?              page of a
    rule book        [ Your question            ] [Find]      rule book
    (watermark)      "leave out names and private details"     (watermark)
                     three questions to try
purple footer: before you rely on an answer
```

The two buildings are cut on the slant of the hood, with a gold seam between. Under 1,152 pixels they lie as a band under the name, and the menu under them.

After the first question:

- The visitor's words stand in a purple bubble on the right, the answer in a white one on the left, the rules below it as coloured books.
- **Keep going:** under the newest answer stands a braid, an invitation and three follow-ups that fit most rules. Without an explanation there are no ready follow-ups, only the advice to ask in other words.
- The question box becomes **"Ask a follow-up"**, says "Question 3 of 6", and stays at the bottom of the screen. On a phone it is kept under a quarter of the height. On a very low screen it does not stick.
- While Reader works, braid is sewn along two lines. With reduced motion it stands still.

## The About page

"The team, and why we built this": who, the difficulty, the answer, as one flowing text with the director's face beside it; how it works, in six numbered steps joined by the braid (it is a real order); why not a general chatbot; where it helps (meetings, staff, students); the architecture; what it cannot do.

Rules for its words:

- Only what is true and checked. "Better than a general chatbot" is said as how it is built, because the two were never compared.
- The owner took out the section with the results of the 60 questions (2027-01-02). The page must go on saying that explanations can be wrong and that the rule itself counts. Before it goes online, decide whether the final test's results belong here.
- The notice about DeepSeek (an AI company in China that may keep what it is sent) was first moved here and then taken out, both by the owner (2027-01-02). Every picture of the system must go on showing DeepSeek as an outside service.

## The architecture chart

An academic flow chart (owner, 2027-01-02), drawn by `web/chart.py` in two shapes, wide and tall; the page shows the one that can be read. Three parts, as papers on such systems draw them: (a) the knowledge base and (b) the fine-tuning,
prepared once, and (c) the RAG steps for every question. The signs are the usual ones: box for a process, diamond for a decision, cylinder for stored data. F1, F2 and F3 tie each fine-tuned model to the places where it works. Red marks the one
outside service. Below it stand a caption, the figure in words (for screen readers and for everyone) and the skills and keywords.
Change it in `web/chart.py` only and run that: it writes the drawing into `about.html` and makes `architecture-computer.png` and `architecture-phone.png`. They hold no ATBU text and are in git.
Every box must be true of the system in use: the counts are those of `src/search.py` (1,533 rules), `runs/search-2-final` (2,881 questions) and `runs/reader9-2B-3408-epochs1` (3,186 examples). Only skills and tools really used may stand in the list.
One thing is simplified: the second search does not go through the re-ranker.
Models for the layout: the RAG survey (arXiv 2312.10997), Modular RAG (arXiv 2407.21059) and RAFT (arXiv 2403.10131).

## The scattered pages

`web/pictures.py` makes them: one inner page of each of the eight documents, its print in the colour of that book, on white paper. On a wide screen they lie scattered to the left and right of the talk, clearly to be seen (62%) and
never behind words. Where there is no room beside the talk (phones and tablets, under 1,152 pixels), all eight lie behind it at full strength (owner, 2027-01-02); the words then stand on white sheets, with wide gaps between the sheets where the pages show. They are decoration and hidden from screen readers.

## What is not in git

`web/private/` holds the crest, photographs, page pictures, where each came from (`source/SOURCES.txt`) and `people.json` (the text about the team and the purpose, names and positions). The repository is public, and permission for ATBU material is pending. Without that folder the page still works, with no pictures or names.

To add a person: put the photograph in `web/private/pictures/`, upright and at least 400 by 480 pixels, and its file name under `"photo"` in `people.json`. Until then the initials stand in the arch.

Downloads come from `data/raw/`, as the original PDFs. There are no Word versions: three documents are scans, and a converted copy could differ from the real rule. The two drafts are never offered.

## What must stay true

- Text contrast at least 4.5 to 1; every control at least 44 pixels; everything works by keyboard; no sideways scrolling of the page at 320 pixels or with text at 200%.
- Nothing is loaded from another site, and text from the server never becomes HTML.
- After a change: look at 390 and 1,440 pixels wide, with an answer open, and run an accessibility check on both pages.

## Before it goes online

1. Written permission, and the release bar in `docs/PLAN.md`.
2. The owner's decision on a notice that questions go to DeepSeek and may be kept there. Visitors are not told now, and data protection law may ask for it.
3. The directorate's agreement to carry its name, the crest, and the names and photographs of its people.
4. A look on a real phone and with a screen reader; neither is done.
