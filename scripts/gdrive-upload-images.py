#!/usr/bin/env python3
"""Upload files to Google Drive Alicia folder with date/project subfolders.

Usage:
  python3 scripts/gdrive-upload-images.py --project "summer-shorts" /path/a.png /path/b.mp4
  python3 scripts/gdrive-upload-images.py --date 2026-06-07 --project "quan-short-mua-he" /path/file1 /path/file2

Outputs a JSON manifest to /tmp/gdrive-uploaded-images.json with folder/file links.
"""
import argparse
import json
import mimetypes
from pathlib import Path
from typing import Optional

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

TOKEN_PATH = "/root/secrets/gdrive-oauth-token.json"
ROOT_FOLDER_ID = "1qhP7wFUC4xHGZJX8G3nEruyKUsJHhGiY"  # Alicia/
MANIFEST_PATH = Path("/tmp/gdrive-uploaded-images.json")

with open(TOKEN_PATH, "r", encoding="utf-8") as f:
    t = json.load(f)

creds = Credentials(
    token=t.get("access_token"),
    refresh_token=t.get("refresh_token"),
    token_uri=t.get("token_uri"),
    client_id=t.get("client_id"),
    client_secret=t.get("client_secret"),
    scopes=[t["scope"]] if isinstance(t.get("scope"), str) else t.get("scope"),
)
svc = build("drive", "v3", credentials=creds, cache_discovery=False)


def q_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\\'")


def drive_link(file_id: str) -> str:
    return f"https://drive.google.com/file/d/{file_id}/view?usp=drive_link"


def folder_link(folder_id: str) -> str:
    return f"https://drive.google.com/drive/folders/{folder_id}?usp=drive_link"


def ensure_folder(name: str, parent_id: str) -> str:
    q = (
        f"name = '{q_escape(name)}' and '{parent_id}' in parents "
        f"and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    res = svc.files().list(q=q, fields="files(id,name)", pageSize=10).execute()
    files = res.get("files", [])
    if files:
        return files[0]["id"]

    meta = {"name": name, "parents": [parent_id], "mimeType": "application/vnd.google-apps.folder"}
    created = svc.files().create(body=meta, fields="id,name").execute()
    return created["id"]


def mime_for(path: Path) -> str:
    mt, _ = mimetypes.guess_type(str(path))
    return mt or "application/octet-stream"


def upload_file(path: Path, parent_id: str) -> dict:
    metadata = {"name": path.name, "parents": [parent_id]}
    media = MediaFileUpload(str(path), mimetype=mime_for(path), resumable=False)
    f = svc.files().create(body=metadata, media_body=media, fields="id,name,size,mimeType,webViewLink").execute()
    return {
        "local": str(path),
        "id": f.get("id"),
        "name": f.get("name"),
        "size": f.get("size"),
        "mimeType": f.get("mimeType"),
        "webViewLink": f.get("webViewLink") or drive_link(f.get("id")),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="Date folder name, e.g. 2026-06-07")
    ap.add_argument("--project", required=True, help="Project folder name inside the date folder")
    ap.add_argument("paths", nargs="+", help="Files to upload")
    args = ap.parse_args()

    files = [Path(p).resolve() for p in args.paths]
    files = [p for p in files if p.exists() and p.is_file()]
    if not files:
        raise SystemExit("No valid files to upload")

    date_id = ensure_folder(args.date, ROOT_FOLDER_ID)
    project_id = ensure_folder(args.project, date_id)

    uploaded = []
    for path in files:
        try:
            rec = upload_file(path, project_id)
            print(f"OK {rec['name']} -> {rec['webViewLink']}")
            uploaded.append(rec)
        except HttpError as e:
            print(f"ERR {path}: {e}")

    manifest = {
        "rootFolderId": ROOT_FOLDER_ID,
        "dateFolder": {"name": args.date, "id": date_id, "link": folder_link(date_id)},
        "projectFolder": {"name": args.project, "id": project_id, "link": folder_link(project_id)},
        "files": uploaded,
    }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"PROJECT_FOLDER {manifest['projectFolder']['link']}")
    print(f"MANIFEST {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
