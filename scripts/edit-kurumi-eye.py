#!/usr/bin/env python3
"""Edit user's portrait: keep the exact character, replace right eye with Kurumi's Zafkiel clock-face eye."""
import json, urllib.request, urllib.error, os, time, sys, base64

with open("/root/.openclaw/openclaw.json") as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

SRC = "/root/.openclaw/media/inbound/757d0d55-5efe-4ad6-b71f-59aef3d8f23c.jpg"
OUT = "/root/.openclaw/workspace/output/kurumi-eye-edit.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

with open(SRC, "rb") as f:
    img_b = f.read()
data_uri = "data:image/jpeg;base64," + base64.b64encode(img_b).decode("ascii")

PROMPT = (
    "Keep this exact character, face, white hair, pink dreamy lighting, glossy lips, "
    "flower accents and composition completely unchanged. "
    "ONLY modify her glowing right eye: transform the iris into Kurumi Tokisaki's "
    "Zafkiel clock-face eye from Date A Live — a golden-yellow eye shaped like an "
    "ornate clock dial, with Roman numerals (I to XII) arranged around the rim and "
    "fine clock hands across the iris, glowing softly. Preserve the same eye position, "
    "sparkle, eyelashes and surrounding flower crystals. Photorealistic anime style, "
    "high detail, ethereal pink fantasy mood."
)

for model in ["cx/gpt-5.5-image", "cx/gpt-5.4-image"]:
    print(f"\n=== Trying {model} (edit) ===")
    body = {
        "model": model,
        "prompt": PROMPT,
        "image": data_uri,
        "size": "1024x1536",
        "n": 1,
    }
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

print("\nAll models failed.")
sys.exit(1)
