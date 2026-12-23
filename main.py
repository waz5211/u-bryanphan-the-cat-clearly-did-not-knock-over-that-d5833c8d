#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Pure-stdlib renderer: draws the scene with scanline shapes on a 2x
supersampled canvas, box-downsamples to 1024x1024, and writes a PNG
with zlib/struct. No third-party packages required.
"""
import math
import os
import struct
import zlib

S = 2                 # supersampling factor
W = H = 1024 * S      # internal canvas
buf = bytearray(W * H * 3)


def _span(y, x1, x2, rgb):
    if y < 0 or y >= H:
        return
    x1 = max(0, int(x1)); x2 = min(W - 1, int(x2))
    if x2 < x1:
        return
    i = (y * W + x1) * 3
    buf[i:i + (x2 - x1 + 1) * 3] = bytes(rgb) * (x2 - x1 + 1)


def _span_alpha(y, x1, x2, rgb, a):
    if y < 0 or y >= H:
        return
    x1 = max(0, int(x1)); x2 = min(W - 1, int(x2))
    ia = 1.0 - a
    r, g, b = rgb
    i = (y * W + x1) * 3
    for _ in range(x1, x2 + 1):
        buf[i] = int(buf[i] * ia + r * a)
        buf[i + 1] = int(buf[i + 1] * ia + g * a)
        buf[i + 2] = int(buf[i + 2] * ia + b * a)
        i += 3


def vgrad(y0, y1, top, bottom):
    """Vertical gradient band (coordinates in 1024-space)."""
    ya, yb = int(y0 * S), int(y1 * S)
    for y in range(max(0, ya), min(H, yb)):
        t = (y - ya) / max(1, yb - ya)
        rgb = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        _span(y, 0, W - 1, rgb)


def rect(x, y, w, h, rgb):
    for yy in range(int(y * S), int((y + h) * S)):
        _span(yy, x * S, (x + w) * S - 1, rgb)


def ellipse(cx, cy, rx, ry, rgb, alpha=None):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        if alpha is None:
            _span(y, cx - dx, cx + dx, rgb)
        else:
            _span_alpha(y, cx - dx, cx + dx, rgb, alpha)


def rrect(x, y, w, h, r, rgb):
    x, y, w, h, r = x * S, y * S, w * S, h * S, r * S
    for yy in range(int(y), int(y + h)):
        dy = min(yy - y, y + h - 1 - yy)
        inset = 0
        if dy < r:
            inset = r - math.sqrt(max(0.0, r * r - (r - dy) ** 2))
        _span(yy, x + inset, x + w - 1 - inset, rgb)


def polygon(points, rgb, alpha=None):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            if alpha is None:
                _span(y, xs[i], xs[i + 1], rgb)
            else:
                _span_alpha(y, xs[i], xs[i + 1], rgb, alpha)


def stamp(cx, cy, r, rgb, alpha=None):
    ellipse(cx, cy, r, r, rgb, alpha)


def polyline(points, width, rgb, alpha=None):
    """Thick round-joined line through points (1024-space)."""
    r = width / 2.0
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, r * 0.5)))
        for i in range(steps + 1):
            t = i / steps
            stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, rgb, alpha)


def bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((
            u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
            u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1],
        ))
    return pts


def arc(cx, cy, rx, ry, a0, a1, n=48):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


# ---------------------------------------------------------------- palette
CREAM_TOP = (253, 238, 214)
CREAM_BOT = (247, 214, 172)
TABLE_TOP = (196, 132, 84)
TABLE_BOT = (160, 98, 58)
TABLE_EDGE = (128, 74, 42)
ORANGE = (243, 156, 74)
ORANGE_D = (222, 120, 48)
ORANGE_DD = (196, 96, 36)
CREAM_FUR = (255, 240, 219)
PINK = (248, 168, 168)
PINK_D = (236, 120, 132)
INK = (58, 40, 34)
TEAL = (46, 140, 150)
TEAL_D = (32, 108, 118)
COFFEE = (96, 54, 32)
COFFEE_L = (132, 80, 46)
GOLD = (250, 198, 74)


def draw():
    # ---- warm kitchen wall + table -------------------------------------
    vgrad(0, 760, CREAM_TOP, CREAM_BOT)
    vgrad(740, 1024, TABLE_TOP, TABLE_BOT)
    rect(0, 736, 1024, 10, (226, 170, 116))          # table back edge light
    rect(0, 980, 1024, 44, TABLE_EDGE)               # table front edge
    # soft wall tiles (faint horizontal lines)
    for ty in (150, 300, 450, 600):
        rect(0, ty, 1024, 3, (244, 222, 190))
    # wood grain streaks on the table
    for gy, gx, gw in ((800, 60, 300), (845, 520, 380), (905, 120, 260),
                       (935, 640, 300), (790, 700, 220)):
        rrect(gx, gy, gw, 7, 3, (176, 112, 66))

    # ---- window (upper left) with morning sun ---------------------------
    rrect(70, 66, 300, 330, 26, (255, 252, 244))
    rrect(90, 86, 260, 290, 18, (188, 226, 232))
    ellipse(268, 168, 52, 52, (255, 224, 130))       # sun
    ellipse(268, 168, 38, 38, (255, 236, 168))
    ellipse(150, 150, 62, 26, (255, 255, 255))        # clouds
    ellipse(196, 138, 46, 22, (255, 255, 255))
    ellipse(168, 330, 74, 30, (168, 208, 160))        # distant hills
    ellipse(292, 342, 56, 28, (150, 196, 146))
    rrect(90, 352, 260, 24, 10, (188, 226, 232))      # tidy hill bottoms
    rect(212, 86, 14, 290, (255, 252, 244))           # mullions
    rect(90, 222, 260, 14, (255, 252, 244))
    rrect(52, 392, 336, 22, 10, (232, 196, 152))      # sill
    # little plant on the sill
    polygon([(104, 392), (150, 392), (142, 350), (112, 350)], (206, 110, 76))
    for lx, ly, lr in ((112, 336, 20), (142, 330, 22), (127, 312, 20)):
        ellipse(lx, ly, lr, lr * 0.72, (96, 168, 104))

    # ---- picture frame (upper right): a fish, naturally -----------------
    rrect(742, 84, 212, 168, 14, (150, 96, 60))
    rrect(758, 100, 180, 136, 8, (252, 246, 230))
    ellipse(838, 168, 58, 30, (120, 190, 200))        # fish body
    polygon([(886, 168), (924, 140), (924, 196)], (96, 168, 182))
    ellipse(806, 158, 7, 7, INK)
    polyline(arc(770, 176, 14, 12, -0.9, 0.9), 5, (96, 168, 182))

    # ---- hanging lamp glow ----------------------------------------------
    polyline([(512, 0), (512, 66)], 7, (120, 88, 64))
    polygon([(452, 128), (572, 128), (540, 64), (484, 64)], TEAL)
    ellipse(512, 130, 60, 12, TEAL_D)
    ellipse(512, 146, 96, 30, (255, 226, 150), alpha=0.30)

    # ---- ground shadows --------------------------------------------------
    ellipse(430, 918, 270, 44, (110, 62, 34), alpha=0.35)   # cat shadow
    ellipse(790, 916, 190, 34, (110, 62, 34), alpha=0.32)   # mug shadow

    # ---- tail (behind body, curling round the side) ----------------------
    tail = bezier((252, 862), (140, 880), (128, 760), (196, 706))
    polyline(tail, 56, ORANGE)
    for t in (0.30, 0.58):                            # soft tail bands
        i = int(t * (len(tail) - 1))
        polyline(tail[max(0, i - 2):i + 3], 56, ORANGE_D)
    stamp(tail[-1][0], tail[-1][1], 26, CREAM_FUR)   # cream tail tip

    # ---- cat body ---------------------------------------------------------
    ellipse(428, 742, 212, 196, ORANGE)               # haunches / body
    ellipse(428, 772, 132, 150, CREAM_FUR)            # cream belly
    # side stripes
    for sx, sy, ex, ey in ((258, 706, 296, 722), (252, 766, 292, 780),
                           (598, 706, 560, 722), (604, 766, 564, 780)):
        polyline(bezier((sx, sy), ((sx + ex) / 2, sy - 8),
                        ((sx + ex) / 2, ey + 8), (ex, ey), 16), 17, ORANGE_D)

    # ---- ears -------------------------------------------------------------
    polygon([(282, 402), (300, 238), (420, 330)], ORANGE)   # left ear
    polygon([(574, 402), (556, 238), (436, 330)], ORANGE)   # right ear
    polygon([(310, 368), (322, 282), (392, 338)], PINK)
    polygon([(546, 368), (534, 282), (464, 338)], PINK)

    # ---- head -------------------------------------------------------------
    ellipse(428, 470, 196, 172, ORANGE)
    ellipse(428, 556, 126, 88, CREAM_FUR)             # muzzle / cheeks
    # forehead stripes
    for sx, ex in ((368, 362), (428, 428), (488, 494)):
        polyline(bezier((sx, 322), (sx, 352), (ex, 366), (ex, 392), 14),
                 19, ORANGE_D)

    # ---- halo of innocence ------------------------------------------------
    polyline(arc(428, 214, 92, 26, 0, 2 * math.pi, 64), 13, GOLD)
    polyline(arc(428, 214, 92, 26, math.pi * 1.05, math.pi * 1.75, 24),
             13, (255, 228, 140))

    # ---- wide innocent eyes, looking straight at the viewer ---------------
    for ex in (348, 508):
        ellipse(ex, 462, 56, 66, (255, 255, 255))     # sclera
        ellipse(ex, 468, 38, 48, (86, 160, 110))      # green iris
        ellipse(ex, 468, 38, 48, (86, 160, 110))
        ellipse(ex, 472, 21, 30, INK)                 # pupil
        ellipse(ex - 13, 442, 13, 16, (255, 255, 255))  # highlights
        ellipse(ex + 12, 492, 7, 9, (255, 255, 255))
        # raised, worried-innocent brows
        brow = bezier((ex - 44, 378), (ex - 16, 360), (ex + 20, 360),
                      (ex + 46, 376), 20)
        polyline(brow, 11, ORANGE_DD)

    # ---- nose + tiny "who, me?" mouth --------------------------------------
    polygon([(404, 540), (452, 540), (428, 566)], PINK_D)
    rrect(404, 532, 48, 16, 8, PINK_D)
    polyline(bezier((428, 566), (428, 580), (410, 592), (392, 584), 16),
             8, INK)
    polyline(bezier((428, 566), (428, 580), (446, 592), (464, 584), 16),
             8, INK)
    ellipse(428, 600, 13, 9, (120, 62, 58))           # small open "o" of surprise

    # ---- blush + whiskers ---------------------------------------------------
    ellipse(292, 548, 42, 24, PINK, alpha=0.55)
    ellipse(564, 548, 42, 24, PINK, alpha=0.55)
    for side in (-1, 1):
        base_x = 428 + side * 96
        for dy, tilt in ((-26, -34), (0, -6), (26, 24)):
            pts = bezier((base_x, 548 + dy * 0.4),
                         (base_x + side * 70, 548 + dy * 0.7 + tilt * 0.3),
                         (base_x + side * 130, 548 + dy + tilt * 0.7),
                         (base_x + side * 164, 548 + dy + tilt), 20)
            polyline(pts, 6, (255, 252, 246))

    # ---- front legs + paws neatly together ----------------------------------
    rrect(356, 742, 58, 168, 28, ORANGE)
    rrect(442, 742, 58, 168, 28, ORANGE)
    ellipse(385, 912, 52, 30, CREAM_FUR)              # paws
    ellipse(471, 912, 52, 30, CREAM_FUR)
    for px in (368, 402, 454, 488):                   # toe lines
        polyline([(px, 894), (px, 918)], 6, (214, 164, 128))
    # hind paws peeking out at the sides
    ellipse(258, 900, 62, 34, ORANGE)
    ellipse(598, 900, 62, 34, ORANGE)
    ellipse(246, 906, 40, 24, CREAM_FUR)
    ellipse(610, 906, 40, 24, CREAM_FUR)

    # ---- coffee spill puddle (under / beside the mug) -----------------------
    for px, py, prx, pry in ((800, 900, 150, 42), (712, 906, 66, 30),
                              (896, 902, 70, 32), (800, 878, 104, 30),
                              (756, 926, 92, 26), (858, 924, 80, 24)):
        ellipse(px, py, prx, pry, COFFEE)
    ellipse(800, 896, 118, 34, COFFEE_L, alpha=0.55)  # glossy sheen
    ellipse(760, 884, 52, 15, (196, 138, 92), alpha=0.7)
    # drips running toward the table edge + stray droplets
    polyline(bezier((852, 934), (858, 954), (850, 968), (854, 986), 16),
             13, COFFEE)
    stamp(854, 988, 9, COFFEE)
    for dx, dy, dr in ((652, 838, 11), (642, 842, 8), (962, 852, 11),
                       (694, 820, 8), (946, 800, 7)):
        ellipse(dx, dy, dr, dr * 0.72, COFFEE)

    # ---- the freshly toppled mug, lying on its side -------------------------
    # body: a tapered shape from base (right) to rim (left, facing cat)
    polygon([(716, 756), (884, 724), (902, 852), (734, 884)], TEAL)
    polygon([(716, 756), (884, 724), (890, 762), (722, 794)], (86, 178, 186))
    # polka dots on the mug
    for dx, dy in ((772, 792), (830, 776), (800, 838), (862, 820)):
        ellipse(dx, dy, 15, 15, (255, 246, 224))
    # rim opening (ellipse, tilted look via offset rings)
    ellipse(724, 820, 40, 66, TEAL_D)
    ellipse(722, 820, 31, 56, (240, 248, 246))
    ellipse(720, 822, 24, 46, COFFEE)                 # coffee still inside
    ellipse(714, 800, 10, 18, COFFEE_L)
    # base ring
    ellipse(892, 788, 22, 64, TEAL_D)
    ellipse(894, 788, 14, 52, (86, 178, 186))
    # handle, now pointing up like a little flag of surrender
    handle = bezier((776, 740), (782, 648), (902, 636), (898, 726), 40)
    polyline(handle, 26, TEAL)
    polyline(handle, 11, (86, 178, 186))
    # coffee trickling from the rim into the puddle
    polyline(bezier((706, 868), (696, 892), (700, 908), (712, 922), 16),
             15, COFFEE)

    # ---- faint steam curls rising off the still-hot spill ------------------
    for sx, sy, sway, rise in ((668, 832, 18, 118), (700, 852, -14, 96),
                                (940, 846, 14, 104)):
        steam = bezier((sx, sy), (sx + sway, sy - rise * 0.36),
                       (sx - sway, sy - rise * 0.68), (sx + sway * 0.4, sy - rise), 32)
        polyline(steam, 10, (255, 252, 246), alpha=0.42)
        polyline(steam, 4, (255, 255, 255), alpha=0.55)

    # ---- motion / surprise marks near the mug -------------------------------
    for mx, my, ang in ((690, 692, -0.7), (740, 656, -0.25), (668, 756, -1.1)):
        x2 = mx + 44 * math.cos(ang + math.pi)
        y2 = my + 44 * math.sin(ang + math.pi)
        polyline([(mx, my), (x2, y2)], 11, (214, 150, 92))
    # sparkles of pure innocence around the cat
    for sx, sy, sr in ((196, 420, 22), (664, 392, 18), (648, 470, 14)):
        polygon([(sx, sy - sr), (sx + sr * 0.28, sy - sr * 0.28),
                 (sx + sr, sy), (sx + sr * 0.28, sy + sr * 0.28),
                 (sx, sy + sr), (sx - sr * 0.28, sy + sr * 0.28),
                 (sx - sr, sy), (sx - sr * 0.28, sy - sr * 0.28)], GOLD)



def downsample():
    """2x box downsample -> rows of RGB bytes at 1024x1024."""
    rows = []
    stride = W * 3
    for y in range(1024):
        top = (2 * y) * stride
        bot = top + stride
        row = bytearray(1024 * 3)
        for x in range(1024):
            i = top + x * 6
            j = bot + x * 6
            o = x * 3
            row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
            row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    rows = downsample()
    if os.path.isdir("/output") and os.access("/output", os.W_OK):
        out = "/output/entry.png"
    else:
        try:
            os.makedirs("/output", exist_ok=True)
            out = "/output/entry.png" if os.access("/output", os.W_OK) \
                else "./entry.png"
        except OSError:
            out = "./entry.png"
    size = write_png(out, rows)
    print(f"wrote {out} (1024x1024, {size} bytes)")


if __name__ == "__main__":
    main()
