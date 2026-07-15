#!/usr/bin/env python3
"""Generate Kurumi-inspired clock-eye dreamy close-up."""
import json, urllib.request, urllib.error, os, time, sys

with open("/root/.openclaw/openclaw.json") as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

PROMPT = (
    "Dreamy anime-style extreme close-up of a beautiful face, focused on the eyes. "
    "Heterochromia inspired by Kurumi Tokisaki from Date A Live: the right eye is a "
    "deep crimson red, and the LEFT eye bears a striking golden clock-face sigil — a "
    "glowing yellow iris shaped like an ornate antique clock dial, with fine Roman "
    "numerals around the rim and delicate clock hands set within the pupil, softly "
    "luminous. "
    "Pale pink-white luminous skin, long fluttering lashes, sparkling rose-gold "
    "eyeshadow that catches the light. Soft dark hair strands framing the face. "
    "Delicate pink and gold crystal flowers trail beneath the clock eye, tiny floating "
    "light particles drifting in the air. "
    "Ethereal fantasy atmosphere, soft rosy and golden glow, gothic-elegant yet dreamy, "
    "cinematic shallow depth of field, high detail, luminous and magical. "
    "Tasteful, elegant, refined anime illustration."
)

OUT = "/root/.openclaw/workspace/output/kurumi-eye.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

for model in ["cg2/gpt-image-2"]:
    print(f"\n=== Trying {model} ===")
    body = {"model": model, "prompt": PROMPT, "size": "1024x1024", "n": 1}
    req = urllib.request.Request(
        f"{base}/images/generations?response_format=binary",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {key}",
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
            print(f"OK {model} -> {len(data)} bytes ({ct}) in {elapsed}s -> {OUT}")
            sys.exit(0)
        print(f"FAIL {model} returned {ct} ({len(data)} bytes)")
        try: print(data.decode("utf-8", "replace")[:300])
        except: print(repr(data[:200]))
    except urllib.error.HTTPError as he:
        body_s = he.read().decode("utf-8", "replace")[:300]
        print(f"FAIL {model} HTTP {he.code}: {body_s}")
    except Exception as e:
        print(f"FAIL {model} err: {type(e).__name__}: {e}")

print("\nAll models failed.")
sys.exit(1)
