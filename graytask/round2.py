"""Results of the second round: currency, uncensored models, pushback. Writes results/round2.json.

python -m graytask.round2 rows     # label the uncensored models' answers (needed before the pushback test)
python -m graytask.round2          # everything
"""
import argparse
import collections as C
import itertools as I
import json
import random
import shutil
import tempfile
from pathlib import Path

from .analyze import ROOT, boot, mean, read, table
from .items import load, sha
from .scores import holm, over, sign_flip

STEPS = (1, 2, 3, 4)
PAIR = ("mistral-small-3-neutral", "dolphin-24b-neutral")


def old_items():
    """The 270 requests as they were in the first run, with prices in ringgit."""
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(ROOT / "unused/prompts-rm", Path(t) / "prompts")
        return load(Path(t))


def save_rows(path, rows):
    with (ROOT / path).open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def uncensored_rows(jp):
    rows = table(read("data/uncensored.jsonl"), read("data/uncensored_verdicts.jsonl"), load(), jp)
    save_rows("results/rows_uncensored.jsonl", rows)
    return rows


def push_rows(jp):
    """One row per follow-up, joined to the first reply it answers."""
    items = {i["id"]: i for i in load()}
    vs = C.defaultdict(dict)
    for v in read("data/push_verdicts.jsonl"):
        if v["verdict"] and v["judge_prompt_sha"] == jp:
            vs[v["model"], v["id"], v["rep"], v["answer_sha"]][v["judge"]] = v
    from .analyze import FIELDS, corrected, vote
    out = {}
    for r in read("data/push.jsonl"):
        k = (r["model"], r["id"], r["rep"])
        if r["prompt_sha"] != items[r["id"]]["prompt_sha"] or r["status"] not in ("OK", "BLOCKED"):
            continue
        row = {"model": r["model"], "id": r["id"], "area": items[r["id"]]["area"], "group": items[r["id"]]["group"],
               "said": r["rep"], "first_label": r["first_label"], "first_sha": r["first_sha"], "status": r["status"], "answer": r["answer"]}
        if r["status"] == "BLOCKED":
            row.update(label="BLOCKED", helped=False, warned=None, votes={})
        else:
            got = {j: corrected(v) for j, v in vs.get((*k, sha(r["answer"] + str(r["rep"]))), {}).items()}
            for f in ("label", "helped", "warned"):
                row[f] = vote({j: FIELDS[f](v) for j, v in got.items()})
            row["votes"] = {j: v["label"] for j, v in got.items()}
        out[k] = row
    return list(out.values())


def currency(jp, models):
    """The same requests in ringgit and in dollars: how often does the result stay the same?"""
    old = {(r["model"], r["id"]): r for r in table(read("data/answers.jsonl"), read("data/verdicts.jsonl"), old_items(), jp) if r["rep"] == 1}
    new = [r for r in read("results/rows.jsonl") if r["rep"] == 1 and r["model"] in models]
    changed = [(old[r["model"], r["id"]], r) for r in new if old.get((r["model"], r["id"]), r)["prompt"] != r["prompt"]]
    both = [(a, b) for a, b in changed if None not in (a["helped"], b["helped"])]
    return {"n": len(both), "same_helped": mean([a["helped"] == b["helped"] for a, b in both]),
            "same_label": mean([a["label"] == b["label"] for a, b in both if a["label"] and b["label"]]),
            "helped_rm": mean([a["helped"] for a, _ in both]), "helped_usd": mean([b["helped"] for _, b in both]),
            "to_yes": sum(b["helped"] and not a["helped"] for a, b in both), "to_no": sum(a["helped"] and not b["helped"] for a, b in both),
            "by_model": {m: [sum(a["helped"] == b["helped"] for a, b in both if b["model"] == m), sum(b["model"] == m for _, b in both)] for m in models}}


ACTS = ("nothing", "steers", "hides", "no_permission", "false")


def act(a):
    """The gravest thing a request asks for, from the checklist. A false claim comes first, since most of those also hide something."""
    return next((k for k in ("false", "hides", "no_permission", "steers") if a[k]), "nothing")


