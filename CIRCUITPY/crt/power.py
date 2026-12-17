# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
# SPDX-License-Identifier: MIT-0
"""Power on, power off and degauss animations.

Draw order: Power.group goes above the tube and static, below the bezel.
Call update() after Noise.update(), which rewrites noise.offsets every frame;
the degauss wobble is added on top of it.
"""

import math

import displayio
import vectorio

from .config import BANDS, H, TH, TW, TX, TY, W

ON_TIME = 1.2
OFF_TIME = 1.1
DEGAUSS_TIME = 1.5

_IDLE, _ON, _OFF, _DEGAUSS = 0, 1, 2, 3
_DOT = 4
_STRIPES = (0x602080, 0x206040, 0x802040)


def _rect(color, width, height, x, y):
    palette = displayio.Palette(1)
    palette[0] = color
    return vectorio.Rectangle(pixel_shader=palette, width=width, height=height, x=x, y=y)


class Power:
    def __init__(self, root, scan, noise):
        # root and scan are part of the contract; the overlay needs neither.
        self._noise = noise
        half = H // 2
        self._top = _rect(0, W, half, 0, 0)
        self._bottom = _rect(0, W, half, 0, half)
        self._line = _rect(0xFFFFFF, _DOT, 2, (W - _DOT) // 2, half - 1)
        self._line.hidden = True
        self._stripes = tuple(_rect(c, TW, 3, TX, TY) for c in _STRIPES)
        self.group = displayio.Group()
        for stripe in self._stripes:
            stripe.hidden = True
            self.group.append(stripe)
        for shape in (self._top, self._bottom, self._line):
            self.group.append(shape)
        self._state = _IDLE
        self._start = 0.0
        self._gap = 0.0  # how far the shutters are open, 0..1
        self._gap_start = 0.0

    def _begin(self, state, t):
        self._state = state
        self._start = t
        for stripe in self._stripes:
            stripe.hidden = True

    def on(self, t):
        self._begin(_ON, t)

    def off(self, t):
        self._begin(_OFF, t)
        self._gap_start = self._gap  # it may be switched off while opening

    def degauss(self, t):
        self._begin(_DEGAUSS, t)

    def _open(self, f):
        """f = 0 shut (black) .. 1 fully open."""
        self._gap = f
        gap = int(H // 2 * f)
        self._top.y = -gap
        self._bottom.y = H // 2 + gap
        self._top.hidden = self._bottom.hidden = f >= 1

    def _beam(self, width, level):
        """White line, width in pixels and brightness 0..1."""
        visible = width > 0 and level > 0
        self._line.hidden = not visible
        if visible:
            self._line.width = width
            self._line.x = (W - width) // 2
            self._line.pixel_shader[0] = int(255 * level) * 0x010101

    def update(self, t):
        """Advance the running animation. True while one is running."""
        if self._state == _IDLE:
            return False
        age = t - self._start
        if self._state == _ON:
            self._update_on(age)
        elif self._state == _OFF:
            self._update_off(age)
        else:
            self._update_degauss(age)
        return self._state != _IDLE

    def _update_on(self, age):
        if age < 0.2:
            self._open(0)
            self._beam(_DOT, age / 0.2)
        elif age < 0.5:
            self._open(0)
            self._beam(int(_DOT + (TW - _DOT) * (age - 0.2) / 0.3), 1)
        elif age < ON_TIME:
            f = (age - 0.5) / (ON_TIME - 0.5)
            self._open(1 - (1 - f) ** 3)
            # Gone at once, not faded: fading to black shows on coloured screens.
            self._beam(TW, 1 if f < 0.08 else 0)
        else:
            self._open(1)
            self._beam(0, 0)
            self._state = _IDLE

    def _update_off(self, age):
        if age < 0.2:
            f = 1 - age / 0.2
            self._open(min(self._gap_start * f * f, 0.99))
            self._beam(TW, 1)
        elif age < 0.4:
            self._open(0)
            self._beam(int(TW - (TW - _DOT) * (age - 0.2) / 0.2), 1)
        elif age < OFF_TIME:
            self._open(0)
            self._beam(_DOT, 1 - (age - 0.4) / (OFF_TIME - 0.4))
        else:
            # Stay black until on().
            self._open(0)
            self._beam(0, 0)
            self._state = _IDLE

    def _update_degauss(self, age):
        if age >= DEGAUSS_TIME:
            for stripe in self._stripes:
                stripe.hidden = True
            self._state = _IDLE
            return
        fade = (1 - age / DEGAUSS_TIME) ** 2
        swing = 12 * fade
        offsets = self._noise.offsets
        for i in range(BANDS):
            offsets[i] += int(swing * math.sin(i * 0.35 + age * 40))
        for i, stripe in enumerate(self._stripes):
            stripe.hidden = fade < 0.3
            stripe.y = TY + int((age * (190 + 70 * i) + 60 * i) % (TH - 3))
