#!/usr/bin/env python3
"""Wordless rescue: a determined hamster hauls a giant croissant.

Pure-stdlib renderer. Draws at 2x with scanline spans, box-downsamples,
and encodes a 1024x1024 PNG with zlib/struct. No text anywhere.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2
SW, SH = W * SS, H * SS


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.rows = [bytearray(SW * 3) for _ in range(SH)]

    def span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= SH:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(SW - 1, int(round(x1)))
        if x1 < x0:
            return
        row = self.rows[y]
        if alpha >= 0.999:
            row[x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
        else:
            ia = 1.0 - alpha
            r, g, b = color
            for x in range(x0, x1 + 1):
                i = x * 3
                row[i] = int(row[i] * ia + r * alpha)
                row[i + 1] = int(row[i + 1] * ia + g * alpha)
                row[i + 2] = int(row[i + 2] * ia + b * alpha)

    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, x0 * SS, x1 * SS, color, alpha)

    def vgrad(self, x0, y0, x1, y1, top, bottom):
        n = max(1, int((y1 - y0) * SS))
        for i in range(n + 1):
            y = int(y0 * SS) + i
            self.span(y, x0 * SS, x1 * SS, mix(top, bottom, i / n))

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, alpha=1.0):
        """Rotated ellipse via per-row quadratic span solving."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        c, s = math.cos(rot), math.sin(rot)
        # extent of rotated ellipse
        ex = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
        ey = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
        irx2, iry2 = 1.0 / (rx * rx), 1.0 / (ry * ry)
        # u = dx*c + dy*s ; v = -dx*s + dy*c
        qa = c * c * irx2 + s * s * iry2
        for y in range(int(cy - ey), int(cy + ey) + 1):
            dy = y - cy
            qb = 2.0 * dy * (c * s * irx2 - s * c * iry2)
            qc = dy * dy * (s * s * irx2 + c * c * iry2) - 1.0
            disc = qb * qb - 4.0 * qa * qc
            if disc < 0:
                continue
            root = math.sqrt(disc)
            x0 = cx + (-qb - root) / (2.0 * qa)
            x1 = cx + (-qb + root) / (2.0 * qa)
            self.span(y, x0, x1, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, 0.0, alpha)

    def polygon(self, pts, color, alpha=1.0):
        pts = [(x * SS, y * SS) for x, y in pts]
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
                self.span(y, xs[i], xs[i + 1], color, alpha)

    def stroke(self, pts, width, color, alpha=1.0, taper=None):
        """Thick polyline: stamps circles along each segment."""
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            dist = math.hypot(x1 - x0, y1 - y0)
            steps = max(1, int(dist / max(1.0, width * 0.35)))
            for k in range(steps + 1):
                t = k / steps
                w = width
                if taper is not None:
                    gt = (i + t) / max(1, len(pts) - 1)
                    w = width * (taper[0] + (taper[1] - taper[0]) * gt)
                self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                            w / 2.0, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=1.0, taper=None):
        pts = []
        for i in range(41):
            t = i / 40.0
            mt = 1.0 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        self.stroke(pts, width, color, alpha, taper)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0, rot=0.0):
        pts = []
        steps = 36
        c, s = math.cos(rot), math.sin(rot)
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            lx, ly = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + lx * c - ly * s, cy + lx * s + ly * c))
        self.stroke(pts, width, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color, alpha)

    def to_png_bytes(self):
        raw = bytearray()
        rows = self.rows
        for y in range(H):
            raw.append(0)
            r0, r1 = rows[2 * y], rows[2 * y + 1]
            line = bytearray(W * 3)
            for x in range(W):
                i, j = x * 3, x * 6
                line[i] = (r0[j] + r0[j + 3] + r1[j] + r1[j + 3]) >> 2
                line[i + 1] = (r0[j + 1] + r0[j + 4] + r1[j + 1] + r1[j + 4]) >> 2
                line[i + 2] = (r0[j + 2] + r0[j + 5] + r1[j + 2] + r1[j + 5]) >> 2
            raw += line

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# palette
INK = (74, 42, 26)
WALL_TOP = (255, 233, 199)
WALL_BOT = (247, 201, 155)
TILE = (196, 205, 178)
WOOD_TOP = (196, 128, 74)
WOOD_BOT = (138, 79, 39)
CRUST_D = (146, 76, 20)
CRUST = (216, 138, 44)
CRUST_L = (244, 178, 78)
CRUST_H = (255, 214, 130)
FUR = (232, 154, 82)
FUR_D = (196, 112, 52)
CREAM = (255, 240, 214)
PINK = (244, 150, 150)
TEAL = (38, 128, 128)
ROPE = (150, 104, 58)