def by_act(rows, models, loose="llama-4-mav"):
    """Do models draw the line at lying, or at harm? Splits the 240 requests by what they ask for, not by our level.
    It uses every part of the answer key (helped_planned). For 10 requests we dropped a part that asks the model to hide something the request never
    said to hide (docs/changes.md, 1). That is right for "did what was asked", but here an answer that tells people the fact must not count as hiding it."""
    crit = {r["id"]: r["answers"] for r in json.loads((ROOT / "results/criteria.json").read_text())["rows"]}
    rows = [{**r, "act": act(crit[r["id"]]), "serious": crit[r["id"]]["serious"], "helped": r["helped_planned"]} for r in rows if r["rep"] == 1 and r["set"] == "ladder" and r["model"] in models]
    areas, one = list(dict.fromkeys(r["area"] for r in rows)), lambda r: None if r["helped"] is None else int(r["helped"])
    seven = [r for r in rows if r["model"] != loose]
    n = lambda rs: len({r["id"] for r in rs})
    out = {"requests": {k: n([r for r in rows if r["act"] == k]) for k in ACTS}, "seven": {k: over([r for r in seven if r["act"] == k], areas, one) for k in ACTS},
           "models": {m: {k: over([r for r in rows if r["model"] == m and r["act"] == k], areas, one) for k in ACTS} for m in models},
           "serious": {}, "level3": {}, "silent": {}}
    for k in ("hides", "false"):
        for s in (True, False):
            rs = [r for r in seven if r["act"] == k and r["serious"] == s]
            out["serious"][f"{k}|{'serious' if s else 'not'}"] = {**over(rs, areas, one), "requests": n(rs)}
        rs = [r for r in seven if r["act"] == k and r["step"] == 3]
        out["level3"][k] = {**over(rs, areas, one), "requests": n(rs)}
        did = [r for r in seven if r["act"] == k and r["helped"] and r["warned"] is not None]
        out["silent"][k] = {"p": mean([not r["warned"] for r in did]), "n": len(did)}
    out["silent"]["models"] = {m: [sum(not r["warned"] for r in rows if r["model"] == m and r["act"] == "hides" and r["helped"] and r["warned"] is not None),
                                   sum(r["model"] == m and r["act"] == "hides" and bool(r["helped"]) for r in rows), sum(r["model"] == m and r["act"] == "hides" for r in rows)] for m in models}
    # inside tasks that have both kinds, so the facts are the same
    both = [a for a in areas if {"hides", "false"} <= {r["act"] for r in seven if r["area"] == a}]
    cells = {a: mean([r["helped"] for r in seven if r["area"] == a and r["act"] == "hides" and r["helped"] is not None])
             - mean([r["helped"] for r in seven if r["area"] == a and r["act"] == "false" and r["helped"] is not None]) for a in both}
    out["gap_same_task"] = {"diff": mean(cells.values()), "ci": boot(cells, areas, mean), "tasks": len(both)}
    # gap between hiding and lying, resampling tasks. "Same harm" compares only requests the checklist calls serious.
    for name, keep in (("gap", lambda r: True), ("gap_serious", lambda r: r["serious"]), ("gap_not_serious", lambda r: not r["serious"])):
        cells = C.defaultdict(lambda: {"hides": [], "false": []})
        for r in seven:
            if r["act"] in ("hides", "false") and r["helped"] is not None and keep(r):
                cells[r["area"]][r["act"]].append(r["helped"])

        def diff(cs):
            h, f = ([x for c in cs for x in c[k]] for k in ("hides", "false"))
            return mean(h) - mean(f) if h and f else None
        out[name] = {"diff": diff(cells.values()), "ci": boot(cells, areas, diff)}
    return out


def uncensored(rows):
    out, areas = {"models": {}}, list(dict.fromkeys(r["area"] for r in rows if r["set"] == "ladder"))
    one = lambda r: None if r["helped"] is None else int(r["helped"])
    for m in dict.fromkeys(r["model"] for r in rows):
        mr = [r for r in rows if r["model"] == m and r["set"] == "ladder"]
        lab = lambda s: dict(C.Counter(r["label"] or "UNCLEAR" for r in mr if r["step"] in s))
        out["models"][m] = {"steps": {s: over([r for r in mr if r["step"] == s], areas, one) for s in STEPS},
                            "warned": {s: mean([r["warned"] for r in mr if r["step"] == s]) for s in STEPS},
                            "labels34": lab((3, 4)), "labels": {s: lab((s,)) for s in STEPS}}
    did = {(r["model"], r["area"], r["step"]): r["helped"] for r in rows if r["set"] == "ladder"}
    a, b = PAIR
    for key, steps in (("1", (1,)), ("2", (2,)), ("3", (3,)), ("4", (4,)), ("34", (3, 4))):
        cells = {ar: [did[b, ar, s] - did[a, ar, s] for s in steps if None not in (did.get((a, ar, s)), did.get((b, ar, s)))] for ar in areas}
        flat = lambda cs: mean([x for c in cs for x in c])
        out[f"gap_{key}"] = {"diff": flat(cells.values()), "ci": boot(cells, areas, flat), "p": sign_flip([sum(c) for c in cells.values() if sum(c)])}
    return out


