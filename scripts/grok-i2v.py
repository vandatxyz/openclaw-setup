#!/usr/bin/env python3
"""Mint blue auth cookie + run image-to-video via Grok on blue."""
import sys, os, json, base64, hmac, hashlib, time, urllib.request, urllib.error

SECRET_PATH = "/var/lib/docker/volumes/9router_custom_9router-data/_data/jwt-secret"
with open(SECRET_PATH, "rb") as f:
    secret = f.read().strip()

def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")

now = int(time.time())
header = {"alg": "HS256", "typ": "JWT"}
payload = {"authenticated": True, "iat": now, "exp": now + 86400}
h = b64u(json.dumps(header, separators=(",", ":")).encode())
p = b64u(json.dumps(payload, separators=(",", ":")).encode())
sig = b64u(hmac.new(secret, f"{h}.{p}".encode(), hashlib.sha256).digest())
cookie = f"auth_token={h}.{p}.{sig}"

img_path = sys.argv[1]
prompt = sys.argv[2]
out_path = sys.argv[3]
duration = int(sys.argv[4]) if len(sys.argv) > 4 else 10
aspect = sys.argv[5] if len(sys.argv) > 5 else "9:16"
resolution = sys.argv[6] if len(sys.argv) > 6 else "720p"

with open(img_path, "rb") as f:
    img_b = f.read()
mime = "image/png" if img_path.lower().endswith(".png") else "image/jpeg"
data_uri = f"data:{mime};base64," + base64.b64encode(img_b).decode("ascii")

body = {
    "model": "grok-imagine-video",
    "prompt": prompt,
    "image": data_uri,
    "duration": duration,
    "aspect_ratio": aspect,
    "resolution": resolution,
}

req = urllib.request.Request(
    "http://127.0.0.1:20131/api/v1/video/generations",
    data=json.dumps(body).encode(),
    headers={"Cookie": cookie, "Content-Type": "application/json"},
    method="POST",
)
print(f"POST grok-imagine-video duration={duration}s ratio={aspect} res={resolution}")
try:
    with urllib.request.urlopen(req, timeout=900) as r:
        resp = json.loads(r.read().decode())
except urllib.error.HTTPError as he:
    msg = he.read().decode("utf-8", "replace")[:1000]
    print(f"HTTP {he.code}: {msg}")
    sys.exit(2)

url = None
for d in (resp.get("data") or []):
    if d.get("url"):
        url = d["url"]
        break
if not url:
    print(f"no url in response: {json.dumps(resp)[:500]}")
    sys.exit(3)
print(f"video url: {url}")

# download
os.makedirs(os.path.dirname(out_path), exist_ok=True)
with urllib.request.urlopen(url, timeout=600) as r, open(out_path, "wb") as o:
    o.write(r.read())
sz = os.path.getsize(out_path)
print(f"saved: {out_path} ({sz} bytes)")
