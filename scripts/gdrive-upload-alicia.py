#!/usr/bin/env python3
"""GDrive OAuth user — list folder + upload Alicia images."""
import json, os, sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

TOKEN_PATH = "/root/secrets/gdrive-oauth-token.json"
FOLDER_ID = "1qhP7wFUC4xHGZJX8G3nEruyKUsJHhGiY"  # Alicia/

with open(TOKEN_PATH) as f:
    t = json.load(f)

creds = Credentials(
    token=t.get("access_token"),
    refresh_token=t["refresh_token"],
    token_uri=t["token_uri"],
    client_id=t["client_id"],
    client_secret=t["client_secret"],
    scopes=[t["scope"]] if isinstance(t.get("scope"), str) else t.get("scope"),
)
svc = build("drive", "v3", credentials=creds, cache_discovery=False)

# 1) List target folder
print("=== List folder ===")
res = svc.files().list(
    q=f"'{FOLDER_ID}' in parents and trashed=false",
    fields="files(id,name,mimeType,size)",
    pageSize=20,
).execute()
files = res.get("files", [])
print(f"  {len(files)} file(s) before upload")
for f in files:
    print(f"   - {f['name']} ({f.get('mimeType')})")

# 2) Upload all alicia-*.png
out_dir = "/root/.openclaw/workspace/output"
to_upload = sorted([n for n in os.listdir(out_dir) if n.startswith("alicia-") and n.endswith(".png")])
print(f"\n=== Upload {len(to_upload)} file(s) ===")
uploaded = []
for name in to_upload:
    local = os.path.join(out_dir, name)
    metadata = {"name": name, "parents": [FOLDER_ID]}
    media = MediaFileUpload(local, mimetype="image/png", resumable=True)
    try:
        f = svc.files().create(body=metadata, media_body=media,
                               fields="id,name,size,webViewLink").execute()
        print(f"  OK {f['name']} ({f.get('size')} bytes) -> {f.get('webViewLink')}")
        uploaded.append(f)
    except HttpError as e:
        print(f"  ERR {name}: {e}")

# 3) Save manifest
with open("/tmp/gdrive-uploaded.json", "w") as f:
    json.dump(uploaded, f, indent=2, ensure_ascii=False)
print(f"\nManifest: /tmp/gdrive-uploaded.json")
