# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
# SPDX-License-Identifier: MIT-0
"""Shows the phosphor bitmap as 54 bands, with flicker, glow line and vignette."""

import math
import random

import displayio

from .config import BAND, BANDS, CELL_H, FX, ROWS, TW, TX, TY
from .profiles import ramp

# Brightness of each palette level. BASE is the normal picture.
GAINS = (0.70, 0.76, 0.82, 0.88, 0.94, 1.0, 1.03, 1.06, 1.09, 1.12)
# Part of the fg colour added to the background, so the glow line shows on black.
LIFTS = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.012, 0.025, 0.04, 0.055)
LEVELS = len(GAINS)
BASE = 5

GLOW_PERIOD = 6.0  # seconds for the glow line to cross the tube
GLOW_HALF = 8  # bands on each side of its centre
FLICKER_STEP = 0.05  # seconds between flicker changes
CURVE_MAX = 4  # px


class Scan:
    def __init__(self, phosphor):
        self.group = displayio.Group(x=TX, y=TY)
        self._phosphor = phosphor
        self._pals = [displayio.Palette(256) for _ in range(LEVELS)]
        self._bands = []
        for i in range(BANDS):
            band = displayio.TileGrid(
                phosphor.phos,
                pixel_shader=self._pals[BASE],
                tile_width=TW,
                tile_height=BAND,
                default_tile=i,
                y=i * BAND,
            )
            self._bands.append(band)
            self.group.append(band)
        self._level = [BASE] * BANDS
        self._x = [0] * BANDS
        self._curve = [0] * BANDS
        # Static dimming toward the top and bottom edge.
        self._vignette = bytearray(BANDS)
        for i in range(BANDS):
            edge = min(i, BANDS - 1 - i)
            self._vignette[i] = max(0, 4 - edge // 2) if FX["vignette"] else 0
        self._flick = 0
        self._flick_at = 0

    def set_profile(self, p):
        # Phosphor bakes the scanlines; call Terminal.set_bloom() after this.
        self._phosphor.scanlines = p["scanlines"] if FX["scanlines"] else 0

        fg = p["fg"]
        colors = ramp(fg, p["bg"])
        fr, fgr, fb = fg >> 16, (fg >> 8) & 255, fg & 255
        for n in range(LEVELS):
            pal = self._pals[n]
            gain = int(GAINS[n] * 256)
            lift = int(LIFTS[n] * 256)
            r0, g0, b0 = fr * lift, fgr * lift, fb * lift
            for i in range(256):
                c = colors[i]
                r = ((c >> 16) * gain + r0) >> 8
                g = (((c >> 8) & 255) * gain + g0) >> 8
                b = ((c & 255) * gain + b0) >> 8
                if r > 255:
                    r = 255
                if g > 255:
                    g = 255
                if b > 255:
                    b = 255
                pal[i] = r << 16 | g << 8 | b

            # Equal 5-bit steps, or RGB565 rounding turns the background purple.
            pal[0] &= 0xF8F8F8
        # On a coloured background the scanlines show between the letters too.
        lines = self._phosphor.scanlines
        self._phosphor.ruled = bool(p["bg"] and lines)
        if self._phosphor.ruled:
            for pal in self._pals:
                c = pal[0]
                dark = 0
                for shift in (16, 8, 0):
                    dark |= int(((c >> shift) & 255) * (1 - 0.4 * lines)) << shift
                pal[1] = dark

        self.edge = self._pals[BASE - 3][0]  # background near the rim

        # Rows near the top and bottom lean right, like the edge of a curved tube.
        depth = p["curve"] * CURVE_MAX
        mid = (ROWS - 1) / 2
        for i in range(BANDS):
            # One shift per text row, so letters are never sheared.
            d = (i * BAND // CELL_H - mid) / mid
            self._curve[i] = int(depth * d * d + 0.5)

    def update(self, t, p, offsets):
        if FX["flicker"]:
            if not 0 <= t - self._flick_at < FLICKER_STEP:
                self._flick_at = t
                self._flick = -1 if random.random() < p["flicker"] * 0.5 else 0
        else:
            self._flick = 0

        glow = p["glowline"] if FX["glowline"] else 0
        # In 1/16 bands, integers to avoid allocation. Starts and ends off the tube.
        centre = int((t % GLOW_PERIOD) / GLOW_PERIOD * (BANDS + 2 * GLOW_HALF) * 16)
        centre -= GLOW_HALF * 16
        peak = min(math.ceil(glow * 8), LEVELS - 1 - BASE)

        flick = self._flick
        pals = self._pals
        levels = self._level
        xs = self._x
        curve = self._curve
        vignette = self._vignette
        bands = self._bands
        for i in range(BANDS):
            level = BASE + flick - vignette[i]
            if peak:
                d = abs(i * 16 - centre)
                if d < GLOW_HALF * 16:
                    level += peak - peak * d // (GLOW_HALF * 16)
            if level != levels[i]:
                levels[i] = level
                bands[i].pixel_shader = pals[level]
            x = offsets[i] + curve[i]
            if x != xs[i]:
                xs[i] = x
                bands[i].x = x
