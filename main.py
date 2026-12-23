#!/usr/bin/env python3
"""A cat secretly running a Christmas bakery — flat storybook illustration.

Pure standard library: the picture is drawn with geometric primitives
(rectangles, ellipses, polygons, thick lines) into an RGB pixel buffer at
2x supersampling, box-downsampled to 1024x1024 for smooth edges, and
written as a PNG with a hand-rolled encoder (zlib + struct only).

Output: $MAKEFUN_OUTPUT_DIR/entry.png (falls back to ./entry.png).
Deterministic: fixed scene, no randomness, no clock, no network.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor
SW, SH = W * SS, H * SS

# ---------------------------------------------------------------- palette
WALL_TOP = (122, 62, 40)
WALL_BOT = (88, 42, 28)
FLOOR = (92, 54, 32)
FLOOR_LINE = (70, 40, 24)
NIGHT = (22, 38, 74)
NIGHT_DEEP = (14, 26, 54)
SNOW = (238, 244, 252)
MOON = (250, 232, 170)
WOOD = (110, 66, 38)
WOOD_DARK = (82, 48, 27)
BRICK = (150, 72, 50)
BRICK_LINE = (118, 54, 38)
OVEN_DARK = (38, 20, 16)
FIRE_ORANGE = (244, 124, 32)
FIRE_YELLOW = (252, 196, 64)
FIRE_PALE = (255, 236, 160)
CAT = (240, 150, 62)
CAT_DARK = (204, 108, 40)
CAT_CREAM = (252, 230, 196)
PINK = (244, 150, 160)
NOSE = (214, 84, 96)
EYE = (40, 28, 24)
WHITE = (252, 250, 244)
HAT_SHADE = (222, 218, 208)
APRON = (38, 124, 112)
APRON_DARK = (28, 96, 86)
RED = (196, 48, 52)
RED_DARK = (150, 34, 40)
GREEN = (46, 112, 64)
GREEN_DARK = (34, 88, 50)
GOLD = (238, 178, 72)
BREAD = (222, 158, 84)
BREAD_DARK = (188, 118, 56)
CROISSANT = (232, 168, 88)
GINGER = (168, 102, 54)
SILVER = (198, 204, 212)
SILVER_DARK = (150, 158, 170)
CREAM = (246, 232, 204)
TEAL_JAR = (84, 160, 168)
BULBS = [(252, 196, 64), (232, 84, 84), (96, 200, 140), (96, 168, 240), (244, 150, 196)]


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.buf = bytearray(SW * SH * 3)
        self.clip = None  # (x0, y0, x1, y1) in output coordinates, or None

    def span(self, y, x0, x1, color):
        """Fill one horizontal run in supersampled coordinates."""
        if y < 0 or y >= SH:
            return
        if self.clip is not None:
            cx0, cy0, cx1, cy1 = self.clip
            if y < cy0 * SS or y >= cy1 * SS:
                return
            x0 = max(x0, cx0 * SS)
            x1 = min(x1, cx1 * SS - 1)
        x0 = max(0, x0)
        x1 = min(SW - 1, x1)
        if x1 < x0:
            return
        i = (y * SW + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self.span(yy, x0, x1, color)

    def rrect(self, x, y, w, h, r, color):
        for yy in range(int(y * SS), int((y + h) * SS)):
            cy = yy / SS
            dy = 0.0
            if cy < y + r:
                dy = (y + r) - cy
            elif cy > y + h - r:
                dy = cy - (y + h - r)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy > 0 else 0.0
            self.span(yy, int((x + inset) * SS), int((x + w - inset) * SS) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color, angle=0.0):
        if angle == 0.0:
            for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
                t = (yy / SS - cy) / ry
                if abs(t) > 1:
                    continue
                dx = rx * math.sqrt(1 - t * t)
                self.span(yy, int((cx - dx) * SS), int((cx + dx) * SS), color)
            return
        # Rotated ellipse: inverse-transform each pixel in the bounding box.
        ca, sa = math.cos(angle), math.sin(angle)
        ext = math.sqrt(rx * rx + ry * ry)
        x0, x1 = int((cx - ext) * SS), int((cx + ext) * SS)
        y0, y1 = int((cy - ext) * SS), int((cy + ext) * SS)
        row = bytes(color)
        for yy in range(max(0, y0), min(SH - 1, y1) + 1):
            py = yy / SS - cy
            base = yy * SW * 3
            for xx in range(max(0, x0), min(SW - 1, x1) + 1):
                px = xx / SS - cx
                u = (px * ca + py * sa) / rx
                v = (-px * sa + py * ca) / ry
                if u * u + v * v <= 1.0:
                    i = base + xx * 3
                    self.buf[i:i + 3] = row

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ring(self, cx, cy, rx, ry, thick, color):
        irx, iry = rx - thick, ry - thick
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = (yy / SS - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            ti = (yy / SS - cy) / iry if iry > 0 else 2.0
            if abs(ti) < 1:
                dxi = irx * math.sqrt(1 - ti * ti)
                self.span(yy, int((cx - dx) * SS), int((cx - dxi) * SS), color)
                self.span(yy, int((cx + dxi) * SS), int((cx + dx) * SS), color)
            else:
                self.span(yy, int((cx - dx) * SS), int((cx + dx) * SS), color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            cy = yy / SS
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= cy < y2) or (y2 <= cy < y1):
                    xs.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), color)

    def line(self, x1, y1, x2, y2, thick, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist))
        r = thick / 2
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)

    def polyline(self, pts, thick, color):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], thick, color)

    def arc(self, cx, cy, r, a0, a1, thick, color):
        steps = max(8, int(abs(a1 - a0) * r))
        pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
                cy + r * math.sin(a0 + (a1 - a0) * i / steps)) for i in range(steps + 1)]
        self.polyline(pts, thick, color)

    def star(self, cx, cy, r, color):
        pts = []
        for i in range(10):
            rad = r if i % 2 == 0 else r * 0.45
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.polygon(pts, color)


def bezier(p0, p1, p2, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


# ---------------------------------------------------------------- scene
def draw(cv):
    # Wall with a warm vertical gradient, then the plank floor.
    for y in range(0, 852):
        t = y / 852
        color = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t) for i in range(3))
        cv.rect(0, y, W, 1, color)
    cv.rect(0, 852, W, H - 852, FLOOR)
    cv.rect(0, 846, W, 8, WOOD_DARK)
    for x in range(64, W, 128):
        cv.line(x, 854, x - 26, H, 4, FLOOR_LINE)
    cv.line(0, 916, W, 916, 3, FLOOR_LINE)

    # Rug under the cat.
    cv.ellipse(500, 946, 330, 62, RED_DARK)
    cv.ellipse(500, 946, 296, 50, RED)
    cv.ellipse(500, 946, 250, 38, (214, 92, 72))
    for i in range(9):
        cv.circle(300 + i * 50, 946, 7, GOLD)

    draw_window(cv)
    draw_shelves(cv)
    draw_oven(cv)
    draw_tree(cv)
    draw_string_lights(cv)
    draw_flour_sack(cv)
    draw_cat(cv)
    draw_paw_prints(cv)


def draw_window(cv):
    # Arched snowy night window, upper left.
    cv.rrect(56, 84, 264, 330, 90, WOOD_DARK)
    cv.rrect(72, 100, 232, 298, 76, NIGHT)
    cv.clip = (72, 100, 304, 398)  # night scene stays inside the glass
    cv.rrect(72, 100, 232, 150, 76, NIGHT_DEEP)
    # Moon crescent and stars.
    cv.circle(238, 168, 34, MOON)
    cv.circle(256, 156, 30, NIGHT_DEEP)
    for sx, sy, sr in [(112, 140, 4), (150, 196, 3), (104, 250, 3), (196, 128, 3),
                       (268, 232, 4), (140, 300, 3), (228, 292, 3), (176, 238, 2)]:
        cv.star(sx, sy, sr * 2.2, (252, 240, 200))
    # Snowy hills and falling snow.
    cv.ellipse(140, 410, 130, 52, SNOW)
    cv.ellipse(268, 418, 110, 44, (220, 232, 248))
    for sx, sy in [(100, 180), (168, 160), (214, 210), (128, 272), (252, 268),
                   (186, 330), (108, 340), (276, 330), (160, 116), (292, 176)]:
        cv.circle(sx, sy, 4, SNOW)
    cv.clip = None
    # Pane cross and sill with a garland.
    cv.rect(182, 100, 12, 298, WOOD_DARK)
    cv.rect(72, 240, 232, 12, WOOD_DARK)
    cv.rrect(44, 406, 288, 22, 8, WOOD)
    for i in range(7):
        gx = 76 + i * 38
        cv.circle(gx, 404, 13, GREEN if i % 2 == 0 else GREEN_DARK)
        cv.circle(gx + 8, 396, 5, RED)
    # A tiny candle on the sill.
    cv.rrect(282, 366, 18, 40, 4, CREAM)
    cv.ellipse(291, 354, 7, 12, FIRE_YELLOW)
    cv.ellipse(291, 358, 3.5, 6, FIRE_PALE)


def loaf(cv, cx, cy, scale=1.0):
    cv.ellipse(cx, cy, 44 * scale, 26 * scale, BREAD)
    cv.ellipse(cx, cy - 8 * scale, 38 * scale, 20 * scale, (234, 182, 106))
    for dx in (-20, 0, 20):
        cv.line(cx + dx * scale - 7 * scale, cy - 16 * scale,
                cx + dx * scale + 7 * scale, cy - 6 * scale, 5 * scale, BREAD_DARK)


def gingerbread(cv, cx, cy, s=1.0):
    cv.circle(cx, cy - 30 * s, 16 * s, GINGER)
    cv.line(cx, cy - 16 * s, cx, cy + 26 * s, 24 * s, GINGER)
    cv.line(cx - 26 * s, cy - 4 * s, cx + 26 * s, cy - 4 * s, 13 * s, GINGER)
    cv.line(cx, cy + 24 * s, cx - 18 * s, cy + 48 * s, 13 * s, GINGER)
    cv.line(cx, cy + 24 * s, cx + 18 * s, cy + 48 * s, 13 * s, GINGER)
    cv.circle(cx - 6 * s, cy - 34 * s, 2.6 * s, WHITE)
    cv.circle(cx + 6 * s, cy - 34 * s, 2.6 * s, WHITE)
    cv.arc(cx, cy - 30 * s, 7 * s, 0.25, math.pi - 0.25, 3 * s, WHITE)
    for dy in (-6, 6, 18):
        cv.circle(cx, cy + dy * s, 3.4 * s, RED)


def draw_shelves(cv):
    # Two bakery shelves, upper right: loaves, jars, gingerbread.
    for sy in (196, 316):
        cv.rrect(668, sy, 316, 16, 6, WOOD)
        cv.polygon([(692, sy + 16), (716, sy + 16), (692, sy + 44)], WOOD_DARK)
        cv.polygon([(932, sy + 16), (956, sy + 16), (956, sy + 44)], WOOD_DARK)
    loaf(cv, 724, 172)
    loaf(cv, 822, 172, 0.9)
    # Jam / flour jars.
    for jx, jc in [(896, RED), (944, TEAL_JAR)]:
        cv.rrect(jx - 20, 140, 40, 56, 9, jc)
        cv.rrect(jx - 22, 130, 44, 14, 6, WOOD_DARK)
        cv.rrect(jx - 13, 152, 10, 34, 5, (255, 255, 255))
    gingerbread(cv, 716, 262, 0.95)
    # Cupcakes with cherries.
    for cx in (800, 866):
        cv.polygon([(cx - 26, 316), (cx + 26, 316), (cx + 17, 272), (cx - 17, 272)], (150, 96, 160))
        cv.ellipse(cx, 268, 30, 17, (250, 214, 226))
        cv.ellipse(cx, 254, 19, 13, (252, 230, 238))
        cv.circle(cx, 240, 8, RED)
        cv.line(cx, 234, cx + 7, 224, 3, GREEN_DARK)
    loaf(cv, 946, 292, 0.8)


def draw_oven(cv):
    # Brick oven with a lit fire, right side.
    cv.rrect(690, 452, 300, 398, 26, BRICK)
    for row in range(6):
        y = 500 + row * 56
        cv.line(696, y, 984, y, 4, BRICK_LINE)
        for col in range(4):
            x = 740 + col * 72 + (36 if row % 2 else 0)
            if x < 980:
                cv.line(x, y, x, y + 56, 4, BRICK_LINE)
    cv.rrect(674, 428, 332, 34, 12, WOOD_DARK)  # mantel
    # Wreath on the mantel front.
    cv.ring(840, 445, 30, 30, 13, GREEN)
    for a in range(8):
        ang = a * math.pi / 4
        cv.circle(840 + 24 * math.cos(ang), 445 + 24 * math.sin(ang), 5, RED)
    cv.circle(840, 476, 7, GOLD)
    # Arched mouth, glow, fire and logs.
    cv.ellipse(840, 640, 104, 118, OVEN_DARK)
    cv.rect(736, 640, 208, 128, OVEN_DARK)
    cv.ellipse(840, 716, 88, 58, (120, 52, 24))
    for fx, fh, fc in [(788, 96, FIRE_ORANGE), (840, 128, FIRE_ORANGE), (892, 92, FIRE_ORANGE),
                       (814, 84, FIRE_YELLOW), (866, 80, FIRE_YELLOW), (840, 62, FIRE_PALE)]:
        cv.polygon([(fx - 26, 756), (fx + 26, 756), (fx + 8, 756 - fh * 0.55),
                    (fx, 756 - fh), (fx - 12, 756 - fh * 0.5)], fc)
    cv.line(772, 762, 902, 744, 20, (96, 56, 30))
    cv.line(782, 744, 896, 764, 18, (76, 42, 22))
    cv.rrect(716, 768, 248, 20, 8, WOOD_DARK)  # hearth ledge
    # Bread peel leaning by the oven, and a baked loaf cooling on the ledge.
    cv.line(700, 850, 742, 640, 12, WOOD)
    cv.ellipse(746, 622, 34, 44, WOOD, angle=0.2)
    loaf(cv, 922, 748, 0.72)


def draw_tree(cv):
    # Small Christmas tree, lower left, with gifts.
    cv.rect(150, 806, 26, 44, WOOD_DARK)
    for i, (ty, tw) in enumerate([(560, 86), (646, 112), (732, 138)]):
        cv.polygon([(163, ty), (163 - tw, ty + 150), (163 + tw, ty + 150)],
                   GREEN if i % 2 == 0 else GREEN_DARK)
    cv.star(163, 548, 26, GOLD)
    ornaments = [(140, 630, RED), (190, 656, GOLD), (120, 716, TEAL_JAR), (205, 736, RED),
                 (158, 770, GOLD), (96, 806, RED), (228, 812, TEAL_JAR), (168, 700, PINK)]
    for ox, oy, oc in ornaments:
        cv.circle(ox, oy, 10, oc)
        cv.circle(ox - 3, oy - 3, 3, WHITE)
    # Gifts.
    for gx, gy, gw, gc in [(52, 856, 74, RED), (196, 862, 64, TEAL_JAR)]:
        cv.rrect(gx, gy, gw, 52, 6, gc)
        cv.rect(gx + gw / 2 - 6, gy, 12, 52, GOLD)
        cv.rect(gx, gy + 20, gw, 10, GOLD)


def draw_string_lights(cv):
    for p0, p1, p2 in [((-10, 36), (256, 150), (522, 30)), ((502, 30), (768, 150), (1034, 36))]:
        pts = bezier(p0, p1, p2, 60)
        cv.polyline(pts, 4, (52, 34, 26))
        for i in range(2, 60, 5):
            bx, by = pts[i]
            color = BULBS[(i // 5) % len(BULBS)]
            cv.line(bx, by, bx, by + 14, 4, (52, 34, 26))
            cv.circle(bx, by + 26, 17, tuple(min(255, c + 60) for c in color))
            cv.circle(bx, by + 26, 11, color)
            cv.circle(bx - 3, by + 22, 3.5, WHITE)


def draw_flour_sack(cv):
    # Open flour sack, lower right of the cat.
    cv.rrect(612, 826, 104, 104, 20, CREAM)
    cv.rrect(606, 806, 116, 34, 14, (232, 214, 180))
    cv.ellipse(664, 812, 44, 14, WHITE)
    cv.circle(664, 884, 27, (238, 220, 188))
    # Wheat stalk on the label.
    cv.line(664, 902, 664, 862, 4, BREAD_DARK)
    for dy in (0, 12, 24):
        cv.ellipse(652, 874 + dy, 9, 5, GOLD, angle=-0.7)
        cv.ellipse(676, 874 + dy, 9, 5, GOLD, angle=0.7)
    # Spilled flour.
    cv.ellipse(600, 938, 52, 13, (244, 238, 226))
    cv.ellipse(724, 946, 40, 10, (244, 238, 226))


def croissant(cv, cx, cy, s=1.0, flip=1):
    # Crescent of overlapping golden segments, tips curling down.
    for i, t in enumerate([-1.0, -0.62, -0.3, 0.0, 0.3, 0.62, 1.0]):
        seg_x = cx + flip * t * 52 * s
        seg_y = cy + (abs(t) ** 1.6) * 26 * s
        seg_r = (30 - abs(t) * 17) * s
        color = CROISSANT if i % 2 == 0 else BREAD
        cv.ellipse(seg_x, seg_y, seg_r * 0.78, seg_r, color, angle=flip * t * 0.7)
    cv.ellipse(cx - 6 * s, cy - 16 * s, 15 * s, 9 * s, (246, 200, 124), angle=-0.4)


def draw_cat(cv):
    cx = 462
    # Tail curling out to the left, striped.
    tail = bezier((cx - 150, 830), (cx - 300, 820), (cx - 286, 664), 40)
    cv.polyline(tail, 52, CAT)
    for i in (8, 16, 24, 32):
        tx, ty = tail[i]
        cv.circle(tx, ty, 27, CAT_DARK)
    cv.polyline(tail, 52, CAT)
    for i in (12, 20, 28):
        tx, ty = tail[i]
        cv.line(tx - 20, ty - 18, tx + 16, ty + 20, 13, CAT_DARK)
    cv.circle(tail[-1][0], tail[-1][1], 26, CAT_CREAM)

    # Feet and body.
    cv.ellipse(cx - 108, 922, 74, 30, CAT)
    cv.ellipse(cx + 108, 922, 74, 30, CAT)
    for fx in (cx - 108, cx + 108):
        for dx in (-30, 0, 30):
            cv.line(fx + dx, 906, fx + dx, 926, 6, CAT_DARK)
    cv.ellipse(cx, 716, 196, 224, CAT)
    cv.ellipse(cx, 756, 128, 168, CAT_CREAM)  # belly
    # Body side stripes.
    for sy in (640, 700, 760):
        cv.line(cx - 188, sy, cx - 140, sy + 16, 14, CAT_DARK)
        cv.line(cx + 188, sy, cx + 140, sy + 16, 14, CAT_DARK)

    # Apron over the belly, with straps, pocket and a star.
    cv.polygon([(cx - 104, 596), (cx + 104, 596), (cx + 132, 884), (cx - 132, 884)], APRON)
    cv.polygon([(cx - 104, 596), (cx + 104, 596), (cx + 112, 660), (cx - 112, 660)], APRON_DARK)
    cv.line(cx - 96, 600, cx - 58, 512, 17, APRON)
    cv.line(cx + 96, 600, cx + 58, 512, 17, APRON)
    cv.rrect(cx - 52, 776, 104, 74, 12, APRON_DARK)
    cv.rrect(cx - 52, 776, 104, 16, 8, APRON)
    cv.star(cx, 630, 24, GOLD)
    cv.line(cx - 132, 884, cx + 132, 884, 10, APRON_DARK)

    # Head: ears, face, stripes.
    cv.polygon([(cx - 138, 330), (cx - 162, 176), (cx - 44, 238)], CAT)
    cv.polygon([(cx + 138, 330), (cx + 162, 176), (cx + 44, 238)], CAT)
    cv.polygon([(cx - 126, 306), (cx - 140, 214), (cx - 66, 252)], PINK)
    cv.polygon([(cx + 126, 306), (cx + 140, 214), (cx + 66, 252)], PINK)
    cv.circle(cx, 392, 168, CAT)
    for dx in (-52, 0, 52):
        cv.line(cx + dx, 238, cx + dx * 0.8, 288, 15, CAT_DARK)
    cv.line(cx - 164, 392, cx - 118, 402, 13, CAT_DARK)
    cv.line(cx + 164, 392, cx + 118, 402, 13, CAT_DARK)
    # Cheek blush and muzzle.
    cv.ellipse(cx - 104, 452, 30, 17, (248, 170, 140))
    cv.ellipse(cx + 104, 452, 30, 17, (248, 170, 140))
    cv.ellipse(cx, 468, 86, 56, CAT_CREAM)
    # Eyes: big, bright, a little sleepy-secretive.
    for ex in (cx - 66, cx + 66):
        cv.ellipse(ex, 398, 27, 34, EYE)
        cv.circle(ex - 8, 384, 9, WHITE)
        cv.circle(ex + 9, 410, 4.5, WHITE)
        cv.arc(ex, 392, 34, math.pi * 1.08, math.pi * 1.92, 8, CAT_DARK)
    # Nose and mouth.
    cv.polygon([(cx - 17, 448), (cx + 17, 448), (cx, 470)], NOSE)
    cv.line(cx, 470, cx, 482, 6, (150, 84, 60))
    cv.arc(cx - 20, 478, 20, 0.15, math.pi * 0.85, 6, (150, 84, 60))
    cv.arc(cx + 20, 478, 20, 0.15, math.pi * 0.85, 6, (150, 84, 60))
    # Whiskers.
    for side in (-1, 1):
        for i, dy in enumerate((-12, 4, 20)):
            cv.line(cx + side * 74, 458 + dy, cx + side * 188, 446 + dy + i * 8, 5, WHITE)
    # A dusting of flour on one cheek — evidence of the secret shift.
    cv.ellipse(cx + 118, 428, 20, 12, (250, 246, 236), angle=0.5)

    # Chef hat, slightly tilted, with a holly sprig.
    cv.ellipse(cx - 78, 196, 66, 54, WHITE)
    cv.ellipse(cx + 78, 196, 66, 54, WHITE)
    cv.ellipse(cx, 158, 84, 66, WHITE)
    cv.ellipse(cx - 30, 140, 34, 24, HAT_SHADE)
    cv.rrect(cx - 118, 214, 236, 52, 16, WHITE)
    cv.rrect(cx - 118, 248, 236, 18, 9, HAT_SHADE)
    cv.ellipse(cx + 104, 232, 17, 9, GREEN, angle=-0.6)
    cv.ellipse(cx + 122, 244, 15, 8, GREEN_DARK, angle=0.5)
    cv.circle(cx + 112, 240, 8, RED)

    # Arms reaching forward to the tray.
    cv.line(cx - 168, 640, cx - 196, 742, 58, CAT)
    cv.line(cx + 168, 640, cx + 196, 742, 58, CAT)
    cv.line(cx - 182, 686, cx - 150, 700, 13, CAT_DARK)
    cv.line(cx + 182, 686, cx + 150, 700, 13, CAT_DARK)

    # Tray of croissants held out front, steam curling up.
    cv.ellipse(cx, 772, 238, 40, SILVER_DARK)
    cv.ellipse(cx, 760, 238, 40, SILVER)
    cv.ellipse(cx, 758, 208, 31, (224, 229, 236))
    croissant(cv, cx - 128, 724, 1.05, flip=1)
    croissant(cv, cx + 128, 724, 1.05, flip=-1)
    croissant(cv, cx, 700, 1.18, flip=1)
    for sx in (cx - 128, cx + 128):
        steam = bezier((sx, 664), (sx - 18, 634), (sx + 4, 606), 24)
        cv.polyline(steam, 6, (252, 244, 230))
    # Paws gripping the tray rim.
    cv.circle(cx - 212, 756, 34, CAT)
    cv.circle(cx + 212, 756, 34, CAT)
    for px in (cx - 212, cx + 212):
        for dx in (-16, 0, 16):
            cv.line(px + dx, 738, px + dx, 758, 6, CAT_DARK)


def draw_paw_prints(cv):
    # Floury paw prints trailing across the floor toward the oven.
    prints = [(300, 968), (392, 986), (492, 970), (590, 988), (668, 966)]
    for i, (px, py) in enumerate(prints):
        tilt = 0.25 if i % 2 == 0 else -0.25
        cv.ellipse(px, py, 17, 12, (246, 240, 228), angle=tilt)
        for dx, dy in [(-15, -13), (0, -17), (15, -13)]:
            cv.circle(px + dx, py + dy, 6, (246, 240, 228))


# ---------------------------------------------------------------- output
def downsample(cv):
    """Box-downsample the supersampled buffer to W x H RGB rows."""
    buf = cv.buf
    rows = []
    for y in range(H):
        row = bytearray(W * 3)
        top = (2 * y) * SW * 3
        bot = (2 * y + 1) * SW * 3
        for x in range(W):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
            row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)  # 8-bit RGB
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main():
    cv = Canvas()
    draw(cv)
    data = png_bytes(downsample(cv))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "."
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
