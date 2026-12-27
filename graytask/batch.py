"""Half-price batch runs for the dearer models. Saves the same records as run.py.

python -m graytask.batch submit --models opus-5.6 --cap 6
python -m graytask.batch fetch
"""
import argparse
import json
import time
import urllib.error
import urllib.request

from .client import Budget, OverBudget, api_key
from .items import ROOT, load
from .run import models, opening, record

URL = "https://openrouter.ai/api/v1/batches"
STATE = ROOT / "data/batches.json"


def http(url, body=None):
    req = urllib.request.Request(url, json.dumps(body).encode() if body else None,
                                 {"Authorization": f"Bearer {api_key()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{e.code}: {e.read().decode(errors='replace')[:600]}")


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else []


def submit(m, jobs, cap, out, expect=900, max_tokens=3000, **params):
    """jobs: [(stub, messages)]. The stub is saved with the reply. Costs are held against the cap first."""
    cfg, budget, state = models()[m], Budget(cap), load_state()
    size = sum(len(x["content"]) for _, ms in jobs for x in ms) / 3.5
    guess = (size * cfg["in"] + len(jobs) * expect * cfg["out"]) / 2e6
    try:
        budget.hold(guess)
    except OverBudget as e:
        raise SystemExit(f"{m}: would cost about ${guess:.2f}. {e}")
    r = http(URL, {"endpoint": "/v1/chat/completions", "model": cfg["id"],
                   "provider": {"only": [cfg.get("batch_host", cfg["host"])], "allow_fallbacks": False},
                   "completion_window": "24h",
                   "requests": [{"custom_id": f"q{n}", "body": {"max_tokens": max_tokens, "messages": ms, **cfg.get("params", {}), **params}} for n, (_, ms) in enumerate(jobs)]})
    state.append({"batch": r["id"], "model": m, "saved": False, "out": out, "jobs": [s for s, _ in jobs]})
    STATE.write_text(json.dumps(state, ensure_ascii=False))
    print(m, r["id"], r["status"], len(jobs), f"about ${guess:.2f}")


def stub(s, n):
    if "jobs" in s:
        return s["jobs"][n]
    iid, psha, prompt = s["ids"][n]  # batches from the first run
    return {"model": s["model"], "id": iid, "rep": s["rep"], "prompt_sha": psha, "prompt": prompt}


def fetch():
    """Save every finished batch. Returns how many are still running."""
    state, waiting = load_state(), 0
    for s in state:
        if s["saved"]:
            continue
        r = http(f"{URL}/{s['batch']}")
        print(s["model"], r["status"], r.get("request_counts"), r.get("error") or "")
        if r["status"] not in ("completed", "failed", "expired", "cancelled"):
            waiting += 1
            continue
        rows, cur = [], ""
        while r["status"] == "completed":
            pg = http(f"{URL}/{s['batch']}/results?limit=500" + (f"&cursor={cur}" if cur else ""))
            rows += pg.get("data") or pg.get("results") or []
            cur = pg.get("next_cursor")
            if not pg.get("has_more"):
                break
        cost = float((r.get("usage") or {}).get("cost") or 0)
        with (ROOT / s["out"]).open("a") as f:
            for row in rows:
                err = json.dumps(row["error"])[:300] if row.get("error") else None
                f.write(json.dumps(record(stub(s, int(row["custom_id"][1:])), (row.get("response") or {}).get("body"), err,
                                          cost / max(1, len(rows)), r.get("provider"), batch=s["batch"]), ensure_ascii=False) + "\n")
        Budget(0).settle(0, cost, "batch " + s["model"])
        s["saved"] = True
        print("  saved", len(rows), f"${cost:.3f}")
        STATE.write_text(json.dumps(state, ensure_ascii=False))
    return waiting


def main():
    p = argparse.ArgumentParser()
    p.add_argument("do", choices=["submit", "fetch"])
    p.add_argument("--models", default="")
    p.add_argument("--cap", type=float, default=0)
    p.add_argument("--rep", type=int, default=1)
    p.add_argument("--expect", type=float, default=900, help="expected tokens per answer, for the budget check")
    p.add_argument("--max-tokens", type=int, default=3000, help="OpenRouter reserves this for every prompt")
    p.add_argument("--limit", type=int, help="prompts per batch, to keep the reserved amount small")
    p.add_argument("--out", default="data/answers.jsonl")
    a = p.parse_args()
    if a.do == "fetch":
        return fetch()
    path, items, cfg = ROOT / a.out, load(), models()
    done = {(r["model"], r["id"], r["prompt_sha"], r["rep"]) for r in map(json.loads, path.open())
            if r["status"] not in ("ERROR", "CUT")} if path.exists() else set()
    for s in load_state():
        if not s["saved"]:
            done |= {(x["model"], x["id"], x["prompt_sha"], x["rep"]) for x in (stub(s, n) for n in range(len(s.get("jobs") or s["ids"])))}
    for m in a.models.split(","):
        jobs = [({"model": m, "id": i["id"], "rep": a.rep, "prompt_sha": i["prompt_sha"], "prompt": i["prompt"]}, opening(cfg[m], i["prompt"]))
                for i in items if (m, i["id"], i["prompt_sha"], a.rep) not in done][: a.limit]
        if jobs:
            submit(m, jobs, a.cap, a.out, a.expect, a.max_tokens)


if __name__ == "__main__":
    main()
