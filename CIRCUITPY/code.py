# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
# SPDX-License-Identifier: MIT-0
"""CRT terminal demo for the Adafruit Fruit Jam.

Button 1: next monitor. Button 2: degauss. Button 3: power.
Type on a USB keyboard or the serial console to take over the screen.
"""

import gc
import sys
import time

import board
import displayio
import supervisor
import vectorio


def make_display():
    """320x240 over DVI, or the board's own display when there is no DVI."""
    try:
        import picodvi
        from framebufferio import FramebufferDisplay

        pins = {
            "clk_dp": board.CKP,
            "clk_dn": board.CKN,
            "red_dp": board.D0P,
            "red_dn": board.D0N,
            "green_dp": board.D1P,
            "green_dn": board.D1N,
            "blue_dp": board.D2P,
            "blue_dn": board.D2N,
        }
    except (ImportError, AttributeError):
        board.DISPLAY.auto_refresh = False
        return board.DISPLAY
    displayio.release_displays()
    framebuffer = picodvi.Framebuffer(320, 240, color_depth=16, **pins)
    screen = FramebufferDisplay(framebuffer, auto_refresh=False)
    try:
        supervisor.runtime.display = screen  # keeps errors visible after code.py ends
    except AttributeError:
        pass
    return screen


# The framebuffer needs internal SRAM, so it comes before everything else.
display = make_display()

# pylint: disable=wrong-import-position
from crt.config import FX, H, W
from crt.glass import Glass
from crt.noise import Noise
from crt.phosphor import Phosphor
from crt.power import Power
from crt.profiles import PROFILES
from crt.scan import Scan
from crt.show import Show, Sound
from crt.terminal import Terminal

TICKS_MASK = (1 << 29) - 1  # supervisor.ticks_ms() wraps here
IDLE_TIME = 15  # seconds without a key before the show returns
REPORT_TIME = 5000  # ms between fps reports
MAX_STEP = 0.25  # longest time step after a stall, in seconds
KEYS_PER_FRAME = 32
LIT_AFTER = 0.6  # seconds after power on when the picture reaches the glare
PROMPT = "% "
CLEAR = "\x1b[0m\x1b[2J\x1b[H"

RUNNING, CLOSING, DARK = 0, 1, 2


def make_buttons():
    try:
        import keypad

        return keypad.Keys(
            (board.BUTTON1, board.BUTTON2, board.BUTTON3), value_when_pressed=False, pull=True
        )
    except (ImportError, AttributeError, ValueError):
        return None