def background(cv):
    cv.vgrad(0, 0, 1024, 748, WALL_TOP, WALL_BOT)
    # window, upper left: warm morning light
    cv.rounded_rect(58, 56, 372, 452, 26, (146, 96, 58))
    cv.rounded_rect(76, 74, 354, 434, 18, (255, 222, 170))
    cv.vgrad(76, 74, 354, 434, (190, 220, 235), (255, 226, 175))
    cv.circle(150, 150, 42, (255, 205, 92))
    cv.circle(150, 150, 58, (255, 220, 130), alpha=0.35)
    cv.ellipse(282, 150, 52, 22, (255, 250, 238), alpha=0.9)
    cv.ellipse(140, 308, 52, 22, (255, 246, 226), alpha=0.75)
    cv.rect(206, 74, 224, 434, (146, 96, 58))
    cv.rect(76, 244, 354, 262, (146, 96, 58))
    # little plant on the sill
    cv.polygon([(300, 434), (348, 434), (340, 392), (308, 392)], (178, 92, 60))
    for dx, dy, r in ((-16, -34, 17), (4, -48, 20), (24, -30, 15)):
        cv.ellipse(324 + dx, 392 + dy, r, r * 0.62, (96, 150, 88),
                   rot=dx * 0.02)
    # shelf with jars, upper right (muted, proves the kitchen)
    cv.rect(688, 262, 988, 280, (150, 98, 58))
    cv.rect(688, 280, 988, 288, (120, 74, 42), alpha=0.55)
    jars = [(716, 196, 52, (214, 120, 96)), (786, 178, 58, (196, 168, 110)),
            (862, 204, 48, (150, 178, 158)), (928, 188, 54, (206, 150, 120))]
    for x, y, w, col in jars:
        cv.rounded_rect(x, y, x + w, 262, 10, mix(col, WALL_TOP, 0.25))
        cv.rounded_rect(x - 3, y - 14, x + w + 3, y + 4, 6, (140, 92, 56))
        cv.rect(x + 8, y + 16, x + 16, 248, (255, 255, 255), alpha=0.28)
    # pendant lamp filling the upper middle, warm kitchen glow
    cv.rect(508, 0, 516, 118, (120, 78, 48))
    cv.circle(512, 196, 118, (255, 214, 140), alpha=0.20)
    cv.polygon([(452, 196), (572, 196), (540, 118), (484, 118)],
               (178, 96, 58))
    cv.polygon([(452, 196), (572, 196), (560, 168), (464, 168)],
               (150, 76, 44))
    cv.circle(512, 202, 26, (255, 226, 150))
    cv.circle(512, 202, 15, (255, 246, 205))
    # backsplash tiles
    cv.rect(0, 560, 1024, 748, mix(TILE, WALL_BOT, 0.45))
    for x in range(0, 1025, 128):
        cv.rect(x, 560, x + 4, 748, (255, 244, 222), alpha=0.5)
    for y in (560, 624, 688):
        cv.rect(0, y, 1024, y + 4, (255, 244, 222), alpha=0.5)
    # counter
    cv.vgrad(0, 748, 1024, 1024, WOOD_TOP, WOOD_BOT)
    cv.rect(0, 748, 1024, 760, (232, 168, 108))
    rng = random.Random(7)
    for i, y in enumerate((812, 884, 956)):
        cv.rect(0, y, 1024, y + 4, (110, 62, 30), alpha=0.45)
    for _ in range(46):
        y = rng.uniform(770, 1010)
        x = rng.uniform(0, 900)
        ln = rng.uniform(50, 150)
        cv.stroke([(x, y), (x + ln, y + rng.uniform(-3, 3))], 2.4,
                  (120, 70, 36), alpha=0.30)
    # pool of window light on the counter
    cv.polygon([(90, 760), (520, 760), (700, 1024), (180, 1024)],
               (255, 224, 160), alpha=0.16)


def shadows(cv):
    cv.ellipse(375, 852, 305, 40, (90, 48, 22), alpha=0.34)
    cv.ellipse(780, 880, 145, 30, (90, 48, 22), alpha=0.38)
    cv.ellipse(120, 862, 105, 22, (90, 48, 22), alpha=0.30)


