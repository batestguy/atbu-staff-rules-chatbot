"""Makes the page's pictures from files that are not in git: the crest, and pages of the rule books as purple watermarks.

    .venv\\Scripts\\python.exe web\\pictures.py

Needs web/private/source/atbu-crest.png (the university's website, wp-content/uploads/2021/05/cropped-logo-atbu-alumni.png) and the PDFs in data/raw/.
Everything goes to web/private/pictures/, which is not in git: the repository is public and permission is pending.
"""
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

HERE = Path(__file__).parent
RAW, SOURCE, OUT = HERE.parent / "data" / "raw", HERE / "private" / "source", HERE / "private" / "pictures"
LEAVES = (("guidelines-pg-2025", 13), ("laws-establishment", 5), ("cos-senior-2017", 11), ("policy-ai", 5))       # page of the PDF, counted from 1
INK, WIDE = (75, 32, 160), 760


def leaf(doc, page):
    """One page of a rule book: its print in purple, the paper see-through."""
    sheet = pymupdf.open(RAW / f"{doc}.pdf")[page - 1]
    zoom = WIDE / sheet.rect.width
    p = sheet.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
    grey = Image.frombytes("L", (p.width, p.height), p.samples)
    out = Image.new("RGBA", grey.size, (*INK, 0))
    out.putalpha(ImageOps.invert(grey).point(lambda v: 0 if v < 40 else v))       # the grey of a scan goes
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    crest = Image.open(SOURCE / "atbu-crest.png").convert("RGBA")
    crest = crest.crop(crest.getbbox())
    crest.thumbnail((320, 320), Image.LANCZOS)
    crest.save(OUT / "crest.webp", quality=88)
    for n, (doc, page) in enumerate(LEAVES, 1):
        leaf(doc, page).save(OUT / f"leaf-{n}.webp", quality=60)
    for f in sorted(OUT.glob("*.webp")):
        print(f.name, f.stat().st_size // 1024, "KB", Image.open(f).size)


if __name__ == "__main__":
    main()
