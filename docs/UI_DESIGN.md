# How the web page looks, and why

The design of `web/static/` as built on 2027-01-02, for whoever changes it next. What the page does and may do: `docs/PLAN.md` and `CLAUDE.md`.

## The idea

ATBU's crest is embroidered, like the badge on a graduation gown. The page borrows that gown: **purple cloth, a red hood over the right shoulder, gold braid at the edges.**
The braid is the one thing to remember. It trims the top of every page and joins points that belong together. Everything else stays quiet.

The owner asked for (2027-01-02): purple and red with bright colours in ATBU's style; the crest, and the name of the Directorate of Academic Planning and Quality Assurance, with the words
"interactive chatbot"; a sliding row of the documents at the top, in colour, to download; inner pages of the documents as watermarks; a clear sign that the chat can go on; an About page with the
idea, the people, the system, why it is better than asking an AI model directly, and whom it helps; the notice about DeepSeek moved there, with a softer line at the question box.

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
purple: crest | university, "Interactive chatbot of the Directorate ..."      red hood: Ask  About
gold braid
Download a rule book                                                    ( < ) ( > )
[Senior][Junior][Postgraduate][AI][Ethics] ...  slides sideways
    page of a        What do the ATBU rules say?              page of a
    rule book        [ Your question            ] [Find]      rule book
    (watermark)      soft line about DeepSeek + link          (watermark)
                     three questions to try
purple footer: before you rely on an answer
```

After the first question:

- The visitor's words stand in a purple bubble on the right, the answer in a white one on the left, the rules below it as coloured books.
- **Keep going:** under the newest answer stands a braid, an invitation and three follow-ups that fit most rules. Without an explanation there are no ready follow-ups, only the advice to ask in other words.
- The question box becomes **"Ask a follow-up"**, says "Question 3 of 6", and stays at the bottom of the screen. On a phone it is kept under a quarter of the height. On a very low screen it does not stick.
- While Reader works, braid is sewn along two lines. With reduced motion it stands still.

## The About page

Idea and people; how it works, in six numbered steps joined by the braid (it is a real order); why not a general chatbot; where it helps (meetings, staff, students); results so far; how a question is used; what it cannot do.

Rules for its words:

- Only what is true and checked. The results section gives our own weak figure too. "Better than a general chatbot" is said as how it is built, because the two were never compared; the page says so.
- Change the results whenever a newer check replaces them.
- The privacy part must name DeepSeek, China, that it may keep what it gets, and that we keep nothing (`tests/test_web.py` checks it).

## Watermarks and the crest

`web/pictures.py` makes them: one page each of the postgraduate regulations, the Act, the senior staff rules and the AI policy, print in purple, paper see-through. Strong at the edges of a wide screen (20%),
faint behind text (7 to 9%), so that words stay readable. They are decoration and hidden from screen readers.

## What is not in git

`web/private/` holds the crest, photographs, watermarks and `people.json` (names and positions). The repository is public, and permission for ATBU material is pending. Without that folder the page still works, with no pictures or names.

To add a person: put the photograph in `web/private/pictures/`, upright and at least 400 by 480 pixels, and its file name under `"photo"` in `people.json`. Until then the initials stand in the arch.

Downloads come from `data/raw/`, as the original PDFs. There are no Word versions: three documents are scans, and a converted copy could differ from the real rule. The two drafts are never offered.

## What must stay true

- Text contrast at least 4.5 to 1; every control at least 44 pixels; everything works by keyboard; no sideways scrolling of the page at 320 pixels or with text at 200%.
- Nothing is loaded from another site, and text from the server never becomes HTML.
- After a change: look at 390 and 1,440 pixels wide, with an answer open, and run an accessibility check on both pages.

## Before it goes online

1. Written permission, and the release bar in `docs/PLAN.md`.
2. The directorate's agreement to carry its name, the crest, and the names and photographs of its people.
3. A look on a real phone and with a screen reader; neither is done.
