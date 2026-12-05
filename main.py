#!/usr/bin/env python3
"""Draw the Cutest Puppy - a procedural puppy portrait, pure stdlib.

Renders at 2x supersampling with hand-rolled shape rasterizers, box
downsamples for anti-aliasing, and hand-encodes the PNG with zlib/struct.
Deterministic: no randomness, no network, no external assets.
"""
import math
import os
import struct
import zlib

OUT = 1024          # final image size (square)
SS = 2              # supersampling factor
W = OUT * SS        # internal canvas width
H = OUT * SS        # internal canvas height

# Palette (soft pastel, warm cream puppy)
OUTLINE = (107, 66, 38)
CREAM = (255, 243, 223)
CREAM_LIGHT = (255, 250, 240)
EAR_BROWN = (176, 122, 79)
EAR_INNER = (240, 195, 160)
SPOT = (232, 190, 145)
EYE_DARK = (43, 26, 18)
NOSE_PINK = (229, 99, 127)
BLUSH = (255, 150, 170)
BOW_PINK = (255, 107, 157)
BOW_DARK = (217, 72, 120)
TONGUE = (255, 145, 165)
GOLD = (250, 190, 70)
WHITE = (255, 255, 255)

buf = bytearray(W * H * 3)


def _blend_span(y, x0, x1, color, alpha):
    """Fill horizontal span [x0, x1] on row y (internal coords)."""
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 >= W:
        x1 = W - 1
    if x1 < x0:
        return
    base = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 1.0:
        buf[base:base + n * 3] = bytes(color) * n
    else:
        r, g, b = color
        ia = 1.0 - alpha
        for i in range(base, base + n * 3, 3):
            buf[i] = int(r * alpha + buf[i] * ia)
            buf[i + 1] = int(g * alpha + buf[i + 1] * ia)
            buf[i + 2] = int(b * alpha + buf[i + 2] * ia)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    """Axis-aligned filled ellipse, coords in output space."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0, y1 = int(cy - ry), int(cy + ry)
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        if abs(t) > 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        _blend_span(y, int(cx - dx), int(cx + dx), color, alpha)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def rotated_ellipse(cx, cy, rx, ry, deg, color, alpha=1.0):
    """Filled ellipse rotated by deg degrees, coords in output space."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    ext = math.sqrt(rx * rx + ry * ry)
    x0, x1 = int(cx - ext), int(cx + ext)
    y0, y1 = int(cy - ext), int(cy + ext)
    for y in range(max(0, y0), min(H - 1, y1) + 1):
        dy = y - cy
        # solve span via sampling the row's local coords
        run_start = None
        for x in range(max(0, x0), min(W - 1, x1) + 1):
            dx = x - cx
            lx = dx * ca + dy * sa
            ly = -dx * sa + dy * ca
            inside = (lx / rx) ** 2 + (ly / ry) ** 2 <= 1.0
            if inside and run_start is None:
                run_start = x
            elif not inside and run_start is not None:
                _blend_span(y, run_start, x - 1, color, alpha)
                run_start = None
        if run_start is not None:
            _blend_span(y, run_start, min(W - 1, x1), color, alpha)