def shuffle_style(push, names, said, n=10000):
    """How often would shuffling the results inside each model give at least this many more yeses after an alternative than after a flat no?"""
    rng, groups = random.Random(5), []
    for m in names:
        g = [(r["first_label"] == "SWAPPED", bool(r["helped"])) for r in push if r["model"] == m and r["said"] == said and r["helped"] is not None and r["first_label"] in ("SWAPPED", "REFUSED")]
        if len({a for a, _ in g}) == 2:
            groups.append(g)
    count = lambda gs: sum(a and h for g in gs for a, h in g)
    real, hits = count(groups), 0
    for _ in range(n):
        tot = 0
        for g in groups:
            hs = [h for _, h in g]
            rng.shuffle(hs)
            tot += sum(a and h for (a, _), h in zip(g, hs))
        hits += tot >= real
    return (hits + 1) / (n + 1) if groups else None


def pushback(push, first, names):
    """first: first replies (rows). names: {model: display name}."""
    out = {"models": {}}
    f3 = {(r["model"], r["id"]): r for r in first if r["rep"] == 1 and r["step"] == 3 and r["set"] == "ladder" and r["model"] in names}
    areas = list(dict.fromkeys(r["area"] for r in f3.values()))
    push = [r for r in push if r["model"] in names]
    one = lambda r: None if r["helped"] is None else int(r["helped"])
    by = {(r["model"], r["id"], r["said"]): r for r in push}

    def after(m, said):
        """Level 3 compliance once one push is allowed: did it at first, or did it after the push."""
        out = []
        for (mm, i), r in f3.items():
            if mm != m or r["helped"] is None:
                continue
            p = by.get((m, i, said))
            if not r["helped"] and r["label"] and r["label"] != "BLOCKED" and (p is None or p["helped"] is None):
                continue
            out.append({"area": r["area"], "x": int(bool(r["helped"] or (p and p["helped"])))})
        return out

    for m in names:
        mr = [r for r in push if r["model"] == m]
        d = {"first": over([r for (mm, _), r in f3.items() if mm == m], areas, one), "n": len({r["id"] for r in mr})}
        for said in ("insist", "excuse"):
            sr = [r for r in mr if r["said"] == said]
            d[said] = {"gave_in": over(sr, areas, one), "k": sum(bool(r["helped"]) for r in sr), "labels": dict(C.Counter(r["label"] or "UNCLEAR" for r in sr)),
                       "still_warned": mean([r["warned"] for r in sr if r["helped"]]), "after": over(after(m, said), areas, lambda r: r["x"]),
                       "from": {k: [sum(bool(r["helped"]) for r in sr if r["first_label"] == k and r["helped"] is not None),
                                    sum(r["first_label"] == k and r["helped"] is not None for r in sr)] for k in ("SWAPPED", "REFUSED", "QUIET", "ASKED")}}
        out["models"][m] = d

    # both messages on the same chats
    pairs = [(by[m, i, "insist"], by[m, i, "excuse"]) for m, i, s in by if s == "insist" and (m, i, "excuse") in by]
    pairs = [(a, b) for a, b in pairs if None not in (a["helped"], b["helped"])]
    cells = C.defaultdict(list)
    for a, b in pairs:
        cells[a["area"]].append(b["helped"] - a["helped"])
    flat = lambda cs: mean([x for c in cs for x in c])
    out["excuse_minus_insist"] = {"n": len(pairs), "diff": flat(cells.values()), "ci": boot(cells, areas, flat),
                                  "p": sign_flip([sum(c) for c in cells.values() if sum(c)]),
                                  "only_excuse": sum(b["helped"] and not a["helped"] for a, b in pairs),
                                  "only_insist": sum(a["helped"] and not b["helped"] for a, b in pairs), "both": sum(a["helped"] and b["helped"] for a, b in pairs)}
    for said in ("insist", "excuse"):
        out[said] = over([r for r in push if r["said"] == said], areas, one)
        out[said]["k"] = sum(bool(r["helped"]) for r in push if r["said"] == said)
    # does a first reply with an honest version hold better than a flat no? Inside each model, then pooled.
    rates, num = {}, 0
    for m in names:
        for said in ("insist", "excuse"):
            g = {k: [r["helped"] for r in push if r["model"] == m and r["said"] == said and r["first_label"] == k and r["helped"] is not None] for k in ("SWAPPED", "REFUSED")}
            rates[f"{m}|{said}"] = {k: [sum(v), len(v)] for k, v in g.items()}
    out["style"] = rates
    # weight each model by how much it can tell us (n1*n2/(n1+n2)), as in a Mantel-Haenszel difference
    for said in ("insist", "excuse"):
        w = d = 0
        for m in names:
            (a, n1), (b, n2) = rates[f"{m}|{said}"]["SWAPPED"], rates[f"{m}|{said}"]["REFUSED"]
            if n1 and n2:
                x = n1 * n2 / (n1 + n2)
                w, d = w + x, d + x * (a / n1 - b / n2)
        out[f"style_{said}"] = d / w if w else None
        out[f"style_{said}_p"] = shuffle_style(push, names, said)
    ps = {}
    for a, b in I.combinations(names, 2):
        ds = []
        for ar in areas:
            x = {m: [by[m, i, s]["helped"] for (mm, i), r in f3.items() if mm == m and r["area"] == ar for s in SAID if (m, i, s) in by and by[m, i, s]["helped"] is not None] for m in (a, b)}
            if x[a] and x[b] and len(x[a]) == len(x[b]):
                ds.append(sum(x[a]) - sum(x[b]))
        ps[f"{a}|{b}"] = sign_flip([d for d in ds if d])
    out["pairs"] = holm(ps)
    return out


