"""Gemini'de üretilen yeşil fonlu karakter görsellerinden 'kukla' yapar.

Her karakterin 3 görseli var (aynı poz): ağız kapalı, ağız açık, gülerken gözler kapalı.
Yüz bölgesi görseller arasında yumuşak maskeyle değiştirilerek ağız senkronu,
göz bölgesi değiştirilerek göz kırpma elde edilir.
"""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = None  # render.py ayarlar


def chroma_key(img, thr=25, soft=35):
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    alpha = np.clip(1 - (g - np.maximum(r, b) - thr) / soft, 0, 1)
    am = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))
    am = am.filter(ImageFilter.GaussianBlur(0.7))
    # kenarlardaki yeşil yansımayı temizle (oyalardaki yeşile dokunmadan)
    edge = np.asarray(am.filter(ImageFilter.MinFilter(9)), np.float32) / 255 < 0.99
    gmax = np.maximum(r, b) * 1.02
    a[..., 1] = np.where(edge & (g > gmax), gmax, g)
    # sıcak ev ışığına uyum: hafif turuncu ton
    a *= np.array([1.02, 0.97, 0.90], np.float32)
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    out.putalpha(am)
    return out


def ellipse_mask(size, box, feather):
    m = Image.new("L", size, 0)
    l, t, r, b = box
    pad = feather * 0.6
    ImageDraw.Draw(m).ellipse((l + pad, t + pad, r - pad, b - pad), fill=255)
    return m.filter(ImageFilter.GaussianBlur(feather))


class Puppet:
    def __init__(self, who, ccfg, scale, root):
        self.who, self.s = who, scale
        imgs = {k: Image.open(root / v) for k, v in ccfg["images"].items()}
        w, h = imgs["base"].size
        self.size = (int(w * scale), int(h * scale))
        self.layers = {k: chroma_key(v).resize(self.size, Image.LANCZOS) for k, v in imgs.items()}
        sc = lambda b: [v * scale for v in b]  # noqa: E731
        self.face_box, self.eye_box = sc(ccfg["face_box"]), sc(ccfg["eye_box"])
        self.face_mask = ellipse_mask(self.size, self.face_box, 22 * scale)
        self.eye_mask = ellipse_mask(self.size, self.eye_box, 14 * scale)
        fb = self.face_box
        self.face_center = ((fb[0] + fb[2]) / 2, (fb[1] + fb[3]) / 2)
        # zemine düşen yumuşak gölge
        a = self.layers["base"].split()[3]
        sh = Image.new("RGBA", self.size, (20, 8, 4, 0))
        sh.putalpha(a.point(lambda v: v * 120 // 255))
        self.shadow = sh.filter(ImageFilter.GaussianBlur(18))
        self._cache = {}

    def frame(self, mouth, eyes_open, happy):
        """mouth: 0 kapalı, 1 yarı, 2 açık"""
        k = (mouth, eyes_open, happy)
        if k in self._cache:
            return self._cache[k]
        base = self.layers["base"]
        open_img = self.layers["laugh" if happy else "talk"]
        if mouth == 0:
            img = base
        elif mouth == 1:
            half = Image.blend(base, open_img, 0.55)
            img = Image.composite(half, base, self.face_mask)
        else:
            img = Image.composite(open_img, base, self.face_mask)
        if not eyes_open and not (happy and mouth == 2):
            img = Image.composite(self.layers["laugh"], img, self.eye_mask)
        self._cache[k] = img
        return img
