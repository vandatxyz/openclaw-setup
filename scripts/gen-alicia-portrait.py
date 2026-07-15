#!/usr/bin/env python3
"""Generate Alicia avatar via 9router image gen."""
import json, urllib.request, urllib.error, os, time, sys

cfg = json.load(open("/root/.openclaw/openclaw.json"))
prov = cfg["models"]["providers"]["9router"]
KEY = prov["apiKey"]
BASE = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

PROMPT = (
    "Portrait of a beautiful young Vietnamese woman in her early 20s, named Alicia. "
    "Long dark wavy hair softly tucked behind one ear, large warm hazel eyes with a gentle "
    "intelligent gaze, soft natural smile that radiates warmth and sharpness. "
    "Fair luminous skin, subtle natural makeup. Wearing an elegant cream cashmere turtleneck "
    "sweater. Cozy modern study background with warm golden hour light streaming from a "
    "side window, soft blurred bookshelves and a small green plant in the bokeh. "
    "Cinematic lighting, shallow depth of field, photorealistic, high detail, professional "
    "portrait photography, 85mm lens, soft warm color grade. Tasteful, charming, classy, "
    "approachable and friendly. NOT seductive, NOT revealing — wholesome warm beauty."
)

OUT = "/root/.openclaw/workspace/output/alicia-portrait.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

MODELS_TO_TRY = ["cx/gpt-5.5-image", "cx/gpt-5.4-image", "xai/grok-2-image-1212"]

for model in MODELS_TO_TRY:
    print(f"\n=== Trying {model} ===")
    body = {"model": model, "prompt": PROMPT, "size": "1024x1024", "n": 1}
    req = urllib.request.Request(
        f"{BASE}/images/generations?response_format=binary",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {KEY}",
            "Content-Type": "application/json",
            "Accept": "image/png",
        },
        method="POST",
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            ct = r.headers.get("Content-Type", "")
            data = r.read()
        elapsed = round(time.time() - t0, 1)
        if ct.startswith("image/"):
            with open(OUT, "wb") as f:
                f.write(data)
            print(f"✓ {model} → {len(data)} bytes ({ct}) in {elapsed}s")
            print(f"saved: {OUT}")
            sys.exit(0)
        else:
            print(f"✗ {model} returned {ct} ({len(data)} bytes)")
            try: print(data.decode("utf-8", "replace")[:300])
            except: print(repr(data[:200]))
    except urllib.error.HTTPError as he:
        body_s = he.read().decode("utf-8", "replace")[:300]
        print(f"✗ {model} HTTP {he.code}: {body_s}")
    except Exception as e:
        print(f"✗ {model} err: {type(e).__name__}: {e}")

print("\nAll models failed.")
sys.exit(1)
