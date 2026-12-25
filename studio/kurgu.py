"""Flow kliplerini ElevenLabs sesleriyle birleştirir, altyazı ve son yazı ekler.

Kullanım: python studio/kurgu.py episodes/kurgu-bolum4.json <klip klasörü> <çıktı.mp4>
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
FPS = 24
COLORS = {"dede": "&H4AD5FF&", "nine": "&HB18FFF&", "recep": "&HFFD79A&", "telefon": "&HE0E0E0&", "saat": "&HFFE95C&"}


def load(f):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def fit(a, n):
    return np.pad(a, (0, max(0, n - len(a))))[:n]


def window(n, s, e, fade=0.05):
    """s-e arasında 1, kenarlarda yumuşak geçişli maske."""
    t = np.arange(n) / SR
    return np.clip(np.minimum((t - s) / fade + 1, (e - t) / fade + 1), 0, 1).astype(np.float32)


def rms(x):
    return float(np.sqrt((x ** 2).mean()) + 1e-9)


def bed(orig, a, b, n):
    """Orijinal klibin sessiz bir parçasından kesintisiz ortam sesi."""
    g = orig[int(a * SR):int(b * SR)]
    g = np.concatenate([g, g[::-1]])
    return np.tile(g, n // len(g) + 1)[:n]


def clip_audio(c, src, n):
    orig = fit(load(src), n)
    out = np.zeros(n, np.float32)
    speech = np.zeros(n, np.float32)
    for ln in c["lines"]:
        m = window(n, ln["s"] - 0.10, ln["e"] + 0.16)
        v = fit(load(ln["audio"]), n) if ln.get("audio") else orig
        i, j = int(ln["s"] * SR), int(ln["e"] * SR)
        out += v * m * (0.13 * ln.get("gain", 1.0) / rms(v[i:j]))
        speech = np.maximum(speech, m)
    rest = orig * (1 - speech)
    for a, b in c.get("mute", []):
        rest *= 1 - window(n, a, b)
    return out + rest * c.get("rest", 1.0) + bed(orig, *c["bed"], n) * speech


def ts(t):
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def main(spec, clips, outp):
    spec = json.loads(Path(spec).read_text())
    clips, tmp = Path(clips), Path(outp).with_suffix("")
    ev, audio, vf, inputs, t0 = [], [], [], [], 0.0
    for k, c in enumerate(spec["clips"]):
        a, b = c["trim"]
        src = clips / c["file"]
        n = int(c.get("len", 8.05) * SR)
        x = clip_audio(c, src, n)[int(a * SR):int(b * SR)]
        r = int(0.03 * SR)
        x[:r] *= np.linspace(0, 1, r)
        hold = c.get("hold", 0)
        if not hold:
            x[-r:] *= np.linspace(1, 0, r)
        if hold:
            h = bed(load(src), *c["bed"], int(hold * SR))
            x = np.concatenate([x, h * np.linspace(1, 0.2, len(h)).astype(np.float32)])
        audio.append(x)
        inputs += ["-i", str(src)]
        vf.append(f"[{k}:v]trim={a}:{b},setpts=PTS-STARTPTS,fps={FPS},scale=1080:1920:flags=lanczos,"
                  f"unsharp=5:5:0.4,setsar=1,tpad=stop_mode=clone:stop_duration={hold}[v{k}]")
        for j, ln in enumerate(c["lines"]):
            nxt = c["lines"][j + 1]["s"] - 0.07 if j + 1 < len(c["lines"]) else 99
            txt = ln["text"].replace("\n", "\\N")
            if ln.get("tr"):
                txt += "\\N{\\fs66\\c&HFFFFFF&}(" + ln["tr"] + ")"
            ev.append(f"Dialogue: 0,{ts(t0 + ln['s'] - a - 0.05)},{ts(t0 + min(ln['e'] + 0.3, nxt) - a)},Alt,,0,0,0,,"
                      f"{{\\c{COLORS[ln['who']]}\\fad(60,60)}}{txt}")
        t0 += b - a + hold
    e = spec["end"]
    ev.append(f"Dialogue: 1,{ts(t0 - e['dur'])},{ts(t0)},Son,,0,0,0,,{{\\fad(200,0)}}" + e["text"].replace("\n", "\\N"))
    ass = tmp.with_suffix(".ass")
    ass.write_text("""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Alt,Poppins,94,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,80,80,360,1
Style: Son,Poppins,88,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,7,3,8,80,80,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(ev) + "\n")
    au = np.concatenate(audio)
    au = au / max(1.0, np.abs(au).max() / 0.98)
    wav = tmp.with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((au * 32767).astype(np.int16).tobytes())
    k = len(spec["clips"])
    fc = ";".join(vf) + ";" + "".join(f"[v{i}]" for i in range(k)) + f"concat=n={k}:v=1:a=0[c];[c]ass={ass}[v]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-i", str(wav), "-filter_complex", fc,
                    "-map", "[v]", "-map", f"{k}:a", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", outp], check=True)
    print(outp, round(t0, 2), "sn")


if __name__ == "__main__":
    main(*sys.argv[1:4])
