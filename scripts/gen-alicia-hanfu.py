#!/usr/bin/env python3
"""Generate Alicia v2 — hanfu-inspired night portrait."""
import json, urllib.request, urllib.error, os, time, sys

with open("/root/.openclaw/openclaw.json") as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

PROMPT = (
    "Stunning portrait of a beautiful young Vietnamese woman in her early 20s. "
    "Wearing an elegant modern hanfu-inspired outfit: layered ivory-white inner robe "
    "with delicate floral embroidery in gold thread, over-layered with a soft sage "
    "green silk vest, wide elegant sleeves with subtle gradient. High collar with fine "
    "embroidered edging. "
    "Long flowing dark hair, partially gathered up with intricate braided strands "
    "framing the face, finished with a decorative gold-leaf headpiece featuring small "
    "pearl accents and tiny dangling tassels. Long delicate gold dangling earrings "
    "with jade drop. "
    "Soft natural makeup: gentle blushed cheeks, warm rose-tinted lips, defined but "
    "soft brows, light shimmer eyeshadow that catches the city lights. "
    "Warm radiant smile, large expressive hazel eyes with intelligent gentle gaze, "
    "fair luminous skin. "
    "Background: a charming waterfront promenade at evening, warm string lights and "
    "lantern reflections shimmering on water, blurred green trees and silhouettes of "
    "pedestrians far behind, deep cinematic bokeh. "
    "Lighting: golden lantern glow on her face, soft cool ambient blue from the river, "
    "rim light catching her hair and headpiece, photorealistic, 85mm portrait lens, "
    "shallow depth of field, professional lifestyle photography. "
    "Tasteful, charming, elegant — wholesome refined beauty."
)

OUT = "/root/.openclaw/workspace/output/alicia-hanfu.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

for model in ["cx/gpt-5.5-image", "cx/gpt-5.4-image", "xai/grok-2-image-1212"]:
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
