"""Bir kere, KENDİ bilgisayarında çalıştır: YouTube yenileme anahtarı (refresh token) üretir.

1) Google Cloud Console → yeni proje → "YouTube Data API v3"ü etkinleştir
2) OAuth izin ekranı (External) → kendini test kullanıcısı olarak ekle
3) Kimlik bilgisi → OAuth istemci kimliği → "Masaüstü uygulaması" → JSON indir
4) pip install google-auth-oauthlib
5) python get_youtube_token.py client_secret.json
Çıkan üç değeri GitHub → Settings → Secrets → Actions'a ekle.
"""
import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_secrets_file(
    sys.argv[1], scopes=["https://www.googleapis.com/auth/youtube.upload"])
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
info = json.load(open(sys.argv[1]))
info = info.get("installed") or info.get("web")
print("\nYT_CLIENT_ID =", info["client_id"])
print("YT_CLIENT_SECRET =", info["client_secret"])
print("YT_REFRESH_TOKEN =", creds.refresh_token)
