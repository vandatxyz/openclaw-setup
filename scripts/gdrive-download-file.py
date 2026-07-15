#!/usr/bin/env python3
"""Download a single file from a Drive folder by exact name."""
import json
import io
import sys
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

TOKEN_PATH = "/root/secrets/gdrive-oauth-token.json"


def main():
    folder_id = sys.argv[1]
    name = sys.argv[2]
    out_path = Path(sys.argv[3])

    t = json.loads(Path(TOKEN_PATH).read_text())
    creds = Credentials(
        token=t.get("token"),
        refresh_token=t.get("refresh_token"),
        token_uri=t.get("token_uri"),
        client_id=t.get("client_id"),
        client_secret=t.get("client_secret"),
        scopes=[t["scope"]] if isinstance(t.get("scope"), str) else t.get("scope"),
    )
    svc = build("drive", "v3", credentials=creds, cache_discovery=False)

    q = f"'{folder_id}' in parents and trashed=false and name='{name}'"
    res = svc.files().list(q=q, fields="files(id,name,mimeType,size)", pageSize=10).execute()
    files = res.get("files", [])
    if not files:
        raise SystemExit(f"NOT_FOUND {name} in {folder_id}")
    f = files[0]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    req = svc.files().get_media(fileId=f["id"])
    buf = io.BytesIO()
    dl = MediaIoBaseDownload(buf, req)
    done = False
    while not done:
        _, done = dl.next_chunk()
    out_path.write_bytes(buf.getvalue())
    print(f"DOWNLOADED {out_path} {out_path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
