#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Pure-stdlib procedural illustration: a wide-eyed tabby sitting in
statue-calm innocence beside a freshly toppled mug, glossy coffee
spill and a trail of wet paw prints giving it away. Renders at 2x
and box-downsamples for antialiasing, writes a 1024x1024 PNG.
"""
import math
import os
import struct
import zlib

S = 2                # supersample factor
W = 1024 * S
H = 1024 * S
px = bytearray(W * H * 3)


def blend(i, r, g, b, a):
    if a >= 255:
        px[i] = r; px[i + 1] = g; px[i + 2] = b
    elif a > 0:
        ia = 255 - a
        px[i] = (r * a + px[i] * ia) // 255
        px[i + 1] = (g * a + px[i + 1] * ia) // 255
        px[i + 2] = (b * a + px[i + 2] * ia) // 255


def hspan(y, x0, x1, col, a=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0); x1 = min(W - 1, x1)
    if x1 < x0:
        return
    r, g, b = col
    base = y * W * 3
    if a >= 255:
        seg = bytes((r, g, b)) * (x1 - x0 + 1)
        px[base + x0 * 3: base + (x1 + 1) * 3] = seg
    else:
        for x in range(x0, x1 + 1):
            blend(base + x * 3, r, g, b, a)


def rect(x, y, w, h, col, a=255):
    for yy in range(int(y * S), int((y + h) * S)):
        hspan(yy, int(x * S), int((x + w) * S) - 1, col, a)


def vgrad(x, y, w, h, top, bot):
    y0, y1 = int(y * S), int((y + h) * S)
    for yy in range(y0, y1):
        t = (yy - y0) / max(1, y1 - y0 - 1)
        col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        hspan(yy, int(x * S), int((x + w) * S) - 1, col)


def ellipse(cx, cy, rx, ry, col, a=255):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    y0, y1 = int(cy - ry), int(cy + ry)
    for yy in range(y0, y1 + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        hspan(yy, int(cx - dx), int(cx + dx), col, a)


def ellipse_grad(cx, cy, rx, ry, top, bot, a=255):
    cyS, ryS = cy * S, ry * S
    y0, y1 = int(cyS - ryS), int(cyS + ryS)
    for yy in range(y0, y1 + 1):
        t = (yy - cyS) / ryS
        if abs(t) > 1:
            continue
        dx = rx * S * math.sqrt(1 - t * t)
        f = (t + 1) / 2
        col = tuple(int(top[i] + (bot[i] - top[i]) * f) for i in range(3))
        hspan(yy, int(cx * S - dx), int(cx * S + dx), col, a)


def poly(pts, col, a=255):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for yy in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1e = pts[i]
            x2, y2e = pts[(i + 1) % n]
            if (y1e <= yy < y2e) or (y2e <= yy < y1e):
                xs.append(x1 + (yy - y1e) * (x2 - x1) / (y2e - y1e))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            hspan(yy, int(xs[i]), int(xs[i + 1]), col, a)


def stamp(cx, cy, r, col, a=255):
    ellipse(cx, cy, r, r, col, a)


def line(x1, y1, x2, y2, w, col, a=255):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * S / 2))
    for i in range(steps + 1):
        t = i / steps
        stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col, a)


def bezier(p0, p1, p2, p3, w, col, a=255):
    steps = 90
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]
        line(prev[0], prev[1], x, y, w, col, a)
        prev = (x, y)


def arc(cx, cy, rx, ry, a0, a1, w, col, alpha=255):
    steps = 80
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col, alpha)
        prev = p


# ---------- palette ----------
WALL_T = (252, 231, 199); WALL_B = (243, 205, 160)
WOOD_T = (196, 132, 82); WOOD_B = (146, 90, 52)
FUR = (238, 154, 74); FUR_D = (196, 106, 44); FUR_L = (250, 196, 128)
CREAM = (255, 243, 222); INK = (58, 38, 28)
COFFEE = (74, 42, 24); COFFEE_L = (122, 76, 42)
MUG = (214, 64, 52); MUG_D = (168, 42, 38); MUG_L = (240, 110, 92)
GREEN = (74, 160, 92)

# ---------- room ----------
vgrad(0, 0, 1024, 660, WALL_T, WALL_B)
# window with morning light, upper left
rect(64, 58, 300, 356, (255, 250, 236))
vgrad(80, 74, 268, 324, (196, 228, 246), (252, 236, 196))
ellipse(272, 150, 52, 52, (255, 214, 110))
ellipse(272, 150, 40, 40, (255, 230, 150))
for cx, cy, rx in ((150, 150, 58), (196, 138, 44), (140, 300, 66), (300, 330, 52)):
    ellipse(cx, cy, rx, rx * 0.36, (255, 252, 244), 220)
rect(204, 74, 14, 324, (255, 250, 236))
rect(80, 226, 268, 14, (255, 250, 236))
rect(48, 414, 332, 18, (232, 196, 152))
# plant on sill
poly([(112, 414), (168, 414), (158, 462), (122, 462)], (186, 96, 62))
for ang, ln in ((-0.9, 74), (-0.45, 92), (0.0, 100), (0.45, 88), (0.9, 70)):
    ex = 140 + math.sin(ang) * ln; ey = 414 - math.cos(ang) * ln
    bezier((140, 416), (140 + math.sin(ang) * ln * 0.4, 416 - ln * 0.6),
           (ex, ey + 26), (ex, ey), 13, (84, 150, 84))
    ellipse(ex, ey, 17, 10, (104, 172, 96))
# tilted picture frame, upper right (knocked crooked: collateral)
poly([(742, 84), (952, 116), (928, 282), (718, 250)], (140, 92, 58))
poly([(762, 106), (930, 132), (912, 258), (740, 232)], (250, 238, 214))
ellipse(838, 176, 44, 34, (238, 154, 74))
poly([(806, 152), (796, 118), (826, 140)], FUR)
poly([(868, 152), (880, 118), (850, 140)], FUR)
ellipse(822, 174, 7, 9, INK); ellipse(854, 174, 7, 9, INK)
arc(838, 188, 16, 10, 0.2, math.pi - 0.2, 4, INK)
# bunting string
bezier((392, 66), (560, 130), (700, 96), (716, 60), 4, (170, 128, 92))
for i, col in enumerate(((214, 64, 52), (244, 178, 84), (104, 172, 150),
                         (110, 150, 210), (232, 130, 160))):
    bx = 452 + i * 52; by = 96 + int(18 * math.sin(i * 1.1))
    poly([(bx, by), (bx + 38, by + 6), (bx + 16, by + 46)], col)

# ---------- table ----------
vgrad(0, 640, 1024, 384, WOOD_T, WOOD_B)
rect(0, 640, 1024, 10, (222, 164, 108))
for i, yy in enumerate((712, 796, 884, 972)):
    line(0, yy, 1024, yy - 14, 5, (128, 78, 44), 150)
for xx in (120, 420, 760):
    line(xx, 646, xx - 130, 1024, 4, (140, 88, 50), 90)
# soft light pool
ellipse(430, 800, 470, 190, (255, 220, 160), 60)

# ---------- spill (the evidence) ----------
ellipse(392, 884, 330, 92, (90, 52, 30), 110)          # shadow
spill = [(150, 856), (250, 812), (420, 800), (580, 826), (668, 872),
         (620, 922), (470, 950), (300, 946), (176, 918), (128, 886)]
poly(spill, COFFEE)
poly([(196, 858), (300, 826), (452, 820), (574, 844), (612, 876),
      (520, 916), (360, 926), (232, 906), (182, 882)], COFFEE_L)
poly([(260, 852), (380, 834), (500, 846), (540, 868), (440, 896),
      (320, 892), (264, 874)], (150, 98, 56))
ellipse(360, 862, 120, 20, (255, 236, 200), 90)          # gloss
ellipse(520, 892, 66, 12, (255, 236, 200), 70)
for dx, dy, dr in ((108, 902, 17), (716, 906, 14), (764, 862, 10),
                   (96, 838, 11), (688, 956, 12), (214, 968, 13)):
    ellipse(dx, dy, dr, dr * 0.55, COFFEE)
    ellipse(dx - dr * 0.3, dy - dr * 0.2, dr * 0.35, dr * 0.18, (255, 236, 200), 120)
# wet paw-print trail from spill to the cat
for i, (pxx, pyy, sc) in enumerate(((452, 978, 1.05), (524, 950, 0.95),
                                    (592, 982, 0.88), (656, 954, 0.8))):
    ellipse(pxx, pyy, 17 * sc, 13 * sc, COFFEE, 215)
    for ox in (-16, -6, 5, 15):
        ellipse(pxx + ox * sc, pyy - 17 * sc, 6 * sc, 8 * sc, COFFEE, 215)

# ---------- toppled mug, foreground left ----------
ellipse(300, 838, 210, 44, (90, 52, 30), 120)
# handle behind body
arc(452, 742, 62, 74, -1.25, 1.45, 30, MUG_D)
arc(452, 742, 62, 74, -1.25, 1.45, 17, MUG)
# body lying on its side, mouth toward lower-left
poly([(196, 664), (428, 700), (442, 822), (214, 850)], MUG)
poly([(196, 664), (428, 700), (434, 756), (204, 736)], MUG_L)
poly([(206, 800), (438, 778), (442, 822), (214, 850)], MUG_D)
# cream stripe with dots
poly([(214, 736), (434, 756), (436, 782), (210, 768)], CREAM)
for i in range(6):
    ellipse(248 + i * 34, 754 + i * 2, 8, 8, MUG)
# base (right end)
ellipse(436, 760, 30, 62, MUG_D)
ellipse(436, 760, 19, 48, (196, 58, 48))
# mouth rim + coffee inside (left end)
ellipse(202, 756, 42, 94, CREAM)
ellipse(202, 756, 33, 82, (250, 232, 204))
ellipse(200, 758, 25, 70, COFFEE)
ellipse(192, 724, 10, 26, COFFEE_L)
ellipse(188, 712, 5, 13, (255, 236, 200), 160)
# drip from rim into spill
bezier((196, 842), (188, 872), (206, 884), (198, 906), 13, COFFEE)
ellipse(198, 912, 12, 8, COFFEE)
# spoon + sugar cubes
line(66, 884, 150, 862, 11, (196, 200, 206))
ellipse(52, 888, 27, 16, (214, 218, 224))
ellipse(48, 884, 17, 9, (238, 242, 246))
for sx, sy in ((560, 756), (600, 782), (548, 796)):
    poly([(sx, sy), (sx + 34, sy - 8), (sx + 40, sy + 24), (sx + 6, sy + 32)],
         (255, 250, 238))
    poly([(sx, sy), (sx + 34, sy - 8), (sx + 40, sy + 24), (sx + 6, sy + 32)],
         (220, 205, 180), 60)
# steam curls
for sx, ph in ((250, 0.0), (330, 1.6), (420, 3.1)):
    pts = [(sx + 26 * math.sin(ph + t * 4.4), 640 - t * 150) for t in
           [i / 24 for i in range(25)]]
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 10,
             (255, 252, 246), 78)

# ---------- the cat: statue-calm, enormous innocence ----------
ellipse(742, 928, 238, 52, (90, 52, 30), 130)           # shadow
# tail curled around front, tip near spill
bezier((896, 842), (964, 902), (880, 968), (760, 956), 54, FUR_D)
bezier((896, 842), (964, 902), (880, 968), (760, 956), 40, FUR)
for tx, ty in ((930, 892), (896, 934), (842, 954)):
    line(tx - 14, ty - 20, tx + 10, ty + 16, 13, FUR_D)
ellipse(752, 954, 30, 22, CREAM)
# haunches + body
ellipse_grad(742, 742, 196, 216, FUR_L, FUR)
ellipse(612, 852, 92, 104, FUR)
ellipse(872, 852, 92, 104, FUR)
ellipse_grad(742, 776, 118, 168, CREAM, (250, 226, 192))   # chest
# body stripes
for sx, sy, ln in ((586, 724, 54), (576, 786, 62), (898, 724, 54),
                   (908, 786, 62), (620, 664, 44), (864, 664, 44)):
    line(sx, sy, sx + (ln if sx < 742 else -ln), sy + 16, 15, FUR_D, 190)
# front legs straight down, paws together (too neat)
for lx in (690, 794):
    poly([(lx - 34, 770), (lx + 34, 770), (lx + 38, 918), (lx - 38, 918)], FUR)
    ellipse(lx, 924, 46, 26, CREAM)
    for tx in (-18, 0, 18):
        line(lx + tx, 906, lx + tx, 930, 5, (196, 150, 110))
line(742, 790, 742, 906, 6, FUR_D, 120)
# tail swept in front, tip pointing at the spill like a culprit
bezier((918, 856), (986, 946), (852, 992), (700, 978), 46, FUR_D)
bezier((918, 856), (986, 946), (852, 992), (700, 978), 34, FUR)
ellipse(694, 976, 28, 19, CREAM)
# one paw edge dipped in coffee: the tell
ellipse(664, 936, 30, 15, COFFEE, 200)
# head, big and round, slight tilt of pure denial
ellipse_grad(742, 446, 196, 172, FUR_L, FUR)
# ears
poly([(592, 372), (566, 216), (690, 300)], FUR)
poly([(892, 372), (918, 216), (794, 300)], FUR)
poly([(600, 344), (588, 254), (656, 306)], (250, 176, 170))
poly([(884, 344), (896, 254), (828, 306)], (250, 176, 170))
poly([(600, 344), (588, 254), (656, 306)], (240, 140, 140), 90)
# forehead stripes
for sx in (686, 726, 766, 806):
    line(sx, 292, sx - 6, 348, 14, FUR_D, 200)
# cheek stripes
for sx, sy in ((566, 470), (572, 516), (918, 470), (912, 516)):
    line(sx, sy, sx + (52 if sx < 742 else -52), sy + 10, 12, FUR_D, 170)
# muzzle
ellipse(742, 540, 104, 66, CREAM)
ellipse(694, 556, 52, 40, (255, 248, 232))
ellipse(790, 556, 52, 40, (255, 248, 232))
# blush
ellipse(612, 530, 34, 19, (250, 160, 140), 110)
ellipse(872, 530, 34, 19, (250, 160, 140), 110)
# ENORMOUS innocent eyes, pupils dilated, staring at viewer
for ex in (664, 820):
    ellipse(ex, 448, 56, 66, (255, 252, 246))
    ellipse(ex, 452, 45, 56, GREEN)
    ellipse(ex, 452, 45, 56, (52, 128, 72), 90)
    ellipse(ex - 9, 456, 30, 44, (24, 20, 18))               # dilated pupil
    ellipse(ex - 15, 424, 13, 17, (255, 255, 255))       # main glint
    ellipse(ex + 16, 486, 7, 9, (255, 255, 255), 220)    # second glint
    arc(ex, 446, 57, 67, math.pi * 1.08, math.pi * 1.92, 9, INK)  # lid
# raised brows: who, me?
arc(664, 372, 44, 26, math.pi * 1.15, math.pi * 1.85, 9, FUR_D)
arc(820, 372, 44, 26, math.pi * 1.15, math.pi * 1.85, 9, FUR_D)
# tiny nose + flat unbothered mouth
poly([(724, 522), (760, 522), (742, 542)], (238, 120, 128))
line(742, 542, 742, 556, 6, INK)
arc(722, 548, 21, 15, 0.15, math.pi * 0.95, 6, INK)
arc(762, 548, 21, 15, 0.05, math.pi * 0.85, 6, INK)
# whiskers, perfectly still
for wy, dy in ((522, -16), (544, 2), (566, 20)):
    line(648, wy, 500, wy + dy, 5, (255, 250, 240), 230)
    line(836, wy, 984, wy + dy, 5, (255, 250, 240), 230)
# fur tufts on cheeks
for cx, cy in ((560, 560), (924, 560)):
    for k in range(3):
        line(cx, cy + k * 22, cx + (-34 if cx < 742 else 34), cy + 16 + k * 22,
             10, FUR)

# a single coffee drop on the chin: case closed
ellipse(772, 592, 9, 13, COFFEE)
ellipse(769, 586, 3, 5, COFFEE_L)
# chest fluff zigzag + soft fur strokes
for i in range(5):
    fx = 668 + i * 37
    poly([(fx, 648), (fx + 20, 648), (fx + 10, 684)], CREAM)
for sx, sy in ((600, 820), (884, 820), (624, 892), (860, 892), (586, 640), (898, 640)):
    line(sx, sy, sx + (30 if sx < 742 else -30), sy + 12, 8, FUR_L, 160)

# ---------- vignette + warm wash ----------
for i in range(46):
    a = int(1 + i * 0.28)
    rect(0, i * 2, 1024, 2, (120, 72, 40), a)
    rect(0, 1024 - i * 2 - 2, 1024, 2, (120, 72, 40), a)
    rect(i * 2, 0, 2, 1024, (120, 72, 40), a)
    rect(1024 - i * 2 - 2, 0, 2, 1024, (120, 72, 40), a)


def write_png(path):
    out_w = W // S
    raw = bytearray()
    for y in range(out_w):
        raw.append(0)
        for x in range(out_w):
            r = g = b = 0
            for dy in range(S):
                base = ((y * S + dy) * W + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += px[i]; g += px[i + 1]; b += px[i + 2]
            n = S * S
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", out_w, out_w, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
