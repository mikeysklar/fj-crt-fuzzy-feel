# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
# SPDX-License-Identifier: MIT-0
"""Monitor bezel, curved tube outline and a faint edge glint, drawn over the tube."""

import bitmaptools
import displayio

from .config import BAND, BANDS, H, TH, W

# Palette slots. Four-sided parts use slot + 0 top, 1 left, 2 right, 3 bottom.
CLEAR = 0
FACE = 1
LIP = 5
RIM_LIGHT = 9
RIM_DARK = 10
EDGE_LIGHT = 11
EDGE_DARK = 12
SHADOW = 13
GLINT = 14

EDGE = 20  # px strip on each side that holds the whole bezel
DEFAULT_FRAME = 0x8C8474

# Brightness of each side: light comes from the top left.
FACE_SHADE = (1.15, 1.0, 0.72, 0.58)
# The lip slopes toward the glass, so its lighting is reversed.
LIP_SHADE = (0.22, 0.30, 0.50, 0.62)

FACE_SIDES = (FACE, FACE + 1, FACE + 2, FACE + 3)
LIP_SIDES = (LIP, LIP + 1, LIP + 2, LIP + 3)
EDGE_SIDES = (EDGE_LIGHT, EDGE_LIGHT, EDGE_DARK, EDGE_DARK)
RIM_SIDES = (RIM_DARK, RIM_DARK, RIM_LIGHT, RIM_LIGHT)

# Nested outlines, outside in:
# (half width, half height, side bulge, top bulge, corner power, colours)
LAYERS = (
    (160, 120, 0, 0, 60, EDGE_SIDES),
    (159, 119, 0, 0, 60, FACE_SIDES),
    (156, 117, 2, 2, 24, RIM_SIDES),
    (155, 116, 2, 2, 24, LIP_SIDES),
    (152, 114, 3, 2, 22, (SHADOW,) * 4),
    (151, 113, 3, 2, 22, (CLEAR,) * 4),
)


def _mix(a, b, f):
    """Blend two 0xRRGGBB colours, f = share of b."""
    out = 0
    for shift in (16, 8, 0):
        ca = (a >> shift) & 255
        cb = (b >> shift) & 255
        out |= int(ca + (cb - ca) * f) << shift
    return out


def _shade(color, f):
    """Scale brightness; above 1.0 goes toward white."""
    if f > 1:
        return _mix(color, 0xFFFFFF, f - 1)
    return _mix(0, color, f)


def _half_width(dy, layer):
    """Half the open width of a layer, dy rows from the centre. 0 if closed."""
    a0, b0, bulge_x, bulge_y, power, _ = layer
    a = a0 - bulge_x * (dy / b0) ** 2
    lo, hi = 0.0, a
    for _ in range(8):
        x = (lo + hi) / 2
        b = b0 - bulge_y * (x / a0) ** 2
        if (x / a) ** power + (dy / b) ** power <= 1:
            lo = x
        else:
            hi = x
    return int(lo + 0.5)


class Glass:
    def __init__(self):
        self._bitmap = displayio.Bitmap(W, H, 16)
        self._palette = displayio.Palette(16)
        self._palette.make_transparent(CLEAR)
        self._draw_bezel()
        self._draw_glint()
        self.group = displayio.Group()
        # Four edge strips, so the open tube costs nothing to composite.
        for width, height, tile, x, y in (
            (W, EDGE, 0, 0, 0),
            (W, EDGE, H // EDGE - 1, 0, H - EDGE),
            (EDGE, H, 0, 0, 0),
            (EDGE, H, W // EDGE - 1, W - EDGE, 0),
        ):
            self.group.append(
                displayio.TileGrid(
                    self._bitmap,
                    pixel_shader=self._palette,
                    tile_width=width,
                    tile_height=height,
                    default_tile=tile,
                    x=x,
                    y=y,
                )
            )

        half = TH / 2
        self.curve = tuple(
            int(3.6 * abs((i * BAND + BAND / 2 - half) / half) ** 4 + 0.5) for i in range(BANDS)
        )
        self.set_profile({})

    def _span(self, x1, x2, y, color):
        if x2 > x1:
            bitmaptools.fill_region(self._bitmap, x1, y, x2, y + 1, color)

    def _draw_bezel(self):
        cx = W // 2
        self._bitmap.fill(SHADOW)
        for layer in LAYERS:
            top, left, right, bottom = layer[5]
            for m in range(H // 2):
                half = _half_width(H / 2 - m - 0.5, layer)
                if not half:
                    continue
                x1, x2 = cx - half, cx + half
                # Mitred corners: the sides take over past the 45 degree line.
                for y, middle in ((m, top), (H - 1 - m, bottom)):
                    self._span(x1, min(m, x2), y, left)
                    self._span(max(x1, m), min(x2, W - m), y, middle)
                    self._span(max(x1, W - m), x2, y, right)

    def _draw_glint(self):
        bitmap = self._bitmap
        opening = LAYERS[-1]
        # Thin reflection just inside the left edge of the glass.
        for y in range(22, 92):
            x = W // 2 - _half_width(H / 2 - y - 0.5, opening) + 1
            bitmap[x, y] = GLINT

    def set_profile(self, p):
        """Recolour from the profile's frame, fg and bg. No redraw."""
        frame = p.get("frame", DEFAULT_FRAME)
        fg = p.get("fg", 0xFFFFFF)
        bg = p.get("bg", 0)
        pal = self._palette
        for i in range(4):
            pal[FACE + i] = _shade(frame, FACE_SHADE[i])
            # The lip picks up a little light from the phosphor.
            pal[LIP + i] = _mix(_shade(frame, LIP_SHADE[i]), fg, 0.10)
        pal[RIM_LIGHT] = _shade(frame, 1.25)
        pal[RIM_DARK] = _shade(frame, 0.42)
        pal[EDGE_LIGHT] = _shade(frame, 1.45)
        pal[EDGE_DARK] = _shade(frame, 0.35)
        pal[SHADOW] = _shade(bg, 0.25)
        pal[GLINT] = _mix(bg, 0xC8D8FF, 0.16)
