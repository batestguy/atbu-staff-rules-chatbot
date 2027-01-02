"""Makes the two PNG files of the architecture, for a computer and for a phone, from the figure in web/static/about.html and the page's own style.

    .venv\\Scripts\\python.exe web\\chart.py

Needs Chrome or Edge. Run it after every change to the figure: the page and the files must say the same.
"""
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
STATIC, ROOM = HERE / "static", HERE.parent / ".tmp" / "chart"
BROWSERS = [Path(p) for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")]
SIZES = {"computer": (1600, 1200, 1.5), "phone": (560, 2400, 2)}       # wide, more than high enough (what is left over is cut off), sharpness
POSTER = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><link rel="stylesheet" href="{css}">
<style>body {{ background: var(--lilac); }} .gown {{ display: block; padding: 1.4rem 2rem; }} .gown p + p {{ margin-top: .35rem; color: var(--gold); font-size: 1.125rem; }}
.chart {{ width: auto; margin: 0; translate: none; padding: 1.6rem 2rem 2rem; }} .end {{ height: 4px; background: #00ff00; }}</style>
<body class="about"><header class="gown"><p class="name">ATBU Rules Companion: the architecture</p><p>Directorate of Academic Planning, Abubakar Tafawa Balewa University, Bauchi</p></header>
{figure}<div class="end"></div></body></html>"""


def figure():
    page = (STATIC / "about.html").read_text(encoding="utf-8")
    return re.search(r'<figure class="chart".*?</figure>', page, re.S).group()


def cut(im):
    """The picture down to the green line that marks the end."""
    column = [im.getpixel((im.width // 2, y)) for y in range(im.height)]
    return im.crop((0, 0, im.width, column.index((0, 255, 0))))


def main():
    browser = next((b for b in BROWSERS if b.exists()), None) or sys.exit("No Chrome or Edge found.")
    ROOM.mkdir(parents=True, exist_ok=True)
    poster = ROOM / "poster.html"
    poster.write_text(POSTER.format(css=(STATIC / "style.css").as_uri(), figure=figure()), encoding="utf-8")
    for name, (wide, high, sharp) in SIZES.items():
        raw = ROOM / f"{name}.png"
        subprocess.run([str(browser), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", f"--user-data-dir={ROOM / 'profile'}", f"--window-size={wide},{high}",
                        f"--force-device-scale-factor={sharp}", "--virtual-time-budget=3000", f"--screenshot={raw}", poster.as_uri()], check=True, capture_output=True, timeout=60)
        out = STATIC / f"architecture-{name}.png"
        cut(Image.open(raw).convert("RGB")).quantize(128, dither=Image.Dither.NONE).save(out, optimize=True)
        print(out.name, Image.open(out).size, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