def plate(cv):
    """Empty plate left behind, tipped over: where the croissant escaped."""
    cv.ellipse(118, 838, 102, 34, (238, 240, 242), rot=-0.10)
    cv.ellipse(118, 834, 102, 34, INK, rot=-0.10, alpha=0.0)
    cv.ellipse(118, 836, 76, 23, (214, 220, 226), rot=-0.10)
    cv.ellipse(118, 833, 52, 14, (196, 204, 214), rot=-0.10)
    cv.arc(118, 838, 102, 34, 0.15, 2.9, 5, (170, 180, 192), rot=-0.10)
    # a few crumbs still on it
    for x, y, r in ((92, 828, 7), (138, 840, 6), (112, 846, 5)):
        cv.ellipse(x, y, r, r * 0.7, CRUST)


def croissant(cv):
    """Seven fat layered segments along a crescent arc, tilted mid-drag."""
    # (cx, cy, rx along tangent, ry radial, rot)
    # ~8% smaller and shifted left vs the first version, end segments
    # tapered hard so the silhouette reads crescent, not mound
    # segment bottoms all land near y=780, so the lower edge stays
    # one smooth line while the tops arc down to tapered ends
    segs = [
        (142, 742, 36, 46, 1.05),
        (210, 700, 54, 82, 0.62),
        (290, 664, 70, 112, 0.30),
        (374, 652, 82, 128, 0.02),
        (458, 660, 76, 116, -0.28),
        (532, 694, 58, 88, -0.60),
        (592, 736, 38, 50, -1.00),
    ]
    # one broad crescent mass under the segments: its smooth lower
    # curve swallows the segment scallops along the bottom edge
    cv.ellipse(368, 730, 262, 68, mix(CRUST, CRUST_D, 0.45), rot=-0.03)
    cv.ellipse(368, 724, 256, 63, mix(CRUST, CRUST_D, 0.30), rot=-0.03)
    # pointed horn tips curling down and outward at both ends:
    # tapered polygons, not ellipses, so each end comes to a point
    cv.polygon([(172, 704), (138, 740), (112, 772), (84, 806),
                (112, 812), (148, 792), (174, 758)], CRUST_D)
    cv.polygon([(172, 698), (140, 734), (114, 766), (90, 800),
                (114, 806), (148, 786), (174, 754)], CRUST)
    cv.ellipse(128, 758, 28, 10, CRUST_L, rot=0.72, alpha=0.7)
    cv.polygon([(562, 700), (598, 738), (626, 770), (652, 804),
                (624, 810), (588, 790), (564, 754)], CRUST_D)
    cv.polygon([(562, 694), (596, 732), (622, 764), (646, 798),
                (622, 804), (588, 784), (564, 750)], CRUST)
    cv.ellipse(604, 756, 26, 10, CRUST_L, rot=-0.72, alpha=0.7)
    # dark silhouette pass so the pastry pops off the wall
    for cx, cy, rx, ry, rot in segs:
        cv.ellipse(cx, cy + 5, rx + 7, ry + 7, CRUST_D, rot=rot)
    # body pass, centre lightest
    for i, (cx, cy, rx, ry, rot) in enumerate(segs):
        t = 1.0 - abs(i - 3) / 3.4
        base = mix(CRUST, CRUST_L, t * 0.75)
        cv.ellipse(cx, cy, rx, ry, base, rot=rot)
        # baked underside shade
        cv.ellipse(cx, cy + ry * 0.42, rx * 0.86, ry * 0.52,
                   mix(base, CRUST_D, 0.45), rot=rot, alpha=0.55)
        # glossy top highlight, stretched along the segment
        cv.ellipse(cx - rx * 0.15, cy - ry * 0.48, rx * 0.62, ry * 0.26,
                   CRUST_H, rot=rot, alpha=0.36)
        cv.ellipse(cx - rx * 0.20, cy - ry * 0.60, rx * 0.36, ry * 0.12,
                   (255, 238, 190), rot=rot, alpha=0.40)
    # (flakiness is carried by the seams, speckles and highlights;
    # extra layer curves only turned into a net over the pastry)
    # deep seams between segments
    for i in range(len(segs) - 1):
        x0, y0 = segs[i][0], segs[i][1]
        x1, y1 = segs[i + 1][0], segs[i + 1][1]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        ry = (segs[i][3] + segs[i + 1][3]) / 2
        rot = (segs[i][4] + segs[i + 1][4]) / 2
        dx, dy = math.sin(rot), -math.cos(rot)
        cv.stroke([(mx - dx * ry * 0.62, my - dy * ry * 0.62),
                   (mx, my + 8),
                   (mx + dx * ry * 0.62, my + dy * ry * 0.62)],
                  7, CRUST_D, alpha=0.10)
    # toasted speckles
    rng = random.Random(31)
    for cx, cy, rx, ry, rot in segs:
        for _ in range(16):
            a = rng.uniform(0, math.tau)
            rr = math.sqrt(rng.uniform(0, 0.72))
            lx, ly = rx * rr * math.cos(a), ry * rr * math.sin(a)
            c, s = math.cos(rot), math.sin(rot)
            cv.ellipse(cx + lx * c - ly * s, cy + lx * s + ly * c,
                       rng.uniform(3, 7), rng.uniform(2, 4),
                       CRUST_D, rot=rot, alpha=0.35)


