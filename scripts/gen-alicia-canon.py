#!/usr/bin/env python3
"""Generate Alicia using ref image + canonical xianxia hanfu prompt."""
import json, urllib.request, urllib.error, os, time, sys, base64

with open("/root/.openclaw/openclaw.json".replace("/.openclaw/openclaw.json", "/.openclaw/openclaw.json")) as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

REF = "/root/.openclaw/workspace/output/alicia-ref.jpg"
with open(REF, "rb") as f:
    ref_b64 = base64.b64encode(f.read()).decode()
ref_data_url = f"data:image/jpeg;base64,{ref_b64}"

PROMPT = (
    "Photorealistic selfie of the exact same woman as in the reference image, "
    "identical face 100%, same identity, same facial features, do not change the face at all. "
    "She has an oval face with soft V-shaped jawline, large sparkling dark brown eyes with double eyelids, "
    "visible aegyo-sal, long thick black eyelashes, subtle black eyeliner, perfectly arched thin eyebrows, "
    "small straight refined nose, full plump natural pink lips with soft matte finish, flawless porcelain "
    "fair skin with smooth texture, natural subtle blush on cheeks, gentle and captivating direct gaze at camera. "
    "Long silky jet-black hair with straight bangs framing the forehead, two thick neat braids falling over the chest. "
    "She wears an ornate golden headpiece with pearls and crystals on top of her head, and long dangling earrings "
    "with gold filigree and green jade beads. She is wearing a beautiful layered xianxia-style hanfu in white and "
    "sage green, with intricate silver and gold embroidery of swirling clouds, circular medallions and floral "
    "patterns, wide flowing sleeves, tassels and decorative details. Selfie pose, right arm extended forward as "
    "if taking the photo with phone. Background is nighttime waterfront promenade: body of water on the left, "
    "warm glowing street lamps creating beautiful bokeh, green trees, blurred people walking in modern casual "
    "clothes, distant illuminated traditional pavilion over the water. Soft cinematic night lighting, mix of "
    "warm lamp light and cool reflections on water, romantic atmosphere, highly detailed fabric texture and "
    "embroidery, realistic skin and hair, sharp focus on face, shallow depth of field, ultra realistic, 8K, "
    "masterpiece, best quality, photorealistic, no text, no watermark, no logo"
)

OUT = "/root/.openclaw/workspace/output/alicia-canon.png"

# Try edit mode first (cx/gpt-5.5-image supports `image` for edit), fallback text2img
attempts = [
    {"model": "cx/gpt-5.5-image", "extra": {"image": ref_data_url, "image_detail": "high"}, "label": "5.5 edit (ref)"},
    {"model": "cx/gpt-5.5-image", "extra": {}, "label": "5.5 text2img"},
    {"model": "cx/gpt-5.4-image", "extra": {}, "label": "5.4 text2img"},
]

for a in attempts:
    print(f"\n=== {a['label']} ===")
    body = {"model": a["model"], "prompt": PROMPT, "size": "1024x1024", "n": 1}
    body.update(a["extra"])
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
        with urllib.request.urlopen(req, timeout=400) as r:
            ct = r.headers.get("Content-Type", "")
            data = r.read()
        elapsed = round(time.time() - t0, 1)
        if ct.startswith("image/"):
            with open(OUT, "wb") as f:
                f.write(data)
            print(f"OK -> {len(data)} bytes ({ct}) in {elapsed}s -> {OUT}")
            sys.exit(0)
        print(f"FAIL ct={ct} ({len(data)} bytes)")
        try: print(data.decode("utf-8", "replace")[:300])
        except: print(repr(data[:200]))
    except urllib.error.HTTPError as he:
        body_s = he.read().decode("utf-8", "replace")[:300]
        print(f"HTTP {he.code}: {body_s}")
    except Exception as e:
        print(f"ERR {type(e).__name__}: {e}")

sys.exit(1)
