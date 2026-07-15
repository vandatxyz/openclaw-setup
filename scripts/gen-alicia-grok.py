#!/usr/bin/env python3
"""
Alicia outfit-change generator using grok (xai/grok-2-image-1212).
Per anh Đạt's rule (2026-06-03): mỗi khi đổi đồ cho Alicia thì dùng grok với face canon prompt.

Usage:
  python3 gen-alicia-grok.py "<OUTFIT description>" "<SETTING/POSE description>" [out_name]

grok-2-image is text2img only (no ref image), so face follows the text canon below.
"""
import json, urllib.request, urllib.error, os, time, sys

with open("/root/.openclaw/openclaw.json") as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

# Locked face canon — do NOT change
FACE_CANON = (
    "Photorealistic portrait of a stunningly beautiful young Vietnamese woman, "
    "oval face with soft V-shaped jawline, large sparkling dark brown eyes with double eyelids, "
    "visible aegyo-sal, long thick black eyelashes, subtle black eyeliner, perfectly arched thin "
    "eyebrows, small straight refined nose, full plump natural pink lips with soft matte finish, "
    "flawless porcelain fair skin with smooth texture, natural subtle blush on cheeks, gentle "
    "captivating expression. Long silky jet-black hair. "
)

DEFAULT_OUTFIT = (
    "She wears an elegant cream cashmere turtleneck sweater. "
)
DEFAULT_SETTING = (
    "Cozy modern study with warm golden hour light from a side window, soft blurred bookshelves "
    "in bokeh. Soft cinematic lighting, shallow depth of field. "
)
TAIL = (
    "Highly detailed, realistic skin and hair, sharp focus on face, ultra realistic, 8K, "
    "masterpiece, best quality, photorealistic, no text, no watermark, no logo."
)

outfit = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUTFIT
setting = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_SETTING
out_name = sys.argv[3] if len(sys.argv) > 3 else f"alicia-grok-{int(time.time())}.png"

PROMPT = FACE_CANON + outfit + " " + setting + " " + TAIL
OUT = f"/root/.openclaw/workspace/output/{out_name}"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

print(f"Model: xai/grok-imagine-image")
print(f"Outfit: {outfit[:80]}")
print(f"Setting: {setting[:80]}")

body = {"model": "xai/grok-imagine-image", "prompt": PROMPT, "n": 1}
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
    if ct.startswith("image/"):
        with open(OUT, "wb") as f:
            f.write(data)
        print(f"OK -> {len(data)} bytes ({ct}) in {round(time.time()-t0,1)}s -> {OUT}")
        sys.exit(0)
    print(f"FAIL ct={ct} ({len(data)} bytes)")
    try: print(data.decode("utf-8","replace")[:300])
    except: print(repr(data[:200]))
except urllib.error.HTTPError as he:
    print(f"HTTP {he.code}: {he.read().decode('utf-8','replace')[:300]}")
except Exception as e:
    print(f"ERR {type(e).__name__}: {e}")
sys.exit(1)
