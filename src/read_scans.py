"""Read the scanned pages with text recognition (RapidOCR). Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\read_scans.py policy-ip [more documents] [--part 1/3]

Writes data/processed/scans/<document>/pNN.json (lines with their place on the page and how sure the reader is) and pNN.png (the
page picture, for the second reading and the judges). Pages already read are skipped, so run the same line again after a stop.
--part 1/3 reads every third page: run the three parts at the same time to finish sooner.
This is the first of two readings. A page is not usable until the second reading agrees or a judge has settled it.
"""
import json
import sys

import numpy as np
import pymupdf

from check_questions import ROOT

SCANS = ROOT / "data" / "processed" / "scans"
DPI = 200
THREADS = 2


def picture(page, dpi=DPI):
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    return pix, np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]


def rows(lines, share=0.5):
    """Put pieces that stand beside each other on one row, left to right. A number and its title come as two pieces."""
    top, bottom, left = (lambda l: min(p[1] for p in l["box"])), (lambda l: max(p[1] for p in l["box"])), (lambda l: min(p[0] for p in l["box"]))
    out = []
    for line in sorted(lines, key=lambda l: top(l) + bottom(l)):
        for row in out:
            a, b = min(map(top, row)), max(map(bottom, row))
            if min(b, bottom(line)) - max(a, top(line)) > share * min(b - a, bottom(line) - top(line)):
                row.append(line)
                break
        else:
            out.append([line])
    return [sorted(row, key=left) for row in out]


def text_of(lines):
    return "\n".join("  ".join(l["text"] for l in row) for row in rows(lines))


def main():
    args, part, of = sys.argv[1:], 1, 1
    if "--part" in args:
        at = args.index("--part")
        part, of = map(int, args[at + 1].split("/"))
        del args[at:at + 2]
    if not args:
        sys.exit(__doc__)
    from rapidocr_onnxruntime import RapidOCR
    engine = RapidOCR(intra_op_num_threads=THREADS, inter_op_num_threads=1)
    for doc in args:
        out = SCANS / doc
        out.mkdir(parents=True, exist_ok=True)
        for page in pymupdf.open(ROOT / "data" / "raw" / f"{doc}.pdf"):
            n = page.number + 1
            path = out / f"p{n:02d}.json"
            if (n - 1) % of != part - 1 or path.exists():
                continue
            pix, image = picture(page)
            pix.save(out / f"p{n:02d}.png")
            found, _ = engine(image)
            lines = [{"text": t, "sure": round(float(s), 3), "box": [[round(float(v)) for v in p] for p in box]} for box, t, s in found or []]
            path.write_text(json.dumps(lines, ensure_ascii=False), encoding="utf-8", newline="\n")
            print(doc, n, len(lines), "lines", round(sum(l["sure"] for l in lines) / max(1, len(lines)), 3), flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
