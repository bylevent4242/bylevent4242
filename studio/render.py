"""Bölüm YAML → dikey Shorts videosu (MP4).

Kullanım:
    python studio/render.py episodes/001-akilli-telefon.yaml
"""
import json
import math
import random
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from characters import BODIES, HEADS, HEAD_W, BODY_W  # noqa: E402
from scene import foreground, living_room  # noqa: E402
from tts import SR, speak  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LAYOUT = {"dede": 290, "nine": 790}  # karakter merkez x
BODY_Y = 920
PIVOT = (HEAD_W // 2, 420)  # kafa sprite'ında boyun noktası


def font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
              str(ROOT / "assets" / "font.ttf")):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size)


def no_emoji(text):
    """Video üstündeki yazıdan emojileri ayıkla (font desteklemiyor); başlıkta kalırlar."""
    return "".join(c for c in text if ord(c) < 0x2190 or 0x3000 <= ord(c) < 0xFE00).strip()


def wrap(text, fnt, maxw, draw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def caption_img(name, color, text):
    f_name, f_txt = font(46), font(64)
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    lines = wrap(no_emoji(text), f_txt, 940, tmp)
    lh = 80
    h = 80 + lh * len(lines) + 30
    img = Image.new("RGBA", (1080, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    nw = d.textlength(name, font=f_name) + 44
    d.rounded_rectangle(((1080 - nw) / 2, 0, (1080 + nw) / 2, 64), radius=30, fill=color)
    d.text((540, 32), name, font=f_name, fill="#2B1A10", anchor="mm")
    for i, ln in enumerate(lines):
        d.text((540, 80 + lh * i + lh / 2), ln, font=f_txt, fill="white", anchor="mm",
               stroke_width=8, stroke_fill="#111111")
    return img


def hook_img(text):
    img = Image.new("RGBA", (1080, 170), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((540, 85), no_emoji(text), font=font(84), fill="#FFE14D", anchor="mm",
           stroke_width=10, stroke_fill="#111111")
    return img


class Head:
    """Döndürülmüş kafa sprite'larını önbellekler."""

    def __init__(self, who):
        self.fn, self.cache = HEADS[who], {}

    def get(self, mouth, eyes, mood, angle):
        a = round(angle * 2) / 2
        k = (mouth, eyes, mood, a)
        if k not in self.cache:
            im = self.fn(mouth, eyes, mood)
            self.cache[k] = im if a == 0 else im.rotate(a, Image.BICUBIC, center=PIVOT)
        return self.cache[k]


def build_timeline(ep, cfg):
    gap = cfg["video"]["line_gap"]
    t, segs, chunks, real = 0.4, [], [np.zeros(int(SR * 0.4), np.float32)], True
    for ln in ep["lines"]:
        audio, is_real = speak(ln["text"], ln["who"], cfg)
        real &= is_real
        dur = len(audio) / SR
        segs.append({**ln, "mood": ln.get("mood", "normal"), "start": t, "end": t + dur, "audio": audio})
        pause = gap + float(ln.get("pause", 0))
        chunks += [audio, np.zeros(int(SR * pause), np.float32)]
        t += dur + pause
    tail = cfg["video"]["tail"]
    chunks.append(np.zeros(int(SR * tail), np.float32))
    return segs, np.concatenate(chunks), t + tail, real


def mouth_levels(seg, fps):
    a = seg["audio"]
    hop = SR // fps
    n = max(1, len(a) // hop)
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2) + 1e-9) for i in range(n)])
    ref = np.percentile(rms, 90) + 1e-6
    v = rms / ref
    lv = np.select([v < 0.18, v < 0.45, v < 0.8], [0, 1, 2], 3)
    # tek karelik titremeyi yumuşat
    for i in range(1, len(lv) - 1):
        if lv[i - 1] == lv[i + 1] != lv[i]:
            lv[i] = lv[i - 1]
    return lv


def blink_schedule(dur, seed):
    rnd, t, out = random.Random(seed), rnd_start(seed), []
    while t < dur:
        out.append(t)
        t += rnd.uniform(2.0, 4.5)
    return out


def rnd_start(seed):
    return random.Random(seed * 7).uniform(0.5, 2.0)


def render(ep_path, out_dir=ROOT / "out"):
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    ep = yaml.safe_load(Path(ep_path).read_text())
    slug = Path(ep_path).stem
    W, H, fps = cfg["video"]["width"], cfg["video"]["height"], cfg["video"]["fps"]
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"▶ {slug}: ses hazırlanıyor")
    segs, mix, total, real = build_timeline(ep, cfg)
    if not real:
        print("  ⚠ ElevenLabs anahtarı/ses ID yok → TEST SESİ kullanıldı")
    for s in segs:
        s["lv"] = mouth_levels(s, fps)
        c = cfg["characters"][s["who"]]
        s["cap"] = caption_img(c["name"], c["caption_color"], s["text"])

    bg = living_room(W, H).convert("RGB")
    fg = foreground(W, H)
    bodies = {w: BODIES[w]() for w in LAYOUT}
    heads = {w: Head(w) for w in LAYOUT}
    blinks = {w: blink_schedule(total, i + 1) for i, w in enumerate(LAYOUT)}
    hook = hook_img(ep["hook"]) if ep.get("hook") else None
    last_mood = {w: "normal" for w in LAYOUT}

    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "voice.wav"
        with wave.open(str(wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())

        out = out_dir / f"{slug}.mp4"
        music = cfg.get("music", {}).get("file")
        cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", str(wav)]
        if music and (ROOT / music).exists():
            vol = cfg["music"].get("volume", 0.08)
            cmd += ["-stream_loop", "-1", "-i", str(ROOT / music), "-filter_complex",
                    f"[2:a]volume={vol}[m];[1:a][m]amix=inputs=2:duration=first[a]",
                    "-map", "0:v", "-map", "[a]"]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(cfg["video"]["crf"]),
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                "-movflags", "+faststart", str(out)]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)

        n_frames = int(math.ceil(total * fps))
        print(f"▶ {n_frames} kare çiziliyor ({total:.1f} sn)")
        for fi in range(n_frames):
            t = fi / fps
            cur = next((s for s in segs if s["start"] <= t < s["end"]), None)
            if cur:
                last_mood[cur["who"]] = cur["mood"]
            frame = bg.copy().convert("RGBA")

            for who, cx in LAYOUT.items():
                speaking = cur is not None and cur["who"] == who
                mood = last_mood[who]
                mouth = 0
                angle = 1.2 * math.sin(t * 0.9 + (0 if who == "dede" else 2))
                pop = 0.0
                if speaking:
                    k = int((t - cur["start"]) * fps)
                    mouth = int(cur["lv"][min(k, len(cur["lv"]) - 1)])
                    angle += 2.6 * math.sin(t * 6.3) * (0.4 + 0.2 * mouth)
                    dt = t - cur["start"]
                    pop = 26 * math.exp(-dt * 6) * abs(math.sin(dt * 16))
                    if mood == "angry":
                        angle += 1.5 * math.sin(t * 22)
                elif cur is not None:
                    angle += 3 if who == "nine" else -3   # konuşana doğru eğil
                eyes = not any(b <= t < b + 0.12 for b in blinks[who])
                breathe = 4 * math.sin(t * 2.2 + (1 if who == "nine" else 0))
                by = BODY_Y + breathe - pop
                frame.alpha_composite(bodies[who], (int(cx - BODY_W / 2), int(by)))
                h = heads[who].get(mouth, eyes, mood, angle)
                frame.alpha_composite(h, (int(cx - PIVOT[0]), int(by + 75 - PIVOT[1] - pop * 0.6)))

            frame.alpha_composite(fg)

            if cur:
                cap, dt = cur["cap"], t - cur["start"]
                s = min(1.0, 0.85 + dt * 1.5)
                if s < 1:
                    cap = cap.resize((int(cap.width * s), int(cap.height * s)), Image.BILINEAR)
                frame.alpha_composite(cap, (int((W - cap.width) / 2), int(440 - cap.height / 2)))
            if hook and t < 1.8:
                frame.alpha_composite(hook, (0, 40))

            ff.stdin.write(frame.convert("RGB").tobytes())
        ff.stdin.close()
        if ff.wait() != 0:
            raise SystemExit("ffmpeg hata verdi")

    meta = {k: ep.get(k) for k in ("title", "description", "tags", "privacy")}
    meta.update(slug=slug, duration=round(total, 2), test_audio=not real, file=str(out.name))
    (out_dir / f"{slug}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
    print(f"✔ {out}  ({total:.1f} sn)")
    if total > 60:
        print("  ⚠ 60 saniyeyi geçti — Shorts için kısaltmayı düşün")
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        render(p)
