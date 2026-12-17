# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
# SPDX-License-Identifier: MIT-0
"""Screen geometry and effect switches for the CRT demo."""

W, H = 320, 240
CELL_W, CELL_H = 6, 12
COLS, ROWS = 53, 20
TW, TH = COLS * CELL_W, ROWS * CELL_H  # 318 x 240: the whole screen, no bezel
TX, TY = (W - TW) // 2, (H - TH) // 2
BAND = 4
BANDS = TH // BAND

# Turn effects off here to gain speed.
FX = {
    "bloom": True,
    "burnin": True,
    "scanlines": True,
    "flicker": True,
    "glowline": True,
    "noise": False,  # static specks
    "jitter": True,
    "hsync": True,
    "glass": False,  # drawn bezel and glare
    "vignette": False,  # darker top and bottom rows
    "sound": True,
}
