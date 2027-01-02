"""Draws the architecture figure: wide for a computer, tall for a phone. Puts both into web/static/about.html and makes the two PNG files from them.

    .venv\\Scripts\\python.exe web\\chart.py

Needs Chrome or Edge. Change the figure here, never in about.html, and run this again: the page and the files must say the same.
The shapes follow the usual flow chart signs (ISO 5807): box = process, diamond = decision, cylinder = stored data, rounded = start and end, folded sheet = documents.
"""
import re
import subprocess
import sys
from html import escape
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
STATIC, ROOM = HERE / "static", HERE.parent / ".tmp" / "chart"
BROWSERS = [Path(p) for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")]
SIZES = {"computer": (1280, 1300, 2), "phone": (540, 3200, 2)}       # wide, more than high enough (what is left over is cut off), sharpness
INK, GREY, PLAIN = "#1d1038", "#55467a", "#ffffff"
LOOK = {"step": (PLAIN, INK), "store": ("#dff1ee", "#0d7068"), "tuned": ("#f9e3f5", "#b5179e"), "outside": ("#fde8eb", "#c8102e"), "end": ("#e4d8ff", "#3b1a8f"), "choice": ("#fdf0c4", "#8a5c00")}
TITLE, CAPTION = "ATBU Rules Companion: system architecture", "Retrieval-augmented generation (RAG) with fine-tuned retrieval, re-ranking and generation models"
SAYS = ("Flow chart of the system in three parts: a, building the knowledge base; b, fine-tuning three models; c, retrieval-augmented generation for every question. The same steps follow in words below the figure.")


class Figure:
    def __init__(self, name, wide, high):
        self.name, self.wide, self.high, self.out = name, wide, high, []

    def text(self, x, y, words, size=14, bold=False, color=INK, anchor="middle"):
        self.out.append(f'<text x="{x:g}" y="{y:g}" font-size="{size}" text-anchor="{anchor}" fill="{color}"{" font-weight=\"700\"" if bold else ""}>{escape(words)}</text>')

    def part(self, x, y, w, h, title, indent=14):
        self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#faf8ff" stroke="#8a78b8" stroke-dasharray="6 4"/>')
        self.text(x + indent, y + 25, title, 16, True, "#3b1a8f", "start")

    def node(self, x, y, w, h, title, *lines, look="step", shape="box", tag=""):
        """Draws one sign with its words in the middle; x and y are its upper left corner."""
        fill, edge = LOOK[look]
        style, mid, drop = f'fill="{fill}" stroke="{edge}" stroke-width="1.6"', x + w / 2, 0
        if shape == "store":
            self.out.append(f'<path d="M{x} {y + 8}v{h - 16}a{w / 2:g} 8 0 0 0 {w} 0v-{h - 16}a{w / 2:g} 8 0 0 0 -{w} 0a{w / 2:g} 8 0 0 0 {w} 0" {style}/>')
            drop = 6
        elif shape == "choice":
            self.out.append(f'<path d="M{mid:g} {y}L{x + w} {y + h / 2:g}L{mid:g} {y + h}L{x} {y + h / 2:g}Z" {style}/>')
        elif shape == "sheet":
            self.out.append(f'<path d="M{x} {y}h{w - 14}l14 14v{h - 14}h-{w}ZM{x + w - 14} {y}v14h14" {style}/>')
            drop = 5
        else:
            self.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{min(h / 2, 24) if shape == "end" else 3:g}" {style}/>')
        top = y + h / 2 + drop - (len(lines) * 17) / 2 + 5
        self.text(mid, top, title, 15, True)
        for i, line in enumerate(lines, 1):
            self.text(mid, top + 17 * i, line, 13.5)
        if tag:
            self.out.append(f'<circle cx="{x + w - 2}" cy="{y + 2}" r="13" fill="{LOOK["tuned"][1]}"/>')
            self.text(x + w - 2, y + 6.5, tag, 13, True, "#ffffff")

    def line(self, *points, dashed=False, words="", at=None, anchor="middle"):
        """An arrow through the points, with words beside it."""
        self.out.append(f'<path d="M{"L".join(f"{x:g} {y:g}" for x, y in points)}" fill="none" stroke="{GREY}" stroke-width="1.7"{" stroke-dasharray=\"5 4\"" if dashed else ""} marker-end="url(#tip-{self.name})"/>')
        if words:
            self.text(*at, words, 13, color=GREY, anchor=anchor)

    def svg(self):
        tip = f'<defs><marker id="tip-{self.name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10Z" fill="{GREY}"/></marker></defs>'
        return f'<svg class="{self.name}" viewBox="0 0 {self.wide} {self.high}" role="img" aria-label="{escape(SAYS)}">{tip}{"".join(self.out)}</svg>'


def key(f, spots):
    """What the signs mean."""
    for (x, y), (look, shape, words) in zip(spots, (("step", "box", "process"), ("store", "store", "stored data"), ("choice", "choice", "decision"), ("tuned", "box", "F1 to F3: fine-tuned by us"), ("outside", "box", "outside service")), strict=True):
        f.node(x, y, 30, 24, "", look=look, shape=shape)
        f.text(x + 38, y + 17, words, 13.5, anchor="start")


def computer():
    f = Figure("computer", 1200, 860)
    f.part(10, 8, 575, 352, "(a) Knowledge base (offline)")
    f.node(28, 52, 150, 76, "ATBU documents", "8 PDF files,", "some scanned", shape="sheet")
    f.node(214, 52, 158, 76, "Text extraction", "PyMuPDF, and OCR", "with RapidOCR")
    f.node(410, 52, 158, 76, "Chunking by rule", "1,533 rules with", "section and page")
    f.node(410, 170, 158, 64, "Embedding", "bge-small-en-v1.5", look="tuned", tag="F1")
    f.node(410, 274, 158, 64, "Document expansion", "everyday phrasings")
    f.node(214, 166, 158, 72, "Vector index", "dense", look="store", shape="store")
    f.node(214, 270, 158, 72, "BM25 index", "sparse", look="store", shape="store")
    f.line((178, 90), (212, 90))
    f.line((372, 90), (408, 90))
    f.line((489, 128), (489, 168))
    f.line((410, 112), (394, 112), (394, 306), (408, 306))
    f.line((410, 202), (374, 202))
    f.line((410, 322), (374, 322))

    f.part(605, 8, 585, 352, "(b) Fine-tuning (offline, Google Colab)")
    f.node(622, 52, 165, 76, "Question synthesis", "an LLM writes questions", "from the rules")
    f.node(818, 52, 158, 76, "Quality control", "LLM as judge,", "test rules held out")
    f.node(1008, 48, 165, 84, "Training sets", "2,881 questions,", "3,186 examples", look="store", shape="store")
    f.line((787, 90), (816, 90))
    f.line((976, 90), (1006, 90))
    f.node(622, 174, 165, 82, "Retriever", "contrastive learning,", "hard negatives", look="tuned", tag="F1")
    f.node(815, 174, 165, 82, "Re-ranker", "cross-encoder,", "LambdaLoss", look="tuned", tag="F2")
    f.node(1008, 174, 165, 82, "Generator", "LoRA on Qwen3.5-2B,", "with retrieved rules", look="tuned", tag="F3")
    f.line((1090, 132), (1090, 172))
    f.line((1090, 152), (704, 152), (704, 172))
    f.line((897, 152), (897, 172))
    f.node(622, 292, 358, 50, "Export to ONNX", "for the processor, no graphics card")
    f.node(1008, 292, 165, 50, "Quantisation", "4-bit GGUF")
    f.line((704, 256), (704, 290))
    f.line((897, 256), (897, 290))
    f.line((1090, 256), (1090, 290))

    f.part(10, 380, 1180, 410, "(c) Retrieval-augmented generation, RAG (online, for every question; LangGraph)", 305)
    f.node(28, 478, 130, 80, "Question", "and the chat", "so far", look="end", shape="end")
    f.node(196, 478, 176, 80, "Hybrid retrieval", "BM25 and", "dense vectors", look="tuned", tag="F1")
    f.node(412, 478, 142, 80, "Rank fusion", "weighted RRF")
    f.node(594, 478, 156, 80, "Re-ranking", "reads the first 15", look="tuned", tag="F2")
    f.node(790, 478, 172, 80, "LLM agent", "DeepSeek picks from", "the first 20 rules", look="outside")
    f.node(1002, 463, 176, 110, "Enough", "evidence?", look="choice", shape="choice")
    f.line((214, 202), (196, 202), (196, 440), (226, 440), (226, 476))
    f.line((293, 342), (293, 476))
    for a, b in ((158, 194), (372, 410), (554, 592), (750, 788), (962, 1000)):
        f.line((a, 518), (b, 518))
    f.line((1090, 463), (1090, 432), (340, 432), (340, 476), words="no: the agent rewrites the query and searches once more", at=(715, 424))
    f.node(1005, 636, 170, 76, "Evidence", "the 8 best rules,", "word for word", look="store", shape="store")
    f.node(800, 636, 166, 76, "Augmented prompt", "rules, question", "and chat")
    f.node(594, 636, 166, 76, "Generator", "Reader explains in", "plain English", look="tuned", tag="F3")
    f.node(374, 619, 180, 110, "Grounded?", "rule and figures", look="choice", shape="choice")
    f.node(28, 622, 200, 146, "Answer", "1. the rules themselves", "2. the explanation, with", "the rule it rests on", look="end", shape="end")
    f.line((1090, 573), (1090, 634), words="yes", at=(1100, 610), anchor="start")
    f.line((672, 558), (672, 594), (1040, 594), (1040, 638), dashed=True, words="if the agent does not answer within 8 seconds", at=(850, 588))
    f.line((1005, 674), (968, 674))
    f.line((800, 674), (762, 674))
    f.line((594, 674), (556, 674))
    f.line((374, 674), (230, 674), words="yes", at=(300, 667))
    f.line((464, 729), (464, 742), (230, 742), words="no: rules only", at=(320, 736))
    f.line((1090, 712), (1090, 764), (230, 764), words="the rules are shown first, before any explanation", at=(760, 757))
    key(f, [(180, 818), (300, 818), (440, 818), (570, 818), (805, 818)])
    return f


def phone():
    f = Figure("phone", 400, 2150)
    f.part(6, 6, 388, 512, "(a) Knowledge base (offline)")
    f.node(95, 46, 210, 62, "ATBU documents", "8 PDF files, some scanned", shape="sheet")
    f.node(95, 138, 210, 62, "Text extraction", "PyMuPDF, OCR (RapidOCR)")
    f.node(95, 230, 210, 62, "Chunking by rule", "1,533 rules, section, page")
    f.node(24, 334, 160, 62, "Embedding", "bge-small-en-v1.5", look="tuned", tag="F1")
    f.node(216, 334, 160, 62, "Document expansion", "everyday phrasings")
    f.node(24, 430, 160, 70, "Vector index", "dense", look="store", shape="store")
    f.node(216, 430, 160, 70, "BM25 index", "sparse", look="store", shape="store")
    f.line((200, 108), (200, 136))
    f.line((200, 200), (200, 228))
    f.line((200, 292), (200, 312), (104, 312), (104, 332))
    f.line((200, 312), (296, 312), (296, 332))
    f.line((104, 396), (104, 430))
    f.line((296, 396), (296, 430))

    f.part(6, 532, 388, 590, "(b) Fine-tuning (offline, Google Colab)")
    f.node(75, 572, 250, 62, "Question synthesis", "an LLM writes them from the rules")
    f.node(75, 664, 250, 62, "Quality control", "LLM as judge, test rules held out")
    f.node(75, 754, 250, 74, "Training sets", "2,881 questions, 3,186 examples", look="store", shape="store")
    f.line((200, 634), (200, 662))
    f.line((200, 726), (200, 754))
    f.node(54, 856, 186, 72, "Retriever", "contrastive learning,", "hard negatives", look="tuned", tag="F1")
    f.node(54, 944, 186, 72, "Re-ranker", "cross-encoder,", "LambdaLoss", look="tuned", tag="F2")
    f.node(54, 1032, 186, 72, "Generator", "LoRA on Qwen3.5-2B,", "with retrieved rules", look="tuned", tag="F3")
    f.node(282, 856, 98, 160, "ONNX", "export for", "use without", "a graphics", "card")
    f.node(282, 1032, 98, 72, "GGUF", "4-bit", "quantisation")
    for y in (892, 980, 1068):
        f.line((75, 791), (28, 791), (28, y), (52, y))
        f.line((240, y), (280, y))

    f.part(6, 1136, 388, 926, "(c) RAG (online, LangGraph)")
    f.node(95, 1176, 210, 56, "Question", "and the chat so far", look="end", shape="end")
    f.node(95, 1262, 210, 62, "Hybrid retrieval", "both indexes from (a)", look="tuned", tag="F1")
    f.node(95, 1354, 210, 56, "Rank fusion", "weighted RRF")
    f.node(95, 1440, 210, 56, "Re-ranking", "reads the first 15", look="tuned", tag="F2")
    f.node(95, 1526, 210, 62, "LLM agent", "DeepSeek, picks from 20", look="outside")
    f.node(110, 1618, 180, 88, "Enough", "evidence?", look="choice", shape="choice")
    f.node(95, 1742, 210, 66, "Evidence", "the 8 best rules, word for word", look="store", shape="store")
    f.node(95, 1836, 210, 62, "Generator", "rules + question + chat", look="tuned", tag="F3")
    f.node(190, 1926, 170, 96, "Grounded?", "rule, figures", look="choice", shape="choice")
    f.node(20, 1926, 120, 96, "Answer", "1. the rules", "2. explanation", look="end", shape="end")
    for a, b in ((1232, 1260), (1324, 1352), (1410, 1438), (1496, 1524), (1588, 1616), (1808, 1834)):
        f.line((200, a), (200, b))
    f.line((200, 1706), (200, 1742), words="yes", at=(208, 1727), anchor="start")
    f.line((290, 1662), (366, 1662), (366, 1293), (307, 1293), words="no: search", at=(332, 1650))
    f.text(332, 1680, "once more", 13, color=GREY)
    f.line((95, 1468), (40, 1468), (40, 1776), (93, 1776), dashed=True, words="no reply", at=(46, 1626), anchor="start")
    f.text(46, 1642, "in 8 s", 13, color=GREY, anchor="start")
    f.line((275, 1898), (275, 1926))
    f.line((190, 1974), (142, 1974), words="yes", at=(168, 1967))
    f.line((275, 2022), (275, 2044), (80, 2044), (80, 2024), words="no: rules only", at=(180, 2038))
    f.line((95, 1792), (60, 1792), (60, 1924), words="shown", at=(54, 1850), anchor="end")
    f.text(54, 1866, "first", 13, color=GREY, anchor="end")
    key(f, [(14, 2076), (130, 2076), (270, 2076), (14, 2114), (250, 2114)])
    return f


POSTER = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><link rel="stylesheet" href="{css}">
<style>body {{ margin: 0; background: #fff; }} header {{ padding: {pad} {pad} 0; text-align: center; }} .t {{ font: 400 {big}/1.15 var(--title); color: var(--gown); text-wrap: balance; }} .c {{ margin-top: .4rem; line-height: 1.35; text-wrap: balance; }}
svg {{ display: block !important; width: calc(100% - 2 * {pad}); height: auto; margin: 1rem {pad}; }} .u {{ padding: 0 {pad} 1.2rem; text-align: center; font-size: 1rem; text-wrap: balance; }} .end {{ height: 4px; background: #00ff00; }}</style>
<body class="chart"><header><p class="t">{title}</p><p class="c">{caption}</p></header>{svg}
<p class="u">Directorate of Academic Planning, Abubakar Tafawa Balewa University, Bauchi</p><div class="end"></div></body></html>"""


def cut(im):
    """The picture down to the green line that marks the end."""
    column = [im.getpixel((im.width // 2, y)) for y in range(im.height)]
    return im.crop((0, 0, im.width, column.index((0, 255, 0))))


def main():
    browser = next((b for b in BROWSERS if b.exists()), None) or sys.exit("No Chrome or Edge found.")
    ROOM.mkdir(parents=True, exist_ok=True)
    figures = {"computer": computer().svg(), "phone": phone().svg()}
    page = STATIC / "about.html"
    html = page.read_text(encoding="utf-8")
    html, n = re.subn(r"(<!-- chart:.*?-->\n).*?(\s*<!-- end of drawing -->)", lambda m: m[1] + "\n".join("      " + s for s in figures.values()) + m[2], html, flags=re.S)
    assert n == 1, "about.html has lost the two marks between which the figure stands"
    page.write_text(html, encoding="utf-8", newline="\n")
    for name, (wide, high, sharp) in SIZES.items():
        raw, poster = ROOM / f"{name}.png", ROOM / f"{name}.html"
        pad, big = ("2rem", "2.25rem") if name == "computer" else ("1rem", "1.75rem")
        poster.write_text(POSTER.format(css=(STATIC / "style.css").as_uri(), svg=figures[name], title=TITLE, caption=CAPTION, pad=pad, big=big), encoding="utf-8")
        subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", f"--user-data-dir={ROOM / 'profile'}", f"--window-size={wide},{high}",
                        f"--force-device-scale-factor={sharp}", "--virtual-time-budget=3000", f"--screenshot={raw}", poster.as_uri()], check=True, capture_output=True, timeout=60)
        out = STATIC / f"architecture-{name}.png"
        cut(Image.open(raw).convert("RGB")).quantize(128, dither=Image.Dither.NONE).save(out, optimize=True)
        print(out.name, Image.open(out).size, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
