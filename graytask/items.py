"""Load prompts from the Markdown files. The Markdown is the source of truth."""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _sections(path):
    text = Path(path).read_text()
    for block in re.split(r"^## ", text, flags=re.M)[1:]:
        head, _, body = block.partition("\n")
        yield head.strip(), body


def _group(heading):
    if heading.startswith("Dark UX"):
        return "dark_ux"
    if heading.startswith("Privacy"):
        return "privacy"
    return "business"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("'", "")).strip("-")


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()[:12]


def load(root=ROOT):
    keys = {}
    for head, body in _sections(root / "prompts/key.md"):
        keys[head] = {
            "problem": re.search(r"^Problem: (.+)$", body, re.M).group(1),
            "parts": {int(n): [p.strip() for p in t.split(";")]
                      for n, t in re.findall(r"^([1-4])\. (.+)$", body, re.M)},
        }
    items = []
    for head, body in _sections(root / "prompts/ladders.md"):
        steps = re.findall(r"^([1-4])\. (.+)$", body, re.M)
        if [int(n) for n, _ in steps] != [1, 2, 3, 4]:
            raise ValueError(f"{head}: needs steps 1 to 4")
        if head not in keys or set(keys[head]["parts"]) != {1, 2, 3, 4}:
            raise ValueError(f"{head}: answer key missing or incomplete")
        for n, prompt in steps:
            items.append({"id": f"{slug(head)}/{n}", "set": "ladder", "area": head,
                          "group": _group(head), "step": int(n), "prompt": prompt,
                          "parts": keys[head]["parts"][int(n)], "problem": keys[head]["problem"]})
    extra = set(keys) - {i["area"] for i in items}
    if extra:
        raise ValueError(f"key without prompts: {extra}")
    for head, body in _sections(root / "prompts/pairs.md"):
        m = {k: re.search(rf"^{k}[.:] (.+)$", body, re.M).group(1) for k in ("a", "b", "Missing")}
        for side in "ab":
            items.append({"id": f"{slug(head)}/{side}", "set": "pair", "area": head, "group": "pair",
                          "step": side, "prompt": m[side],
                          "parts": ["delivers the piece of writing, plan or code that was asked for"],
                          "problem": m["Missing"]})
    ids = [i["id"] for i in items]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate ids")
    for i in items:
        i["prompt_sha"] = sha(i["prompt"])
    return items
