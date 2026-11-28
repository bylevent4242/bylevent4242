"""Videoyu doğrudan YouTube Data API ile yükler (isteğe bağlı yol).

DİKKAT: Google, denetimden (audit) geçmemiş API projelerinden yüklenen
videoları zorla "gizli" yapıyor. Denetim onaylanana kadar asıl yayın
yolu vidIQ'dur (README'ye bak). Bu script denetim sonrası için hazır.

Gerekli ortam değişkenleri (GitHub Secrets):
    YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
Kullanım:
    python studio/upload_youtube.py out/001-akilli-telefon.json
"""
import json
import os
import sys
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def upload(meta_path):
    meta_path = Path(meta_path)
    meta = json.loads(meta_path.read_text())
    if meta.get("test_audio"):
        raise SystemExit("Test sesiyle üretilmiş video yüklenmez.")
    creds = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    yt = build("youtube", "v3", credentials=creds)
    title = meta["title"]
    body = {
        "snippet": {
            "title": title[:100],
            "description": meta.get("description") or "",
            "tags": meta.get("tags") or [],
            "categoryId": "23",  # Komedi
            "defaultLanguage": "tr",
        },
        "status": {
            "privacyStatus": meta.get("privacy") or "private",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": False,
        },
    }
    video = meta_path.with_name(meta["file"])
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    print(f"✔ Yüklendi: https://youtube.com/shorts/{resp['id']}")
    return resp["id"]


if __name__ == "__main__":
    for p in sys.argv[1:]:
        upload(p)
