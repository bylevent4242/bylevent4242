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
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from puppet import Puppet  # noqa: E402
from tts import SR, speak  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W, H = 1080, 1920


# ------------------------------------------------------------------ yazılar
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
    img = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    nw = d.textlength(name, font=f_name) + 44
    d.rounded_rectangle(((W - nw) / 2, 0, (W + nw) / 2, 64), radius=30, fill=color)
    d.text((W / 2, 32), name, font=f_name, fill="#2B1A10", anchor="mm")
    for i, ln in enumerate(lines):
        d.text((W / 2, 80 + lh * i + lh / 2), ln, font=f_txt, fill="white", anchor="mm",
               stroke_width=8, stroke_fill="#111111")
    return img


def hook_img(text):
    img = Image.new("RGBA", (W, 170), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((W / 2, 85), no_emoji(text), font=font(84), fill="#FFE14D", anchor="mm",
           stroke_width=10, stroke_fill="#111111")
    return img


# ------------------------------------------------------------------ ses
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
    v = rms / (np.percentile(rms, 90) + 1e-6)
    lv = np.select([v < 0.2, v < 0.55], [0, 1], 2)
    for i in range(1, len(lv) - 1):  # tek karelik titremeyi yumuşat
        if lv[i - 1] == lv[i + 1] != lv[i]:
            lv[i] = lv[i - 1]
    return lv


def blink_schedule(dur, seed):
    rnd = random.Random(seed)
    t, out = rnd.uniform(0.5, 2.0), []
    while t < dur:
        out.append(t)
        t += rnd.uniform(2.2, 4.8)
    return out


# ------------------------------------------------------------------ sahne
def load_background(cfg):
    bg = Image.open(ROOT / cfg["background"]).convert("RGB")
    s = max(W / bg.width, H / bg.height)
    bg = bg.resize((math.ceil(bg.width * s), math.ceil(bg.height * s)), Image.LANCZOS)
    l, t = (bg.width - W) // 2, (bg.height - H) // 2
    bg = bg.crop((l, t, l + W, t + H)).filter(ImageFilter.GaussianBlur(1.6))
    return ImageEnhance.Brightness(bg).enhance(0.88).convert("RGBA")


def shot_for(i, seg):
    """Kamera planı: ilk replik geniş, sonra konuşana yakın; her 3. replikte geniş."""
    if i == 0 or i % 3 == 0:
        return "wide"
    return seg["who"]


def camera(frame, zoom, cx, cy):
    cw, ch = W / zoom, H / zoom
    l = min(max(cx - cw / 2, 0), W - cw)
    t = min(max(cy - ch / 2, 0), H - ch)
    if zoom <= 1.0:
        return frame
    return frame.resize((W, H), Image.BICUBIC, box=(l, t, l + cw, t + ch))


def render(ep_path, out_dir=ROOT / "out"):
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    ep = yaml.safe_load(Path(ep_path).read_text())
    slug = Path(ep_path).stem
    fps = cfg["video"]["fps"]
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"▶ {slug}: ses hazırlanıyor")
    segs, mix, total, real = build_timeline(ep, cfg)
    if not real:
        print("  ⚠ ElevenLabs anahtarı/ses ID yok → TEST SESİ kullanıldı")
    for i, s in enumerate(segs):
        s["lv"] = mouth_levels(s, fps)
        c = cfg["characters"][s["who"]]
        s["cap"] = caption_img(c["name"], c["caption_color"], s["text"])
        s["shot"] = shot_for(i, s)

    print("▶ karakterler hazırlanıyor")
    scale = cfg.get("character_scale", 0.9)
    bg = load_background(cfg)
    pup, pos = {}, {}
    for who, c in cfg["characters"].items():
        p = Puppet(who, c, scale, ROOT)
        pup[who] = p
        x0 = c["x"] - p.size[0] / 2
        y0 = H + 30 - p.size[1]
        pos[who] = (x0, y0)
    order = list(cfg["characters"])  # sonraki önde
    face_xy = {w: (pos[w][0] + pup[w].face_center[0], pos[w][1] + pup[w].face_center[1]) for w in order}
    blinks = {w: blink_schedule(total, i + 3) for i, w in enumerate(order)}
    hook = hook_img(ep["hook"]) if ep.get("hook") else None
    mood = {w: "normal" for w in order}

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
        last = segs[0]
        for fi in range(n_frames):
            t = fi / fps
            cur = next((s for s in segs if s["start"] <= t < s["end"]), None)
            if cur:
                last = cur
                mood[cur["who"]] = cur["mood"]
            frame = bg.copy()

            for who in order:
                speaking = cur is not None and cur["who"] == who
                mouth, pop = 0, 0.0
                if speaking:
                    k = int((t - cur["start"]) * fps)
                    mouth = int(cur["lv"][min(k, len(cur["lv"]) - 1)])
                    dt = t - cur["start"]
                    pop = 18 * math.exp(-dt * 6) * abs(math.sin(dt * 14))
                eyes = not any(b <= t < b + 0.13 for b in blinks[who])
                happy = mood[who] == "happy" and speaking
                img = pup[who].frame(mouth, eyes, happy)
                bob = 5 * math.sin(t * 2.1 + (1.3 if who == "nine" else 0))
                if speaking:
                    bob += 3 * math.sin(t * 7.5) * (mouth > 0)
                x, y = pos[who][0], pos[who][1] + bob - pop
                frame.alpha_composite(pup[who].shadow, (int(x + 16), int(y + 20)))
                frame.alpha_composite(img, (int(x), int(y)))

            # kamera
            seg = last
            prog = min(1.0, max(0.0, t - seg["start"]) / max(0.1, seg["end"] - seg["start"] + 0.3))
            if seg["shot"] == "wide":
                z, cx, cy = 1.0 + 0.035 * prog, W / 2, H * 0.6
            else:
                z = 1.55 + 0.08 * prog
                cx, cy = face_xy[seg["shot"]]
                cy += 120
            if cur and cur["mood"] == "surprised":
                z += 0.12 * math.exp(-(t - cur["start"]) * 5)
            if cur and cur["mood"] == "angry" and t - cur["start"] < 0.5:
                cx += 7 * math.sin(t * 70)
                cy += 5 * math.cos(t * 55)
            frame = camera(frame, round(z, 4), cx, cy)

            if cur:
                cap, dt = cur["cap"], t - cur["start"]
                s = min(1.0, 0.85 + dt * 1.5)
                if s < 1:
                    cap = cap.resize((int(cap.width * s), int(cap.height * s)), Image.BILINEAR)
                cy_cap = 520 if cur["shot"] == "wide" else 1440
                frame.alpha_composite(cap, (int((W - cap.width) / 2), int(cy_cap - cap.height / 2)))
            if hook and t < 1.8:
                frame.alpha_composite(hook, (0, 150))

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
