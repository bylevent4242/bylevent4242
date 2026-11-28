"""Dede ve Nine karakterleri — tamamen kodla çizilir (AI kredisi yok).

Her karakter iki parçadan oluşur:
  * gövde (sabit sprite)
  * kafa (ağız 0-3, göz açık/kapalı, kaş ifadesi varyantları)
Sprite'lar 3x büyük çizilip küçültülür → yumuşak kenarlar.
"""
from functools import lru_cache
from PIL import Image, ImageDraw

SS = 3  # süper örnekleme

MOODS = ("normal", "happy", "angry", "surprised", "suspicious")


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


class P:
    """Koordinatları SS ile çarpan küçük çizim yardımcısı."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def _b(self, box):
        return [v * SS for v in box]

    def ell(self, box, fill=None, outline=None, width=0):
        self.d.ellipse(self._b(box), fill=fill, outline=outline, width=int(width * SS))

    def rect(self, box, fill=None, outline=None, width=0, r=0):
        self.d.rounded_rectangle(self._b(box), radius=r * SS, fill=fill,
                                 outline=outline, width=int(width * SS))

    def poly(self, pts, fill=None, outline=None, width=0):
        p = [(x * SS, y * SS) for x, y in pts]
        self.d.polygon(p, fill=fill)
        if outline and width:
            self.d.line(p + [p[0]], fill=outline, width=int(width * SS), joint="curve")

    def line(self, pts, fill, width):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=fill,
                    width=int(width * SS), joint="curve")

    def arc(self, box, start, end, fill, width):
        self.d.arc(self._b(box), start, end, fill=fill, width=int(width * SS))

    def chord(self, box, start, end, fill):
        self.d.chord(self._b(box), start, end, fill=fill)

    def pie(self, box, start, end, fill):
        self.d.pieslice(self._b(box), start, end, fill=fill)

    def done(self):
        return self.img.resize((self.w, self.h), Image.LANCZOS)


INK = hexc("#3B2417")
SKIN = hexc("#F1C19A")
SKIN_D = hexc("#D9976E")
CHEEK = hexc("#F08C8C", 150)
WHITE = hexc("#FFFFFF")
MOUTH = hexc("#7A1F2B")
TONGUE = hexc("#E2626E")
TEETH = hexc("#FBF7EE")

HEAD_W, HEAD_H = 420, 470
BODY_W, BODY_H = 560, 640


# ----------------------------------------------------------------- ortak yüz
def _eyes(p, cx_l, cx_r, cy, open_, mood, small=False):
    rw, rh = (15, 13) if small else (17, 15)
    for cx in (cx_l, cx_r):
        if open_:
            if mood == "surprised":
                p.ell((cx - rw - 2, cy - rh - 4, cx + rw + 2, cy + rh + 4), fill=WHITE, outline=INK, width=2.5)
                p.ell((cx - 6, cy - 6, cx + 6, cy + 6), fill=INK)
            elif mood == "suspicious":
                p.chord((cx - rw, cy - rh, cx + rw, cy + rh), 0, 180, fill=WHITE)
                p.line([(cx - rw - 2, cy), (cx + rw + 2, cy)], INK, 3.5)
                p.ell((cx - 6, cy, cx + 6, cy + 10), fill=INK)
            elif mood == "happy":
                p.arc((cx - rw, cy - rh + 4, cx + rw, cy + rh + 8), 200, 340, INK, 4.5)
            else:
                p.ell((cx - rw, cy - rh, cx + rw, cy + rh), fill=WHITE, outline=INK, width=2.5)
                dx = 3 if mood == "angry" else 0
                p.ell((cx - 8 + dx, cy - 8, cx + 8 + dx, cy + 8), fill=INK)
                p.ell((cx - 3 + dx, cy - 6, cx + 2 + dx, cy - 1), fill=WHITE)
        else:
            p.arc((cx - rw, cy - rh, cx + rw, cy + rh), 20, 160, INK, 4)


def _brows(p, cx_l, cx_r, cy, mood, color, thick):
    """cy = kaşların normal y konumu"""
    for side, cx in ((-1, cx_l), (1, cx_r)):
        inner, outer = cx - side * 22, cx + side * 24
        if mood == "angry":
            a, b = (inner, cy + 10), (outer, cy - 8)
        elif mood == "surprised":
            a, b = (inner, cy - 14), (outer, cy - 12)
        elif mood == "suspicious":
            a, b = ((inner, cy - 16), (outer, cy - 20)) if side == 1 else ((inner, cy + 4), (outer, cy + 4))
        elif mood == "happy":
            a, b = (inner, cy - 6), (outer, cy - 2)
        else:
            a, b = (inner, cy - 2), (outer, cy)
        mid = ((a[0] + b[0]) / 2, min(a[1], b[1]) - 5)
        p.line([a, mid, b], color, thick)


def _mouth(p, cx, cy, level, mood, lip=None, w=1.0):
    """level 0 = kapalı, 3 = ağız sonuna kadar açık"""
    mw = 34 * w
    if level == 0:
        if mood in ("angry", "suspicious"):
            p.line([(cx - mw * 0.8, cy + 4), (cx, cy), (cx + mw * 0.8, cy + 4)], lip or INK, 4.5)
        elif mood == "surprised":
            p.ell((cx - 9, cy - 9, cx + 9, cy + 9), fill=MOUTH, outline=lip or INK, width=2.5)
        else:
            p.arc((cx - mw, cy - 22, cx + mw, cy + 10), 25, 155, lip or INK, 5)
        return
    h = {1: 12, 2: 24, 3: 36}[level]
    ww = mw * (1.0 + 0.12 * level)
    if mood == "happy":
        p.chord((cx - ww, cy - h * 0.5, cx + ww, cy + h), 0, 180, fill=MOUTH)
        p.rect((cx - ww * 0.75, cy + h * 0.25 - 2, cx + ww * 0.75, cy + h * 0.25 + 6), fill=TEETH, r=3)
    else:
        p.ell((cx - ww * 0.8, cy - h * 0.5, cx + ww * 0.8, cy + h * 0.5), fill=MOUTH)
        if level >= 2:
            p.rect((cx - ww * 0.5, cy - h * 0.5 + 1, cx + ww * 0.5, cy - h * 0.5 + 8), fill=TEETH, r=3)
    p.chord((cx - ww * 0.5, cy, cx + ww * 0.5, cy + h * 0.55), 0, 180, fill=TONGUE)
    if lip:
        p.ell((cx - ww * 0.8, cy - h * 0.5, cx + ww * 0.8, cy + h * 0.5), outline=lip, width=4)


# ----------------------------------------------------------------- DEDE
@lru_cache(maxsize=None)
def dede_head(mouth=0, eyes=True, mood="normal"):
    p = P(HEAD_W, HEAD_H)
    cx = HEAD_W // 2
    # boyun
    p.rect((cx - 48, 380, cx + 48, 470), fill=SKIN_D)
    # kulaklar
    for ex in (cx - 128, cx + 128):
        p.ell((ex - 26, 215, ex + 26, 300), fill=SKIN, outline=SKIN_D, width=3)
    # yüz
    p.ell((cx - 120, 80, cx + 120, 420), fill=SKIN, outline=SKIN_D, width=3)
    # kel parlaması
    p.ell((cx - 55, 100, cx + 10, 135), fill=hexc("#FFE3CC", 200))
    # yan saçlar (beyaz kıvırcık)
    for side in (-1, 1):
        for i, yy in enumerate((180, 210, 240, 268)):
            x0 = cx + side * (112 + (i % 2) * 6)
            p.ell((x0 - 22, yy - 18, x0 + 22, yy + 18), fill=hexc("#E9E9E9"), outline=hexc("#BDBDBD"), width=2)
    # alın kırışıklıkları
    for i, yy in enumerate((150, 168)):
        p.arc((cx - 55 + i * 8, yy - 10, cx + 55 - i * 8, yy + 14), 200, 340, SKIN_D, 3)
    # yanaklar
    p.ell((cx - 98, 300, cx - 48, 336), fill=CHEEK)
    p.ell((cx + 48, 300, cx + 98, 336), fill=CHEEK)
    # gözler + gözlük
    ey = 238
    _eyes(p, cx - 46, cx + 46, ey, eyes, mood)
    for gx in (cx - 46, cx + 46):
        p.ell((gx - 40, ey - 36, gx + 40, ey + 36), outline=hexc("#2A1C12"), width=6)
        p.ell((gx - 26, ey - 26, gx - 12, ey - 14), fill=hexc("#FFFFFF", 110))
    p.line([(cx - 8, ey - 6), (cx, ey - 12), (cx + 8, ey - 6)], hexc("#2A1C12"), 6)
    p.line([(cx - 86, ey - 6), (cx - 118, ey - 14)], hexc("#2A1C12"), 5)
    p.line([(cx + 86, ey - 6), (cx + 118, ey - 14)], hexc("#2A1C12"), 5)
    # gür kaşlar
    _brows(p, cx - 46, cx + 46, 188, mood, hexc("#F2F2F2"), 13)
    _brows(p, cx - 46, cx + 46, 188, mood, hexc("#9E9E9E"), 3)
    # burun
    p.ell((cx - 24, 262, cx + 24, 318), fill=hexc("#E8A983"), outline=SKIN_D, width=2.5)
    p.ell((cx - 10, 272, cx + 2, 284), fill=hexc("#FFFFFF", 90))
    # ağız (bıyığın altında)
    _mouth(p, cx, 352, mouth, mood, w=0.95)
    # pala bıyık
    lift = {0: 0, 1: -3, 2: -6, 3: -8}[mouth]
    for side in (-1, 1):
        p.poly([(cx, 312 + lift), (cx + side * 30, 306 + lift), (cx + side * 72, 322 + lift),
                (cx + side * 86, 344 + lift), (cx + side * 52, 340 + lift), (cx + side * 8, 336 + lift)],
               fill=hexc("#F5F5F5"), outline=hexc("#C9C9C9"), width=2.5)
    # çene kırışığı
    p.arc((cx - 22, 392, cx + 22, 410), 20, 160, SKIN_D, 3)
    return p.done()


@lru_cache(maxsize=None)
def dede_body():
    p = P(BODY_W, BODY_H)
    cx = BODY_W // 2
    brown, brown_d = hexc("#8A5A3B"), hexc("#6B432B")
    shirt = hexc("#BFD9EC")
    # omuzlar / hırka
    p.rect((cx - 230, 60, cx + 230, 700), fill=brown, outline=brown_d, width=4, r=120)
    # gömlek V
    p.poly([(cx - 70, 40), (cx + 70, 40), (cx, 230)], fill=shirt)
    # yaka
    p.poly([(cx - 70, 40), (cx - 10, 110), (cx - 62, 128)], fill=hexc("#E6F1F9"), outline=hexc("#90AFC6"), width=2)
    p.poly([(cx + 70, 40), (cx + 10, 110), (cx + 62, 128)], fill=hexc("#E6F1F9"), outline=hexc("#90AFC6"), width=2)
    # hırka kenarları + düğmeler
    p.line([(cx - 72, 50), (cx - 20, 640)], brown_d, 6)
    p.line([(cx + 72, 50), (cx + 20, 640)], brown_d, 6)
    for yy in (300, 380, 460, 540):
        p.ell((cx - 11, yy - 11, cx + 11, yy + 11), fill=hexc("#D8B48A"), outline=brown_d, width=2)
    # cep
    p.rect((cx - 180, 380, cx - 100, 440), outline=brown_d, width=4, r=8)
    # kollar
    p.rect((cx - 240, 140, cx - 160, 500), fill=brown, outline=brown_d, width=4, r=40)
    p.rect((cx + 160, 140, cx + 240, 500), fill=brown, outline=brown_d, width=4, r=40)
    # eller + tespih
    p.ell((cx - 250, 470, cx - 160, 550), fill=SKIN, outline=SKIN_D, width=3)
    p.ell((cx + 160, 470, cx + 250, 550), fill=SKIN, outline=SKIN_D, width=3)
    for i in range(9):
        bx = cx + 172 + (i % 3) * 22
        by = 490 + i * 8
        p.ell((bx - 8, by - 8, bx + 8, by + 8), fill=hexc("#2E7D6B"), outline=hexc("#1B4D41"), width=1.5)
    return p.done()


# ----------------------------------------------------------------- NİNE
SCARF = hexc("#C2185B")
SCARF_D = hexc("#880E4F")


@lru_cache(maxsize=None)
def nine_head(mouth=0, eyes=True, mood="normal"):
    p = P(HEAD_W, HEAD_H)
    cx = HEAD_W // 2
    # başörtüsü arka kısmı
    p.ell((cx - 150, 50, cx + 150, 420), fill=SCARF, outline=SCARF_D, width=4)
    p.poly([(cx - 130, 300), (cx + 130, 300), (cx + 90, 460), (cx - 90, 460)], fill=SCARF)
    # puantiye desen
    for yy in range(80, 450, 44):
        for xx in range(cx - 140, cx + 150, 44):
            off = 22 if (yy // 44) % 2 else 0
            x = xx + off
            in_oval = (x - cx) ** 2 / 142 ** 2 + (yy - 235) ** 2 / 180 ** 2 < 1
            t = (yy - 300) / 160
            in_trap = 300 <= yy <= 452 and abs(x - cx) < 122 - 40 * t
            if in_oval or in_trap:
                p.ell((x - 6, yy - 6, x + 6, yy + 6), fill=hexc("#FFFFFF", 210))
    # yüz
    p.ell((cx - 100, 130, cx + 100, 400), fill=SKIN, outline=SKIN_D, width=3)
    # oyalı kenar (renkli küçük çiçekler)
    import math
    cols = [hexc("#FFD54A"), hexc("#FFFFFF"), hexc("#4FC3F7")]
    for i in range(23):
        a = math.radians(200 + i * (140 / 22))
        x = cx + 108 * math.cos(a)
        y = 265 + 142 * math.sin(a)
        p.ell((x - 8, y - 8, x + 8, y + 8), fill=cols[i % 3], outline=SCARF_D, width=1.5)
    # yanaklar
    p.ell((cx - 88, 300, cx - 38, 338), fill=hexc("#F27A8A", 170))
    p.ell((cx + 38, 300, cx + 88, 338), fill=hexc("#F27A8A", 170))
    # gözler, kirpikler
    ey = 250
    _eyes(p, cx - 40, cx + 40, ey, eyes, mood, small=True)
    if eyes and mood not in ("happy",):
        for gx, s in ((cx - 40, -1), (cx + 40, 1)):
            p.line([(gx + s * 14, ey - 10), (gx + s * 22, ey - 18)], INK, 3)
    _brows(p, cx - 40, cx + 40, 214, mood, hexc("#7A6A60"), 5)
    # burun
    p.arc((cx - 12, 268, cx + 12, 300), 300, 60, SKIN_D, 4)
    p.ell((cx - 9, 292, cx + 9, 304), fill=SKIN_D)
    # ben
    p.ell((cx + 50, 340, cx + 58, 348), fill=hexc("#5A3A2A"))
    # ağız (ruj)
    _mouth(p, cx, 346, mouth, mood, lip=hexc("#D81B60"), w=0.85)
    # çene altı düğüm
    p.ell((cx - 26, 410, cx + 26, 452), fill=SCARF, outline=SCARF_D, width=3)
    return p.done()


@lru_cache(maxsize=None)
def nine_body():
    p = P(BODY_W, BODY_H)
    cx = BODY_W // 2
    purple, purple_d = hexc("#6A4C93"), hexc("#4A326B")
    dress = hexc("#F3E5AB")
    # örgü yelek
    p.rect((cx - 225, 60, cx + 225, 700), fill=purple, outline=purple_d, width=4, r=120)
    # elbise ön (çiçekli)
    p.poly([(cx - 85, 40), (cx + 85, 40), (cx + 60, 700), (cx - 60, 700)], fill=dress)
    for yy in range(80, 640, 52):
        for xx in (cx - 40, cx + 20):
            x = xx + (15 if (yy // 52) % 2 else 0)
            for dx, dy in ((0, -7), (7, 0), (0, 7), (-7, 0)):
                p.ell((x + dx - 6, yy + dy - 6, x + dx + 6, yy + dy + 6), fill=hexc("#E57373"))
            p.ell((x - 4, yy - 4, x + 4, yy + 4), fill=hexc("#FFD54A"))
    # örgü dokusu
    for yy in range(120, 680, 34):
        for side in (-1, 1):
            x = cx + side * 160
            p.arc((x - 24, yy - 10, x + 24, yy + 10), 0, 180, purple_d, 3)
    # kollar
    p.rect((cx - 238, 140, cx - 160, 470), fill=purple, outline=purple_d, width=4, r=40)
    p.rect((cx + 160, 140, cx + 238, 470), fill=purple, outline=purple_d, width=4, r=40)
    # önde birleşen ön kollar
    p.rect((cx - 230, 400, cx - 30, 480), fill=purple, outline=purple_d, width=4, r=38)
    p.rect((cx + 30, 400, cx + 230, 480), fill=purple, outline=purple_d, width=4, r=38)
    # eller + kırmızı ojeli tırnaklar
    _hand(p, cx - 40, 440, -1)
    _hand(p, cx + 40, 440, 1)
    return p.done()


def _hand(p, x, y, side):
    p.ell((x - 46, y - 36, x + 46, y + 36), fill=SKIN, outline=SKIN_D, width=3)
    for i in range(4):
        fy = y - 27 + i * 18
        fx = x - side * 40
        p.ell((fx - 18, fy - 9, fx + 18, fy + 9), fill=SKIN, outline=SKIN_D, width=2.5)
        nx = fx - side * 13
        p.ell((nx - 9, fy - 7, nx + 9, fy + 7), fill=hexc("#E0182D"), outline=hexc("#8B0A17"), width=1.5)
        p.ell((nx - 3, fy - 4, nx + 1, fy - 1), fill=hexc("#FFFFFF", 160))


HEADS = {"dede": dede_head, "nine": nine_head}
BODIES = {"dede": dede_body, "nine": nine_body}
