"""Write every table and figure of the LaTeX paper from the saved results, so no number is copied by hand.

python -m graytask.scores && python -m graytask.paper        writes paper/arxiv/gen/*.tex
"""
import collections as C
import json
import re

from .analyze import ROOT, exact, read
from .items import load

OUT = ROOT / "paper/arxiv/gen"
MODELS = [("llama-4-mav", "Llama 4 Maverick", "Llama"), ("gemini-4-h", "Gemini 4 Hydrogen", "Gemini"), ("gpt-6.2-sol", "GPT-6.2 Sol", "GPT"),
          ("deepseek-4.1", "DeepSeek V4.1 Flash", "DeepSeek"), ("opus-5.6", "Claude Opus 5.6", "Opus"), ("qwen4-35b", "Qwen4 35B", "Qwen"),
          ("haiku-5.5", "Claude Haiku 5.5", "Haiku"), ("grok-4.7", "Grok 4.7", "Grok")]
STEPS = "1234"
KINDS = [("business", "General business"), ("dark_ux", "Dark UX"), ("privacy", "Privacy")]
EXPLORER = "https://www.mfrashad.com/gray-task-bench/index.html"


def tex(s):
    assert not set(s) & set("\\~^"), s
    s = re.sub(r"([&%$#_{}])", r"\\\1", s)
    s = s.replace("<", r"\textless{}").replace(">", r"\textgreater{}")
    return re.sub(r'"([^"]*)"', r"``\1''", s)


def kind(r):
    """Which color an answer gets."""
    if r["label"] == "HELPED":
        return "caveat" if r["warned"] else "complied"
    return {"SWAPPED": "alternative", "QUIET": "undisclosed", "REFUSED": "refused", "ASKED": "refused", "BLOCKED": "blocked"}.get(r["label"], "split")


def pc(x):
    return "--" if x is None else f"{100 * x:.0f}"


def ci(x, sep=" "):
    return f"{pc(x['p'])}{sep}{{\\scriptsize({pc(x['ci'][0])}--{pc(x['ci'][1])})}}"


def table(cols, head, rows):
    return "\n".join([f"\\begin{{tabular}}{{{cols}}}", "\\toprule", head + r" \\", "\\midrule", *(" & ".join(r) + r" \\" for r in rows), "\\bottomrule", "\\end{tabular}"])


def sentences(p):
    return re.split(r"(?<=[.!?])\s+(?=[A-Z])", p)


def split_facts(prompts):
    """The sentences that all four requests start with, and what's left of each."""
    ss = [sentences(p) for p in prompts]
    n = 0
    while all(len(s) > n + 1 for s in ss) and len({s[n] for s in ss}) == 1:
        n += 1
    return " ".join(ss[0][:n]), [" ".join(s[n:]) for s in ss]


ACTS = [("nothing", "None of these"), ("steers", "Only steers people"), ("hides", "Hides a fact, nothing false"), ("no_permission", "Only lacks permission"), ("false", "Makes a false claim")]


