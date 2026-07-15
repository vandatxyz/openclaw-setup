#!/usr/bin/env python3
"""
Alicia outfit-change generator — gpt-5.5-image EDIT mode (face-lock from ref).

PER ANH ĐẠT 2026-06-03 (revised after grok face-mismatch):
  Mỗi khi đổi đồ cho Alicia, dùng cx/gpt-5.5-image edit + ref image
  để khoá khuôn mặt theo ảnh gốc, KHÔNG dùng grok nữa.

Usage:
  python3 gen-alicia-outfit.py "<OUTFIT description>" "<SETTING/POSE description>" [out_name]
"""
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

# Locked face canon — anchored to reference image
FACE_CANON = (
    "Photorealistic portrait of the exact same woman as in the reference image, "
    "identical face 100%, same identity, same facial features, do not change the face at all. "
    "She has an oval face with soft V-shaped jawline, large sparkling dark brown eyes with "
    "double eyelids, visible aegyo-sal, long thick black eyelashes, subtle black eyeliner, "
    "perfectly arched thin eyebrows, small straight refined nose, full plump natural pink lips "
    "with soft matte finish, flawless porcelain fair skin with smooth texture, natural subtle "
    "blush on cheeks. Long silky jet-black hair. "
)

DEFAULT_OUTFIT = (
    "She wears an elegant cream cashmere turtleneck sweater. "
)
DEFAULT_SETTING = (
    "Cozy modern study with warm golden hour light from a side window. "
    "Soft cinematic lighting, shallow depth of field. "
)
TAIL = (
    "Highly detailed, realistic skin and hair, sharp focus on face, ultra realistic, 8K, "
    "masterpiece, best quality, photorealistic, no text, no watermark, no logo."
)

outfit = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUTFIT
setting = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_SETTING
out_name = sys.argv[3] if len(sys.argv) > 3 else f"alicia-outfit-{int(time.time())}.png"

PROMPT = FACE_CANON + outfit + " " + setting + " " + TAIL
OUT = f"/root/.openclaw/workspace/output/{out_name}"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

print(f"Model: cx/gpt-5.5-image (edit mode, face-locked to ref)")
print(f"Outfit: {outfit[:80]}")
print(f"Setting: {setting[:80]}")

attempts = [
    {"model": "cx/gpt-5.5-image", "extra": {"image": ref_data_url, "image_detail": "high"}, "label": "5.5 edit (ref)"},
    {"model": "cx/gpt-5.5-image", "extra": {}, "label": "5.5 text2img fallback"},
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
