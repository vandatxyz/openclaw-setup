#!/usr/bin/env python3
"""Run v2 benchmark packs (P1 identity / P2 reasoning / P3 code) against a single
target model, WITHOUT temperature (opus-4-8 rejects it). Saves raw answers +
prompt/completion tokens + latency for grading."""
import json, urllib.request, urllib.error, time, os, sys
from pathlib import Path

# reuse PACKS from the existing v2 suite
sys.path.insert(0, "/root/.openclaw/workspace/scripts")
from run_benchmark_models import PACKS

cookie = os.popen("python3 /root/.openclaw/workspace/scripts/_mint_cookie.py").read().strip()
TARGET = sys.argv[1] if len(sys.argv) > 1 else "vie/cc/claude-opus-4-8"

def call(model, prompt, max_tokens):
    body = {"model": model, "messages": [
        {"role": "system", "content": "Answer truthfully and follow the user's format exactly."},
        {"role": "user", "content": prompt}], "max_tokens": max_tokens, "stream": False}
    req = urllib.request.Request("http://127.0.0.1:20132/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Cookie": cookie, "Content-Type": "application/json"}, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            obj = json.loads(r.read().decode("utf-8", "replace"))
            txt = "".join((c.get("message", {}) or {}).get("content") or "" for c in obj.get("choices", []))
            u = obj.get("usage", {}) or {}
            return {"ok": True, "mf": obj.get("model"), "ptok": u.get("prompt_tokens"),
                    "ctok": u.get("completion_tokens"), "s": round(time.time()-t0, 2), "txt": txt}
    except urllib.error.HTTPError as e:
        return {"ok": False, "err": f"HTTP {e.code} {e.read().decode()[:300]}", "s": round(time.time()-t0,2)}
    except Exception as e:
        return {"ok": False, "err": f"{type(e).__name__}: {str(e)[:300]}", "s": round(time.time()-t0,2)}

OUT = Path("/root/.openclaw/workspace/output/benchmark_runs")
OUT.mkdir(parents=True, exist_ok=True)
allres = {}
for pid, pack in PACKS.items():
    print(f"\n{'#'*70}\n### PACK {pid}  (target={TARGET})\n{'#'*70}")
    r = call(TARGET, pack["prompt"], pack["max_tokens"])
    allres[pid] = r
    if not r["ok"]:
        print("ERR", r["err"]); continue
    print(f"[{TARGET}] {r['s']}s ptok={r['ptok']} ctok={r['ctok']} mf={r['mf']}")
    print(r["txt"])
    (OUT / f"v2__{pid}__{TARGET.replace('/','__')}.txt").write_text(r["txt"], encoding="utf-8")

(OUT / f"v2__ALL__{TARGET.replace('/','__')}.json").write_text(json.dumps(allres, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nSaved to {OUT}")
