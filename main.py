#!/usr/bin/env python3
"""Night Shift: one penguin, one tiny lighthouse, three sleepy boats.

One deterministic 1024x1024 PNG, Python standard library only. Painted on a
2048x2048 supersampled canvas (scanline polygons, ellipses, capsule strokes),
box-downsampled, PNG written with zlib/struct. No fonts, no external images,
no randomness: identical output every run.
"""
import math
import os
import struct
import zlib

S = 2
W = H = 1024
CW, CH = W * S, H * S


def hx(code):
    code = code.lstrip("#")
    return tuple(int(code[i:i + 2], 16) for i in (0, 2, 4))


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def _span(self, y, x0, x1, rgb):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        i = (y * CW + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)

    def vgrad(self, top, bottom, y0=0, y1=H):
        for yy in range(int(y0 * S), int(y1 * S)):
            t = (yy / S - y0) / max(1.0, y1 - y0)
            rgb = tuple(round(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
            self._span(yy, 0, CW - 1, rgb)

    def rect(self, x, y, w, h, rgb):
        for yy in range(int(y * S), int((y + h) * S)):
            self._span(yy, x * S, (x + w) * S - 1, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            dy = (yy / S - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(yy, (cx - dx) * S, (cx + dx) * S, rgb)

    def circle(self, cx, cy, r, rgb):
        self.ellipse(cx, cy, r, r, rgb)

    def poly(self, pts, rgb):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = yy / S
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, nodes[i] * S, nodes[i + 1] * S, rgb)

    def line(self, x1, y1, x2, y2, width, rgb):
        ang = math.atan2(y2 - y1, x2 - x1) + math.pi / 2
        ox, oy = math.cos(ang) * width / 2, math.sin(ang) * width / 2
        self.poly([(x1 + ox, y1 + oy), (x2 + ox, y2 + oy),
                   (x2 - ox, y2 - oy), (x1 - ox, y1 - oy)], rgb)
        self.circle(x1, y1, width / 2, rgb)
        self.circle(x2, y2, width / 2, rgb)

    def ring(self, cx, cy, r, width, rgb, a0=0.0, a1=360.0):
        steps = max(24, int(abs(a1 - a0)))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, rgb)

    def blob(self, cx, cy, rx, ry, wobble, seed, rgb):
        pts = []
        for i in range(48):
            a = 2 * math.pi * i / 48
            k = 1 + wobble * math.sin(3 * a + seed) + 0.5 * wobble * math.sin(5 * a + seed * 2)
            pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
        self.poly(pts, rgb)

    def heart(self, cx, cy, size, rgb):
        self.circle(cx - size * 0.42, cy - size * 0.25, size * 0.48, rgb)
        self.circle(cx + size * 0.42, cy - size * 0.25, size * 0.48, rgb)
        self.poly([(cx - size * 0.86, cy - size * 0.05),
                   (cx + size * 0.86, cy - size * 0.05),
                   (cx, cy + size)], rgb)

    def downsample(self):
        out = bytearray(W * H * 3)
        for y in range(H):
            for x in range(W):
                acc = [0, 0, 0]
                for dy in range(S):
                    base = ((y * S + dy) * CW + x * S) * 3
                    for dx in range(S):
                        i = base + dx * 3
                        acc[0] += self.px[i]; acc[1] += self.px[i + 1]; acc[2] += self.px[i + 2]
                j = (y * W + x) * 3
                out[j] = acc[0] // 4; out[j + 1] = acc[1] // 4; out[j + 2] = acc[2] // 4
        return bytes(out)


def write_png(path, raw):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xffffffff)
    scan = b"".join(b"\x00" + raw[y * W * 3:(y + 1) * W * 3] for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(scan, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# palette -----------------------------------------------------------------
NIGHT, NIGHT2 = hx("16264f"), hx("2c4a7c")
SEA, SEA_D, FOAM = hx("1d5f7a"), hx("14465e"), hx("cfeef2")
MOON, STAR, BEAM = hx("ffe9a8"), hx("fff6d8"), hx("ffd76e")
RED, RED_D, CREAM = hx("e4574d"), hx("b83a34"), hx("fff3d6")
INK, SLATE, WHITE = hx("1d2733"), hx("3d5266"), hx("ffffff")
ORANGE, PINK, TEAL = hx("f59b3c"), hx("ffb3ab"), hx("2aa198")
ROCK, ROCK_D, WOOD = hx("5b6b7d"), hx("3e4c5e"), hx("8a5a33")


def sky_and_sea(c):
    c.vgrad(NIGHT, hx("3a6ea5"), 0, 640)
    c.vgrad(SEA, SEA_D, 640, 1024)
    # stars, deterministic scatter
    for i in range(90):
        x = int((math.sin(i * 127.1) * 43758.5 % 1) * 1024)
        y = int((math.sin(i * 311.7) * 12543.8 % 1) * 560)
        if 300 < x < 760 and y < 420:
            continue
        c.circle(x, y, 3 if i % 3 else 5, STAR)
    for x, y in [(120, 140), (900, 90), (820, 300), (90, 380)]:
        c.line(x - 16, y, x + 16, y, 6, STAR)
        c.line(x, y - 16, x, y + 16, 6, STAR)
    # sleepy crescent moon with a nightcap
    c.circle(872, 150, 74, MOON)
    c.circle(908, 128, 66, hx("1d3260"))
    c.ring(848, 168, 26, 9, hx("8a6d2f"), 15, 165)      # closed eye
    c.ellipse(830, 204, 17, 11, PINK)
    c.poly([(806, 104), (862, 72), (896, 96), (838, 124)], RED)
    c.circle(900, 98, 15, WHITE)
    # distant headland + tiny houses with lit windows, far left
    c.poly([(0, 640), (0, 560), (150, 520), (270, 600), (300, 640)], hx("223c5e"))
    for x, y in [(52, 566), (118, 544), (182, 568)]:
        c.rect(x, y, 40, 34, hx("2c4a7c"))
        c.poly([(x - 5, y), (x + 45, y), (x + 20, y - 24)], hx("16264f"))
        c.rect(x + 13, y + 11, 14, 14, BEAM)
    # wave scallops
    for row, y in enumerate(range(690, 1010, 64)):
        for i in range(9):
            x = i * 128 + (64 if row % 2 else 0)
            c.ring(x, y, 34, 7, hx("2b7d99"), 15, 165)
    # moonlight path on the water
    for i, y in enumerate(range(668, 1000, 44)):
        c.ellipse(872 + (18 if i % 2 else -18), y, 58 - i * 2, 9, hx("7fb6c9"))


def boat(c, cx, cy, scale, hull, sail, flip=1):
    """A little boat that is plainly falling asleep at the wheel."""
    s = scale
    c.poly([(cx - 88 * s, cy), (cx + 88 * s, cy),
            (cx + 58 * s, cy + 52 * s), (cx - 58 * s, cy + 52 * s)], hull)
    c.rect(cx - 88 * s, cy - 10 * s, 176 * s, 14 * s, WOOD)
    c.line(cx, cy - 8 * s, cx, cy - 150 * s, 9 * s, WOOD)
    # droopy sail, nodding like a head
    c.poly([(cx + 6 * s * flip, cy - 146 * s), (cx + 6 * s * flip, cy - 26 * s),
            (cx + 84 * s * flip, cy - 34 * s)], sail)
    c.poly([(cx - 6 * s * flip, cy - 128 * s), (cx - 6 * s * flip, cy - 26 * s),
            (cx - 58 * s * flip, cy - 40 * s)], CREAM)
    # sleepy face on the hull: closed eyes, tiny yawn
    for dx in (-34, 34):
        c.ring(cx + dx * s, cy + 20 * s, 13 * s, 6 * s, INK, 15, 165)
    c.ellipse(cx, cy + 38 * s, 11 * s, 13 * s, INK)
    c.ellipse(cx - 58 * s, cy + 32 * s, 13 * s, 8 * s, PINK)
    c.ellipse(cx + 58 * s, cy + 32 * s, 13 * s, 8 * s, PINK)
    # pillow under the sail + a blanket over the bow
    c.blob(cx - 52 * s * flip, cy - 18 * s, 30 * s, 15 * s, 0.15, cx, WHITE)
    c.poly([(cx + 30 * s, cy - 8 * s), (cx + 88 * s, cy - 8 * s),
            (cx + 66 * s, cy + 34 * s), (cx + 38 * s, cy + 30 * s)], TEAL)
    # stern lantern, still lit thanks to the penguin
    c.line(cx - 80 * s * flip, cy - 8 * s, cx - 80 * s * flip, cy - 52 * s, 6 * s, WOOD)
    c.circle(cx - 80 * s * flip, cy - 62 * s, 17 * s, BEAM)
    c.circle(cx - 80 * s * flip, cy - 62 * s, 9 * s, hx("fff3c4"))
    # wake + dream bubbles rising
    c.ellipse(cx, cy + 66 * s, 96 * s, 13 * s, FOAM)
    for i, (dx, dy, r) in enumerate([(70, -170, 10), (96, -206, 14), (128, -250, 19)]):
        c.ring(cx + dx * s * flip, cy + dy * s, r * s, 5 * s, hx("bfe0ee"))


def lighthouse(c):
    # rocky island
    c.blob(512, 880, 300, 120, 0.10, 1.2, ROCK_D)
    c.blob(512, 856, 290, 112, 0.10, 1.2, ROCK)
    c.blob(356, 820, 90, 52, 0.16, 3.1, hx("6d8095"))
    c.blob(676, 828, 96, 56, 0.16, 5.2, hx("6d8095"))
    c.ellipse(512, 968, 330, 34, FOAM)
    # tower: red and white bands tapering up to the gallery
    bands = [(CREAM, 800, 896, 62, 68), (RED, 712, 800, 57, 62),
             (CREAM, 624, 712, 52, 57), (RED, 526, 624, 47, 52)]
    for col, ytop, ybot, hw_top, hw_bot in bands:
        c.poly([(512 - hw_bot, ybot), (512 + hw_bot, ybot),
                (512 + hw_top, ytop), (512 - hw_top, ytop)], col)
    # door + two warm windows, one with a tiny curtain
    c.poly([(486, 896), (538, 896), (538, 830), (512, 806), (486, 830)], WOOD)
    c.circle(528, 858, 6, BEAM)
    for x, y in [(512, 668), (512, 772)]:
        c.rect(x - 24, y - 30, 48, 60, INK)
        c.rect(x - 17, y - 23, 34, 46, BEAM)
        c.line(x, y - 23, x, y + 23, 6, INK)
    c.poly([(495, 745), (529, 745), (529, 772), (512, 760), (495, 772)], RED)
    # gallery deck the penguin stands on, stretching right of the lamp
    c.rect(420, 552, 360, 20, SLATE)
    c.poly([(470, 572), (560, 572), (540, 626), (492, 626)], SLATE)
    c.poly([(640, 572), (740, 572), (660, 656)], SLATE)
    for x in range(428, 780, 26):
        c.line(x, 552, x, 500, 7, SLATE)
    c.line(420, 500, 780, 500, 9, SLATE)
    # lamp room
    c.rect(452, 372, 120, 96, INK)
    c.rect(464, 384, 96, 72, BEAM)
    c.ellipse(512, 420, 34, 30, hx("fff3c4"))
    c.line(488, 384, 488, 456, 8, INK)
    c.line(536, 384, 536, 456, 8, INK)
    c.poly([(438, 372), (586, 372), (512, 292)], RED_D)
    c.circle(512, 288, 15, RED)
    # (the beams themselves are painted in main(), behind tower and boats)


def penguin(c):
    """The keeper himself, on the gallery, mid-polish and mid-yawn."""
    # body
    c.ellipse(660, 470, 74, 96, INK)
    c.ellipse(660, 458, 74, 96, hx("2b3a4a"))
    c.ellipse(660, 492, 48, 66, WHITE)
    # feet gripping the rail
    c.ellipse(626, 566, 30, 14, ORANGE)
    c.ellipse(696, 566, 30, 14, ORANGE)
    # one flipper polishing the lamp glass, cloth in hand
    c.line(606, 440, 540, 410, 34, hx("2b3a4a"))
    c.blob(532, 406, 30, 24, 0.2, 1.0, hx("bfe8dd"))
    for x, y in [(506, 372), (492, 420), (524, 448)]:
        c.line(x - 13, y, x + 13, y, 6, STAR)
        c.line(x, y - 13, x, y + 13, 6, STAR)
    # other flipper holding a mug of cocoa, steam curling
    c.line(714, 452, 772, 492, 34, hx("2b3a4a"))
    c.rect(756, 478, 52, 46, RED)
    c.ring(816, 500, 17, 9, RED, -80, 80)
    c.ellipse(782, 480, 26, 9, hx("7a4a2b"))
    c.circle(776, 476, 8, WHITE); c.circle(792, 478, 7, WHITE)
    c.ring(772, 446, 13, 7, hx("d9ecf5"), 180, 430)
    c.ring(796, 430, 11, 7, hx("d9ecf5"), 180, 430)
    # face: brave, but the eyelids are winning
    c.ellipse(660, 392, 56, 50, WHITE)
    for x in (638, 682):
        c.ellipse(x, 388, 13, 16, INK)
        c.circle(x - 4, 381, 5, WHITE)
        c.poly([(x - 17, 366), (x + 17, 366), (x + 17, 382), (x - 17, 376)], hx("2b3a4a"))
    c.poly([(644, 410), (676, 410), (660, 432)], ORANGE)   # beak, mid-yawn
    c.ellipse(660, 424, 10, 8, hx("b85c1e"))
    c.ellipse(612, 414, 15, 10, PINK)
    c.ellipse(708, 414, 15, 10, PINK)
    # nightcap with pompom, keeper's scarf streaming in the sea breeze
    c.poly([(612, 356), (700, 344), (756, 300), (668, 316), (620, 326)], TEAL)
    c.circle(762, 298, 19, WHITE)
    c.line(608, 360, 712, 348, 16, hx("1d7a70"))
    c.line(622, 442, 574, 486, 24, hx("f4b942"))
    c.line(574, 486, 540, 472, 20, hx("f4b942"))
    for x in (548, 566):
        c.line(x, 476, x - 6, 500, 7, RED)
    # oil can + spare matches at his feet, tools of the trade
    c.poly([(742, 566), (788, 566), (780, 524), (750, 524)], hx("c96f4a"))
    c.line(780, 530, 806, 506, 9, hx("c96f4a"))
    c.rect(748, 512, 34, 14, WOOD)


def extras(c):
    # alarm clock on the rocks: the shift is NOT over
    c.circle(300, 846, 40, CREAM)
    c.ring(300, 846, 40, 10, RED)
    c.circle(268, 806, 15, RED); c.circle(332, 806, 15, RED)
    c.line(300, 846, 300, 818, 8, INK)
    c.line(300, 846, 324, 858, 8, INK)
    c.line(276, 880, 262, 902, 9, INK); c.line(324, 880, 338, 902, 9, INK)
    # thermos + a half-eaten fish sandwich on a crate
    c.rect(700, 820, 96, 66, WOOD)
    c.line(700, 820, 796, 886, 8, hx("6d4525")); c.line(796, 820, 700, 886, 8, hx("6d4525"))
    c.rect(724, 756, 34, 66, TEAL); c.rect(724, 742, 34, 18, RED)
    c.poly([(758, 820), (800, 820), (779, 792)], CREAM)
    c.ellipse(779, 812, 17, 9, hx("9fd0e8"))
    # gull asleep on a buoy, one eye open on duty
    c.poly([(96, 900), (176, 900), (158, 956), (114, 956)], RED)
    c.rect(96, 892, 80, 14, CREAM)
    c.ellipse(136, 868, 40, 26, WHITE)
    c.circle(104, 850, 20, WHITE)
    c.poly([(88, 850), (62, 858), (88, 864)], ORANGE)
    c.circle(100, 846, 5, INK)
    c.ring(116, 844, 10, 5, SLATE, 15, 165)
    # hearts drifting from keeper to boats
    for x, y, s in [(420, 560, 20), (606, 596, 16), (330, 640, 15)]:
        c.heart(x, y, s, PINK)


def main():
    # Scene order matters: sky/sea first, then the lamp beams, then the
    # sleepy boats and tower in front of them, and finally the penguin
    # keeper on the gallery with his cocoa, cloth, and alarm clock --
    # he is the hero, so he is painted last and stays crisp on top.
    c = Canvas()
    sky_and_sea(c)
    # beams behind the tower so the lamp itself stays crisp
    c.poly([(470, 400), (40, 286), (40, 580), (470, 444)], hx("e8c65a"))
    c.poly([(554, 400), (984, 286), (984, 580), (554, 444)], hx("e8c65a"))
    c.poly([(470, 408), (120, 340), (120, 540), (470, 438)], hx("f7d774"))
    c.poly([(554, 408), (904, 340), (904, 540), (554, 438)], hx("f7d774"))
    boat(c, 196, 742, 0.92, hx("c96f4a"), CREAM, flip=1)
    boat(c, 838, 756, 0.86, TEAL, hx("ffe1dc"), flip=-1)
    lighthouse(c)
    penguin(c)
    extras(c)
    boat(c, 512, 946, 0.52, RED, CREAM, flip=1)
    path = os.environ.get("ENTRY_PNG", "/output/entry.png")
    size = write_png(path, c.downsample())
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
