#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Pure-stdlib deterministic renderer: draws a 2048x2048 scene with simple
raster primitives, box-downsamples to 1024x1024 for anti-aliasing, and
writes /output/entry.png (or ./entry.png when /output is absent).

The gag: a big orange tabby sits bolt upright with paws neatly together,
huge innocent eyes fixed on the viewer and a slightly crooked halo, while
right beside it a red mug lies on its side in a spreading coffee spill.
No words anywhere: the face does all the denying.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024 * SS


def C(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, col, a):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - a) + col[k] * a)

    def _span(self, y, xa, xb, col, a):
        xa, xb = max(0, int(xa)), min(self.w - 1, int(xb))
        if xb < xa or not (0 <= y < self.h):
            return
        if a >= 1.0:
            i = (y * self.w + xa) * 3
            self.px[i:i + (xb - xa + 1) * 3] = bytes(col) * (xb - xa + 1)
        else:
            for x in range(xa, xb + 1):
                self.blend(x, y, col, a)

    def vgrad(self, x0, y0, x1, y1, top, bot):
        for y in range(int(y0), int(y1)):
            t = (y - y0) / max(1, y1 - y0 - 1)
            col = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
            self._span(y, x0, x1 - 1, col, 1.0)

    def rect(self, x0, y0, x1, y1, col, a=1.0):
        for y in range(int(y0), int(y1)):
            self._span(y, x0, x1 - 1, col, a)

    def rrect(self, x0, y0, x1, y1, r, col, a=1.0):
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        for y in range(int(y0), int(y1)):
            dy = max(y0 + r - y, y - (y1 - r), 0)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0
            self._span(y, x0 + inset, x1 - inset - 1, col, a)

    def ellipse(self, cx, cy, rx, ry, col, a=1.0):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(max(0.0, 1 - t * t))
            self._span(y, cx - dx, cx + dx, col, a)

    def ring(self, cx, cy, rx, ry, thick, col, a=1.0):
        steps = 220
        for i in range(steps):
            t = 2 * math.pi * i / steps
            self.ellipse(cx + rx * math.cos(t), cy + ry * math.sin(t),
                         thick, thick, col, a)

    def poly(self, pts, col, a=1.0):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], col, a)

    def line(self, x0, y0, x1, y1, thick, col, a=1.0):
        dist = max(1.0, math.hypot(x1 - x0, y1 - y0))
        steps = int(dist / max(1.0, thick * 0.35)) + 1
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                         thick, thick, col, a)

    def curve(self, pts, thick, col, a=1.0):
        # Catmull-Rom through pts.
        p = [pts[0]] + list(pts) + [pts[-1]]
        for i in range(1, len(p) - 2):
            for s in range(41):
                t = s / 40.0
                x = 0.5 * ((2 * p[i][0]) + (-p[i-1][0] + p[i+1][0]) * t +
                           (2*p[i-1][0] - 5*p[i][0] + 4*p[i+1][0] - p[i+2][0]) * t*t +
                           (-p[i-1][0] + 3*p[i][0] - 3*p[i+1][0] + p[i+2][0]) * t*t*t)
                y = 0.5 * ((2 * p[i][1]) + (-p[i-1][1] + p[i+1][1]) * t +
                           (2*p[i-1][1] - 5*p[i][1] + 4*p[i+1][1] - p[i+2][1]) * t*t +
                           (-p[i-1][1] + 3*p[i][1] - 3*p[i+1][1] + p[i+2][1]) * t*t*t)
                self.ellipse(x, y, thick, thick, col, a)


def s(v):
    return v * SS


