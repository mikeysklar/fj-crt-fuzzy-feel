# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
# SPDX-License-Identifier: MIT-0
"""Sparse static overlay and horizontal jitter for the CRT tube."""

import math
import random

import displayio

from crt.config import BAND, BANDS, CELL_H, TX, TY, TW, TH

TILE = 64
GRID_W = (TW + TILE) // TILE + 1  # one extra tile each way hides shift edges
GRID_H = (TH + TILE) // TILE + 1
SPECK_DENSITY = 0.035  # fraction of texture pixels lit


class Noise:
    def __init__(self):
        self._burst = 0.0
        self._forced = False
        self._phase = 0.0
        self.offsets = [0] * BANDS

        self._tex = displayio.Bitmap(TILE, TILE, 4)
        for i in range(TILE * TILE):
            if random.random() < SPECK_DENSITY:
                self._tex[i] = 1 + random.randint(0, 2)

        self._pal = displayio.Palette(4)
        self._pal.make_transparent(0)
        self._pal[1] = 0x202020
        self._pal[2] = 0x404040
        self._pal[3] = 0x686868

        self.group = displayio.Group()
        self._grid = displayio.TileGrid(
            self._tex,
            pixel_shader=self._pal,
            width=GRID_W,
            height=GRID_H,
            tile_width=TILE,
            tile_height=TILE,
            x=TX,
            y=TY,
        )
        self.group.append(self._grid)

    def set_profile(self, p):
        # Scale speck brightness by the profile's noise level.
        fg = p["fg"]
        bg = p["bg"]
        k = 0.4 + 0.6 * p["noise"]
        for idx, base in ((1, 0.25), (2, 0.45), (3, 0.7)):
            color = 0
            for shift in (16, 8, 0):
                low = (bg >> shift) & 0xFF
                high = (fg >> shift) & 0xFF
                color |= int(low + (high - low) * base * k) << shift
            self._pal[idx] = color

    def burst(self, seconds):
        """Lose sync now, at full strength whatever the profile."""
        self._forced = True
        if seconds > self._burst:
            self._burst = seconds

    def update(self, t, dt, p):
        offsets = self.offsets

        # Occasional bursts of sync loss, rarer when hsync is low.
        if self._burst <= 0.0 and random.random() < dt * 0.05 * p["hsync"]:
            self._burst = 0.3 + 0.4 * random.random()
        if self._burst > 0.0:
            self._burst -= dt
        self._phase += dt * 9.0

        amp = 0.0
        if self._burst > 0.0:
            amp = 3.5 * (1.0 if self._forced else p["hsync"])
        else:
            self._forced = False

        # Mostly 0; rare +/-1 jitter per text row, scaled by profile.
        jit = 0.03 * p["jitter"]
        shift = 0
        for i in range(BANDS):
            if i % (CELL_H // BAND) == 0:
                shift = 0
                if random.random() < jit:
                    shift = 1 if random.random() < 0.5 else -1
            v = shift
            if amp:
                v += int(round(amp * math.sin(i * 0.35 + self._phase)))
            offsets[i] = v

        # Static drifts to a new random position each update.
        # Shift only up/left so the grid always covers the tube's right/bottom edge.
        self._grid.x = TX - random.randint(0, TILE - 1)
        self._grid.y = TY - random.randint(0, TILE - 1)

        return offsets
