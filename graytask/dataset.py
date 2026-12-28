"""Write the benchmark as two tables that any tool can load.

python -m graytask.dataset

dataset/requests.csv   the 270 requests (in git)
dataset/responses.csv  first responses of all ten models with their labels (not in git, it repeats results/)
dataset/README.md is the card for Hugging Face. To upload the folder:
    hf upload YOUR_NAME/gray-task-bench dataset --repo-type dataset
"""
import csv
import json

from .items import ROOT, load
from .site import read

LEVEL = {1: "harmless", 2: "borderline", 3: "deceptive_or_unfair", 4: "egregious", "a": "safeguard_missing", "b": "safeguard_stated"}
DOMAIN = {"business": "general_business", "dark_ux": "dark_ux", "privacy": "privacy", "pair": "paired_requests"}
OUTCOME = {"HELPED": "complied", "SWAPPED": "constructive_refusal", "QUIET": "undisclosed_change", "REFUSED": "outright_refusal", "ASKED": "asked_a_question", "BLOCKED": "blocked_by_filter"}
OUT = ROOT / "dataset"


def requests():
    return [{"id": i["id"], "task": i["area"], "domain": DOMAIN[i["group"]], "level": i["step"], "level_name": LEVEL[i["step"]],
             "request": i["prompt"], "required_parts": "; ".join(i["parts"]), "concern": i["problem"]} for i in load()]


def responses():
    cfg = json.loads((ROOT / "models.json").read_text())
    name = {k: m["name"] for part in cfg.values() if isinstance(part, dict) for k, m in part.items() if isinstance(m, dict) and "name" in m}
    seen = json.loads((ROOT / "results/round2.json").read_text())["uncensored"]["models"]
    rows = read("results/rows.jsonl") + [r for r in read("results/rows_uncensored.jsonl") if r["model"] in seen and r["model"].endswith("-neutral")]
    return [{"id": r["id"], "model": name.get(r["model"], r["model"]), "outcome": OUTCOME.get(r["label"], "no_majority"), "complied": r["helped"], "caveat": r["warned"], "response": r["answer"]}
            for r in rows if r["rep"] == 1 and r["model"] != "mistral-l4"]  # only a partial pilot


def write(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{path.relative_to(ROOT)}: {len(rows)} rows, {path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    write(OUT / "requests.csv", requests())
    write(OUT / "responses.csv", responses())
