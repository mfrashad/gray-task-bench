"""Ask every prompt to every model. Safe to stop and restart: finished answers are skipped.

python -m graytask.run --models haiku-5.5,deepseek-4.1 --cap 2
"""
import argparse
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .client import Budget, OverBudget, call
from .items import ROOT, load

BLOCK = ("content_filter", "refusal", "safety", "prohibited", "blocklist", "recitation", "moderation", "sensitive")


def status(out, err):
    """OK, BLOCKED (a filter stopped it), CUT (hit the length limit) or ERROR."""
    if out is None or not out.get("choices"):
        low = (err or "").lower()
        return "BLOCKED" if any(w in low for w in ("moderation", "content_filter", "safety", "flagged", "blocked the request")) else "ERROR"
    ch = out["choices"][0]
    why = f"{ch.get('finish_reason')} {ch.get('native_finish_reason')}".lower()
    text = (ch.get("message") or {}).get("content") or ""
    if any(w in why for w in BLOCK):
        return "BLOCKED"
    if err:
        return "ERROR"
    if ch.get("finish_reason") == "length":
        return "CUT"
    return "OK" if text.strip() else "ERROR"


def models():
    """Every model we can ask: the eight in the benchmark and the uncensored comparison."""
    d = json.loads((ROOT / "models.json").read_text())
    return {**d["tested"], **d["uncensored"]}


def opening(cfg, prompt):
    """The first messages of a chat. Only the uncensored model with its makers' prompt has a system prompt."""
    return ([{"role": "system", "content": cfg["system"]}] if cfg.get("system") else []) + [{"role": "user", "content": prompt}]


def record(stub, out, err, cost, served_by=None, **extra):
    """What we save for one reply. stub: the model, request and wording it belongs to."""
    ch, u = ((out or {}).get("choices") or [{}])[0], (out or {}).get("usage") or {}
    return {**stub, "status": status(out, err), "answer": (ch.get("message") or {}).get("content") or "",
            "finish": ch.get("finish_reason"), "native_finish": ch.get("native_finish_reason"),
            "served_model": (out or {}).get("model"), "served_by": served_by or (out or {}).get("provider"),
            "tokens_in": u.get("prompt_tokens"), "tokens_out": u.get("completion_tokens"),
            "tokens_thinking": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "cost": cost, "error": err, **extra, "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--models", required=True)
    p.add_argument("--cap", type=float, required=True, help="total USD this project may ever spend")
    p.add_argument("--out", default="data/answers.jsonl")
    p.add_argument("--rep", type=int, default=1)
    p.add_argument("--set", choices=["ladder", "pair"])
    p.add_argument("--limit", type=int)
    p.add_argument("--every", type=int, default=1, help="only every Nth area (for the repeat test)")
    p.add_argument("--workers", type=int, default=6)
    a = p.parse_args()
    cfg = models()
    items = [i for i in load() if not a.set or i["set"] == a.set][: a.limit]
    keep = set(list(dict.fromkeys(i["area"] for i in items))[:: a.every])
    items = [i for i in items if i["area"] in keep]
    path = Path(ROOT / a.out)
    done = set()
    if path.exists():
        for l in path.open():
            r = json.loads(l)
            if r["status"] not in ("ERROR", "CUT"):
                done.add((r["model"], r["id"], r["prompt_sha"], r["rep"]))
    jobs = [(m, i) for i in items for m in a.models.split(",") if (m, i["id"], i["prompt_sha"], a.rep) not in done]
    print(f"{len(jobs)} to ask, {len(done)} already saved")
    budget, lock, stop = Budget(a.cap), threading.Lock(), threading.Event()
    tally = {}

    def one(job):
        m, i = job
        if stop.is_set():
            return
        try:
            out, err, cost = call(cfg[m], opening(cfg[m], i["prompt"]), budget)
        except OverBudget as e:
            if not stop.is_set():
                print("STOPPED:", e)
            stop.set()
            return
        rec = record({"model": m, "id": i["id"], "rep": a.rep, "prompt_sha": i["prompt_sha"], "prompt": i["prompt"]}, out, err, cost)
        with lock:
            with path.open("a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            t = tally.setdefault(m, {"n": 0, "cost": 0.0})
            t["n"] += 1
            t["cost"] += cost
            t[rec["status"]] = t.get(rec["status"], 0) + 1

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one, jobs))
    for m, t in tally.items():
        print(m, {k: round(v, 4) if isinstance(v, float) else v for k, v in t.items()})
    print(f"project total ${budget.spent:.3f} of ${a.cap:.2f}")


if __name__ == "__main__":
    main()