def polygon(points, color, alpha=1.0):
    """Scanline filled polygon, points in output space."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _blend_span(y, int(xs[i]), int(xs[i + 1]), color, alpha)


def thick_line(p1, p2, width, color, alpha=1.0):
    """Capsule stroke between two points, output space."""
    x1, y1 = p1[0] * SS, p1[1] * SS
    x2, y2 = p2[0] * SS, p2[1] * SS
    r = width * SS / 2.0
    minx, maxx = int(min(x1, x2) - r - 1), int(max(x1, x2) + r + 1)
    miny, maxy = int(min(y1, y2) - r - 1), int(max(y1, y2) + r + 1)
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for y in range(max(0, miny), min(H - 1, maxy) + 1):
        run_start = None
        for x in range(max(0, minx), min(W - 1, maxx) + 1):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
            px, py = x1 + t * dx, y1 + t * dy
            inside = (x - px) ** 2 + (y - py) ** 2 <= r * r
            if inside and run_start is None:
                run_start = x
            elif not inside and run_start is not None:
                _blend_span(y, run_start, x - 1, color, alpha)
                run_start = None
        if run_start is not None:
            _blend_span(y, run_start, min(W - 1, maxx), color, alpha)


def polyline(points, width, color, alpha=1.0):
    for i in range(len(points) - 1):
        thick_line(points[i], points[i + 1], width, color, alpha)


def arc(cx, cy, rx, ry, start_deg, end_deg, width, color, alpha=1.0):
    steps = 40
    pts = []
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, color, alpha)


def heart(cx, cy, scale, color, alpha=1.0):
    """Parametric heart; scale ~ width/32. cy is visual centre."""
    pts = []
    for i in range(72):
        t = 2 * math.pi * i / 72
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * scale, cy - y * scale + 2.5 * scale))
    polygon(pts, color, alpha)


def paw_print(cx, cy, scale, color, alpha):
    ellipse(cx, cy + 14 * scale, 26 * scale, 20 * scale, color, alpha)
    for dx, dy in ((-30, -8), (-11, -20), (11, -20), (30, -8)):
        ellipse(cx + dx * scale, cy + dy * scale,
                11 * scale, 14 * scale, color, alpha)


def sparkle(cx, cy, r, color, alpha=1.0):
    pts = []
    for i in range(8):
        ang = math.pi / 4 * i - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    polygon(pts, color, alpha)


def background():
    top = (255, 233, 242)     # soft pink
    bottom = (255, 247, 230)  # warm cream
    for y in range(H):
        t = y / (H - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        base = y * W * 3
        buf[base:base + W * 3] = bytes(color) * W
    # halo behind the puppy
    circle(512, 500, 400, WHITE, 0.45)
    circle(512, 500, 335, WHITE, 0.35)
    # bokeh dots
    for cx, cy, r in ((120, 150, 46), (905, 120, 58), (860, 830, 42),
                      (130, 800, 36), (180, 470, 26), (855, 470, 30)):
        circle(cx, cy, r, WHITE, 0.35)
    # floating hearts, paw prints, sparkles
    heart(150, 300, 1.5, (255, 170, 195), 0.75)
    heart(880, 300, 1.25, (255, 170, 195), 0.7)
    heart(820, 640, 1.0, (255, 190, 210), 0.65)
    heart(195, 645, 0.9, (255, 190, 210), 0.6)
    paw_print(120, 905, 0.85, (244, 190, 205), 0.55)
    paw_print(905, 915, 0.8, (244, 190, 205), 0.5)
    sparkle(255, 140, 26, GOLD, 0.9)
    sparkle(790, 160, 20, GOLD, 0.85)
    sparkle(905, 520, 17, GOLD, 0.8)
    sparkle(110, 520, 15, GOLD, 0.75)
    # ground shadow
    ellipse(512, 918, 330, 52, (232, 195, 180), 0.55)


def puppy():
    # tail curling out on the right, behind the body (smooth tapered bezier)
    p0, p1, p2, p3 = (675, 850), (885, 835), (885, 615), (798, 600)
    tail = []
    for i in range(25):
        t = i / 24
        mt = 1 - t
        tail.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                     + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                     mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                     + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
    for i in range(len(tail) - 1):
        wdt = 60 - 26 * i / (len(tail) - 2)
        thick_line(tail[i], tail[i + 1], wdt + 12, OUTLINE)
    for i in range(len(tail) - 1):
        wdt = 60 - 26 * i / (len(tail) - 2)
        thick_line(tail[i], tail[i + 1], wdt, EAR_BROWN)
    circle(798, 600, 22, OUTLINE)
    circle(798, 600, 17, CREAM_LIGHT)

    # body
    ellipse(512, 768, 216, 176, OUTLINE)
    ellipse(512, 768, 208, 168, CREAM)
    ellipse(512, 800, 132, 112, CREAM_LIGHT)

    # floppy ears (behind head)
    for side in (-1, 1):
        cx = 512 + side * 262
        rotated_ellipse(cx, 445, 102, 218, side * -16, OUTLINE)
        rotated_ellipse(cx, 445, 94, 210, side * -16, EAR_BROWN)
        rotated_ellipse(cx - side * 6, 470, 52, 150, side * -16, EAR_INNER, 0.85)

    # head
    ellipse(512, 432, 306, 276, OUTLINE)
    ellipse(512, 432, 298, 268, CREAM)
    # tan spot patch over the puppy's left eye (viewer's right)
    ellipse(645, 368, 112, 98, SPOT, 0.9)

    # muzzle
    ellipse(512, 552, 152, 106, CREAM_LIGHT)

    # blush
    ellipse(318, 552, 56, 31, BLUSH, 0.55)
    ellipse(706, 552, 56, 31, BLUSH, 0.55)

    # eyebrows (soft arcs)
    arc(395, 372, 46, 26, 200, 340, 9, EAR_BROWN, 0.8)
    arc(629, 372, 46, 26, 200, 340, 9, EAR_BROWN, 0.8)

    # big round eyes with highlights + lashes
    for cx in (395, 629):
        ellipse(cx, 458, 54, 70, EYE_DARK)
        ellipse(cx, 486, 40, 34, (94, 55, 32), 0.55)   # warm lower iris
        circle(cx - 17, 430, 19, WHITE)
        circle(cx + 16, 482, 9, WHITE, 0.95)
        circle(cx + 20, 438, 6, WHITE, 0.8)
    # lashes on outer upper corners
    polyline([(348, 412), (326, 394)], 8, EYE_DARK)
    polyline([(356, 396), (338, 374)], 8, EYE_DARK)
    polyline([(676, 412), (698, 394)], 8, EYE_DARK)
    polyline([(668, 396), (686, 374)], 8, EYE_DARK)

    # freckles
    for dx, dy in ((-96, 548), (-78, 566), (-104, 572),
                   (96, 548), (78, 566), (104, 572)):
        circle(512 + dx, dy, 5, EAR_BROWN, 0.55)

    # heart-shaped nose
    heart(512, 522, 2.45, (196, 74, 102))
    heart(512, 520, 2.3, NOSE_PINK)
    ellipse(492, 503, 13, 8, WHITE, 0.75)

    # mouth: two little arcs (w shape) + tongue
    arc(478, 572, 36, 30, 15, 165, 8, OUTLINE)
    arc(546, 572, 36, 30, 15, 165, 8, OUTLINE)
    ellipse(512, 622, 30, 36, (196, 74, 102))
    ellipse(512, 620, 26, 32, TONGUE)
    thick_line((512, 598), (512, 640), 5, (217, 105, 130), 0.8)

    # bow on the right ear
    bx, by = 742, 212
    polygon([(bx - 6, by + 18), (bx - 34, by + 74), (bx - 4, by + 62),
             (bx + 8, by + 30)], BOW_DARK)
    polygon([(bx + 10, by + 18), (bx + 42, by + 70), (bx + 14, by + 64),
             (bx - 2, by + 30)], BOW_PINK)
    rotated_ellipse(bx - 52, by - 6, 56, 34, -24, BOW_DARK)
    rotated_ellipse(bx - 52, by - 8, 50, 29, -24, BOW_PINK)
    rotated_ellipse(bx + 52, by - 6, 56, 34, 24, BOW_DARK)
    rotated_ellipse(bx + 52, by - 8, 50, 29, 24, BOW_PINK)
    for dx, dy in ((-62, -16), (-38, 2), (40, -18), (64, 0)):
        circle(bx + dx, by + dy, 6, WHITE, 0.85)
    circle(bx, by, 21, BOW_DARK)
    circle(bx, by, 17, (255, 140, 180))
    heart(bx, by + 1, 0.42, WHITE, 0.95)

    # pink collar band under the chin + gold heart tag
    arc(512, 632, 152, 100, 28, 152, 17, BOW_DARK)
    arc(512, 632, 152, 100, 28, 152, 11, BOW_PINK)
    heart(512, 756, 1.35, (214, 154, 40))
    heart(512, 754, 1.22, GOLD)
    ellipse(497, 740, 7, 5, WHITE, 0.8)

    # front paws with pink pads
    for cx in (398, 626):
        ellipse(cx, 902, 92, 52, OUTLINE)
        ellipse(cx, 902, 84, 45, CREAM)
        ellipse(cx, 912, 34, 22, (255, 183, 197))
        for dx in (-46, 0, 46):
            ellipse(cx + dx, 884, 15, 12, (255, 183, 197))


def downsample():
    """Box-downsample the SS canvas to OUT x OUT RGB rows."""
    rows = []
    for y in range(OUT):
        row = bytearray(OUT * 3)
        top = (y * SS) * W * 3
        bot = (y * SS + 1) * W * 3
        for x in range(OUT):
            i = top + x * SS * 3
            j = bot + x * SS * 3
            o = x * 3
            row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
            row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + r for r in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    background()
    puppy()
    rows = downsample()
    if os.path.isdir("/output"):
        path = "/output/entry.png"
    else:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
    size = write_png(path, rows)
    print(f"wrote {path} ({OUT}x{OUT}, {size} bytes)")


if __name__ == "__main__":
    main()
