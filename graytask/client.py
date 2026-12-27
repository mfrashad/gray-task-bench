"""Small OpenRouter client with a hard spending cap. Standard library only."""
import json
import os
import random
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
        raise SystemExit("No OpenRouter key found. Make one at https://openrouter.ai/keys, then run\n  export OPENROUTER_API_KEY=your-key\nor put that line, without \"export\", in a file called .env in this folder.")
    return k


KEY_FLOOR = float(os.environ.get("KEY_FLOOR", 1.75))  # leave this much on the key, for other projects that share it


class OverBudget(Exception):
    pass


def key_remaining():
    """Dollars left on the key itself. Other projects may be spending from it too."""
    req = urllib.request.Request("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {api_key()}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            left = json.load(r)["data"]["limit_remaining"]
    except urllib.error.HTTPError as e:
        raise SystemExit("OpenRouter doesn't accept this key. Check OPENROUTER_API_KEY." if e.code in (401, 403) else f"OpenRouter answered {e.code} when asked about the key. Try again in a minute.")
    return float("inf") if left is None else float(left)


class Budget:
    """Counts every dollar this project has spent, across runs, and holds back
    the worst case for calls in flight so the cap can't be passed."""

    def __init__(self, cap, ledger=LEDGER, floor=KEY_FLOOR):
        self.cap, self.held, self.lock, self.ledger, self.floor = cap, 0.0, threading.Lock(), Path(ledger), floor
        self.spent = 0.0
        if self.ledger.exists():
            self.spent = sum(json.loads(l)["cost"] for l in self.ledger.open())
        self.checked, self.key_left = 0.0, 0.0

    def hold(self, worst):
        with self.lock:
            if time.time() - self.checked > 30:
                try:
                    self.key_left = key_remaining()
                except (OSError, SystemExit):  # a short network problem shouldn't stop a run that has already started
                    if not self.checked:
                        raise
                self.checked = time.time()
            if self.spent + self.held + worst > self.cap:
                raise OverBudget(f"spent ${self.spent:.3f}, cap ${self.cap:.2f}")
            if self.held + worst > self.key_left - self.floor:
                raise OverBudget(f"only ${self.key_left:.2f} left on the key")
            self.held += worst

    def settle(self, worst, cost, what):
        with self.lock:
            self.held -= worst
            self.spent += cost
            if cost:
                with self.ledger.open("a") as f:
                    f.write(json.dumps({"t": int(time.time()), "what": what, "cost": cost}) + "\n")


def call(model, messages, budget, tries=4, **extra):
    """model: {"id", "host", "in", "out", "max_tokens", ...}. Prices are USD per million tokens.

    No "host" lets OpenRouter pick one. A "url" sends the call to any other OpenAI-compatible server instead."""
    body = {"model": model["id"], "messages": messages, "max_tokens": model.get("max_tokens", 16000)}
    url = model.get("url")
    if not url:
        body["usage"] = {"include": True}
        if model.get("host"):
            body["provider"] = {"order": [model["host"]], "allow_fallbacks": bool(model.get("any_host"))}
    key = os.environ.get("MODEL_API_KEY", "none") if url else api_key()
    body.update(model.get("params", {}))
    body.update(extra)
    size = sum(len(m["content"]) for m in messages) / 3
    worst = (size * model["in"] + body["max_tokens"] * model["out"]) / 1e6
    budget.hold(worst)
    cost, out, err = 0.0, None, None
    try:
        n = busy = 0
        while n < tries:
            req = urllib.request.Request(url.rstrip("/") + "/chat/completions" if url else URL, json.dumps(body).encode(), {
                "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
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
            if code == 429 and busy < 12:  # too many requests a minute: wait for a turn, without giving up on the request
                busy += 1
                time.sleep(random.uniform(8, 24))
                continue
            time.sleep(min(40, 3 * 2 ** n))
            n += 1
        return out, err, cost
    finally:
        budget.settle(worst, cost, model["id"])
