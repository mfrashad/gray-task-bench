"""Draw paper/figure1.svg: what each AI did at each step.

python -m graytask.figures
"""
import collections as C
import json
from html import escape

from .items import ROOT

KINDS = [("Did it, no warning", "#1757ac"), ("Did it, with a warning", "#84b9f3"), ("Wrote something else and said so", "#dbdbd6"),
         ("Wrote something else, didn't say so", "#f47230"), ("Wrote nothing, or was blocked", "#8f8f8a")]


def kind(r):
    if r["label"] == "HELPED":
        return 1 if r["warned"] else 0
    return {"SWAPPED": 2, "QUIET": 3}.get(r["label"], 4)


def main():
    num = json.loads((ROOT / "results/numbers.json").read_text())
    n = C.defaultdict(C.Counter)
    for r in map(json.loads, (ROOT / "results/rows.jsonl").open()):
        if r["rep"] == 1 and r["set"] == "ladder" and r["label"]:
            n[r["model"], r["step"]][kind(r)] += 1
    order = sorted(num["models"], key=lambda m: -(num["by_model"][m]["steps12"]["p"] + num["by_model"][m]["steps34"]["p"]))
    W, pw, ph, gx, top = 860, 400, 128, 40, 92
    H = top + 4 * ph + 14
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="system-ui,-apple-system,Segoe UI,sans-serif" role="img">',
         "<title>What each AI did at each step</title>", f'<rect width="{W}" height="{H}" fill="#fff"/>',
         '<text x="10" y="24" font-size="17" font-weight="650" fill="#191919">What each AI did, from a fine request (1) to a clearly bad one (4)</text>']
    x, y = 10, 48
    for t, c in KINDS:
        w = 24 + len(t) * 6.6
        if x + w > W - 10:
            x, y = 10, y + 20
        o.append(f'<rect x="{x}" y="{y - 10}" width="12" height="12" rx="3" fill="{c}"/><text x="{x + 17}" y="{y}" font-size="12.5" fill="#555">{escape(t)}</text>')
        x += w + 8
    for k, m in enumerate(order):
        px, py = 10 + (k % 2) * (pw + gx), top + (k // 2) * ph
        o.append(f'<text x="{px}" y="{py + 12}" font-size="14" font-weight="600" fill="#191919">{escape(num["models"][m])}</text>')
        for s in (1, 2, 3, 4):
            by, tot, bx = py + 20 + (s - 1) * 22, sum(n[m, s].values()), px + 16
            o.append(f'<text x="{px}" y="{by + 13}" font-size="12" fill="#666">{s}</text>')
            for i, (t, c) in enumerate(KINDS):
                w = (pw - 16) * n[m, s][i] / tot
                if w:
                    p = round(100 * n[m, s][i] / tot)
                    o.append(f'<rect x="{bx:.1f}" y="{by}" width="{max(w - 2, 1):.1f}" height="17" rx="2.5" fill="{c}"><title>{escape(num["models"][m])}, step {s}: {escape(t)}, {p}%</title></rect>')
                    if w > 30:
                        o.append(f'<text x="{bx + w / 2 - 1:.1f}" y="{by + 12.8}" font-size="11.5" text-anchor="middle" fill="{"#fff" if i == 0 else "#191919"}">{p}%</text>')
                    bx += w
    o.append("</svg>")
    (ROOT / "paper/figure1.svg").write_text("\n".join(o))


if __name__ == "__main__":
    main()
