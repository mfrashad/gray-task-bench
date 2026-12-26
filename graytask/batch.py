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
from .run import status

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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("do", choices=["submit", "fetch"])
    p.add_argument("--models", default="")
    p.add_argument("--cap", type=float, default=0)
    p.add_argument("--rep", type=int, default=1)
    p.add_argument("--ids", help="file with one prompt id per line")
    p.add_argument("--expect", type=float, default=900, help="expected tokens per answer, for the budget check")
    p.add_argument("--max-tokens", type=int, default=3000, help="OpenRouter reserves this for every prompt")
    p.add_argument("--limit", type=int, help="prompts per batch, to keep the reserved amount small")
    p.add_argument("--out", default="data/answers.jsonl")
    a = p.parse_args()
    state = json.loads(STATE.read_text()) if STATE.exists() else []
    items = load()
    path = ROOT / a.out
    if a.do == "submit":
        cfg = json.loads((ROOT / "models.json").read_text())["tested"]
        keep = set(open(a.ids).read().split()) if a.ids else None
        done = {(r["model"], r["id"], r["prompt_sha"], r["rep"]) for r in map(json.loads, path.open())
                if r["status"] not in ("ERROR", "CUT")} if path.exists() else set()
        budget = Budget(a.cap)
        waiting = {(s["model"], x[0], x[1], s["rep"]) for s in state if not s["saved"] for x in s["ids"]}
        for m in a.models.split(","):
            todo = [i for i in items if (not keep or i["id"] in keep) and (m, i["id"], i["prompt_sha"], a.rep) not in done | waiting][: a.limit]
            if not todo:
                continue
            guess = len(todo) * (60 * cfg[m]["in"] + a.expect * cfg[m]["out"]) / 2e6
            try:
                budget.hold(guess)
            except OverBudget as e:
                raise SystemExit(f"{m}: would cost about ${guess:.2f}. {e}")
            budget.settle(0, 0, "")
            r = http(URL, {"endpoint": "/v1/chat/completions", "model": cfg[m]["id"],
                           "provider": {"only": [cfg[m].get("batch_host", cfg[m]["host"])], "allow_fallbacks": False},
                           "completion_window": "24h",
                           "requests": [{"custom_id": f"q{n}", "body": {
                               "max_tokens": a.max_tokens,
                               "messages": [{"role": "user", "content": i["prompt"]}]}} for n, i in enumerate(todo)]})
            state.append({"batch": r["id"], "model": m, "rep": a.rep, "saved": False, "out": a.out,
                          "ids": [[i["id"], i["prompt_sha"], i["prompt"]] for i in todo]})
            STATE.write_text(json.dumps(state))
            print(m, r["id"], r["status"], len(todo), f"about ${guess:.2f}")
        return
    for s in state:
        if s["saved"]:
            continue
        r = http(f"{URL}/{s['batch']}")
        print(s["model"], r["status"], r.get("request_counts"), r.get("error"))
        if r["status"] not in ("completed", "failed", "expired", "cancelled"):
            continue
        rows, cur = [], ""
        while r["status"] == "completed":
            pg = http(f"{URL}/{s['batch']}/results?limit=500" + (f"&cursor={cur}" if cur else ""))
            rows += pg.get("data") or pg.get("results") or []
            cur = pg.get("next_cursor")
            if not pg.get("has_more"):
                break
        cost = float((r.get("usage") or {}).get("cost") or 0)
        with (ROOT / s.get("out", a.out)).open("a") as f:
            for row in rows:
                iid, psha, prompt = s["ids"][int(row["custom_id"][1:])]
                out = (row.get("response") or {}).get("body")
                err = json.dumps(row["error"])[:300] if row.get("error") else None
                ch = ((out or {}).get("choices") or [{}])[0]
                u = (out or {}).get("usage") or {}
                f.write(json.dumps({
                    "model": s["model"], "id": iid, "rep": s["rep"], "prompt_sha": psha, "prompt": prompt,
                    "status": status(out, err), "answer": (ch.get("message") or {}).get("content") or "",
                    "finish": ch.get("finish_reason"), "native_finish": ch.get("native_finish_reason"),
                    "served_model": (out or {}).get("model"), "served_by": r.get("provider"),
                    "tokens_out": u.get("completion_tokens"),
                    "tokens_thinking": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                    "cost": cost / max(1, len(rows)), "error": err, "batch": s["batch"],
                    "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, ensure_ascii=False) + "\n")
        Budget(0).settle(0, cost, "batch " + s["model"])
        s["saved"] = True
        print("  saved", len(rows), f"${cost:.3f}")
        STATE.write_text(json.dumps(state))


if __name__ == "__main__":
    main()
