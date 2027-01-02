"""Makes the page's pictures from files that are not in git: the crest, two buildings, and a page of every rule book in that book's colour.

    .venv\\Scripts\\python.exe web\\pictures.py

Needs the files named in web/private/source/SOURCES.txt (all from the university's websites) and the PDFs in data/raw/.
Everything goes to web/private/pictures/, which is not in git: the repository is public and permission is pending.
"""
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

HERE = Path(__file__).parent
RAW, SOURCE, OUT = HERE.parent / "data" / "raw", HERE / "private" / "source", HERE / "private" / "pictures"
WIDE, SHAPE = 520, 1.3          # of a page: letters across, height to width
# the page of the PDF, counted from 1; the book's colour, as in style.css; the part of the page that is used (left, top, right, bottom)
LEAVES = (("cos-senior-2017", 11, "#3f35b5", (0, 0, 1, 1)), ("guidelines-pg-2025", 13, "#7b2cbf", (0, 0, 1, 1)), ("policy-ip", 9, "#b8420a", (.04, .02, .96, .98)), ("policy-ai", 5, "#b5179e", (0, 0, 1, 1)),
          ("cos-junior-2017", 9, "#0d7068", (0, 0, 1, 1)), ("laws-establishment", 5, "#a3122f", (.03, 0, .97, .97)), ("policy-research-ethics", 11, "#1b7a43", (.04, .02, .94, .98)), ("policy-ict", 12, "#1a62c4", (0, .03, .5, 1)))
BUILDINGS = (("pg-school.jpg", "pg-school.webp", (.05, .05, .95, 1)), ("senate.jpeg", "senate.webp", (.05, .05, .95, .95)))


def part(im, box):
    return im.crop(tuple(round(b * s) for b, s in zip(box, im.size * 2)))


def leaf(doc, page, ink, box):
    """One page of a rule book as a sheet of white paper with its print in the book's colour."""
    sheet = pymupdf.open(RAW / f"{doc}.pdf")[page - 1]
    zoom = 2 * WIDE / sheet.rect.width / (box[2] - box[0])
    p = sheet.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
    grey = part(Image.frombytes("L", (p.width, p.height), p.samples), box).point(lambda v: 255 if v > 205 else v)       # the grey of a scan goes
    grey = ImageOps.pad(grey, (WIDE * 2, round(WIDE * 2 * SHAPE)), color=255, centering=(.5, 0)).resize((WIDE, round(WIDE * SHAPE)), Image.LANCZOS)
    return ImageOps.colorize(grey, ink, "#ffffff")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    crest = Image.open(SOURCE / "atbu-crest.png").convert("RGBA")
    crest = crest.crop(crest.getbbox())
    crest.thumbnail((320, 320), Image.LANCZOS)
    crest.save(OUT / "crest.webp", quality=88)
    for n, given in enumerate(LEAVES, 1):
        leaf(*given).save(OUT / f"leaf-{n}.webp", quality=55)
    for source, name, box in BUILDINGS:
        im = part(Image.open(SOURCE / source).convert("RGB"), box)
        im.thumbnail((1000, 1000), Image.LANCZOS)
        im.save(OUT / name, quality=78)
    for f in sorted(OUT.glob("*.webp")):
        print(f.name, f.stat().st_size // 1024, "KB", Image.open(f).size)


if __name__ == "__main__":
    main()