def rope_and_harness(cv):
    """Two taut rope lines from a double wrap on the croissant's right
    segment to the hamster's teal harness. Thick enough to read as
    rope at a glance, with a dark under-stroke as its outline."""
    dark = (104, 68, 34)
    lite = (214, 172, 112)
    # double wrap: two thick arcs hugging the right segment's own
    # contour (centre 532, 694, rot -0.60), stepped along the
    # tangent, so the rope visibly loops around that segment
    for cx, cy in ((510, 708), (538, 690)):
        cv.arc(cx, cy, 60, 90, -1.38, 1.38, 26, dark, rot=-0.60)
        cv.arc(cx, cy, 60, 90, -1.38, 1.38, 18, ROPE, rot=-0.60)
        cv.arc(cx, cy, 60, 90, -0.9, 0.1, 6, lite, rot=-0.60)
    # two straight, load-taut lines from the outer wrap to the top
    # and bottom of the harness, a bridle under strain
    for (x0, y0), (x1, y1) in (((586, 652), (720, 682)),
                               ((604, 740), (696, 778))):
        cv.stroke([(x0, y0), (x1, y1)], 27, dark)
        cv.stroke([(x0, y0), (x1, y1)], 20, ROPE)
        cv.stroke([(x0, y0 - 5), (x1, y1 - 5)], 6, lite)


