#!/usr/bin/env python3
"""One image: a cat beside a wrecked sofa, wearing total innocence.

Pure standard library. Draws a cartoon scene into a pixel buffer with
scanline shape fills at 2x supersampling, box-downsamples, and encodes
a 1024x1024 PNG with zlib + struct. No text, no panels, no assets.
Writes /output/entry.png (or argv[1] when given, for local checks).
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
S = 2                      # supersampling factor
CW, CH = W * S, H * S
buf = bytearray(CW * CH * 3)

INK = (58, 38, 32)         # warm dark outline


def _span(y, x0, x1, col):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + n * 3] = bytes(col) * n


def rect(x, y, w, h, col):
    for yy in range(int(y * S), int((y + h) * S)):
        _span(yy, x * S, (x + w) * S - 1, col)


def ellipse(cx, cy, rx, ry, col):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = ((yy / S) - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, (cx - dx) * S, (cx + dx) * S, col)


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, col)


def poly(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i] * S, xs[i + 1] * S, col)


def line(x1, y1, x2, y2, wdt, col):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * S / 2))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, wdt / 2, wdt / 2, col)


def ring(cx, cy, rx, ry, wdt, col, tilt=0.0):
    steps = 140
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        x = cx + rx * math.cos(a)
        y = cy + ry * math.sin(a) + tilt * math.cos(a)
        ellipse(x, y, wdt / 2, wdt / 2, col)


def o_ellipse(cx, cy, rx, ry, col, ow=7):
    ellipse(cx, cy, rx + ow, ry + ow, INK)
    ellipse(cx, cy, rx, ry, col)


def o_rrect(x, y, w, h, r, col, ow=7):
    rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
    rrect(x, y, w, h, r, col)


def o_poly(pts, col, ow=6):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    big = []
    for x, y in pts:
        d = math.hypot(x - cx, y - cy) or 1
        big.append((x + (x - cx) / d * ow, y + (y - cy) / d * ow))
    poly(big, INK)
    poly(pts, col)


def puff(cx, cy, r, col=(255, 252, 244)):
    for dx, dy, rr in ((-0.55, 0.15, 0.62), (0.0, -0.25, 0.8),
                       (0.55, 0.15, 0.62), (0.0, 0.3, 0.7)):
        ellipse(cx + dx * r, cy + dy * r, rr * r, rr * r * 0.85, col)
    ellipse(cx, cy + 0.46 * r, 0.5 * r, 0.2 * r, (238, 233, 220))


def tuft(cx, cy, r, col):
    """A little clump of shed fur: soft mound with stray strands."""
    for dx, dy, rr in ((-0.5, 0.18, 0.5), (0.0, -0.05, 0.62), (0.5, 0.18, 0.5)):
        ellipse(cx + dx * r, cy + dy * r, rr * r, rr * r * 0.5, col)
    for dx, dy in ((-12, -2), (-2, -6), (9, -3)):
        line(cx + dx * r / 30, cy + dy * r / 30,
             cx + (dx + 11) * r / 30, cy + (dy - 4) * r / 30, 3, (214, 108, 34))


def tear(x, y, ln, ang, wdt, col):
    """One curved, tapered claw tear (lens shape along a bent path)."""
    dx, dy = math.cos(ang), math.sin(ang)
    px, py = -dy, dx
    left, right = [], []
    for i in range(13):
        t = i / 12
        bend = 0.07 * ln * math.sin(math.pi * t)
        cxp = x + dx * ln * t + px * bend
        cyp = y + dy * ln * t + py * bend
        hw = wdt * math.sin(math.pi * (0.08 + 0.84 * t))
        left.append((cxp + px * hw, cyp + py * hw))
        right.append((cxp - px * hw, cyp - py * hw))
    poly(left + right[::-1], col)


def slash(x, y, ln, ang, col=(255, 248, 230)):
    """A set of three parallel claw tears, dark rim under pale stuffing."""
    px, py = -math.sin(ang), math.cos(ang)
    for off in (-0.24, 0.0, 0.24):
        ox, oy = x + px * off * ln, y + py * off * ln
        tear(ox, oy, ln, ang, 10, col)                      # stuffing showing
        tear(ox, oy, ln, ang, 4.5, INK)                     # dark slit


def scene():
    # ---- room: wall, floor, rug -------------------------------------
    for yy in range(760):
        t = yy / 760
        rect(0, yy, W, 1, (int(252 - 26 * t), int(231 - 30 * t), int(196 - 34 * t)))
    rect(0, 752, W, 16, (214, 178, 140))                    # baseboard
    for yy in range(768, H):
        t = (yy - 768) / 256
        rect(0, yy, W, 1, (int(196 - 40 * t), int(138 - 30 * t), int(88 - 20 * t)))
    for i, yy in enumerate(range(812, H, 52)):              # plank seams
        rect(0, yy, W, 4, (150, 100, 60))
        rect((i * 317) % W, yy - 48, 4, 48, (150, 100, 60))
    ellipse(512, 918, 470, 96, (178, 74, 74))               # rug
    ellipse(512, 918, 428, 80, (205, 102, 92))
    ellipse(512, 918, 372, 62, (226, 138, 116))

    # crooked picture frame (the room has suffered too)
    o_poly([(96, 84), (330, 58), (344, 238), (110, 262)], (146, 96, 58), 5)
    poly([(122, 106), (310, 84), (320, 218), (134, 238)], (190, 220, 228))
    ellipse(258, 128, 30, 30, (250, 205, 92))               # sun in picture
    poly([(134, 238), (210, 160), (268, 238)], (110, 168, 118))
    poly([(220, 238), (286, 176), (320, 218), (318, 236)], (86, 142, 98))

    # window, top right: sky, sun, curtains (one curtain clawed down)
    o_rrect(756, 36, 228, 252, 10, (150, 196, 220), 8)
    ellipse(918, 104, 34, 34, (250, 205, 92))
    ellipse(828, 118, 44, 20, (255, 255, 255))
    ellipse(862, 104, 34, 18, (255, 255, 255))
    rect(862, 36, 12, 252, (120, 84, 56))
    rect(756, 152, 228, 12, (120, 84, 56))
    poly([(756, 36), (828, 36), (800, 288), (756, 288)], (196, 84, 92))
    poly([(984, 36), (920, 36), (962, 196), (984, 288)], (196, 84, 92))
    slash(798, 100, 88, 1.30, (255, 226, 214))              # curtain got it too

    # ---- sofa (teal) --------------------------------------------------
    TEAL, TEAL_D, TEAL_L = (38, 140, 148), (24, 102, 112), (66, 172, 178)
    ellipse(360, 862, 330, 34, (120, 70, 44))               # floor shadow
    o_rrect(70, 330, 590, 330, 46, TEAL_D)                  # back frame
    o_rrect(96, 356, 262, 252, 36, TEAL_L)                  # left back cushion (intact)
    o_rrect(374, 356, 262, 252, 36, TEAL)                   # right back cushion (doomed)
    o_rrect(48, 520, 118, 300, 44, TEAL)                    # left arm
    o_rrect(566, 520, 118, 300, 44, TEAL_D)                 # right arm
    o_rrect(150, 600, 440, 128, 34, TEAL_L)                 # seat cushion
    rect(150, 716, 440, 14, TEAL_D)
    for lx in (110, 600):                                   # legs
        poly([(lx, 820), (lx + 34, 820), (lx + 28, 866), (lx + 6, 866)], (96, 62, 40))

    # cat-shaped dent pressed into the seat (curled-cat silhouette)
    DENT = (22, 92, 102)
    ellipse(292, 670, 112, 38, DENT)                        # curled body dent
    ellipse(392, 650, 44, 36, DENT)                         # head dent
    poly([(362, 632), (368, 592), (392, 622)], DENT)        # ear dents
    poly([(402, 622), (426, 594), (430, 634)], DENT)
    ring(292, 670, 112, 38, 7, (14, 66, 76))                # dent rim
    for i in range(25):                                     # curled tail groove
        a = math.pi * (0.15 + 1.1 * i / 24)
        ellipse(268 + 74 * math.cos(a), 668 + 24 * math.sin(a), 3, 3, (16, 76, 86))
    ellipse(392, 650, 44, 36, DENT)
    poly([(362, 632), (368, 592), (392, 622)], DENT)
    poly([(402, 622), (426, 594), (430, 634)], DENT)
    for ex in (378, 406):                                   # closed-eye grooves
        line(ex - 9, 652, ex + 9, 652, 5, (14, 66, 76))

    # claw sets across the right back cushion + seat edge
    slash(452, 386, 176, 1.10)
    slash(540, 404, 140, 1.18)
    slash(470, 516, 88, 1.25)
    slash(214, 424, 126, 1.05)                              # even the good cushion
    # stuffing bursting out of the tears
    for cx, cy, r in ((500, 470, 46), (584, 420, 36), (446, 560, 34),
                      (606, 556, 30), (238, 500, 28), (548, 636, 26)):
        puff(cx, cy, r)
    # orange fur everywhere on the teal
    FUR = (250, 176, 104)
    for cx, cy in ((180, 420), (300, 560), (420, 400), (620, 600),
                   (210, 640), (520, 700), (130, 580), (640, 470), (350, 610)):
        tuft(cx, cy, 30, FUR)

    # a sofa spring has escaped and stands to attention
    for i in range(5):
        ring(628, 470 - i * 26, 22 - i * 2, 9, 7, (120, 128, 138))
    ellipse(628, 356, 13, 10, (120, 128, 138))

    # toppled cushion on the floor, leaning, also slashed (with thickness)
    poly([(196, 962), (398, 918), (398, 946), (196, 990)], TEAL_D)
    poly([(398, 918), (356, 800), (356, 828), (398, 946)], TEAL_D)
    o_poly([(150, 846), (356, 800), (398, 918), (196, 962)], TEAL, 7)
    slash(228, 832, 112, 0.55)
    puff(330, 886, 34)
    tuft(260, 916, 30, FUR)

    # stuffing trail from sofa toward the cat
    for cx, cy, r in ((668, 856, 30), (716, 884, 24), (648, 902, 20),
                      (760, 852, 18), (700, 930, 22), (600, 884, 18)):
        puff(cx, cy, r)

    # ---- cat (orange tabby), sitting upright, total innocence -------
    CAT, CAT_D, CREAM = (247, 152, 56), (214, 108, 34), (255, 236, 205)
    ellipse(826, 946, 150, 30, (120, 70, 44))               # shadow
    # tail lying along the rug in front, striped, cream tip
    line(768, 934, 664, 958, 40, CAT)
    line(664, 958, 618, 944, 36, CAT)
    ellipse(610, 942, 22, 17, CREAM)
    for tx, ty in ((724, 946), (676, 954), (640, 950)):
        line(tx, ty - 14, tx + 7, ty + 12, 10, CAT_D)
    # body
    o_ellipse(826, 788, 128, 158, CAT, 8)
    ellipse(826, 826, 82, 112, CREAM)                       # belly
    for i, yy in enumerate((700, 748, 796)):                # tabby stripes
        line(716, yy, 756, yy + 16, 11, CAT_D)
        line(936, yy, 896, yy + 16, 11, CAT_D)
    # hind paws
    o_ellipse(736, 930, 56, 30, CAT, 7)
    o_ellipse(916, 930, 56, 30, CAT, 7)
    for px in (716, 740, 896, 920):
        line(px, 916, px, 940, 6, CAT_D)
    # front leg down (left), raised paw (right): "wasn't me"
    line(786, 806, 788, 902, 44, CAT)
    o_ellipse(788, 916, 32, 22, CAT, 6)
    for px in (776, 792):
        line(px, 904, px, 926, 5, CAT_D)
    line(884, 770, 946, 664, 48, CAT)
    o_ellipse(954, 640, 40, 46, CREAM, 7)                   # raised paw pad
    ellipse(954, 656, 17, 13, (244, 150, 160))              # toe beans
    for dx in (-24, 0, 24):
        ellipse(954 + dx, 622, 9, 11, (244, 150, 160))
    puff(918, 700, 22)                                      # stuffing stuck to paw!

    # head: big, round, blameless
    poly([(742, 470), (726, 356), (806, 414)], CAT)         # ears (ink underlay)
    poly([(910, 470), (926, 356), (846, 414)], CAT)
    o_poly([(748, 462), (736, 372), (798, 418)], CAT, 6)
    o_poly([(904, 462), (916, 372), (854, 418)], CAT, 6)
    poly([(756, 440), (750, 396), (784, 424)], (250, 178, 178))
    poly([(896, 440), (902, 396), (868, 424)], (250, 178, 178))
    o_ellipse(826, 530, 138, 122, CAT, 8)
    ellipse(826, 592, 86, 58, CREAM)                        # muzzle patch
    for dx in (-46, 0, 46):                                 # forehead stripes
        line(826 + dx, 424, 826 + dx, 462, 11, CAT_D)
    # huge innocent eyes, looking straight at the viewer
    for ex in (772, 880):
        o_ellipse(ex, 522, 34, 42, (255, 255, 255), 6)
        ellipse(ex, 524, 21, 29, (40, 90, 60))              # green iris
        ellipse(ex, 524, 11, 19, (24, 20, 18))              # pupil, dead centre
        ellipse(ex - 8, 510, 8, 10, (255, 255, 255))        # sparkle
        ellipse(ex + 9, 544, 4, 5, (255, 255, 255))
        line(ex - 36, 468, ex + 30, 458, 8, CAT_D)          # raised brows
    # tiny nose + small, sweet, lying smile
    poly([(812, 578), (840, 578), (826, 594)], (238, 110, 130))
    ring(808, 594, 19, 15, 6, INK)
    ring(844, 594, 19, 15, 6, INK)
    rect(784, 578, 84, 16, CREAM)                           # keep only smile arcs
    ellipse(826, 592, 86, 58, CREAM)
    poly([(812, 578), (840, 578), (826, 594)], (238, 110, 130))
    for i in range(31):                                     # smile curve
        a = math.pi * (0.12 + 0.76 * i / 30)
        ellipse(808 + 18 * math.cos(a), 592 + 14 * math.sin(a), 3.4, 3.4, INK)
        ellipse(844 + 18 * math.cos(a), 592 + 14 * math.sin(a), 3.4, 3.4, INK)
    ellipse(736, 586, 26, 15, (250, 178, 160))              # blush
    ellipse(916, 586, 26, 15, (250, 178, 160))
    for sgn in (-1, 1):                                     # whiskers
        for dy, tilt in ((-8, -14), (6, 0), (20, 14)):
            line(826 + sgn * 52, 584 + dy, 826 + sgn * 148, 584 + dy + tilt, 5, (255, 250, 238))
    puff(884, 430, 20)                                      # stuffing on its head too

    # halo, tilted, slightly too pleased with itself
    ring(826, 330, 86, 24, 15, (250, 196, 64), tilt=10)
    ring(826, 330, 86, 24, 6, (255, 226, 130), tilt=10)
    for cx, cy, r in ((664, 300, 16), (986, 420, 13), (700, 470, 11)):
        poly([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28), (cx + r, cy),
              (cx + r * 0.28, cy + r * 0.28), (cx, cy + r),
              (cx - r * 0.28, cy + r * 0.28), (cx - r, cy),
              (cx - r * 0.28, cy - r * 0.28)], (250, 205, 92))


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x; j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def main():
    scene()
    write_png(sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png",
              downsample())


if __name__ == "__main__":
    main()
