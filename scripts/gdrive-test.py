#!/usr/bin/env python3
"""Test Google Drive service account: list folder contents + upload sample image."""
import sys, os, json, time
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

SA_PATH = "/root/secrets/gdrive-sa.json"
FOLDER_ID = "1qhP7wFUC4xHGZJX8G3nEruyKUsJHhGiY"  # Alicia/

SCOPES = ["https://www.googleapis.com/auth/drive"]

creds = service_account.Credentials.from_service_account_file(SA_PATH, scopes=SCOPES)
svc = build("drive", "v3", credentials=creds, cache_discovery=False)

# 1) List folder
print("=== List folder ===")
try:
    res = svc.files().list(
        q=f"'{FOLDER_ID}' in parents and trashed=false",
        fields="files(id,name,mimeType,size,modifiedTime)",
        pageSize=20,
    ).execute()
    files = res.get("files", [])
    print(f"  found {len(files)} file(s)")
    for f in files:
        print(f"   - {f['name']} ({f.get('mimeType')}) id={f['id']}")
except HttpError as e:
    print(f"  ERR: {e}")
    sys.exit(1)

# 2) Upload test file
print("\n=== Upload alicia-princess.png ===")
local = "/root/.openclaw/workspace/output/alicia-princess.png"
metadata = {"name": "alicia-princess.png", "parents": [FOLDER_ID]}
media = MediaFileUpload(local, mimetype="image/png", resumable=True)
try:
    f = svc.files().create(body=metadata, media_body=media,
                           fields="id,name,webViewLink,size").execute()
    print(f"  uploaded: {f['name']} ({f.get('size')} bytes)")
    print(f"  id: {f['id']}")
    print(f"  link: {f.get('webViewLink')}")
except HttpError as e:
    print(f"  ERR: {e}")
    sys.exit(1)
