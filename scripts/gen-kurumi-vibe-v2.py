#!/usr/bin/env python3
"""Text2img v2: hyper-detailed semi-realistic Kurumi-eye portrait. Push realism + wow."""
import json, urllib.request, urllib.error, os, time, sys

with open("/root/.openclaw/openclaw.json") as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

PROMPT = (
    "Hyper-detailed cinematic close-up beauty portrait of a stunning young woman, "
    "semi-realistic CGI render blending photorealism with ethereal fantasy anime "
    "aesthetic. Flawless luminous porcelain skin with real fine texture, soft peach "
    "fuzz, subsurface scattering, delicate natural pores and a healthy dewy glow. "
    "Long flowing silky platinum-white hair with individual strands catching the light. "
    "Soft glossy rose-pink lips with realistic moisture highlights, gently blushed "
    "cheeks, refined small nose. "
    "Her right eye is the dramatic focal point: Kurumi Tokisaki's Zafkiel clock-face "
    "eye from Date A Live — a deep golden-amber iris built like an ornate antique clock "
    "dial, crisp Roman numerals I to XII arranged precisely around the rim, fine "
    "metallic clock hands across the iris, inner mechanical gears faintly visible, "
    "glowing with warm golden inner light, razor-sharp detail and intricate craftsmanship. "
    "The left eye soft and natural in tone. Long fluttering lashes, shimmering "
    "fine-glitter eyeshadow, delicate translucent pink crystal flowers blooming and "
    "trailing beneath the eye, catching tiny light refractions. "
    "Lighting: soft cinematic rim light, warm rosy key light with cool ambient fill, "
    "gentle volumetric glow, dreamy creamy bokeh background in pink and lavender. "
    "Shot like an 85mm f/1.4 macro beauty photograph, ultra-sharp focus on the eye, "
    "shallow depth of field, 8k, hyper-detailed, luxury editorial fantasy mood, "
    "professional color grading, breathtaking and surreal."
)

OUT = "/root/.openclaw/workspace/output/kurumi-vibe-v2.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

for model in ["cg2/gpt-image-2"]:
    print(f"=== Trying {model} ===")
    body = {"model": model, "prompt": PROMPT, "size": "1024x1536", "n": 1, "quality": "hd"}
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
