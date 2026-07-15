#!/usr/bin/env python3
"""Probe a 9router model with a question via green endpoint."""
import sys, json, urllib.request, urllib.error

cookie = sys.argv[1]
model = sys.argv[2]
question = sys.argv[3]
maxtok = int(sys.argv[4]) if len(sys.argv) > 4 else 400

body = {
    "model": model,
    "messages": [
        {"role": "system", "content": "Answer truthfully and concisely."},
        {"role": "user", "content": question},
    ],
    "temperature": 0,
    "max_tokens": maxtok,
    "stream": False,
}
req = urllib.request.Request(
    "http://127.0.0.1:20132/api/v1/chat/completions",
    data=json.dumps(body).encode(),
    headers={"Cookie": cookie, "Content-Type": "application/json", "Accept": "application/json"},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=180) as r:
        raw = r.read().decode("utf-8", "replace")
        try:
            obj = json.loads(raw)
            text = ""
            for ch in obj.get("choices", []):
                m = ch.get("message", {})
                text += m.get("content") or ""
            usage = obj.get("usage", {})
            print(f"[{model}] model_field={obj.get('model')} usage={usage}")
            print(f"[{model}] TEXT: {text}")
        except Exception:
            print(f"[{model}] RAW(2k): {raw[:2000]}")
except urllib.error.HTTPError as e:
    body = e.read().decode("utf-8", "replace")[:600]
    print(f"[{model}] HTTP {e.code} body={body}")
except Exception as e:
    print(f"[{model}] ERR: {type(e).__name__} {e}")