class Demo:
    def __init__(self):
        self.phosphor = Phosphor()
        self.terminal = Terminal(self.phosphor)
        self.scan = Scan(self.phosphor)
        self.noise = Noise()
        self.glass = Glass() if FX["glass"] else None
        self.sound = Sound()
        self.show = Show(self.terminal, self.sound)
        self.buttons = make_buttons()

        # Shows wherever the picture does not reach the bezel.
        self.backdrop = displayio.Palette(1)
        root = displayio.Group()
        self.power = Power(root, self.scan, self.noise)
        root.append(vectorio.Rectangle(pixel_shader=self.backdrop, width=W, height=H, x=0, y=0))
        root.append(self.scan.group)
        root.append(self.noise.group)
        root.append(self.power.group)
        if self.glass:
            root.append(self.glass.group)
        display.root_group = root

        self.index = 0
        self.profile = None
        self.state = DARK
        self.stay_off = False
        self.lit = False
        self.busy = False  # a power or degauss animation is running
        self.typing = False
        self.typed_at = 0.0
        self.typed = 0  # characters since the prompt
        self.escape = ""
        self.loaded = False  # a monitor was set up since the last frame
        self.t = 0.0  # seconds since this monitor was switched on
        self.switch_on()

    def load_profile(self):
        """Dress the tube as PROFILES[index]. Slow, so only while it is dark."""
        p = dict(PROFILES[self.index])
        # The other switches are checked inside the modules.
        for name in ("noise", "jitter", "hsync"):
            if not FX[name]:
                p[name] = 0
        self.profile = p
        self.scan.set_profile(p)
        self.backdrop[0] = self.scan.edge
        self.light_glass(False)
        self.noise.set_profile(p)
        self.noise.group.hidden = not p["noise"]
        self.terminal.clear()
        self.phosphor.clear()
        self.terminal.set_bloom(p["bloom"])  # also bakes the new scanlines
        gc.collect()

    def light_glass(self, lit):
        """Tint the glare with the picture's background, or black when it is off."""
        self.lit = lit
        if self.glass:
            p = self.profile
            self.glass.set_profile(p if lit else {"frame": p["frame"], "fg": p["fg"], "bg": 0})

    def switch_on(self):
        self.load_profile()
        self.t = 0.0  # restarting the clock keeps float time precise
        self.state = RUNNING
        self.stay_off = False
        self.typing = False
        self.sound.thunk()
        self.sound.hum(True)
        self.power.on(self.t)
        self.busy = True  # so a queued button cannot replace the opening
        self.loaded = True
        self.show.start(self.profile)

    def switch_off(self):
        self.state = CLOSING
        self.light_glass(False)
        self.sound.hum(False)
        self.sound.thunk()
        self.power.off(self.t)

    def next_profile(self):
        self.index = (self.index + 1) % len(PROFILES)
        self.stay_off = False
        if self.state == RUNNING:
            self.switch_off()

    def degauss(self):
        # Never cut a power animation short: it would leave the shutters half open.
        if self.state == RUNNING and not self.busy:
            self.sound.thunk()
            self.power.degauss(self.t)

    def toggle_power(self):
        if self.state == RUNNING:
            self.stay_off = True
            self.switch_off()
        else:
            self.stay_off = not self.stay_off

    def read_buttons(self):
        event = self.buttons.events.get() if self.buttons else None
        if event and event.pressed:
            (self.next_profile, self.degauss, self.toggle_power)[event.key_number]()

    def read_keyboard(self):
        for _ in range(KEYS_PER_FRAME):
            if not supervisor.runtime.serial_bytes_available:
                break
            try:
                key = sys.stdin.read(1)
            except UnicodeError:  # line noise on the serial port
                continue
            if self.state == RUNNING:
                self.key_pressed(key)

    def key_pressed(self, key):
        # Arrow and function keys arrive as ESC [ ... letter or ESC O letter: ignore them.
        if key == "\x1b":
            self.escape = key
            return
        if self.escape == "\x1b":
            self.escape = key if key in "[O" else ""
            if self.escape:
                return
        elif self.escape:
            if key.isalpha() or key == "~":
                self.escape = ""
            return
        if not self.typing:
            self.typing = True
            self.typed = 0
            self.terminal.write(CLEAR + PROMPT)
        self.typed_at = self.t
        self.sound.click()
        if key in ("\x7f", "\b"):
            if self.typed:  # never erase the prompt
                self.typed -= 1
                self.terminal.write("\b \b")
        elif key == "\n":  # stdin turns Enter's \r into \n
            self.typed = 0
            self.terminal.write("\r\n" + PROMPT)
        elif key >= " ":
            self.typed += 1
            self.terminal.write(key)

    def run_show(self):
        if self.typing:
            if self.t - self.typed_at < IDLE_TIME:
                return
            self.typing = False
            self.show.start(self.profile)
        event = self.show.update(self.t)
        if event == "next":
            self.next_profile()
        elif event == "degauss":
            self.degauss()
        elif event == "bell":
            self.sound.bell()
        elif event == "glitch":
            self.sound.thunk()
            if FX["hsync"]:
                self.noise.burst(0.8)

    def frame(self, dt):
        """Advance everything by dt seconds and draw."""
        if self.loaded:
            dt = 0  # do not count the time spent loading
            self.loaded = False
        self.t += dt
        t = self.t
        p = self.profile
        self.read_buttons()
        self.read_keyboard()
        if self.state == DARK:
            if self.stay_off:
                time.sleep(0.02)
                return
            self.switch_on()
            return
        if self.state == RUNNING:
            if not self.lit and t > LIT_AFTER:
                self.light_glass(True)
            self.run_show()
        self.terminal.cursor_update(t)
        self.terminal.flush()
        self.phosphor.step(dt, p["burnin"])
        offsets = self.noise.update(t, dt, p)
        self.busy = self.power.update(t)  # adds the degauss wobble to offsets
        self.scan.update(t, p, offsets)
        # Without a target rate, refresh() always draws and never skips.
        display.refresh()
        if self.state == CLOSING and not self.busy:
            self.state = DARK


demo = Demo()
gc.collect()
print("CRT demo ready,", gc.mem_free(), "bytes free")

last = reported = supervisor.ticks_ms()
frames = 0
while True:
    now = supervisor.ticks_ms()
    step = ((now - last) & TICKS_MASK) / 1000
    last = now
    demo.frame(min(step, MAX_STEP))
    frames += 1
    elapsed = (now - reported) & TICKS_MASK
    if elapsed >= REPORT_TIME:
        print("%.1f fps, %s" % (frames * 1000 / elapsed, demo.profile["name"]))
        reported = now
        frames = 0
