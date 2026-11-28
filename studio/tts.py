"""ElevenLabs seslendirme (önbellekli) + anahtar yoksa test sesi."""
import hashlib
import json
import os
import subprocess
import urllib.request
from pathlib import Path

import numpy as np

SR = 44100
CACHE = Path(__file__).resolve().parent.parent / "cache" / "tts"


def _decode(path):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
        check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def _elevenlabs(text, voice_id, cfg, out):
    key = os.environ["ELEVENLABS_API_KEY"]
    el = cfg["elevenlabs"]
    url = (f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
           f"?output_format={el.get('output_format', 'mp3_44100_128')}")
    body = json.dumps({"text": text, "model_id": el["model_id"],
                       "voice_settings": el.get("voice_settings", {})}).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=120) as r:
        out.write_bytes(r.read())


def _fake_voice(text, pitch):
    """Anahtar yokken kullanılan hece benzeri ses — ağız senkronu testi için."""
    dur = max(0.8, 0.068 * len(text))
    t = np.arange(int(SR * dur)) / SR
    syl = np.clip(np.sin(2 * np.pi * 4.2 * t + np.sin(2 * np.pi * 0.7 * t) * 2), 0, 1) ** 0.6
    f0 = pitch * (1 + 0.08 * np.sin(2 * np.pi * 1.3 * t))
    ph = np.cumsum(2 * np.pi * f0 / SR)
    tone = sum(np.sin(k * ph) / k for k in range(1, 6))
    env = np.minimum(1, np.minimum(t / 0.05, (dur - t) / 0.08))
    return (0.25 * tone * syl * env).astype(np.float32)


def speak(text, who, cfg):
    """Bir repliğin sesini numpy dizisi olarak döndürür."""
    voice_id = cfg["characters"][who]["voice_id"]
    use_api = bool(os.environ.get("ELEVENLABS_API_KEY")) and not voice_id.startswith("BURAYA")
    if not use_api:
        return _fake_voice(text, 120 if who == "dede" else 210), False
    CACHE.mkdir(parents=True, exist_ok=True)
    k = hashlib.sha1(json.dumps([text, voice_id, cfg["elevenlabs"]], sort_keys=True).encode()).hexdigest()
    mp3 = CACHE / f"{k}.mp3"
    if not mp3.exists():
        print(f"  ElevenLabs → {who}: {text[:40]}…")
        _elevenlabs(text, voice_id, cfg, mp3)
    return _decode(mp3), True
