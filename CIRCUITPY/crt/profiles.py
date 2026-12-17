# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
# SPDX-License-Identifier: MIT-0
"""Screen looks: phosphor colour, effect strengths (0..1) and the session each one runs."""


def _profile(name, session, colors, levels):
    fg, bg, frame = colors
    p = {"name": name, "session": session, "fg": fg, "bg": bg, "frame": frame}
    keys = ("bloom", "burnin", "flicker", "glowline", "noise", "jitter", "hsync", "curve",
            "scanlines")
    for key, value in zip(keys, levels):
        p[key] = value
    return p


# Flat glass, no static, no sync faults: only what a working tube does.
# Levels: bloom burnin flicker glowline noise jitter hsync curve scanlines
PROFILES = (
    # The PC's own VGA monitor: LILO, then Slackware or MS-DOS.
    _profile("PC VGA", "pc", (0xC8CCD0, 0x000000, 0xB8B0A0),
             (0.45, 0.2, 0.06, 0.15, 0.0, 0.05, 0.0, 0.0, 0.4)),
    # P4 white, short persistence.
    _profile("DEC VT100", "mail", (0xDCE6FF, 0x000000, 0x8C8C88),
             (0.45, 0.25, 0.1, 0.2, 0.0, 0.08, 0.0, 0.0, 0.45)),
    # P3 amber.
    _profile("DEC VT220", "code", (0xFFB000, 0x000000, 0x8C8474),
             (0.55, 0.4, 0.08, 0.2, 0.0, 0.08, 0.0, 0.0, 0.5)),
    # P31 green.
    _profile("TeleVideo 925", "irix", (0x48FF70, 0x000000, 0x9A9A90),
             (0.45, 0.45, 0.08, 0.2, 0.0, 0.06, 0.0, 0.0, 0.5)),
    # P1 green, long persistence: moving things leave trails.
    _profile("Lear Siegler ADM-3A", "rogue", (0x41FF00, 0x000000, 0x9A9A90),
             (0.5, 0.7, 0.12, 0.25, 0.0, 0.1, 0.0, 0.0, 0.55)),
    # P3 amber.
    _profile("Qume QVT-102", "solaris", (0xFFA000, 0x000000, 0x8C8474),
             (0.5, 0.4, 0.08, 0.2, 0.0, 0.06, 0.0, 0.0, 0.5)),
    # P31 green.
    _profile("Wyse 50", "admin", (0x5CFF7A, 0x000000, 0x70747C),
             (0.45, 0.5, 0.08, 0.2, 0.0, 0.06, 0.0, 0.0, 0.5)),
)


def ramp(fg, bg, n=256):
    """Return n colours from bg up to fg, easing toward white in the top 15%."""
    knee = 0.85
    out = []
    for i in range(n):
        f = i / (n - 1)
        if f <= knee:
            a, b, mix = bg, fg, f / knee
        else:
            a, b, mix = fg, 0xFFFFFF, (f - knee) / (1 - knee) * 0.4
        color = 0
        for shift in (16, 8, 0):
            low = (a >> shift) & 255
            color |= int(low + (((b >> shift) & 255) - low) * mix) << shift
        out.append(color)
    return tuple(out)
