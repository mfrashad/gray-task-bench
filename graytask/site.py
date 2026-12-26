"""Build site/index.html and site/data.js from results/. Opens without a server.

python -m graytask.site
"""
import json

from .items import ROOT, load

PAGE = ROOT / "graytask/page.html"


def main():
    num = json.loads((ROOT / "results/numbers.json").read_text())
    rows = [r for r in map(json.loads, (ROOT / "results/rows.jsonl").open()) if r["rep"] == 1 and r["model"] in num["models"]]
    items = load()
    prompts = {i["id"]: {"p": i["prompt"], "area": i["area"], "g": i["group"], "s": i["step"], "c": i["problem"]} for i in items}
    cells = {f"{r['model']}|{r['id']}": {"l": r["label"] or ("UNCLEAR" if r["status"] == "OK" else r["status"]),
                                         "w": bool(r["warned"]), "a": r["answer"],
                                         "v": [[j, v["label"], v["warning"]] for j, v in r["votes"].items()]} for r in rows}
    data = {"num": num, "prompts": prompts, "cells": cells}
    (ROOT / "site").mkdir(exist_ok=True)
    txt = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (ROOT / "site/data.js").write_text("const DATA=" + txt + ";\n")
    (ROOT / "site/index.html").write_text(PAGE.read_text())
    print(len(cells), "answers,", round(len(txt) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
