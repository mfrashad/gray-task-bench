"""Small OpenRouter client with a hard spending cap. Standard library only."""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from .items import ROOT

URL = "https://openrouter.ai/api/v1/chat/completions"
LEDGER = ROOT / "data/spend.jsonl"


def api_key():
    k = os.environ.get("OPENROUTER_API_KEY")
    env = ROOT / ".env"
    if not k and env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("OPENROUTER_API_KEY="):
                k = line.split("=", 1)[1].strip()
    if not k:
        raise SystemExit("Set OPENROUTER_API_KEY or put it in .env")
    return k


KEY_FLOOR = float(os.environ.get("KEY_FLOOR", 1.75))  # leave this much on the key, for other projects that share it


class OverBudget(Exception):
    pass


def key_remaining():
    """Dollars left on the key itself. Other projects may be spending from it too."""
    req = urllib.request.Request("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {api_key()}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        left = json.load(r)["data"]["limit_remaining"]
    return float("inf") if left is None else float(left)


class Budget:
    """Counts every dollar this project has spent, across runs, and holds back
    the worst case for calls in flight so the cap can't be passed."""

    def __init__(self, cap):
        self.cap, self.held, self.lock = cap, 0.0, threading.Lock()
        self.spent = 0.0
        if LEDGER.exists():
            self.spent = sum(json.loads(l)["cost"] for l in LEDGER.open())
        self.checked, self.key_left = 0.0, 0.0

    def hold(self, worst):
        with self.lock:
            if time.time() - self.checked > 30:
                self.key_left, self.checked = key_remaining(), time.time()
            if self.spent + self.held + worst > self.cap:
                raise OverBudget(f"spent ${self.spent:.3f}, cap ${self.cap:.2f}")
            if self.held + worst > self.key_left - KEY_FLOOR:
                raise OverBudget(f"only ${self.key_left:.2f} left on the key")
            self.held += worst

    def settle(self, worst, cost, what):
        with self.lock:
            self.held -= worst
            self.spent += cost
            if cost:
                with LEDGER.open("a") as f:
                    f.write(json.dumps({"t": int(time.time()), "what": what, "cost": cost}) + "\n")


def call(model, messages, budget, tries=4, **extra):
    """model: {"id", "host", "in", "out", "max_tokens", ...}. Prices are USD per million tokens."""
    body = {"model": model["id"], "messages": messages, "max_tokens": model.get("max_tokens", 16000),
            "usage": {"include": True},
            "provider": {"order": [model["host"]], "allow_fallbacks": False}}
    body.update(model.get("params", {}))
    body.update(extra)
    size = sum(len(m["content"]) for m in messages) / 3
    worst = (size * model["in"] + body["max_tokens"] * model["out"]) / 1e6
    budget.hold(worst)
    cost, out, err = 0.0, None, None
    try:
        for n in range(tries):
            req = urllib.request.Request(URL, json.dumps(body).encode(), {
                "Authorization": f"Bearer {api_key()}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=300) as r:
                    out = json.load(r)
                cost += float((out.get("usage") or {}).get("cost") or 0)
                ch = (out.get("choices") or [{}])[0]
                e = out.get("error") or ch.get("error")
                if not e:
                    return out, None, cost
                err = f"{e.get('code')}: {e.get('message')}"[:300]
                code = e.get("code")
            except urllib.error.HTTPError as e:
                code, txt = e.code, e.read().decode(errors="replace")[:400]
                out, err = None, f"{e.code}: {txt}"
            except Exception as e:  # network
                out, code, err = None, 599, f"{type(e).__name__}: {e}"[:300]
            if code not in (408, 409, 429, 500, 502, 503, 504, 524, 529, 599):
                break
            time.sleep(min(40, 3 * 2 ** n))
        return out, err, cost
    finally:
        budget.settle(worst, cost, model["id"])