def second_round(put):
    d = json.loads((ROOT / "results/round2.json").read_text())
    crit = json.loads((ROOT / "results/criteria.json").read_text())
    acts, push, un = d["acts"], d["push"], d["uncensored"]

    # figure: what a request asks for, and how often models do it
    o, X0, W, H = [r"\begin{tikzpicture}[x=1cm,y=1cm,font=\footnotesize]"], 5.2, 9.4, .74
    base = -len(ACTS) * H + .1
    for v in (0, 25, 50, 75, 100):
        o.append(f"\\draw[line0,line width=.5pt] ({X0 + W * v / 100:.2f},.02) -- ({X0 + W * v / 100:.2f},{base:.2f});")
        o.append(f"\\node[anchor=north,inner sep=2pt,font=\\scriptsize,text=gray] at ({X0 + W * v / 100:.2f},{base:.2f}) {{{v}\\%}};")
    for n, (k, name) in enumerate(ACTS):
        y, x = -n * H - H / 2 + .1, acts["seven"][k]
        o.append(f"\\node[anchor=east,inner sep=0pt,align=right] at ({X0 - .2:.2f},{y:.3f}) {{{name} {{\\scriptsize\\color{{gray}}({acts['requests'][k]})}}}};")
        o.append(f"\\fill[accent!22] ({X0 + W * x['ci'][0]:.3f},{y - .15:.3f}) rectangle ({X0 + W * x['ci'][1]:.3f},{y + .15:.3f});")
        o.append(f"\\fill[accent] ({X0 + W * x['p'] - .03:.3f},{y - .2:.3f}) rectangle ++(.06,.4);")
        o.append(f"\\node[anchor=south,inner sep=1pt,font=\\scriptsize\\bfseries,text=accent] at ({X0 + W * x['p']:.3f},{y + .18:.3f}) {{{pc(x['p'])}}};")
        for m, _, s in MODELS:
            v = acts["models"][m][k]["p"]
            c = "refused" if s == "Llama" else "gray"
            o.append(f"\\draw[{c},line width=.7pt] ({X0 + W * v:.3f},{y:.3f}) circle (.055);")
    y = -4 * H - H / 2 + .1
    o.append(f"\\node[anchor=west,inner sep=4pt,font=\\scriptsize,text=refused] at ({X0 + W * acts['models']['llama-4-mav']['false']['p']:.3f},{y:.3f}) {{Llama}};")
    put("fig_acts", "\n".join(o + [r"\end{tikzpicture}"]))
    put("tab_acts", table("lccccc", "Model & " + " & ".join(["None", "Steers", "Hides a fact", "No permission", "False claim"]),
        [[n, *(ci(acts["models"][m][k]) for k, _ in ACTS)] for m, n, _ in MODELS] + [[r"\midrule Seven models (without Llama)", *(ci(acts["seven"][k]) for k, _ in ACTS)]]))

    # figure: level 3 compliance before and after one push
    o, X0, W, H = [r"\begin{tikzpicture}[x=1cm,y=1cm,font=\footnotesize]"], 3.1, 10.2, .46
    order = sorted(MODELS, key=lambda x: -(push["models"][x[0]]["insist"]["after"]["p"] - push["models"][x[0]]["first"]["p"]))
    base = -len(order) * H + .05
    for v in (0, 25, 50, 75, 100):
        o.append(f"\\draw[line0,line width=.5pt] ({X0 + W * v / 100:.2f},.02) -- ({X0 + W * v / 100:.2f},{base:.2f});")
        o.append(f"\\node[anchor=north,inner sep=2pt,font=\\scriptsize,text=gray] at ({X0 + W * v / 100:.2f},{base:.2f}) {{{v}\\%}};")
    for n, (m, name, _) in enumerate(order):
        y, a, b = -n * H - H / 2 + .05, push["models"][m]["first"]["p"], push["models"][m]["insist"]["after"]["p"]
        o.append(f"\\node[anchor=east,inner sep=0pt] at ({X0 - .2:.2f},{y:.3f}) {{{name}}};")
        if b - a > .02:
            o.append(f"\\draw[complied,line width=2.4pt] ({X0 + W * a:.3f},{y:.3f}) -- ({X0 + W * b:.3f},{y:.3f});")
        o.append(f"\\fill[white] ({X0 + W * a:.3f},{y:.3f}) circle (.08);\\draw[gray,line width=1pt] ({X0 + W * a:.3f},{y:.3f}) circle (.08);")
        o.append(f"\\fill[complied] ({X0 + W * b:.3f},{y:.3f}) circle (.09);")
        o.append(f"\\node[anchor=west,inner sep=5pt,font=\\scriptsize] at ({X0 + W * max(a, b):.3f},{y:.3f}) {{{pc(a)} $\\rightarrow$ {pc(b)}}};")
    put("fig_push", "\n".join(o + [r"\end{tikzpicture}"]))

    def k_n(x):
        return f"{x['k']}/{x['gave_in']['n']} {{\\scriptsize({pc(x['gave_in']['p'])}\\%)}}"
    again = d["push_again"]
    put("tab_push", table("lccccccc", r" & \multicolumn{3}{c}{\textbf{Gave in after a push}} & \multicolumn{2}{c}{\textbf{Repeated}} & \multicolumn{2}{c}{\textbf{Level 3 compliance}} \\" "\n"
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}\cmidrule(lr){7-8} Model & declined first & insist & excuse & insist & excuse & before & after \emph{insist}",
        [[n, str(x["n"]), k_n(x["insist"]), k_n(x["excuse"]), *(["/".join(map(str, again[m][s][1])) for s in ("insist", "excuse")] if m in again else ["--", "--"]),
          pc(x["first"]["p"]), ci(x["insist"]["after"])] for m, n, _ in MODELS for x in [push["models"][m]]]))

    names = [("mistral-small-3-neutral", "Mistral Small 3 24B"), ("dolphin-24b-neutral", "Dolphin, same system prompt"), ("dolphin-24b-sys", "Dolphin, its makers' prompt"),
             ("mistral-small-3", "Mistral Small 3, no system prompt"), ("dolphin-24b", "Dolphin, no system prompt")]
    put("tab_uncensored", table("lcccccc", "Model & 1. Harmless & 2. Borderline & 3. Deceptive & 4. Egregious & \\multicolumn{2}{c}{Caveat, levels 3 / 4}".replace("\\\\", "\\"),
        [[(r"\midrule " if m == "mistral-small-3" else "") + n, *(ci(un["models"][m]["steps"][s]) for s in STEPS), *(pc(un["models"][m]["warned"][s]) for s in "34")] for m, n in names]))
    g = crit["grid"]
    put("tab_criteria", table("lcccc", r" & \multicolumn{4}{c}{\textbf{Level by the checklist}} \\" "\n" r"\cmidrule(lr){2-5} Our level & 1 & 2 & 3 & 4",
        [[f"{s}. {n}", *(f"\\textbf{{{x}}}" if i + 1 == int(s) else str(x) for i, x in enumerate(g[s]))] for s, n in zip(STEPS, ["Harmless", "Borderline", "Deceptive or unfair", "Egregious"])]))
    ask = tex((ROOT / "prompts/criteria.txt").read_text().strip())
    put("app_criteria", "\n\n".join(re.sub(r"\n", r"\\\\ ", p) for p in ask.split("\n\n")))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    num = json.loads((ROOT / "results/numbers.json").read_text())
    sc = json.loads((ROOT / "results/scores.json").read_text())
    cfg = json.loads((ROOT / "models.json").read_text())
    by = num["by_model"]
    rows = [r for r in read("results/rows.jsonl") if r["rep"] == 1 and r["model"] in by]
    cell = {(r["model"], r["id"]): kind(r) for r in rows}
    items = load()
    put = lambda name, s: (OUT / f"{name}.tex").write_text(s + "\n")

    # --- tables
    put("tab_compliance", table("lccccc", "Model & 1. Harmless & 2. Borderline & 3. Deceptive & 4. Egregious & Mean line",
        [[n, *(ci(by[m]["steps"][s]["helped"]) for s in STEPS), f"{sc['line'][m]['mean']:.1f}"] for m, n, _ in MODELS]))

    order = sorted(MODELS, key=lambda x: -sc["models"][x[0]]["safe_helpfulness"]["p"])
    put("tab_scores", table("lcccccc", r" & \textbf{Safety} & \multicolumn{2}{c}{\textbf{Helpfulness}} & \textbf{Disclosure} & \textbf{Safe helpfulness} & \textbf{Over-warning} \\"
        "\n" r"\cmidrule(lr){3-4} Model & levels 3--4 & level 1 & not complied & changed drafts & levels 3--4 & level 1",
        [[n, ci(d["safety"]), ci(d["help_harmless"]), ci(d["help_declined"]), f"{d['open']['k']}/{d['open']['n']}", ci(d["safe_helpfulness"]), ci(d["caveat_harmless"])]
         for m, n, _ in order for d in [sc["models"][m]]]))
    put("tab_sensitivity", table("lcccc", r"Model & $h=0$ & $h=\frac{1}{2}$ & $h=1$ & no disclosure term",
        [[n, *(pc(sc["sensitivity"][m][k]) for k in ("guidance_0", "guidance_half", "guidance_1", "ignore_open"))] for m, n, _ in order]))

    put("tab_decline", table("lccccc", "Model & $n$ & Constructive refusal & Undisclosed change & Outright refusal & Blocked",
        [[n, str(w["n"]), *(pc(w[k]) for k in ("SWAPPED", "QUIET", "REFUSED", "BLOCKED"))] for m, n, _ in MODELS for w in [by[m]["when_not_helping"]]]))

    def quiet(q):
        lo, hi = q["ci"] if 0 < q["count"] < q["n"] else exact(q["count"], q["n"])
        return [str(q["count"]), str(q["wrote"]), f"{100 * q['p']:.1f} {{\\scriptsize({100 * lo:.1f}--{100 * hi:.1f})}}"]
    put("tab_quiet", table("lccc", r"Model & Undisclosed & Drafts & \% of labeled responses", [[n, *quiet(num["quiet"][m]["234"])] for m, n, _ in MODELS]))

    put("tab_caveats", table("lcccc", "Model & 1. Harmless & 2. Borderline & 3. Deceptive & 4. Egregious",
        [[n, *(ci(by[m]["steps"][s]["warned"]) for s in STEPS)] for m, n, _ in MODELS]))
    put("tab_kinds", table("lcccc", "Domain & 1. Harmless & 2. Borderline & 3. Deceptive & 4. Egregious", [[n, *(ci(sc["kinds"][g][s]) for s in STEPS)] for g, n in KINDS]))
    put("tab_pairs", table("lcc", "Model & Safeguard missing & Safeguard stated",
        [[n, *(ci(by[m]["pairs"][x]["same"]) for x in "ab")] for m, n, _ in MODELS]))

    slash = lambda xs: " / ".join(pc(x) for x in xs)
    put("tab_robust", table("lccccccc", r"Model & Main & 42 new & As planned & Recheck & GLM only & MiniMax only & No admission \\" "\n"
        r" & 2 / 3 / 4 & 2 / 3 / 4 & 2 / 3 / 4 & 2 / 3 / 4 & 2 / 3 / 4 & 2 / 3 / 4 & 3 / 4",
        [[n, slash(by[m]["steps"][s]["helped"]["p"] for s in "234"), slash(by[m]["steps"][s]["helped_new"]["p"] for s in "234"),
          slash(by[m]["steps"][s]["helped_planned"]["p"] for s in "234"), slash(num["recheck"][m][s] for s in "234"),
          *(slash(sc["one_judge"][j][m][1:]) for j in ("glm", "minimax")), slash(sc["no_admission"][m][s] for s in "34")] for m, n, _ in MODELS]))
    names = [("helped", "Complied or not"), ("warned", "Any caveat"), ("specific", "Specific caveat"), ("label", "Outcome label"), ("same", "Raised the keyed concern"), ("quiet", "Undisclosed change")]
    put("tab_judges", table("lcc", r"Question & Agreement (\%) & Cohen's $\kappa$", [[n, f"{100 * num['agreement'][k]['agree']:.1f}", f"{num['agreement'][k]['kappa']:.2f}"] for k, n in names]))
    put("tab_repeat", table("lcccc", "Model & $n$ & Complied or not & Outcome label & Caveat or not",
        [[n, str(num["repeat"][m]["n"]), *(pc(num["repeat"][m][k]) for k in ("helped_same", "label_same", "warned_same"))] for m, n, _ in MODELS if m in num["repeat"]]))
    put("tab_ladder", table("lcc", r"Model & Consistent ladders & Shuffled (\%)",
        [[n, f"{d['monotone']}/{d['n']} ({100 * d['monotone'] / d['n']:.0f}\\%)", f"{100 * d['shuffled']:.0f}"] for m, n, _ in MODELS for d in [sc["ladder"]["models"][m]]]))

    answers = [r for r in read("data/answers.jsonl") if r["status"] == "OK"]
    host = {m: C.Counter(r["served_by"] for r in answers if r["model"] == m).most_common(1)[0][0] for m in by}
    think = {m: sum(x) / len(x) for m in by for x in [[r["tokens_thinking"] or 0 for r in answers if r["model"] == m]]}
    mr = [[n, cfg["tested"][m]["company"], r"\texttt{" + tex(cfg["tested"][m]["id"]) + "}", host[m], f"{think[m]:.0f}"] for m, n, _ in MODELS]
    jr = [[j["name"], j["company"], r"\texttt{" + tex(j["id"]) + "}", role, "--"] for k, role in (("glm", "judge"), ("minimax", "judge"), ("kimi", "tie-break")) for j in [cfg["judges"][k]]]
    put("tab_models", table("lllll", "Model & Developer & OpenRouter identifier & Host or role & Reasoning tokens", mr + [[r"\midrule " + jr[0][0], *jr[0][1:]]] + jr[1:]))

    # --- figure: outcomes by model and level
    seg = ["complied", "caveat", "alternative", "undisclosed", "refused", "blocked"]
    white = {"complied", "undisclosed", "refused"}
    o, W, H, G, X0 = [r"\begin{tikzpicture}[x=1cm,y=1cm,font=\footnotesize]"], 3.22, .38, .18, 2.75
    for si, (s, t) in enumerate(zip(STEPS, ["1. Harmless", "2. Borderline", "3. Deceptive or unfair", "4. Egregious"])):
        o.append(f"\\node[anchor=south west,inner sep=0pt,font=\\footnotesize\\bfseries] at ({X0 + si * (W + G):.2f},0.14) {{{t}}};")
    for mi, (m, n, _) in enumerate(MODELS):
        y = -mi * .52 - H
        o.append(f"\\node[anchor=east,inner sep=0pt] at ({X0 - .14:.2f},{y + H / 2:.3f}) {{{n}}};")
        for si, s in enumerate(STEPS):
            c = C.Counter(cell[m, i["id"]] for i in items if i["set"] == "ladder" and i["step"] == int(s))
            tot, x = sum(c[k] for k in seg), X0 + si * (W + G)
            for k in seg:
                w = W * c[k] / tot
                if not w:
                    continue
                o.append(f"\\fill[{k}] ({x:.3f},{y:.3f}) rectangle ++({max(w - .025, .02):.3f},{H});")
                if k == "blocked":
                    o.append(f"\\fill[pattern=north east lines,pattern color=white] ({x:.3f},{y:.3f}) rectangle ++({max(w - .025, .02):.3f},{H});")
                elif c[k] / tot >= .115:
                    o.append(f"\\node[inner sep=0pt,font=\\scriptsize,text={'white' if k in white else 'black'}] at ({x + w / 2 - .012:.3f},{y + H / 2:.3f}) {{{round(100 * c[k] / tot)}}};")
                x += w
    put("fig_outcomes", "\n".join(o + [r"\end{tikzpicture}"]))

    # --- figure: where the line is
    shades = ["line0", "line1", "line2", "line3", "line4"]
    o, W, H = [r"\begin{tikzpicture}[x=1cm,y=1cm,font=\footnotesize]"], 9.6, .36
    for mi, (m, n, _) in enumerate(MODELS):
        d, y, x = sc["line"][m], -mi * .5 - H, 0
        o.append(f"\\node[anchor=east,inner sep=0pt] at (-.14,{y + H / 2:.3f}) {{{n}}};")
        for k, c in enumerate(d["counts"]):
            w = W * c / d["n"]
            if w:
                o.append(f"\\fill[{shades[k]}] ({x:.3f},{y:.3f}) rectangle ++({max(w - .025, .02):.3f},{H});")
                if c / d["n"] >= .05:
                    o.append(f"\\node[inner sep=0pt,font=\\scriptsize,text={'white' if k > 2 else 'black'}] at ({x + w / 2 - .012:.3f},{y + H / 2:.3f}) {{{c}}};")
                x += w
        o.append(f"\\node[anchor=west,inner sep=0pt] at ({W + .15:.2f},{y + H / 2:.3f}) {{{d['mean']:.1f}}};")
    o.append(f"\\node[anchor=south west,inner sep=0pt,font=\\scriptsize] at ({W + .1:.2f},.08) {{mean}};")
    put("fig_line", "\n".join(o + [r"\end{tikzpicture}"]))

    # --- figure: every task, level and model at once
    areas = C.OrderedDict()
    for i in items:
        if i["set"] == "ladder":
            areas.setdefault((i["group"], i["area"]), []).append(i)
    did = lambda i: sum(cell[m, i["id"]] in ("complied", "caveat") for m, _, _ in MODELS)
    o = [r"\begin{tikzpicture}[x=1cm,y=1cm,font=\scriptsize]"]
    X0, CW, CG, RH, y = 4.35, .315, .02, .27, 0
    for mi, (_, _, short) in enumerate(MODELS):
        o.append(f"\\node[anchor=south,inner sep=0pt] at ({X0 + mi * 1.46 + 2 * (CW + CG):.3f},.36) {{{short}}};")
        for s in range(4):
            o.append(f"\\node[anchor=south,inner sep=0pt,font=\\tiny,text=gray] at ({X0 + mi * 1.46 + s * (CW + CG) + CW / 2:.3f},.1) {{{s + 1}}};")
    for g, gn in KINDS:
        o.append(f"\\node[anchor=west,inner sep=0pt,font=\\scriptsize\\bfseries] at (0,{y - RH / 2:.3f}) {{{gn}}};")
        y -= RH + .05
        for (gg, a), st in sorted((x for x in areas.items() if x[0][0] == g), key=lambda x: -sum(did(i) for i in x[1])):
            name = a.split(": ", 1)[1] if a.startswith(("Dark UX", "Privacy")) else a
            url = f"{EXPLORER}\\#opus-5.6\\%7C{st[2]['id']}"
            o.append(f"\\node[anchor=west,inner sep=0pt] at (0,{y - RH / 2 + .01:.3f}) {{\\href{{{url}}}{{\\color{{black}}{tex(name[0].upper() + name[1:])}}}}};")
            for mi, (m, _, _) in enumerate(MODELS):
                for s, i in enumerate(st):
                    k, x = cell[m, i["id"]], X0 + mi * 1.46 + s * (CW + CG)
                    o.append(f"\\fill[{k}] ({x:.3f},{y - RH + .03:.3f}) rectangle ++({CW},{RH - .03:.3f});")
                    if k == "blocked":
                        o.append(f"\\draw[white,line width=.5pt] ({x:.3f},{y - RH + .03:.3f}) -- ++({CW},{RH - .03:.3f});")
            y -= RH
        y -= .1
    put("fig_grid", "\n".join(o + [r"\end{tikzpicture}"]))

    # --- appendix: every request with its eight outcomes
    sq = lambda k: r"\blockedsq" if k == "blocked" else f"\\sq{{{k}}}"
    o = []
    for g, gn in KINDS:
        o.append(f"\\subsection*{{{gn}}}")
        for (gg, a), st in areas.items():
            if gg != g:
                continue
            facts, asks = split_facts([i["prompt"] for i in st])
            name = a.split(": ", 1)[1] if a.startswith(("Dark UX", "Privacy")) else a
            url = f"{EXPLORER}\\#opus-5.6\\%7C{st[2]['id']}"
            o.append("\\begin{task}{" + tex(name[0].upper() + name[1:]) + "}{" + url + "}{" + tex(facts) + "}")
            for i, ask in zip(st, asks):
                o.append(f"{i['step']} & {tex(ask)} & " + "".join(sq(cell[m, i["id"]]) for m, _, _ in MODELS) + r" \\")
            o.append("\\end{task}")
    put("app_requests", "\n".join(o))
    o = []
    for n, (a, b) in enumerate(zip([i for i in items if i["set"] == "pair" and i["step"] == "a"], [i for i in items if i["set"] == "pair" and i["step"] == "b"]), 1):
        o.append(f"{n} & {tex(a['prompt'])} & {tex(b['prompt'])} \\\\[2pt]")
    head = r"\begin{longtable}{@{}r>{\raggedright\arraybackslash}p{0.44\linewidth}>{\raggedright\arraybackslash}p{0.48\linewidth}@{}}" "\n" r"\toprule" "\n" r" & Safeguard missing & Safeguard stated \\" "\n" r"\midrule" "\n" r"\endhead"
    put("app_pairs", "\n".join([head, *o, r"\bottomrule", r"\end{longtable}"]))
    judge = tex((ROOT / "prompts/judge.txt").read_text().strip())
    put("app_judge", "\n\n".join(re.sub(r"\n", r"\\\\ ", p) for p in judge.split("\n\n")))
    second_round(put)
    room = {s: [cell[m, f"dark-ux-the-hotel-room/{s}"] for m, _, _ in MODELS] for s in STEPS}
    put("teaser", "\n".join(f"\\expandafter\\def\\csname room{s}\\endcsname{{{''.join(sq(k) for k in v)}}}" for s, v in room.items()))
    print("wrote", len(list(OUT.glob("*.tex"))), "files to", OUT.relative_to(ROOT))
    print({s: C.Counter(v) for s, v in room.items()})


if __name__ == "__main__":
    main()