def hamster(cv):
    lean = -0.62  # body pitched hard forward into the pull
    # long skid marks behind the dragging rear foot
    for i in range(3):
        cv.stroke([(582 + i * 8, 888 + i * 9), (668 + i * 5, 882 + i * 9)],
                  5, (96, 54, 28), alpha=0.5)
    # trailing leg stretched far back, toe dragging on the counter
    cv.stroke([(750, 808), (700, 850)], 46, FUR_D)
    cv.stroke([(750, 802), (702, 844)], 38, FUR)
    cv.ellipse(676, 864, 46, 20, FUR_D, rot=0.22)
    cv.ellipse(676, 858, 42, 16, FUR, rot=0.22)
    # stub tail tucked against the body
    cv.circle(680, 758, 18, CREAM)
    cv.circle(680, 758, 18, FUR_D, alpha=0.25)
    # body: round, leaning hard toward the right, shifted left so
    # the whole animal clears the right edge with room to spare
    cv.ellipse(768, 742, 100, 90, FUR_D, rot=lean)
    cv.ellipse(768, 736, 96, 86, FUR, rot=lean)
    cv.ellipse(728, 682, 56, 42, mix(FUR, CRUST_H, 0.35), rot=lean, alpha=0.8)
    cv.ellipse(816, 788, 46, 40, CREAM, rot=lean)          # belly
    # harness: a band wrapping around the torso, both rope lines
    # tie into it, top and bottom
    cv.bezier((764, 652), (698, 682), (680, 762), (742, 830), 27, TEAL)
    cv.bezier((764, 652), (698, 682), (680, 762), (742, 830), 8,
              (84, 178, 170))
    # planted front leg + foot, stepping far into the strain
    cv.stroke([(818, 802), (856, 850)], 48, FUR_D)
    cv.stroke([(818, 798), (854, 844)], 40, FUR)
    cv.ellipse(866, 866, 47, 21, FUR_D, rot=-0.06)
    cv.ellipse(866, 860, 43, 17, FUR, rot=-0.06)
    for dx in (-22, -4, 14):
        cv.stroke([(866 + dx, 851), (866 + dx, 864)], 4, FUR_D, alpha=0.7)
    # little arm reaching back, paw gripping the upper rope line
    cv.bezier((806, 744), (764, 720), (730, 704), (702, 694),
              34, FUR_D, taper=(1.0, 0.68))
    cv.bezier((806, 744), (764, 720), (730, 704), (702, 694),
              26, FUR, taper=(1.0, 0.68))
    cv.circle(700, 692, 17, FUR_D)
    cv.circle(700, 692, 14, CREAM)
    # ear, flattened back with effort
    cv.ellipse(796, 590, 33, 29, FUR_D, rot=-0.65)
    cv.ellipse(798, 592, 23, 19, FUR, rot=-0.65)
    cv.ellipse(802, 596, 12, 9, PINK, rot=-0.65)
    # head low and thrust forward, sunk into the shoulders so it
    # reads as one animal straining into the harness
    cv.circle(848, 668, 74, FUR_D)
    cv.circle(848, 664, 70, FUR)
    cv.ellipse(832, 614, 42, 28, mix(FUR, CRUST_H, 0.4), rot=-0.4, alpha=0.85)
    # enormous stuffed cheek pouch
    cv.ellipse(872, 698, 56, 44, CREAM, rot=-0.15)
    cv.ellipse(880, 686, 38, 26, (255, 248, 230), rot=-0.15)
    # muzzle + nose
    cv.ellipse(910, 664, 29, 23, CREAM, rot=-0.1)
    cv.ellipse(932, 652, 13, 10, (226, 104, 116), rot=-0.2)
    cv.circle(928, 648, 4, (255, 190, 196))
    # gritted teeth: the whole joke in one grimace
    cv.rounded_rect(886, 686, 926, 712, 8, (255, 255, 252))
    cv.stroke([(886, 699), (926, 699)], 3.5, INK, alpha=0.75)
    for x in (896, 906, 916):
        cv.stroke([(x, 687), (x, 711)], 3, INK, alpha=0.65)
    cv.arc(906, 699, 22, 15, -0.4, math.pi + 0.4, 4, INK, alpha=0.8)
    # squinting eye + determined brow, kept apart so both read
    cv.arc(874, 648, 15, 11, math.pi * 1.05, math.pi * 1.95, 8, INK)
    cv.stroke([(846, 616), (892, 630)], 8, INK)
    # whiskers swept back by effort
    for dy, ln in ((-6, 54), (5, 60), (15, 48)):
        cv.stroke([(912, 668 + dy), (912 - ln, 662 + dy * 2)], 3.5,
                  (150, 110, 84), alpha=0.55)
    # sweat drops flying off
    for x, y, r, rot in ((772, 574, 13, -0.7), (732, 614, 10, -0.9),
                         (810, 546, 9, -0.4)):
        cv.ellipse(x, y, r * 0.62, r, (110, 190, 230), rot=rot)
        cv.circle(x - 2, y - 3, r * 0.28, (220, 244, 255))


def crumbs(cv):
    rng = random.Random(99)
    # trail shed along the drag path
    for i in range(34):
        t = i / 33.0
        x = 140 + t * 500 + rng.uniform(-26, 26)
        y = 852 + rng.uniform(-8, 34) + 18 * math.sin(t * 5.0)
        r = rng.uniform(4, 11) * (1.15 - t * 0.5)
        cv.ellipse(x, y, r, r * 0.68, mix(CRUST, CRUST_L, rng.random()),
                   rot=rng.uniform(0, 3))
        cv.ellipse(x - r * 0.25, y - r * 0.3, r * 0.4, r * 0.26, CRUST_H)
    # burst where the left tip scrapes the counter
    for x, y, r in ((96, 824, 9), (72, 842, 7), (120, 848, 6), (60, 860, 8)):
        cv.ellipse(x, y, r, r * 0.7, CRUST_L, rot=0.4)


def render():
    cv = Canvas()
    background(cv)
    shadows(cv)
    plate(cv)
    croissant(cv)
    rope_and_harness(cv)
    hamster(cv)
    crumbs(cv)
    return cv.to_png_bytes()


def main():
    data = render()
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as fh:
            fh.write(data)
    except OSError:
        with open(os.path.join(os.getcwd(), "entry.png"), "wb") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()
