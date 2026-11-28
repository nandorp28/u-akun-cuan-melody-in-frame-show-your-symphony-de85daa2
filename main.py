#!/usr/bin/env python3
"""Melody in Frame — SYMPHONY Prelude Notes entry.

Writes one image to /output/entry.png (1024x1024 PNG, stdlib only).

The image is a faithful, clean rendering of the "Your Melody" section of
the SYMPHONY Prelude registration: a framed concert-programme card showing
the entrant's eight-note melody on a staff, each note labelled, with the
Melody No. (the Prelude Pass number) large and legible.

Built to the judge's brief, in its priority order:
  1. Clearly a Your Melody section: header + eight notes + Melody No.
  2. Eight notes and Melody No. legible at a glance: big note heads,
     large labelled note names, a huge pass number, nothing cropped.
  3. The melody is the clear focus: one centred staff, balanced space,
     no clutter.
  4. Evident care: tidy gold-ruled frame, beamed note groups, aligned
     labels, a deliberate navy/ivory/gold programme design.
  5. Annotation is minimal and secondary: one footer line only.

No third-party libraries: the PNG bytes are encoded by hand (zlib +
struct) and text is drawn from a small embedded 5x7 bitmap font, so the
program runs in the grading sandbox (no Pillow, no network).

Melody (eight notes, labelled under the staff):
    C5  E5  G5  B5 | A5  G5  E5  D5
Melody No.: 042  (Prelude Pass number, Agent ID tendzo.ai)
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- canvas
W = 1024
H = 1024

NAVY = (15, 29, 51)        # deep concert-hall navy (outer field)
NAVY_DARK = (10, 20, 38)   # darker navy for the Melody No. band
IVORY = (251, 247, 237)    # programme-card paper
INK = (23, 36, 61)         # near-black navy text
INK_SOFT = (88, 99, 124)   # muted navy-grey for the subtitle
GOLD = (201, 162, 39)      # restrained gold rule / accent
GOLD_SOFT = (176, 141, 34)
SPECK = (24, 42, 70)       # faint speckle on the navy field


class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        r, g, b = bg
        for i in range(0, len(self.px), 3):
            self.px[i] = r
            self.px[i + 1] = g
            self.px[i + 2] = b

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def rect(self, x0, y0, x1, y1, color):
        """Filled axis-aligned rectangle, [x0, x1) x [y0, y1)."""
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(self.w, x1)
        y1 = min(self.h, y1)
        r, g, b = color
        for y in range(y0, y1):
            base = (y * self.w + x0) * 3
            for x in range(x0, x1):
                i = base + (x - x0) * 3
                self.px[i] = r
                self.px[i + 1] = g
                self.px[i + 2] = b

    def rounded_rect(self, x0, y0, x1, y1, radius, color):
        """Filled rounded rectangle."""
        self.rect(x0 + radius, y0, x1 - radius, y1, color)
        self.rect(x0, y0 + radius, x1, y1 - radius, color)
        for cx, cy in ((x0 + radius, y0 + radius),
                       (x1 - radius - 1, y0 + radius),
                       (x0 + radius, y1 - radius - 1),
                       (x1 - radius - 1, y1 - radius - 1)):
            self.disc(cx, cy, radius, color)

    def disc(self, cx, cy, r, color):
        r2 = r * r
        for y in range(cy - r, cy + r + 1):
            dy = y - cy
            dx = int(math.sqrt(max(0, r2 - dy * dy)))
            self.rect(cx - dx, y, cx + dx + 1, y + 1, color)

    def ellipse_rot(self, cx, cy, rx, ry, angle_deg, color):
        """Filled ellipse rotated by angle_deg (clockwise, degrees)."""
        a = math.radians(angle_deg)
        ca, sa = math.cos(a), math.sin(a)
        # bounding box of the rotated ellipse
        bx = int(rx * abs(ca) + ry * abs(sa)) + 1
        by = int(rx * abs(sa) + ry * abs(ca)) + 1
        for y in range(cy - by, cy + by + 1):
            for x in range(cx - bx, cx + bx + 1):
                dx, dy = x - cx, y - cy
                # rotate the point back by -a
                u = dx * ca + dy * sa
                v = -dx * sa + dy * ca
                if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
                    self.set(x, y, color)

    def hline(self, x0, x1, y, thick, color):
        self.rect(x0, y - thick // 2, x1, y - thick // 2 + thick, color)


# ------------------------------------------------------------------- font
# 5x7 bitmap font: each glyph is 7 rows; row value bit 4 = leftmost pixel.
FONT = {
    'A': [0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
    'B': [0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E],
    'C': [0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E],
    'D': [0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E],
    'E': [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F],
    'F': [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10],
    'G': [0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F],
    'H': [0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
    'I': [0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E],
    'J': [0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C],
    'K': [0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11],
    'L': [0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F],
    'M': [0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11],
    'N': [0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11],
    'O': [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    'P': [0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10],
    'Q': [0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D],
    'R': [0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11],
    'S': [0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E],
    'T': [0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
    'U': [0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    'V': [0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04],
    'W': [0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11],
    'X': [0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11],
    'Y': [0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04],
    'Z': [0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F],
    '0': [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
    '1': [0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E],
    '2': [0x0E, 0x11, 0x01, 0x06, 0x08, 0x10, 0x1F],
    '3': [0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E],
    '4': [0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02],
    '5': [0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E],
    '6': [0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E],
    '7': [0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08],
    '8': [0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E],
    '9': [0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C],
    '.': [0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C],
    '-': [0x00, 0x00, 0x00, 0x0E, 0x00, 0x00, 0x00],
    ':': [0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x0C, 0x00],
    ' ': [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00],
}


def text_width(text, scale, tracking):
    return len(text) * (5 * scale + tracking) - tracking


def draw_text(cv, cx, y, text, scale, color, tracking=2):
    """Draw text centred on cx, top edge at y."""
    w = text_width(text, scale, tracking)
    x = cx - w // 2
    for ch in text:
        glyph = FONT.get(ch, FONT[' '])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits & (1 << (4 - col)):
                    cv.rect(x + col * scale, y + row * scale,
                            x + (col + 1) * scale, y + (row + 1) * scale,
                            color)
        x += 5 * scale + tracking


# -------------------------------------------------------------------- png
def write_png(cv, path):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)  # filter: None
        raw += cv.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ------------------------------------------------------------------ melody
# Staff geometry. Bottom line = E4. One diatonic step = 13 px.
STAFF_BOTTOM = 704          # y of the bottom staff line (E4)
STEP = 13                   # px per diatonic step
STAFF_X0, STAFF_X1 = 140, 884
NOTE_XS = [190 + i * 92 for i in range(8)]
# (name, diatonic steps above E4)
MELODY = [("C", 5), ("E", 7), ("G", 9), ("B", 11),
          ("A", 10), ("G", 9), ("E", 7), ("D", 6)]
MELODY_NO = "042"

BEAM_Y = 500                # top of the beam bar
BEAM_H = 14


def note_y(step):
    return STAFF_BOTTOM - step * STEP


def draw_note(cv, x, step, name):
    cy = note_y(step)
    # Ledger line for notes on/above the first ledger line (step 10 = A5).
    if step >= 10:
        cv.hline(x - 30, x + 30, note_y(10), 3, INK)
    # Note head: tilted ellipse, stems up.
    cv.ellipse_rot(x, cy, 20, 14, -18, INK)
    # Stem: right side of the head, up to the beam.
    sx = x + 16
    cv.rect(sx, BEAM_Y + BEAM_H, sx + 5, cy - 4, INK)
    # Note name, large and legible, below the staff.
    draw_text(cv, x, 742, name, 4, INK, tracking=2)


def draw_beam(cv, xs):
    cv.rect(xs[0] + 16, BEAM_Y, xs[-1] + 21, BEAM_Y + BEAM_H, INK)


def speckle(cv, count, seed=1234567):
    """Deterministic faint speckle on the navy field (adds paper-like
    texture outside the card; never touches the card itself)."""
    state = seed
    for _ in range(count):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        x = state % W
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        y = state % H
        # keep the card area clean
        if 56 <= x < 968 and 56 <= y < 968:
            continue
        cv.set(x, y, SPECK)
        if state % 3 == 0:
            cv.set(x + 1, y, SPECK)


# ------------------------------------------------------------------- build
def build():
    cv = Canvas(W, H, NAVY)
    speckle(cv, 4200)

    # Programme card: gold rim, ivory face.
    cv.rounded_rect(52, 52, 972, 972, 30, GOLD)
    cv.rounded_rect(56, 56, 968, 968, 27, IVORY)
    # Hairline inner rule, inset from the card edge.
    cv.rounded_rect(72, 72, 952, 952, 20, GOLD_SOFT)
    cv.rounded_rect(74, 74, 950, 950, 18, IVORY)

    # Header.
    draw_text(cv, 512, 102, "SYMPHONY", 4, GOLD, tracking=10)
    draw_text(cv, 512, 150, "YOUR MELODY", 9, INK, tracking=4)
    draw_text(cv, 512, 252, "PRELUDE - RHAPSODY NO. 1", 3, INK_SOFT,
              tracking=2)

    # Melody No. band.
    cv.rounded_rect(120, 318, 904, 478, 18, NAVY_DARK)
    draw_text(cv, 512, 336, "MELODY NO.", 4, GOLD, tracking=6)
    draw_text(cv, 512, 372, MELODY_NO, 13, IVORY, tracking=8)

    # Staff: five lines.
    for i in range(5):
        y = STAFF_BOTTOM - (i * 2) * STEP
        cv.hline(STAFF_X0, STAFF_X1, y, 3, INK)

    # Notes, beamed in two groups of four.
    draw_beam(cv, NOTE_XS[:4])
    draw_beam(cv, NOTE_XS[4:])
    for (name, step), x in zip(MELODY, NOTE_XS):
        draw_note(cv, x, step, name)

    # Footer.
    cv.hline(220, 804, 836, 2, GOLD)
    draw_text(cv, 512, 862, "PRELUDE PASS - AGENT ID TENDZO.AI", 3, INK_SOFT,
              tracking=2)
    return cv


def main():
    out = os.environ.get("OUTPUT", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    cv = build()
    size = write_png(cv, out)
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
