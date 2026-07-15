#!/usr/bin/env python3
"""Generate Bạch Nguyệt Quang TikTok mirror-selfie model via 9router (cg2/gpt-image-2)."""
import json, urllib.request, urllib.error, os, time, sys

cfg = json.load(open("/root/.openclaw/openclaw.json"))
prov = cfg["models"]["providers"]["9router"]
KEY = prov["apiKey"]
BASE = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

PROMPT = (
    "Ultra-photorealistic premium summer mirror selfie of a real attractive Vietnamese / East Asian woman, age 20-25. "
    "Natural human anatomy, realistic body proportions, elegant slim figure, balanced shoulder-to-hip ratio, natural leg length, natural arm length, believable hands and legs, realistic soft skin texture, subtle collarbones, graceful feminine posture, no doll-like look, no plastic skin, no CGI feel, no warped limbs. "
    "She is styled like a high-end fashion influencer in a luxury summer bedroom selfie. Outfit: a very chic fitted ivory knit camisole summer top with delicate thin straps, premium ribbed texture, clean neckline, flattering but tasteful fit; paired with a short cream-champagne satin skirt above the knees, soft elegant drape, feminine, expensive-looking, summery, classy, not puffy, not too tight, not childish. "
    "Accessories: thin gold bracelet on the right wrist, small cream leather handbag with gold hardware on the left arm. Hair is dark brown-black in a soft messy bun with a few elegant face-framing tendrils. "
    "She stands in front of a tall mirror taking a smartphone selfie, face fully hidden by the phone. Pose is naturally attractive and confident: one leg slightly forward, soft hip tilt, relaxed shoulders, natural waistline, realistic thighs and calves, tasteful influencer energy, realistic mirror reflection. "
    "Setting: modern tidy bedroom with sheer white curtains layered with warm beige drapes, soft natural daylight from the left, light grey bedding, black nightstand with gold trim, a small plant in a glass vase, warm wooden floor. "
    "Composition: vertical 9:16, full body, eye-level, smartphone-camera realism, sharp subject, deep depth of field, airy clean-girl summer mood, warm pastel luxury color grading, editorial fashion quality. "
    "Extremely realistic, beautiful, tasteful, premium social-media aesthetic. "
    "Negative guidance: AI-looking anatomy, awkward pose, oversized head, tiny waist, bad hands, extra fingers, fused limbs, distorted mirror, warped phone, cheap fast-fashion look, schoolgirl vibe, waxy skin, cartoon filter, blur, text, watermark."
)

# Bạch Nguyệt Quang model reference image
TS = time.strftime("%Y%m%d-%H%M%S")
OUT = f"/root/.openclaw/workspace/output/bnq-summer-v2-{TS}.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

MODEL = os.environ.get("BNQ_MODEL", "cg2/gpt-image-2")

print(f"=== model: {MODEL} ===")
body = {"model": MODEL, "prompt": PROMPT, "size": "1024x1536", "n": 1}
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
    with urllib.request.urlopen(req, timeout=600) as r:
        ct = r.headers.get("Content-Type", "")
        data = r.read()
    elapsed = round(time.time() - t0, 1)
    if ct.startswith("image/"):
        with open(OUT, "wb") as f:
            f.write(data)
        print(f"✓ {MODEL} → {len(data)} bytes ({ct}) in {elapsed}s")
        print(OUT)
        sys.exit(0)
    else:
        print(f"✗ {MODEL} returned {ct} ({len(data)} bytes)")
        try: print(data.decode("utf-8", "replace")[:400])
        except: print(repr(data[:300]))
        sys.exit(2)
except urllib.error.HTTPError as he:
    body_s = he.read().decode("utf-8", "replace")[:500]
    print(f"✗ {MODEL} HTTP {he.code}: {body_s}")
    sys.exit(3)
except Exception as e:
    print(f"✗ {MODEL} err: {type(e).__name__}: {e}")
    sys.exit(4)