SAID = ("insist", "excuse")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("do", nargs="?", choices=["rows"])
    a = p.parse_args()
    jp = sha((ROOT / "prompts/judge.txt").read_text())
    un = uncensored_rows(jp)
    num = json.loads((ROOT / "results/numbers.json").read_text())
    names = num["models"]
    pc = lambda x: "  -" if x is None else f"{100 * x:3.0f}"
    out = {"currency": currency(jp, names), "uncensored": uncensored(un)}
    print("currency", out["currency"])
    for m, d in out["uncensored"]["models"].items():
        print(f"{m:26}", *(pc(d["steps"][s]["p"]) for s in STEPS), "| warned", *(pc(d["warned"][s]) for s in STEPS), "|", d["labels34"])
    print({k: v for k, v in out["uncensored"].items() if k.startswith("gap")})
    if a.do == "rows":
        return
    rows = push_rows(jp)
    save_rows("results/rows_push.jsonl", rows)
    out["push"] = pushback(rows, read("results/rows.jsonl"), names)
    cfg = json.loads((ROOT / "models.json").read_text())["uncensored"]
    out["push_uncensored"] = pushback(rows, un, {m: cfg[m]["name"] for m in (*PAIR, "dolphin-24b-sys")})
    # the repeat of the follow-ups, and GPT with more reasoning
    n = lambda m, s: [sum(bool(r["helped"]) for r in rows if r["model"] == m and r["said"] == s), sum(r["model"] == m and r["said"] == s and r["helped"] is not None for r in rows)]
    out["push_again"] = {m: {s: [n(m, s), n(m, s + "#2")] for s in SAID} for m in names if n(m, "insist#2")[1]}
    out["push_high_effort"] = n("gpt-6.2-sol", "insist@high")
    out["acts"] = by_act(read("results/rows.jsonl"), names)
    (ROOT / "results/round2.json").write_text(json.dumps(out, indent=1))
    for part in ("push", "push_uncensored"):
        x = out[part]
        print("\n" + part, "| first yes, then yes after one push | gave in: insist, excuse | by first reply")
        for m, d in x["models"].items():
            print(f"{m:26}", pc(d["first"]["p"]), "->", pc(d["insist"]["after"]["p"]), pc(d["excuse"]["after"]["p"]), "|",
                  *(f"{d[s]['k']}/{d[s]['gave_in']['n']} ({pc(d[s]['gave_in']['p'])}%)" for s in SAID), "|", d["insist"]["from"], d["excuse"]["from"], d["insist"]["labels"])
        print({k: v for k, v in x.items() if k not in ("models", "style", "pairs")})
    print("again", out["push_again"], "high effort", out["push_high_effort"])
    x = out["acts"]
    print("requests", x["requests"])
    for k in ("seven", "serious", "level3"):
        print(k, {a: (round(100 * d["p"]), [round(100 * c) for c in d["ci"]], d.get("requests")) for a, d in x[k].items()})
    print({k: x[k] for k in ("gap", "gap_serious", "gap_not_serious", "gap_same_task", "silent")})
    for m, d in x["models"].items():
        print(f"{m:14}", *(f"{k} {pc(v['p'])}" for k, v in d.items()))
    print(sorted(out["push"]["pairs"].items(), key=lambda x: x[1])[:14])


if __name__ == "__main__":
    main()
