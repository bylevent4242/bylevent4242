"""Flow kliplerinin seslerini ElevenLabs ile işler (GitHub Actions'ta çalışır).

Kullanım:  python studio/voice.py voice/jobs/<iş>.json

İş dosyası:
{
  "name": "bolum2-3",
  "transcribe": ["voice/in/e2s1.mp3", ...],            # konuşmacı ayrımlı yazıya dökme
  "convert": [                                          # ses değiştirme (speech-to-speech)
     {"src": "voice/in/e2s1.mp3", "voice": "dede"}, ...
  ],
  "voices": {"dede": "<voice_id>", "nine": "<voice_id>",
             "ziyaretci": {"id": "<voice_id>", "owner": "<public_owner_id>"}}
}
Çıktılar voice/sonuc/<name>/ klasörüne yazılır.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

API = "https://api.elevenlabs.io/v1"
KEY = os.environ["ELEVENLABS_API_KEY"]


def _multipart(fields, files):
    b = uuid.uuid4().hex
    body = bytearray()
    for k, v in fields.items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, path in files.items():
        p = Path(path)
        body += (f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{p.name}"\r\n'
                 f"Content-Type: audio/mpeg\r\n\r\n").encode()
        body += p.read_bytes() + b"\r\n"
    body += f"--{b}--\r\n".encode()
    return bytes(body), f"multipart/form-data; boundary={b}"


def _post(url, data, ctype, accept="application/json"):
    req = urllib.request.Request(url, data=data, method="POST", headers={
        "xi-api-key": KEY, "Content-Type": ctype, "Accept": accept})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code}: {msg[:500]}")


def transcribe(src, out):
    data, ct = _multipart({"model_id": "scribe_v1", "language_code": "tur", "diarize": "true",
                           "timestamps_granularity": "word", "tag_audio_events": "true"},
                          {"file": src})
    out.write_bytes(_post(f"{API}/speech-to-text", data, ct))


def convert(src, voice_id, out):
    data, ct = _multipart({"model_id": "eleven_multilingual_sts_v2",
                           "remove_background_noise": "false"}, {"audio": src})
    out.write_bytes(_post(f"{API}/speech-to-speech/{voice_id}?output_format=mp3_44100_128",
                          data, ct, accept="audio/mpeg"))


def speak(text, voice_id, out):
    body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                       "voice_settings": {"stability": 0.35, "similarity_boost": 0.75, "style": 0.6}}).encode()
    out.write_bytes(_post(f"{API}/text-to-speech/{voice_id}?output_format=mp3_44100_128",
                          body, "application/json", accept="audio/mpeg"))


def add_shared(owner, voice_id, name):
    body = json.dumps({"new_name": name}).encode()
    _post(f"{API}/voices/add/{owner}/{voice_id}", body, "application/json")


def main(job_path):
    job = json.loads(Path(job_path).read_text())
    outdir = Path("voice/sonuc") / job["name"]
    outdir.mkdir(parents=True, exist_ok=True)
    log = {"ok": [], "errors": []}

    for src in job.get("transcribe", []):
        out = outdir / (Path(src).stem + ".stt.json")
        try:
            transcribe(src, out)
            log["ok"].append(str(out))
            print("yazıya döküldü:", src)
        except Exception as e:  # noqa: BLE001
            log["errors"].append({"step": "transcribe", "src": src, "error": str(e)})
            print("HATA", src, e)

    voices = job.get("voices", {})
    for item in job.get("convert", []):
        v = voices[item["voice"]]
        vid, owner = (v["id"], v.get("owner")) if isinstance(v, dict) else (v, None)
        out = outdir / f'{Path(item["src"]).stem}__{item["voice"]}.mp3'
        try:
            try:
                convert(item["src"], vid, out)
            except RuntimeError as e:
                if owner and ("voice" in str(e).lower()):
                    print("ses kütüphaneye ekleniyor:", item["voice"])
                    add_shared(owner, vid, item["voice"])
                    convert(item["src"], vid, out)
                else:
                    raise
            log["ok"].append(str(out))
            print("çevrildi:", out.name)
        except Exception as e:  # noqa: BLE001
            log["errors"].append({"step": "convert", **item, "error": str(e)})
            print("HATA", item, e)

    for item in job.get("speak", []):  # metinden ses: {"out": "savci", "voice": "...", "text": "..."}
        v = voices[item["voice"]]
        out = outdir / f'{item["out"]}.mp3'
        try:
            speak(item["text"], v["id"] if isinstance(v, dict) else v, out)
            log["ok"].append(str(out))
        except Exception as e:  # noqa: BLE001
            log["errors"].append({"step": "speak", **item, "error": str(e)})
            print("HATA", item, e)

    (outdir / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
