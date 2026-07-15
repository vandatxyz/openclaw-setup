#!/usr/bin/env python3
"""Generate Bạch Nguyệt Quang outfit variations via 9router (cg2/gpt-image-2)."""
import json, urllib.request, urllib.error, os, time, sys, concurrent.futures

cfg = json.load(open("/root/.openclaw/openclaw.json"))
prov = cfg["models"]["providers"]["9router"]
KEY = prov["apiKey"]
BASE = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")
MODEL = "cg2/gpt-image-2"

BASE_BODY = (
    "Photorealistic full-body mirror selfie of a slim, graceful Vietnamese / East Asian "
    "woman in her early 20s. Slender frame, fair luminous skin, dark brown-black hair in a "
    "natural messy high bun with face-framing tendrils. Face fully obscured by the smartphone "
    "she holds up at face level (light phone case, triple camera visible). Right arm relaxed "
    "near a curtain, left arm holding a small cream/off-white leather handbag with metallic "
    "gold lock (Hermès Kelly–style) hooked on left elbow. Standing upright, hip slightly "
    "pushed to the right, body facing camera. Modern elegant bedroom: sheer white voile "
    "curtains layered with brown drapes diffusing soft daylight from the left, light grey "
    "bedding, black nightstand with gold trim, small water-grown plant in glass vase, warm "
    "wood laminate floor. Vertical 9:16 framing, eye-level, full body. Smartphone-camera "
    "look (24-28mm), deep depth of field, both subject and background sharp. Soft pastel "
    "low-contrast warm clean-girl color grade. No UI overlays, no watermark, no text."
)

OUTFITS = [
    ("floral-maxi",
     "Outfit: a long bodycon maxi dress, cream/nude base with watercolor floral pattern in "
     "pale blue and pale yellow; halter neckline with a thin tie behind the neck and a "
     "vertical ruffle frill running down center from chest to waist; bare slim shoulders; "
     "thin gold bracelet on right wrist."),
    ("white-knit-dress",
     "Outfit: a soft ivory ribbed knit bodycon midi dress with subtle scoop neckline, "
     "long sleeves, hugging the figure delicately. Minimal jewelry: a thin gold chain "
     "necklace and small gold hoop earrings. Bare neckline showing collarbone."),
    ("y2k-denim-set",
     "Outfit: a fitted white halter crop top tied at the back, paired with low-rise straight "
     "light-wash denim jeans with a small silver belt; slim midriff visible. Y2K clean girl "
     "vibe, subtle silver hoop earrings."),
    ("oversized-blazer",
     "Outfit: an oversized cream wool double-breasted blazer worn over a soft white silk "
     "slip dress mid-thigh length; soft drape, elegant office-meets-soft-girl look; thin "
     "gold bracelet."),
    ("lace-cottagecore",
     "Outfit: a soft white cotton lace square-neck mini dress with delicate puff sleeves "
     "and tiny floral embroidery; cottagecore romantic vibe; slim waist; thin gold "
     "bracelet on right wrist."),
]

TS = time.strftime("%Y%m%d-%H%M%S")
OUTDIR = "/root/.openclaw/workspace/output"
os.makedirs(OUTDIR, exist_ok=True)

def gen(item):
    name, outfit = item
    prompt = BASE_BODY + " " + outfit
    out = f"{OUTDIR}/bnq-model-{name}-{TS}.png"
    body = {"model": MODEL, "prompt": prompt, "size": "1024x1536", "n": 1}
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
            with open(out, "wb") as f:
                f.write(data)
            return (name, out, len(data), elapsed, None)
        else:
            return (name, None, 0, elapsed, f"non-image {ct}: {data[:200]!r}")
    except urllib.error.HTTPError as he:
        body_s = he.read().decode("utf-8", "replace")[:300]
        return (name, None, 0, round(time.time()-t0,1), f"HTTP {he.code}: {body_s}")
    except Exception as e:
        return (name, None, 0, round(time.time()-t0,1), f"{type(e).__name__}: {e}")

print(f"Generating {len(OUTFITS)} outfits in parallel ...")
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
    results = list(ex.map(gen, OUTFITS))

print()
ok = []
for r in results:
    name, path, sz, t, err = r
    if path:
        print(f"✓ {name} ({sz} bytes, {t}s) {path}")
        ok.append(path)
    else:
        print(f"✗ {name} ({t}s) {err}")

# print final list for chaining
print()
print("OK_PATHS:")
for p in ok:
    print(p)
