"""Arka plan: Anadolu evi salonu (duvar kâğıdı, pencere, dantelli kanepe, çay)."""
from PIL import Image
from characters import P, hexc


def living_room(w=1080, h=1920, night=True):
    p = P(w, h)
    # duvar
    p.rect((0, 0, w, h), fill=hexc("#E9D8B4"))
    for x in range(0, w, 60):
        p.rect((x, 0, x + 24, 1250), fill=hexc("#E2CFA6"))
        for y in range(40, 1250, 120):
            p.ell((x + 4, y, x + 20, y + 16), fill=hexc("#D9C291"))
    # süpürgelik + halı zemin
    p.rect((0, 1250, w, h), fill=hexc("#8E3B2E"))
    p.rect((0, 1240, w, 1262), fill=hexc("#6D4C35"))
    for y in range(1300, h, 90):
        for x in range(-40, w + 40, 120):
            off = 60 if (y // 90) % 2 else 0
            cx, cy = x + off, y
            p.poly([(cx, cy - 34), (cx + 44, cy), (cx, cy + 34), (cx - 44, cy)], fill=hexc("#B5523F"))
            p.poly([(cx, cy - 16), (cx + 20, cy), (cx, cy + 16), (cx - 20, cy)], fill=hexc("#E8B04B"))
    # pencere (gece mavisi + ay)
    sky = hexc("#1F2D5A") if night else hexc("#9FD3F0")
    p.rect((640, 120, 960, 520), fill=hexc("#F7F1E3"), r=10)
    p.rect((660, 140, 940, 500), fill=sky)
    if night:
        p.ell((840, 175, 900, 235), fill=hexc("#FFF4C2"))
        p.ell((858, 168, 912, 222), fill=sky)
        for sx, sy in ((700, 200), (760, 260), (720, 400), (900, 330), (800, 440)):
            p.ell((sx - 4, sy - 4, sx + 4, sy + 4), fill=hexc("#FFFFFF"))
    p.line([(800, 140), (800, 500)], hexc("#F7F1E3"), 10)
    p.line([(660, 320), (940, 320)], hexc("#F7F1E3"), 10)
    # perdeler
    for x0, x1 in ((600, 690), (910, 1000)):
        p.rect((x0, 100, x1, 600), fill=hexc("#C0504D"), r=20)
        for xx in range(x0 + 15, x1, 22):
            p.line([(xx, 110), (xx, 590)], hexc("#A3403D"), 4)
    p.rect((580, 88, 1020, 106), fill=hexc("#6D4C35"), r=8)
    # duvar saati
    p.ell((150, 170, 330, 350), fill=hexc("#F7F1E3"), outline=hexc("#6D4C35"), width=10)
    p.line([(240, 260), (240, 200)], hexc("#3B2417"), 7)
    p.line([(240, 260), (285, 270)], hexc("#3B2417"), 6)
    p.ell((232, 252, 248, 268), fill=hexc("#3B2417"))
    # kanepe
    p.rect((30, 820, 1050, 1420), fill=hexc("#7B2D3B"), r=70)
    p.rect((60, 850, 1020, 1300), fill=hexc("#8E3646"), r=50)
    for x in range(90, 1000, 70):
        p.ell((x - 6, 880, x + 6, 892), fill=hexc("#5E1F2B"))
    # dantel örtü
    p.rect((380, 820, 700, 880), fill=hexc("#FBF7EE"), r=10)
    for x in range(390, 700, 26):
        p.ell((x - 12, 868, x + 12, 896), fill=hexc("#FBF7EE"))
        p.ell((x - 4, 876, x + 4, 884), fill=hexc("#E9D8B4"))
    # kol dayamaları (önde çizilir, render.py'de ayrı)
    return p.done()


def foreground(w=1080, h=1920):
    """Karakterlerin önünde kalan şeyler: kanepe oturağı, sehpa, çay."""
    p = P(w, h)
    p.rect((10, 1440, 1070, 1640), fill=hexc("#6B2533"), r=50)
    p.rect((40, 1455, 1040, 1530), fill=hexc("#8E3646"), r=40)
    p.rect((0, 1000, 120, 1600), fill=hexc("#7B2D3B"), r=50)
    p.rect((960, 1000, 1080, 1600), fill=hexc("#7B2D3B"), r=50)
    # sehpa + ince belli çay bardağı
    p.rect((380, 1600, 700, 1640), fill=hexc("#6D4C35"), r=10)
    p.rect((400, 1640, 420, 1800), fill=hexc("#5A3E2B"))
    p.rect((660, 1640, 680, 1800), fill=hexc("#5A3E2B"))
    for gx in (470, 600):
        p.ell((gx - 40, 1585, gx + 40, 1610), fill=hexc("#E0E0E0"), outline=hexc("#9E9E9E"), width=2)
        p.poly([(gx - 20, 1490), (gx + 20, 1490), (gx + 10, 1540), (gx + 20, 1595), (gx - 20, 1595), (gx - 10, 1540)],
               fill=hexc("#B5361C", 230))
        p.rect((gx - 22, 1486, gx + 22, 1496), fill=hexc("#FFFFFF", 160), r=4)
    return p.done()
