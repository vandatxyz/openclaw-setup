#!/usr/bin/env python3
"""Alicia princess variant — same face, princess outfit, soft pose."""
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

FACE_CANON = (
    "Photorealistic portrait of the exact same woman as in the reference image, "
    "identical face 100%, same identity, same facial features, do not change the face at all. "
    "She has an oval face with soft V-shaped jawline, large sparkling dark brown eyes with double eyelids, "
    "visible aegyo-sal, long thick black eyelashes, subtle black eyeliner, perfectly arched thin eyebrows, "
    "small straight refined nose, full plump natural pink lips with soft matte finish, flawless porcelain "
    "fair skin with smooth texture, natural subtle blush on cheeks, soft dreamy gaze gently looking down "
    "and to the side, lips slightly parted in a gentle peaceful smile. "
    "Long silky jet-black hair styled in elegant loose romantic waves, half-up half-down, decorated with "
    "small white flower clips and pearl pins. "
)

OUTFIT = (
    "She wears a romantic princess gown: pastel powder-blue silk and tulle ball gown with off-shoulder "
    "sweetheart neckline, delicate silver and pearl beadwork along the bodice forming subtle floral motifs, "
    "long sheer gauzy sleeves with light embroidered edges, layered tulle skirt with soft sparkle and "
    "tiny scattered pearl details, gentle pastel gradient flowing into ivory at the hem. "
    "On her head a delicate fairytale tiara of fine silver branches, pearls and small crystal flowers — "
    "ethereal, not heavy. Drop earrings of single small pearls. "
)

POSE = (
    "Pose: gentle three-quarter view, body turned slightly to the side, both hands softly holding the side "
    "of the gown lifting it just a bit, head tilted down a little with a tender shy smile. Camera is at "
    "her eye level, slightly far away, NOT a selfie — full medium portrait shot, professional photographer "
    "framing. "
)

SETTING = (
    "Background: a romantic enchanted garden at golden hour, soft pink and white blooming wisteria archway, "
    "gentle floating petals in the air, a dreamy distant white marble fountain, lush green trees blurred "
    "into beautiful bokeh, warm sunset rays filtering through leaves like gentle godrays. "
    "Lighting: soft warm golden backlight haloing her hair and tiara, gentle fill on her face, magical "
    "fairytale atmosphere, highly detailed fabric texture and embroidery, realistic skin and hair, "
    "shallow depth of field, ultra realistic, 8K, masterpiece, best quality, photorealistic, "
    "no text, no watermark, no logo."
)

PROMPT = FACE_CANON + OUTFIT + POSE + SETTING

OUT = "/root/.openclaw/workspace/output/alicia-princess.png"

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