def draw():
    cv = Canvas(W, H)
    # --- kitchen wall and table -------------------------------------------
    cv.vgrad(0, 0, W, s(700), C("#f6dfba"), C("#eecfa3"))
    cv.rect(0, s(700), W, H, C("#9a6238"))
    cv.vgrad(0, s(700), W, H, C("#b57a45"), C("#8a5527"))
    cv.rect(0, s(694), W, s(706), C("#7c4a22"))
    for i, y in enumerate((770, 845, 925)):
        cv.rect(0, s(y), W, s(y + 5), C("#7c4a22"), 0.35)
    # window with morning light, upper right
    cv.rrect(s(690), s(70), s(950), s(360), s(18), C("#fff6e0"))
    cv.rrect(s(708), s(88), s(932), s(342), s(12), C("#bfe3ef"))
    cv.ellipse(s(862), s(150), s(42), s(42), C("#ffd95e"))
    cv.ellipse(s(770), s(300), s(90), s(34), C("#ffffff"), 0.75)
    cv.ellipse(s(880), s(320), s(80), s(30), C("#ffffff"), 0.7)
    cv.rect(s(812), s(88), s(828), s(342), C("#fff6e0"))
    cv.rect(s(708), s(206), s(932), s(222), C("#fff6e0"))
    # hanging plant, upper left
    cv.line(s(120), 0, s(120), s(96), s(3), C("#8a6a45"))
    cv.poly([(s(74), s(96)), (s(166), s(96)), (s(148), s(160)), (s(92), s(160))],
            C("#c96f4a"))
    for dx, dy, r in ((-46, 6, 34), (0, -16, 40), (46, 4, 34), (-24, 34, 30),
                      (26, 36, 30), (0, 48, 28)):
        cv.ellipse(s(120 + dx), s(96 + dy), s(r), s(r * 0.8), C("#5d9b5a"))
    cv.curve([(s(92), s(150)), (s(70), s(220)), (s(88), s(290))], s(5), C("#4c8a4e"))
    cv.curve([(s(150), s(150)), (s(176), s(215)), (s(158), s(278))], s(5), C("#4c8a4e"))
    # shelf with jars behind the cat
    cv.rect(s(250), s(238), s(620), s(254), C("#a9743f"))
    for x, col in ((300, "#d98c5f"), (392, "#7fa8a0"), (484, "#e3b34c")):
        cv.rrect(s(x), s(168), s(x + 62), s(238), s(10), C(col))
        cv.rect(s(x + 6), s(156), s(x + 56), s(170), C("#8a5a33"))

    # --- coffee spill (drawn before mug and cat paws) ---------------------
    coffee = C("#4a2a16")
    coffee_hi = C("#6f4423")
    cv.ellipse(s(720), s(838), s(255), s(74), coffee)
    cv.ellipse(s(560), s(872), s(150), s(48), coffee)
    cv.ellipse(s(880), s(884), s(120), s(42), coffee)
    cv.ellipse(s(700), s(820), s(190), s(50), coffee_hi, 0.55)
    for x, y, r in ((468, 812, 13), (512, 776, 9), (958, 796, 11),
                    (922, 748, 8), (636, 928, 12), (800, 940, 9)):
        cv.ellipse(s(x), s(y), s(r), s(r * 0.55), coffee)
    # drip trail creeping toward the table edge
    cv.curve([(s(760), s(890)), (s(742), s(950)), (s(756), s(1010))],
             s(11), coffee)

    # --- the cat ------------------------------------------------------------
    fur = C("#e8913a")
    fur_dark = C("#c96f22")
    cream = C("#fff1dc")
    # tail curled neatly around the side, tip twitching up
    cv.curve([(s(196), s(842)), (s(120), s(800)), (s(118), s(700)),
              (s(168), s(640))], s(34), fur)
    cv.curve([(s(168), s(640)), (s(190), s(606)), (s(226), s(598))],
             s(30), fur_dark)
    # haunches and upright body
    cv.ellipse(s(392), s(760), s(215), s(165), fur)
    cv.ellipse(s(392), s(640), s(168), s(215), fur)
    cv.ellipse(s(392), s(700), s(104), s(168), cream)
    # tabby stripes on the body sides
    for y in (560, 620, 680):
        cv.curve([(s(244), s(y)), (s(286), s(y + 16)), (s(316), s(y + 6))],
                 s(9), fur_dark, 0.8)
        cv.curve([(s(540), s(y)), (s(498), s(y + 16)), (s(468), s(y + 6))],
                 s(9), fur_dark, 0.8)
    # front legs straight down, paws pressed together like a choirboy
    cv.rrect(s(330), s(700), s(384), s(884), s(26), fur)
    cv.rrect(s(400), s(700), s(454), s(884), s(26), fur)
    cv.ellipse(s(357), s(888), s(40), s(26), cream)
    cv.ellipse(s(427), s(888), s(40), s(26), cream)
    for x in (344, 357, 370, 414, 427, 440):
        cv.line(s(x), s(874), s(x), s(896), s(3), C("#d9b48c"))
    # hind paws peeking out
    cv.ellipse(s(218), s(884), s(62), s(30), fur)
    cv.ellipse(s(566), s(884), s(62), s(30), fur)
    # ears, tall and alert
    cv.poly([(s(258), s(392)), (s(238), s(196)), (s(372), s(300))], fur)
    cv.poly([(s(526), s(392)), (s(546), s(196)), (s(412), s(300))], fur)
    cv.poly([(s(274), s(360)), (s(264), s(248)), (s(340), s(308))], C("#f4a9a0"))
    cv.poly([(s(510), s(360)), (s(520), s(248)), (s(444), s(308))], C("#f4a9a0"))
    # head
    cv.ellipse(s(392), s(430), s(178), s(152), fur)
    cv.ellipse(s(392), s(508), s(112), s(78), cream)
    # forehead stripes
    for dx in (-56, 0, 56):
        cv.curve([(s(392 + dx), s(292)), (s(392 + dx * 0.9), s(330)),
                  (s(392 + dx * 0.8), s(356))], s(8), fur_dark, 0.85)
    # HUGE innocent eyes, pupils up and to the side, away from the mug
    for cx in (322, 462):
        cv.ellipse(s(cx), s(432), s(52), s(60), C("#ffffff"))
        cv.ellipse(s(cx - 12), s(416), s(30), s(38), C("#3d2b18"))
        cv.ellipse(s(cx - 20), s(400), s(12), s(15), C("#ffffff"))
        cv.ellipse(s(cx + 2), s(438), s(6), s(8), C("#ffffff"), 0.9)
    # raised brows: who, me?
    cv.curve([(s(272), s(352)), (s(322), s(330)), (s(372), s(350))],
             s(8), fur_dark)
    cv.curve([(s(412), s(350)), (s(462), s(330)), (s(512), s(352))],
             s(8), fur_dark)
    # nose and tiny flat mouth
    cv.poly([(s(374), s(492)), (s(410), s(492)), (s(392), s(514))], C("#e2707a"))
    cv.line(s(392), s(514), s(392), s(528), s(4), C("#8a4b3a"))
    cv.curve([(s(356), s(540)), (s(392), s(532)), (s(428), s(540))],
             s(5), C("#8a4b3a"))
    # blush and whiskers
    cv.ellipse(s(272), s(510), s(34), s(18), C("#f2a18a"), 0.55)
    cv.ellipse(s(512), s(510), s(34), s(18), C("#f2a18a"), 0.55)
    for dy, tilt in ((-16, -14), (2, 0), (20, 14)):
        cv.line(s(300), s(500 + dy), s(168), s(492 + dy + tilt), s(3),
                C("#ffffff"), 0.85)
        cv.line(s(484), s(500 + dy), s(616), s(492 + dy + tilt), s(3),
                C("#ffffff"), 0.85)
    # crooked halo, slightly slipping
    cv.ring(s(404), s(196), s(92), s(24), s(9), C("#ffd95e"))
    cv.ring(s(404), s(196), s(92), s(24), s(4), C("#fff0b0"))

    # --- the toppled mug ----------------------------------------------------
    # lying on its side, mouth facing the viewer-left, coffee pouring out
    mug = C("#c93b3b")
    mug_dark = C("#a02c2c")
    # handle arcing up behind the body
    cv.ring(s(852), s(668), s(58), s(66), s(17), mug_dark)
    # body: a lying cylinder seen from the side
    cv.rrect(s(648), s(640), s(884), s(792), s(46), mug)
    cv.rect(s(648), s(640), s(884), s(676), C("#e05a4e"))
    cv.rect(s(648), s(756), s(884), s(792), mug_dark)
    # white band with a paw-print emblem (the evidence!)
    cv.rect(s(742), s(640), s(806), s(792), C("#fff6e8"))
    cv.ellipse(s(774), s(728), s(24), s(19), mug)
    for dx, dy in ((-26, -26), (-9, -36), (9, -36), (26, -26)):
        cv.ellipse(s(774 + dx), s(728 + dy), s(9), s(12), mug)
    # open mouth of the mug: dark ellipse rim at the left end
    cv.ellipse(s(656), s(716), s(40), s(78), mug_dark)
    cv.ellipse(s(656), s(716), s(30), s(66), C("#5a3418"))
    cv.ellipse(s(650), s(742), s(20), s(38), coffee)
    # coffee glugging out onto the spill
    cv.curve([(s(640), s(768)), (s(612), s(806)), (s(596), s(842))],
             s(15), coffee)
    cv.ellipse(s(592), s(852), s(26), s(12), coffee)
    # steam curls rising off the fresh spill
    for x in (700, 800):
        cv.curve([(s(x), s(800)), (s(x - 22), s(736)), (s(x + 18), s(676)),
                  (s(x - 8), s(616))], s(7), C("#ffffff"), 0.55)
    # a few coffee paw prints walking away from the scene... to the cat
    for x, y, sc in ((612, 918, 1.0), (548, 946, 0.9), (492, 918, 0.85)):
        cv.ellipse(s(x), s(y), s(15 * sc), s(11 * sc), coffee, 0.85)
        for dx, dy in ((-15, -13), (-5, -19), (6, -19), (15, -13)):
            cv.ellipse(s(x + dx * sc), s(y + dy * sc), s(5 * sc), s(7 * sc),
                       coffee, 0.85)
    return cv


def downsample(cv):
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        for x in range(1024):
            i = (y * 1024 + x) * 3
            for k in range(3):
                total = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * W + x * SS) * 3 + k
                    for dx in range(SS):
                        total += cv.px[base + dx * 3]
                out[i + k] = total // (SS * SS)
    return out


def write_png(path, px):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += px[y * 1024 * 3:(y + 1) * 1024 * 3]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    px = downsample(draw())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or (
        "/output" if os.path.isdir("/output") else ".")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, px)
    print(f"wrote {path} 1024x1024 {size} bytes")


if __name__ == "__main__":
    main()
