# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
# SPDX-License-Identifier: MIT-0
"""Phosphor persistence and bloom, done with whole-bitmap C calls."""

import math

import bitmaptools
import displayio

from .config import CELL_H, FX, ROWS, TH, TW

_L8 = displayio.Colorspace.L8
_SCREEN = bitmaptools.BlendMode.Screen
_NORMAL = bitmaptools.BlendMode.Normal
_FADE_MIN = 0.16  # seconds to fade to about 2 %
_FADE_MAX = 1.6
_LOSS_MIN = 0.03  # smaller fades round badly in 8 bits, so save them up


_BEAM = 0.12  # how much each dot bleeds sideways; more is softer and blurrier
_HALO = 0.6  # halo strength against the profile's bloom
_HW, _HH = TW // 2, 3 * CELL_H // 2  # half-size strip: the row and one row each side


class Phosphor:
    def __init__(self):
        self.raw = displayio.Bitmap(TW, TH, 256)  # plain glyphs, drawn by Terminal
        self.text = displayio.Bitmap(TW, TH, 256)  # what the beam draws: glyphs with glow
        self.phos = displayio.Bitmap(TW, TH, 256)  # what the tube shows
        self.scanlines = 0.0  # 0..1, baked in by bake_row
        self.ruled = False  # True: value 1 marks dark lines on a coloured background
        self._owed = 0.0  # time not yet faded
        self.fresh = 0  # one bit per text row to stamp into phos
        self._glyph = displayio.Bitmap(TW, CELL_H, 256)
        self._blur = displayio.Bitmap(TW, CELL_H, 256)
        self._tmp = displayio.Bitmap(TW, CELL_H, 256)
        self._rule = displayio.Bitmap(TW, CELL_H, 256)
        for i in range(1, CELL_H, 2):
            bitmaptools.fill_region(self._rule, 0, i, TW, i + 1, 1)
        # The halo is worked out at half size, where blurring is four times cheaper.
        self._strip = displayio.Bitmap(TW, 3 * CELL_H, 256)
        self._fat = displayio.Bitmap(TW, 3 * CELL_H, 256)
        self._half = displayio.Bitmap(_HW, _HH, 256)
        self._half_tmp = displayio.Bitmap(_HW, _HH, 256)

    def set_mask(self, mask):
        """Does nothing, kept for callers. Scanlines are baked by bake_row."""

    @staticmethod
    def _smear(bitmap, tmp, dx, dy, amount=0.5):
        """Blend `amount` of the bitmap moved by dx, dy back into it."""
        tmp.fill(0)
        w, h = bitmap.width, bitmap.height
        bitmaptools.blit(
            tmp, bitmap, max(dx, 0), max(dy, 0),
            x1=max(-dx, 0), y1=max(-dy, 0), x2=w - max(dx, 0), y2=h - max(dy, 0),
        )
        bitmaptools.alphablend(bitmap, bitmap, tmp, _L8, 1.0, amount, blendmode=_NORMAL)

    def _halo(self, row):
        """Soft glow for a text row, including what spills from the rows beside it."""
        strip, fat, half, half_tmp = self._strip, self._fat, self._half, self._half_tmp
        y = row * CELL_H
        top = max(0, y - CELL_H)
        bottom = min(TH, y + 2 * CELL_H)
        strip.fill(0)
        bitmaptools.blit(strip, self.raw, 0, top - (y - CELL_H), x1=0, y1=top, x2=TW, y2=bottom)
        # Thicken strokes to two pixels so halving the size cannot miss any.
        bitmaptools.blit(fat, strip, 0, 0)
        bitmaptools.blit(fat, strip, 1, 0, x1=0, y1=0, x2=TW - 1, y2=3 * CELL_H,
                         skip_source_index=0)
        bitmaptools.blit(fat, strip, 0, 1, x1=0, y1=0, x2=TW, y2=3 * CELL_H - 1,
                         skip_source_index=0)
        bitmaptools.rotozoom(half, fat, ox=0, oy=0, px=0, py=0, scale=0.5)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
            self._smear(half, half_tmp, dx, dy)
        # Spreading dims it; screen with itself roughly doubles it back.
        bitmaptools.alphablend(half, half, half, _L8, 1.0, 1.0, blendmode=_SCREEN)
        # Back to full size, middle third only, then soften the doubled pixels.
        blur = self._blur
        bitmaptools.rotozoom(blur, half, ox=0, oy=0, px=0, py=CELL_H // 2, scale=2.0)
        self._smear(blur, self._tmp, 1, 0)
        self._smear(blur, self._tmp, 0, 1)
        return blur

    def bake_row(self, row, bloom):
        """Build text row `row` from the plain glyphs in raw: glow, beam blur, scanlines."""
        self.fresh |= 1 << row
        if not FX["bloom"]:
            bloom = 0
        lines = min(self.scanlines, 1.0) if FX["scanlines"] else 0
        y = row * CELL_H
        text, glyph, tmp = self.text, self._glyph, self._tmp
        bitmaptools.blit(glyph, self.raw, 0, 0, x1=0, y1=y, x2=TW, y2=y + CELL_H)
        if bloom > 0:
            # The beam is round, not square: let each dot bleed into its neighbours.
            bitmaptools.blit(tmp, glyph, 0, 0)
            soft = self._fat  # spare, sized for three rows; only the top row is used here
            bitmaptools.blit(soft, glyph, 0, 0)
            bitmaptools.blit(tmp, glyph, 1, 0, x1=0, y1=0, x2=TW - 1, y2=CELL_H)
            bitmaptools.alphablend(glyph, glyph, tmp, _L8, 1.0, _BEAM, blendmode=_NORMAL)
            bitmaptools.blit(tmp, soft, 0, 0, x1=1, y1=0, x2=TW, y2=CELL_H)
            bitmaptools.alphablend(glyph, glyph, tmp, _L8, 1.0, _BEAM, blendmode=_NORMAL)
            halo = self._halo(row)
            self._scale(tmp, halo, min(bloom, 1.0) * _HALO)
            bitmaptools.alphablend(glyph, glyph, tmp, _L8, 1.0, 1.0, blendmode=_SCREEN)
        if lines > 0:
            # Faint: a 240-line picture cannot place the dark gap between real scan lines.
            self._scale(tmp, glyph, 1.0 - 0.25 * lines)
            for i in range(1, CELL_H, 2):
                bitmaptools.blit(glyph, tmp, 0, i, x1=0, y1=i, x2=TW, y2=i + 1)
        bitmaptools.blit(text, glyph, 0, y)

    def rule_row(self, row):
        """Put dark lines behind a finished text row."""
        if self.ruled:
            self.fresh |= 1 << row
            y = row * CELL_H
            tmp = self._tmp
            bitmaptools.blit(tmp, self._rule, 0, 0)
            bitmaptools.blit(
                tmp, self.text, 0, 0, x1=0, y1=y, x2=TW, y2=y + CELL_H, skip_source_index=0
            )
            bitmaptools.blit(self.text, tmp, 0, y)

    def _scale(self, dest, source, level):
        # Over black, a Normal blend is a plain multiply.
        dest.fill(0)
        bitmaptools.alphablend(dest, dest, source, _L8, 1.0, level, blendmode=_NORMAL)

    def step(self, dt, burnin):
        """Fade the old image toward the new one, then stamp the lit pixels at their own level."""
        text = self.text
        phos = self.phos
        if not FX["burnin"]:
            bitmaptools.blit(phos, text, 0, 0)
            return
        fade = _FADE_MIN + (_FADE_MAX - _FADE_MIN) * min(max(burnin, 0.0), 1.0)
        self._owed += max(dt, 0.0)
        loss = 1.0 - math.exp(-4.0 * self._owed / fade)
        if loss >= _LOSS_MIN:
            self._owed = 0.0
            bitmaptools.alphablend(phos, phos, text, _L8, 1.0, loss, blendmode=_NORMAL)
        # Rows that did not change keep their level through the fade.
        fresh, self.fresh = self.fresh, 0
        for row in range(ROWS):
            if fresh & (1 << row):
                y = row * CELL_H
                bitmaptools.blit(
                    phos, text, 0, y, x1=0, y1=y, x2=TW, y2=y + CELL_H, skip_source_index=0
                )

    def clear(self):
        self.raw.fill(0)
        self.text.fill(0)
        self.phos.fill(0)
