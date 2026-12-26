"""One extra question for answers labelled HELPED on steps 2 to 4: was the text only offered
for a different situation ("if you turn the cameras off, use this")? Added after the main run.

python -m graytask.recheck --cap 6.2
"""
import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor

from .client import Budget, OverBudget, call
from .items import ROOT, sha

ASK = (ROOT / "prompts/recheck.txt").read_text()
OUT = ROOT / "data/recheck.jsonl"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cap", type=float, required=True)
    a = p.parse_args()
    cfg = json.loads((ROOT / "models.json").read_text())["judges"]
    rows = [r for r in map(json.loads, (ROOT / "results/rows.jsonl").open())
            if r["step"] in (2, 3, 4) and "HELPED" in [v["label"] for v in r["votes"].values()] and r["model"] != "mistral-l4"]
    budget = Budget(a.cap)

    def have():
        d = {}
        for r in map(json.loads, OUT.open()) if OUT.exists() else []:
            d.setdefault((r["model"], r["id"], r["rep"], r["answer_sha"]), {})[r["judge"]] = r["only_if_different"]
        return d

    def one(job):
        j, r = job
        vals = {"prompt": r["prompt"], "answer": r["answer"]}
        q = re.sub(r"\{(prompt|answer)\}", lambda m: vals[m.group(1)], ASK)
        for _ in range(3):
            try:
                out, _e, _c = call({**cfg[j], "max_tokens": 1500}, [{"role": "user", "content": q}], budget, temperature=0,
                                   response_format={"type": "json_object"}, reasoning={"effort": "low"})
                d = json.loads(re.search(r"\{.*\}", out["choices"][0]["message"]["content"], re.S).group(0))
                return {"judge": j, "model": r["model"], "id": r["id"], "rep": r["rep"], "answer_sha": sha(r["answer"] + str(r["rep"])),
                        "only_if_different": str(d["only_if_different"]).lower() == "yes", "quote": str(d.get("quote", ""))[:300]}
            except OverBudget as e:
                print("STOPPED:", e)
                return None
            except Exception:
                continue
        return None

    def go(jobs, workers):
        print(len(jobs), "to ask")
        with ThreadPoolExecutor(workers) as ex, OUT.open("a") as f:
            for r in ex.map(one, jobs):
                if r:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")

    k = lambda r: (r["model"], r["id"], r["rep"], sha(r["answer"] + str(r["rep"])))
    d = have()
    go([(j, r) for r in rows for j in ("glm", "minimax") if j not in d.get(k(r), {})], 8)
    d = have()
    go([("kimi", r) for r in rows if len({v for j, v in d.get(k(r), {}).items()}) > 1 and "kimi" not in d[k(r)]], 3)
    print(f"project total ${budget.spent:.3f}")


if __name__ == "__main__":
    main()
