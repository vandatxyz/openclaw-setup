#!/usr/bin/env python3
"""Generate Alicia — celestial fairy (tien tu / xianxia) portrait."""
import json, urllib.request, urllib.error, os, time, sys

with open("/root/.openclaw/openclaw.json") as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

PROMPT = (
    "Ethereal celestial fairy (xianxia immortal tien tu), breathtaking dreamy anime-eye "
    "beauty rendered with luxurious semi-realistic finish. Full face, soft 3/4 angle, "
    "one large luminous eye as the focal point. Long flowing silver-white hair drifting "
    "weightlessly as if floating in immortal wind, strands catching soft glowing light. "
    "Glossy pink-rosy luminous skin, delicate soft V-shape face, gentle large dewy eyes, "
    "small nose, pink glossy lips, tiny cherry-blossom petals and small floral decor "
    "resting on the cheek. "
    "Wearing layered flowing hanfu of translucent silk gauze in soft jade, lilac and "
    "ivory, embroidered with faint silver lotus and cloud patterns, wide ribbons and long "
    "trailing sleeves billowing through the air. Delicate gold-and-jade hairpiece with "
    "dangling pearl tassels, a faint glowing forehead mark. "
    "Background: misty celestial realm, soft floating clouds, distant pastel mountains, "
    "drifting petals and tiny glowing light particles, faint rainbow halo, deep dreamy "
    "bokeh. "
    "Lighting: ethereal soft glow, warm divine rim light on hair, gentle cool ambient "
    "haze, low contrast, airy pastel palette, fantasy luxury aesthetic. "
    "Ultra detailed, mystical, elegant, serene goddess-like expression, photorealistic "
    "fantasy art."
)

OUT = "/root/.openclaw/workspace/output/alicia-tien-tu.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

for model in ["cg2/gpt-image-2", "cx/gpt-5.5-image", "cx/gpt-5.4-image", "xai/grok-2-image-1212"]:
    print(f"\n=== Trying {model} ===")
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
        try: print(data.decode("utf-8", "replace")[:300])
        except: print(repr(data[:200]))
    except urllib.error.HTTPError as he:
        body_s = he.read().decode("utf-8", "replace")[:300]
        print(f"FAIL {model} HTTP {he.code}: {body_s}")
    except Exception as e:
        print(f"FAIL {model} err: {type(e).__name__}: {e}")

print("\nAll models failed.")
sys.exit(1)
