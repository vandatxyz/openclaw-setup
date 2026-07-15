#!/usr/bin/env python3
"""Alicia office variant — same face, change outfit/setting only."""
import json, urllib.request, urllib.error, os, time, sys, base64

with open("/root/.openclaw/openclaw.json") as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

REF = "/root/.openclaw/workspace/output/alicia-ref.jpg"
with open(REF, "rb") as f:
    ref_b64 = base64.b64encode(f.read()).decode()
ref_data_url = f"data:image/jpeg;base64,{ref_b64}"

# CANON face prompt (locked) + variable outfit/setting block
FACE_CANON = (
    "Photorealistic selfie of the exact same woman as in the reference image, "
    "identical face 100%, same identity, same facial features, do not change the face at all. "
    "She has an oval face with soft V-shaped jawline, large sparkling dark brown eyes with double eyelids, "
    "visible aegyo-sal, long thick black eyelashes, subtle black eyeliner, perfectly arched thin eyebrows, "
    "small straight refined nose, full plump natural pink lips with soft matte finish, flawless porcelain "
    "fair skin with smooth texture, natural subtle blush on cheeks, gentle and captivating direct gaze at camera. "
    "Long silky jet-black hair with straight bangs framing the forehead, two thick neat braids falling over the chest. "
)

OUTFIT = (
    "She wears a sleek modern office outfit: tailored cream beige blazer over a soft white silk blouse "
    "with a subtle bow at the collar, simple delicate gold pendant necklace. "
    "She is wearing round clear-lens glasses (clear frame, no prescription, slim metal rim with subtle gold "
    "tone) sitting naturally on her nose. "
)

SETTING = (
    "Selfie pose, right arm extended forward as if taking the photo with phone. "
    "Background: a bright modern open-plan office with floor-to-ceiling windows, soft natural daylight "
    "streaming in, blurred desks with laptops and small green plants, distant silhouettes of colleagues "
    "working, warm wood textures, deep clean cinematic bokeh. "
    "Soft natural daylight on her face with gentle window highlight, warm golden hour spill, professional "
    "lifestyle photography, sharp focus on face, shallow depth of field, ultra realistic, 8K, masterpiece, "
    "best quality, photorealistic, no text, no watermark, no logo."
)

PROMPT = FACE_CANON + OUTFIT + SETTING

OUT = "/root/.openclaw/workspace/output/alicia-office.png"

attempts = [
    {"model": "cx/gpt-5.5-image", "extra": {"image": ref_data_url, "image_detail": "high"}, "label": "5.5 edit (ref)"},
    {"model": "cx/gpt-5.5-image", "extra": {}, "label": "5.5 text2img"},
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
    except urllib.error.HTTPError as he:
        body_s = he.read().decode("utf-8", "replace")[:300]
        print(f"HTTP {he.code}: {body_s}")
    except Exception as e:
        print(f"ERR {type(e).__name__}: {e}")

sys.exit(1)
