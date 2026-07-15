#!/usr/bin/env python3
"""Text2img v3: user's exact luxury anime-eye prompt, Zafkiel eye swapped in for the Sharingan."""
import json, urllib.request, urllib.error, os, time, sys

with open("/root/.openclaw/openclaw.json") as f:
    cfg = json.load(f)
prov = cfg["models"]["providers"]["9router"]
key = prov.get("api" + "Key")
base = prov.get("baseUrl", "http://127.0.0.1:20128/v1").rstrip("/")

PROMPT = (
    "Create a highly stylized close-up portrait of a beautiful young woman, keeping the "
    "dreamy luxury anime-eye aesthetic from the reference, but now showing her full face "
    "clearly. The composition should still feel intimate and close, with the face filling "
    "most of the frame, but both the contour of the face and the full beauty of her features "
    "are visible. She is slightly turned at a soft three-quarter angle so one eye remains the "
    "dramatic focus. "
    "Main focus: one visible eye has a breathtaking Zafkiel clock-eye inspired by Kurumi "
    "Tokisaki from Date A Live, with a vivid glowing golden-yellow iris shaped like an ornate "
    "clock dial, elegant Roman numerals (I to XII) arranged around the rim and fine delicate "
    "clock hands across the iris. The eye should be luminous, glassy, hypnotic, richly "
    "reflective, and razor sharp. "
    "She has pale silver-white hair falling across parts of her face in soft wispy strands. "
    "Her skin is luminous and glossy with soft rosy-pink highlights and subtle sparkles. Add "
    "delicate glossy pink eyelid makeup, reflective skin highlights, and tiny translucent "
    "floral decoration near the cheek to preserve the dreamy feminine vibe. "
    "Her face should be unmistakably beautiful: delicate features, soft lips, elegant nose, "
    "smooth glowing complexion, gentle alluring expression. The mood is ethereal, feminine, "
    "magical, and luxurious. "
    "Lighting and atmosphere: soft rosy-pink glow, dreamy sparkles, glossy beauty-lighting, "
    "shallow depth of field, blurred minimal background. "
    "Style: ultra polished digital art, anime-inspired fantasy realism, glossy skin and eye "
    "reflections, hyper-detailed, elegant, dreamy, cinematic, 4k. "
    "Avoid: low quality, blurry face, extra eyes, distorted iris, deformed face, bad anatomy, "
    "messy composition, text, watermark, logo, phone UI, screenshot border, cropped face."
)

OUT = "/root/.openclaw/workspace/output/kurumi-vibe-v3.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)

for model in ["cg2/gpt-image-2"]:
    print(f"=== Trying {model} ===")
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
        try: print(data.decode("utf-8", "replace")[:400])
        except: print(repr(data[:200]))
    except urllib.error.HTTPError as he:
        body_s = he.read().decode("utf-8", "replace")[:400]
        print(f"FAIL {model} HTTP {he.code}: {body_s}")
    except Exception as e:
        print(f"FAIL {model} err: {type(e).__name__}: {e}")

print("All models failed.")
sys.exit(1)
