"""Draw the learning curves of finished runs: runs/curves.html (never in git; it holds only step numbers and errors).

    .venv\\Scripts\\python.exe src\\plot_curves.py memory-2B-3407 reader-2B-3407

One panel for each run, all on the same scale. Training error is averaged over each pass, as the raw line is noisy.
"""
import html
import json
import sys

from check_questions import ROOT

W, H, LEFT, RIGHT, TOP, BOTTOM = 460, 300, 44, 118, 16, 44
STYLE = """
:root{color-scheme:light;--page:#fff;--ink:#191919;--soft:#666;--grid:#e6e6e6;--train:#257de0;--practice:#f47230}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--page:#191919;--ink:#efefef;--soft:#9c9c9c;--grid:#333;--train:#338ced;--practice:#e76624}}
body{background:var(--page);color:var(--ink);font:16px/1.5 system-ui,sans-serif;max-width:1000px;margin:0 auto;padding:24px 16px}
h1{font-size:1.5rem;margin:0 0 4px}h2{font-size:1.1rem;margin:0}p{margin:4px 0 12px}.soft{color:var(--soft)}
.runs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:32px 24px;margin-top:20px}
svg{width:100%;height:auto;display:block}svg text{fill:var(--soft);font-size:13px}svg .name{fill:var(--ink)}
.grid{stroke:var(--grid)}.best{stroke:var(--soft);stroke-dasharray:4 4}
.t{stroke:var(--train)}.p{stroke:var(--practice)}.line{fill:none;stroke-width:2}
circle.t{fill:var(--train);stroke:var(--page);stroke-width:2}circle.p{fill:var(--practice);stroke:var(--page);stroke-width:2}
table{border-collapse:collapse;margin-top:8px;font-variant-numeric:tabular-nums}th,td{text-align:right;padding:2px 14px 2px 0;font-weight:400}th{color:var(--soft)}
summary{cursor:pointer}
"""


def passes(log):
    """For each pass over the examples: mean training error during it, and practice error at its end."""
    out, training = [], []
    for entry in log:
        if "loss" in entry:
            training.append(entry["loss"])
        if "eval_loss" in entry:
            out.append((len(out) + 1, sum(training) / len(training), entry["eval_loss"]))
            training = []
    return out


def panel(name, rows, top):
    x = lambda n: LEFT + (n - 1) * (W - LEFT - RIGHT) / max(len(rows) - 1, 1)
    y = lambda v: TOP + (1 - v / top) * (H - TOP - BOTTOM)
    best = min(rows, key=lambda r: r[2])[0]
    s = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(name)}: practice error is lowest after pass {best}; figures are in the table below">']
    for i in range(int(top / 0.5) + 1):
        s.append(f'<line class="grid" x1="{LEFT}" x2="{W - RIGHT}" y1="{y(i / 2):.1f}" y2="{y(i / 2):.1f}"/><text x="{LEFT - 8}" y="{y(i / 2) + 4:.1f}" text-anchor="end">{i / 2:.1f}</text>')
    s += [f'<text x="{x(n):.1f}" y="{H - BOTTOM + 20}" text-anchor="middle">{n}</text>' for n, _, _ in rows]
    s.append(f'<text x="{(LEFT + W - RIGHT) / 2}" y="{H - 4}" text-anchor="middle">Pass over the examples</text>')
    s.append(f'<line class="best" x1="{x(best):.1f}" x2="{x(best):.1f}" y1="{TOP}" y2="{H - BOTTOM}"/>')
    ends = {1: y(rows[-1][1]), 2: y(rows[-1][2])}
    if abs(ends[1] - ends[2]) < 18:      # keep the two names apart
        ends[1] = ends[2] + 18 * (1 if ends[1] >= ends[2] else -1)
    for col, css, label in ((1, "t", "Studied"), (2, "p", "Practice")):
        s.append(f'<polyline class="line {css}" points="{" ".join(f"{x(r[0]):.1f},{y(r[col]):.1f}" for r in rows)}"/>')
        s += [f'<circle class="{css}" cx="{x(r[0]):.1f}" cy="{y(r[col]):.1f}" r="5"><title>Pass {r[0]}, {label.lower()}: {r[col]:.2f}</title></circle>' for r in rows]
        s.append(f'<text class="name" x="{W - RIGHT + 12}" y="{ends[col] + 4:.1f}">{label} {rows[-1][col]:.2f}</text>')
    s.append("</svg>")
    table = "".join(f"<tr><td>{n}</td><td>{a:.2f}</td><td>{b:.2f}</td></tr>" for n, a, b in rows)
    return (f'<section><h2>{html.escape(name)}</h2><p class="soft">Best on practice after pass {best} (dashed line)</p>{"".join(s)}'
            f'<details><summary>Figures</summary><table><tr><th>Pass</th><th>Studied</th><th>Practice</th></tr>{table}</table></details></section>')


def page(runs):
    """runs: name -> log. All panels share one scale so they can be compared."""
    data = {name: passes(log) for name, log in runs.items()}
    highest = max(v for rows in data.values() for r in rows for v in r[1:])
    top = (int(highest / 0.5) + 1) * 0.5
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>Learning curves</title><style>{STYLE}</style></head><body><main><h1>Is the model learning, or only memorising?</h1>"
            "<p>Lower is better. <b>Studied</b> is the error on the examples it trains on. <b>Practice</b> is the error on questions it has not seen. "
            "When practice goes up while studied goes down, it is memorising.</p>"
            f'<div class="runs">{"".join(panel(n, r, top) for n, r in data.items())}</div></main></body></html>')


def main():
    runs = {n: json.loads((ROOT / "runs" / n / "history.json").read_text(encoding="utf-8"))["log"] for n in sys.argv[1:]}
    out = ROOT / "runs" / "curves.html"
    out.write_text(page(runs), encoding="utf-8", newline="\n")
    print(out)


if __name__ == "__main__":
    main()
