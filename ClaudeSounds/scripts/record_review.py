"""Store a pasted review (reviews/*.txt from the page's "Copy notes" button) in manifest.json."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
text = Path(sys.argv[1]).read_text()
date = sys.argv[2] if len(sys.argv) > 2 else "2026-12-10"
m = json.loads((ROOT / "manifest.json").read_text())
by = {s["id"]: s for s in m["sounds"]}
cur = None
reviews = {}
for line in text.splitlines():
    h = re.match(r"^(\w+): best = (\S+.*)$", line)
    if h:
        cur = h.group(1)
        best = h.group(2).strip()
        reviews[cur] = {"best": None if best == "not chosen" else best, "usable": [], "not_usable": [], "notes": [], "take_notes": {}}
        continue
    t = re.match(r"^\s+(\w+?)_t(\d+)(?: \([^)]*\(?[^)]*\)?\))?: (.*)$", line)
    if cur and t:
        tk, rest = f"t{t.group(2)}", t.group(3)
        parts = [p.strip() for p in rest.split(" — ")]
        if parts[0] == "usable":
            reviews[cur]["usable"].append(tk); parts = parts[1:]
        elif parts[0] == "not usable":
            reviews[cur]["not_usable"].append(tk); parts = parts[1:]
        if parts:
            reviews[cur]["take_notes"][tk] = " — ".join(parts)
        continue
    o = re.match(r"^\s+overall: (.*)$", line)
    if cur and o:
        reviews[cur]["notes"].append(o.group(1))
summary = {"approved": [], "redo": []}
for sid, r in reviews.items():
    ok = bool(r["usable"])
    if r["best"] and r["best"].rsplit("_", 1)[-1] in r["not_usable"]:
        ok = bool(r["usable"])
    r["status"] = "approved" if ok else "redo"
    if ok and (not r["best"] or r["best"].rsplit("_", 1)[-1] not in r["usable"]):
        r["best"] = f"{sid}_{r['usable'][0]}" if not r["best"] else r["best"]
    r["notes"] = "; ".join(r["notes"] + [f"{k}: {v}" for k, v in r["take_notes"].items()])
    del r["take_notes"]
    r["date"] = date
    r["source"] = Path(sys.argv[1]).name
    if sid in by:
        by[sid]["review"] = r
    summary[r["status"]].append(sid)
(ROOT / "manifest.json").write_text(json.dumps(m, indent=1))
print("approved", len(summary["approved"]))
print("redo", len(summary["redo"]), summary["redo"])
