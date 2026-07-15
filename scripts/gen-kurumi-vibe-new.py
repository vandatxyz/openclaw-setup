#!/usr/bin/env python3
"""Text2img: brand new portrait in the same vibe as the edited Kurumi-eye image. No source image."""
import json, urllib.request, urllib.error, os, time, sys

with open("/root/.openclaw/openclaw.json") as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

PROMPT = (
    "Dreamy anime-style close-up portrait of a pale beautiful young woman with long "
    "flowing white hair, luminous porcelain skin, soft glossy pink lips and gentle "
    "blushed cheeks. Delicate pink crystal flower accents trailing near her eye. "
    "Her right eye glows and is shaped like Kurumi Tokisaki's Zafkiel clock-face eye "
    "from Date A Live: a golden-yellow iris formed like an ornate clock dial with "
    "Roman numerals (I to XII) around the rim and fine clock hands across it, glowing "
    "softly. Sparkling eyeshadow, long lashes. Soft rosy pink fantasy lighting, "
    "ethereal surreal atmosphere, deep dreamy bokeh. Photorealistic anime illustration, "
    "high detail, luxury aesthetic."
)

OUT = "/root/.openclaw/workspace/output/kurumi-vibe-new.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

for model in ["cg2/gpt-image-2"]:
    print(f"=== Trying {model} ===")
    body = {"model": model, "prompt": PROMPT, "size": "1024x1536", "n": 1}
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
        try: print(data.decode("utf-8", "replace")[:400])
        except: print(repr(data[:200]))
    except urllib.error.HTTPError as he:
        body_s = he.read().decode("utf-8", "replace")[:400]
        print(f"FAIL {model} HTTP {he.code}: {body_s}")
    except Exception as e:
        print(f"FAIL {model} err: {type(e).__name__}: {e}")

print("All models failed.")
sys.exit(1)
