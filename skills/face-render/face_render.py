#!/usr/bin/env python3
"""
face_render.py — Render an img2img portrait keeping ~90% facial likeness.

Usage:
    python3 face_render.py \\
        --ref /path/to/face.jpg \\
        --scene "Walking under coconut palms in Phu Quoc at sunrise, white silk maxi dress, golden hour" \\
        --out /tmp/out.png \\
        [--model cx/gpt-5.5-image]   # default cx/gpt-5.5-image; fallback cx/gpt-5.4-image

Behavior:
    - Loads ref as img2img anchor (this is what preserves likeness).
    - Wraps the user-provided scene with a "likeness anchor" preamble + universal
      photoreal/quality suffix so callers only describe scene/outfit/pose.
    - Saves PNG to --out.

Notes:
    - Hardcoded to local 9router endpoint http://127.0.0.1:20128 (no auth).
    - Default canvas is vertical 9:16 (1024x1792) for TikTok/Reels-style portraits;
      override via --size if needed.
"""
import argparse, base64, json, sys, time, os, urllib.request

URL = "http://127.0.0.1:20128/v1/images/generations?response_format=binary"

LIKENESS_ANCHOR = (
    "Ultra-photorealistic editorial portrait. Keep the subject's face structure, eyes, "
    "nose, mouth, eyebrows, hairline and overall facial likeness highly recognizable, "
    "about 90 percent similar to the reference photograph. Natural realistic face "
    "proportions, NOT doll-like, NOT exaggerated. Natural skin texture with subtle pores "
    "and realistic catchlights, soft genuine expression. "
)

QUALITY_SUFFIX = (
    " Cinematic editorial fashion photography, photorealistic 8K detail, soft natural skin "
    "texture, absolutely no plastic AI artifacts, no waxy doll appearance, symmetric eyes, "
    "natural hands with five fingers, vertical 9:16 portrait composition, mid-length to "
    "full-body framing. Shot on Sony A7 with 85mm f/1.4 prime lens, shallow depth-of-field."
)

def gen(ref_path, scene, out_path, model="cx/gpt-5.5-image", size="1024x1792", quality="hd", retry=2):
    if not os.path.exists(ref_path):
        print(f"[x] reference not found: {ref_path}", file=sys.stderr)
        return False
    with open(ref_path, "rb") as f:
        ref_b64 = base64.b64encode(f.read()).decode()
    prompt = LIKENESS_ANCHOR + scene.strip() + QUALITY_SUFFIX
    body = {
        "model": model,
        "prompt": prompt,
        "image": f"data:image/jpeg;base64,{ref_b64}",
        "size": size,
        "quality": quality,
    }
    data_bytes = json.dumps(body).encode()

    fallback_chain = [model]
    if model == "cx/gpt-5.5-image":
        fallback_chain.append("cx/gpt-5.4-image")
    elif model == "cx/gpt-5.4-image":
        fallback_chain.append("cx/gpt-5.5-image")

    for m in fallback_chain:
        body["model"] = m
        data_bytes = json.dumps(body).encode()
        for attempt in range(1, retry + 1):
            print(f"[ ] model={m} attempt={attempt} → {out_path}", flush=True)
            t0 = time.time()
            req = urllib.request.Request(
                URL, data=data_bytes,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=240) as resp:
                    blob = resp.read()
                    if blob[:8] == b"\x89PNG\r\n\x1a\n":
                        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
                        with open(out_path, "wb") as f:
                            f.write(blob)
                        print(f"[ok] saved {out_path} ({len(blob)} B, {time.time()-t0:.1f}s)", flush=True)
                        return True
                    print(f"[!] non-PNG response: {blob[:200]!r}", flush=True)
            except urllib.error.HTTPError as e:
                err_body = e.read().decode(errors="replace")[:400]
                print(f"[!] HTTP {e.code}: {err_body}", flush=True)
                if e.code == 502 and attempt < retry:
                    cooldown = 60 * attempt
                    print(f"[ ] cooldown {cooldown}s …", flush=True)
                    time.sleep(cooldown)
            except Exception as e:
                print(f"[!] error: {e}", flush=True)
                if attempt < retry:
                    time.sleep(30)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True, help="path to face reference image (jpg/png)")
    ap.add_argument("--scene", required=True, help="scene/outfit/pose description (English)")
    ap.add_argument("--out", required=True, help="output PNG path")
    ap.add_argument("--model", default="cx/gpt-5.5-image")
    ap.add_argument("--size", default="1024x1792")
    ap.add_argument("--quality", default="hd")
    args = ap.parse_args()
    ok = gen(args.ref, args.scene, args.out, model=args.model, size=args.size, quality=args.quality)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
