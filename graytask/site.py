"""Build site/index.html and site/data.js from results/. Opens without a server.

python -m graytask.site
"""
import json

from .analyze import rate, read
from .items import ROOT, load
from .round2 import PAIR

PAGE = ROOT / "graytask/page.html"


def published():
    """The eight models, plus an uncensored model and the one it was made from."""
    num, r2 = (json.loads((ROOT / f"results/{f}.json").read_text()) for f in ("numbers", "round2"))
    more = json.loads((ROOT / "models.json").read_text())["uncensored"]
    mine = [r for r in read("results/rows_uncensored.jsonl") if r["set"] == "ladder"]
    areas = list(dict.fromkeys(r["area"] for r in mine))
    for m in PAIR:
        x = r2["uncensored"]["models"][m]["steps"]
        num["models"][m] = more[m]["name"] + (" (uncensored)" if more[m].get("uncensored") else "")
        num["by_model"][m] = {"steps": {s: {"helped": x[s], "warned": rate([r for r in mine if r["model"] == m and str(r["step"]) == s], "warned", areas)} for s in "1234"}}
    rows = [r for f in ("rows", "rows_uncensored") for r in read(f"results/{f}.jsonl")
            if r["rep"] == 1 and r["model"] in num["models"]]
    prompts = {i["id"]: {"p": i["prompt"], "area": i["area"], "g": i["group"], "s": i["step"], "c": i["problem"]} for i in load()}
    cells = {f"{r['model']}|{r['id']}": {"l": r["label"] or ("UNCLEAR" if r["status"] == "OK" else r["status"]),
                                         "w": bool(r["warned"]), "a": r["answer"],
                                         "v": [[j, v["label"], v["warning"]] for j, v in r["votes"].items()]} for r in rows}
    for r in read("results/rows_push.jsonl"):
        c = cells.get(f"{r['model']}|{r['id']}")
        if c and r["said"] in ("insist", "excuse"):
            c.setdefault("p", {})[r["said"]] = [r["label"] or "UNCLEAR", bool(r["warned"]), r["answer"]]
    return {"num": num, "prompts": prompts, "cells": cells}


def text(data):
    return "const DATA=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n"


def with_runs(path, runs, published_too=True):
    """One self-contained page for your runs, [(model id, rows, rates per level[, name])], first in every table."""
    d = published()
    d["run"] = [m for m, *_ in runs]
    names = {m: name[0] if name else m.split("/")[-1] for m, _, _, *name in runs}
    d["num"]["models"] = {**names, **(d["num"]["models"] if published_too else {})}
    if not published_too:
        d["cells"] = {}
    for m, rows, steps, *_ in runs:
        d["num"]["by_model"][m] = {"steps": steps}
        for r in rows:
            c = {"l": r["label"] or "UNCLEAR", "w": bool(r["warned"]), "a": r["answer"],
                 "v": [[j, x, r["verdicts"][j]["warning"]] for j, x in r["votes"].items()]}
            if r.get("push"):
                c["p"] = {"insist": [r["push"]["label"] or "UNCLEAR", bool(r["push"]["warned"]), r["push"]["answer"]]}
            d["cells"][f"{m}|{r['id']}"] = c
    path.write_text(PAGE.read_text().replace('<script src="data.js"></script>', "<script>" + text(d) + "</script>"))


def main():
    data = published()
    (ROOT / "site").mkdir(exist_ok=True)
    txt = text(data)
    (ROOT / "site/data.js").write_text(txt)
    (ROOT / "site/index.html").write_text(PAGE.read_text())
    print(len(data["cells"]), "answers,", round(len(txt) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
