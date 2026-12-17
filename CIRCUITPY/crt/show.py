# SPDX-FileCopyrightText: 2026 Mikey Sklar for Adafruit Industries
# SPDX-License-Identifier: MIT-0
"""A PC and six serial terminals around a Slackware box in 1993, and the sounds they make."""

import array
import math
import random
import time

from .config import COLS, FX, ROWS

CHARS_PER_UPDATE = 90  # most characters drawn by one Show.update()
CHUNK_TIME = 0.05  # output arrives in pieces this many seconds apart

CLS = "\x1b[0m\x1b[2J\x1b[H"

# Keys a hurried finger hits instead.
NEIGHBOURS = {
    "a": "s", "c": "v", "d": "f", "e": "r", "g": "h", "i": "o", "l": "k",
    "m": "n", "n": "b", "o": "p", "r": "t", "s": "a", "t": "y", "u": "i",
}

# Characters per second for each session's line speed.
BAUD = {"pc": 100000, "mail": 960, "code": 960, "rogue": 120, "admin": 1920, "irix": 1920,
        "solaris": 960}


def at(row, col):
    """Cursor to row, col, counted from 1."""
    return "\x1b[%d;%dH" % (row, col)


# --- The PC on the desk: VGA console, LILO, Slackware or MS-DOS ---

POST = """AMIBIOS (C)1992 American Megatrends Inc.
486DX2-66 CPU
"""
POST_AFTER = """

Primary Master  : WDC AC2340H   325MB
Floppy Drive A: : 1.44 MB 3 1/2"

"""
KERNEL = (
    # (text, pause after it)
    ("Loading linux..........", 1.2),
    ("Uncompressing Linux...done.", 0.5),
    ("Now booting the kernel", 0.6),
    ("Console: colour EGA+ 80x25, 1 virtual console", 0.15),
    ("Serial driver version 3.96 with no options", 0.1),
    ("tty00 at 0x03f8 (irq = 4) is a 16550A", 0.1),
    ("tty01 at 0x02f8 (irq = 3) is a 16550A", 0.1),
    ("lp_init: lp1 exists (0), using polling driver", 0.3),
    ("Calibrating delay loop.. ok - 33.28 BogoMips", 1.0),
    ("Memory: 7404k/8192k available", 0.2),
    ("Floppy drive(s): fd0 is 1.44M", 0.2),
    ("FDC 0 is a 8272A", 0.2),
    ("hda: WDC AC2340H, 325MB w/64KB Cache, CHS=1010/12/55", 0.8),
    ("Partition check:", 0.2),
    ("  hda: hda1 hda2 hda3", 0.6),
    ("VFS: Mounted root (ext2 filesystem) readonly.", 0.4),
    ("Adding Swap: 8188k swap-space", 0.5),
    ("Checking file systems:", 0.2),
    ("/dev/hda2: clean, 11473/86016 files", 1.4),
    ("Remounting root device with read-write enabled.", 0.3),
    ("Mounting local file systems.", 0.3),
    ("Starting daemons: syslogd klogd inetd lpd sendmail", 1.2),
)
ISSUE = "\nWelcome to Linux 0.99pl13.\n\ndarkstar login: "
CONSOLE_MOTD = """Last login: Wed Dec 15 23:10:52 on tty1.
Linux 0.99pl13. (Posix).

Everything should be built top-down, except the
first time.
"""
UNAME = "Linux darkstar 0.99.13 #1 Tue Sep 21 1993 i486"
DF = """Filesystem     1024-blocks  Used Available Capacity
/dev/hda2         343344  254781    88563     74%
/dev/hda3         102800   61322    41478     60%"""
SHUTDOWN = """
Broadcast message from root (tty1)
Thu Dec 16 09:31:04 1993...

The system is going down for reboot NOW !!
Sending all processes the TERM signal...
Sending all processes the KILL signal...
Turning off swap
Unmounting file systems.
Rebooting..."""

DOS_START = """Loading dos

Starting MS-DOS...

HIMEM is testing extended memory...done.

"""
DOS_DIR = """
 Volume in drive C is MS-DOS_6
 Volume Serial Number is 1A2B-3C4D
 Directory of C:\\

DOS          <DIR>     12-02-93   9:14a
WINDOWS      <DIR>     12-02-93   9:40a
GAMES        <DIR>     12-03-93   7:12p
LINUX        <DIR>     12-10-93  11:02p
COMMAND  COM     52925 03-10-93   6:00a
AUTOEXEC BAT       128 12-10-93  11:20p
CONFIG   SYS       146 12-10-93  11:18p
        7 file(s)          53199 bytes
                         41287680 bytes free
"""
AUTOEXEC = """@ECHO OFF
PROMPT $P$G
PATH C:\\DOS;C:\\WINDOWS
SET TEMP=C:\\DOS
LH C:\\DOS\\SMARTDRV.EXE
LH C:\\DOS\\MOUSE.COM
"""
MEM = """
Memory Type      Total  =  Used  +  Free
---------------  -----    -----    -----
Conventional      640K      86K     554K
Upper             155K      41K     114K
Extended (XMS)   7168K    2112K    5056K
---------------  -----    -----    -----
Total memory     7963K    2239K    5724K

Largest executable program size  554K (567,200 bytes)
MS-DOS is resident in the high memory area.
"""
GAMES_DIR = """
 Volume in drive C is MS-DOS_6
 Directory of C:\\GAMES

[.]          [..]         DOOM.EXE     DOOM1.WAD
[KEEN4]      [WOLF3D]     [PRINCE]     [SIMCITY]
        8 file(s)    2938264 bytes
                     41287680 bytes free
"""

# --- Serial terminals on the same Slackware box ---

LAST = "Last login: Wed Dec 15 22:41:07 on ttyS%d.\nLinux 0.99pl13. (Posix).\n\n"
MAIL_MOTD = LAST % 1 + """Beware of bugs in the above code; I have only
proved it correct, not tried it.
                -- Donald Knuth

You have new mail.
"""
WHO = """root     tty1     Dec 16 08:02
lisa     ttyS0    Dec 16 08:47
dave     ttyS2    Dec 16 09:01
kim      ttyS1    Dec 16 09:14"""
MAIL = """Mail version 5.5 6/1/90.  Type ? for help.
"/usr/spool/mail/kim": 2 messages 1 new
    1 lisa   Fri Dec 10 16:20  14/402 "lunch"
>N  2 dave   Thu Dec 16 08:58  11/318 "disk"
"""
MESSAGE = """Message  2:
From dave Thu Dec 16 08:58:13 1993
To: kim
Subject: disk

/usr is at 97% again. Somebody has a 4 MB core
file sitting in their home directory.

It isn't mine.

dave
"""
LS_L = """total 4126
drwxr-xr-x  2 kim users    1024 Dec  1 11:30 bin
-rw-------  1 kim users 4194304 Dec 15 23:58 core
-rw-r--r--  1 kim users    1043 Dec 15 17:02 Makefile
-rwxr-xr-x  1 kim users   24576 Dec 15 17:02 wc
-rw-r--r--  1 kim users    2207 Dec 15 17:01 wc.c"""

CODE_MOTD = LAST % 0 + """UNIX is user friendly. It's just picky about
who its friends are.
"""
HELLO_C = (
    "#include <stdio.h>",
    "",
    "main(argc, argv)",
    "int argc;",
    "char **argv;",
    "{",
    "        int n;",
    "",
    "        n = argc > 1 ? atoi(argv[1]) : 10;",
    "        while (n--)",
    '                printf("hello, world\\n");',
    "}",
)
EDIT_ROW = 9  # the line with the count on it

ROGUE_MOTD = LAST % 2 + """A day without sunshine is like night.
"""
GAMES = """adventure    canfield     hangman      rogue
arithmetic   fortune      mille        snake
backgammon   hack         monop        trek"""
ROOM = (4, 12, 26, 8)  # top row, left column, width, height
# Moves: h j k l and the diagonals y u b n.
STEPS = {
    "h": (0, -1), "j": (1, 0), "k": (-1, 0), "l": (0, 1),
    "y": (-1, -1), "u": (-1, 1), "b": (1, -1), "n": (1, 1),
}
ROGUE_PATH = "jjjnl" + "uuu" + "lllllllllll" + "nnjj"

ADMIN_MOTD = LAST % 3 + """The more things change, the more they stay
insane.
"""
FREE = """        total   used   free  shared buffers
Mem:     7404   5212   2192    1696     964
Swap:    8188      0   8188"""
CAL = """   December 1993
Su Mo Tu We Th Fr Sa
          1  2  3  4
 5  6  7  8  9 10 11
12 13 14 15 16 17 18
19 20 21 22 23 24 25
26 27 28 29 30 31
"""
PS = """  PID TTY STAT  TIME COMMAND
   64 S3  S     0:00 -bash
   97 S3  R     0:00 ps"""


# --- Over the network from darkstar: an SGI Indy and a SPARCstation ---

IRIX_MOTD = LAST % 4 + """Never trust a computer you can't throw out a
window.
"""
TELNET_INDY = """Trying 192.9.200.7...
Connected to indy.
Escape character is '^]'.


IRIX (indy)

login: """
INDY_MOTD = """Last login: Wed Dec 15 18:20:31 from darkstar
IRIX Release 5.1 IP22 indy
Copyright 1987-1993 Silicon Graphics, Inc.
All Rights Reserved.
"""
HINV = """1 100 MHZ IP22 Processor
FPU: MIPS R4010 Floating Point Chip Revision: 0.0
CPU: MIPS R4000 Processor Chip Revision: 3.0
On-board serial ports: 2
On-board bi-directional parallel port
Data cache size: 8 Kbytes
Instruction cache size: 8 Kbytes
Secondary unified cache size: 1 Mbyte
Main memory size: 64 Mbytes
Integral Ethernet: ec0, version 1
Integral SCSI controller 0: Version WD33C93B
  Disk drive: unit 1 on SCSI controller 0
Graphics board: Indy 24-bit
Vino video: unit 0, revision 0, IndyCam connected"""

SUN_MOTD = LAST % 5 + """Weinberg's Second Law: If builders built
buildings the way programmers write programs,
the first woodpecker to come along would
destroy civilization.
"""
SUN_LOGIN = """Last login: Tue Dec 14 17:52:08 from darkstar
Sun Microsystems Inc.   SunOS 5.3   Generic Sep 1993
"""
PSRINFO = """Status of processor 0 as of: 12/16/93 09:40:12
  Processor has been on-line since 12/02/93 08:14:55.
  The sparc processor operates at 40 MHz,
        and has a sparc floating point processor."""


class Show:
    """Logs in, types and reads. Pass a Sound to hear the keys."""

    def __init__(self, term, sound=None):
        self._term = term
        self._sound = sound
        self._script = None
        self._cps = 960
        self._t = None  # time of the current update
        self._start = None
        self._due = 0.0
        self._drawn = 0

    def start(self, profile):
        """Begin this terminal's session; the clock starts at the next update()."""
        name = profile.get("session", "mail")
        self._cps = BAUD.get(name, 960)
        self._start = None
        self._script = getattr(self, "_" + name)()

    def update(self, t):
        """Run whatever is due. Returns an event name or None."""
        if self._script is None:
            return None
        self._t = t
        if self._start is None:
            self._start = self._due = t
        elif t - self._due > 0.5:
            self._due = t  # after a long stall do not rush to catch up
        self._drawn = 0
        while self._due <= t and self._drawn < CHARS_PER_UPDATE:
            step = next(self._script)
            if isinstance(step, str):
                if step == "next":
                    self._script = None
                return step
            self._due += step
        return None

    # Script steps are generators: they yield a delay in seconds or an event.

    def _out(self, s):
        self._term.write(s)
        self._drawn += len(s)

    def _send(self, s):
        """Output from the computer, at the line's speed."""
        s = s.replace("\n", "\r\n")
        n = max(1, int(self._cps * CHUNK_TIME))
        for i in range(0, len(s), n):
            self._out(s[i : i + n])
            yield len(s[i : i + n]) / self._cps

    def _key(self, c, echo=True):
        if self._sound:
            self._sound.click()
        if echo:
            self._out(c)

    def _type(self, s, typo=-1, echo=True, enter=True):
        for i, c in enumerate(s):
            if i == typo and c in NEIGHBOURS:
                # Wrong key, one more before noticing, then the sheepish pause.
                self._key(NEIGHBOURS[c], echo)
                yield 0.11
                slips = 1
                if i + 1 < len(s):
                    self._key(s[i + 1], echo)
                    slips = 2
                yield 0.55
                for _ in range(slips):
                    self._key("\b \b", echo)
                    yield 0.13
                yield 0.25
            self._key(c, echo)
            pause = random.uniform(0.06, 0.16)
            if c == " ":
                pause += 0.08
            elif random.random() < 0.08:
                pause += 0.3
            yield pause
        if enter:
            yield 0.25
            self._key("\r\n", echo)
            yield 0.15

    def _run(self, prompt, command, output="", typo=-1, think=1.0, wait=0.3):
        """Pause, type a command, wait for the machine, print, prompt again."""
        yield think
        yield from self._type(command, typo)
        yield wait
        if output:
            yield from self._send(output.rstrip("\n") + "\n")
        self._out(prompt)


    # --- sessions ---

    def _pc(self):
        """The PC on the desk takes turns: Slackware, then MS-DOS."""
        self._pc_turn = not getattr(self, "_pc_turn", False)
        yield from self._post()
        if self._pc_turn:
            yield from self._slackware()
        else:
            yield from self._dos()

    def _post(self):
        self._out(CLS)
        yield 0.8
        yield from self._send(POST)
        for kb in range(0, 8193, 512):
            self._out("\r%05d KB OK" % kb)
            yield 0.06
        yield "bell"
        yield from self._send(POST_AFTER)
        yield 0.8
        self._out("LILO boot: ")
        yield 1.6

    def _slackware(self):
        p = "darkstar:~# "
        yield from self._type("linux")
        for line, pause in KERNEL:
            yield from self._send(line + "\n")
            yield pause
        yield from self._send(ISSUE)
        yield 1.5
        yield from self._type("root")
        yield 0.8
        yield from self._send(CONSOLE_MOTD)
        self._out(p)
        yield from self._run(p, "uname -a", UNAME, think=1.4)
        yield from self._run(p, "df", DF, think=1.2)
        yield from self._run("", "shutdown -r now", SHUTDOWN, typo=3, think=2.0, wait=0.8)
        yield 2.5
        yield "next"

    def _dos(self):
        p = "\r\nC:\\>"  # COMMAND.COM leaves a blank line before each prompt
        yield from self._type("dos")
        yield from self._send(DOS_START)
        yield 0.6
        self._out(p.lstrip())
        yield from self._run(p, "ver", "\nMS-DOS Version 6.00", think=1.2)
        yield from self._run(p, "dir", DOS_DIR, think=1.0)
        yield from self._run(p, "type autoexec.bat", AUTOEXEC, typo=1, think=1.4)
        yield from self._run(p, "mem", MEM, think=1.2, wait=0.5)
        yield from self._run(p, "ls", "Bad command or file name\n", think=1.6)
        yield 0.9  # wrong machine
        yield from self._run("\r\nC:\\GAMES>", "cd games", think=0.8)
        yield from self._run("\r\nC:\\GAMES>", "dir /w", GAMES_DIR, think=0.9)
        yield 4.0
        yield "next"

    def _login(self, user, motd, prompt):
        """A serial terminal waking up to the getty on darkstar."""
        self._out(CLS)
        yield 1.2
        yield "bell"  # the terminal's power-on beep
        yield 0.8
        self._out("\r\n")
        yield 0.6
        yield from self._send(ISSUE.lstrip("\n"))
        yield 1.4
        yield from self._type(user)
        self._out("Password:")
        yield 0.9
        yield from self._type("x" * random.randint(6, 9), echo=False)
        self._out("\r\n")
        yield 1.1
        yield from self._send(motd.rstrip("\n") + "\n")
        self._out(prompt)

    def _logout(self, command="logout"):
        yield 1.4
        yield from self._type(command)
        yield 0.8
        yield from self._send("\n" + ISSUE)
        yield 4.0
        yield "next"

    def _mail(self):
        p = "darkstar:~$ "
        yield from self._login("kim", MAIL_MOTD, p)
        yield from self._run(p, "who", WHO)
        yield from self._run("& ", "mail", MAIL, typo=1, think=1.6)
        yield from self._run("& ", "2", MESSAGE, think=1.2)
        yield from self._run("& ", "d", think=3.5)
        yield from self._run("", "q", "Held 1 message in /usr/spool/mail/kim", think=0.8)
        self._out(p)
        yield from self._run(p, "ls -l", LS_L, think=1.5)
        yield from self._run(p, "rm core", think=2.5)
        yield from self._logout()

    def _code(self):
        p = "darkstar:~/src/hello$ "
        yield from self._login("lisa", CODE_MOTD, "darkstar:~$ ")
        yield from self._run(p, "cd src/hello")
        yield from self._run(p, "ls", "Makefile  hello.c", think=0.8)
        yield from self._run("", "vi hello.c", typo=4, wait=0.5)
        yield from self._vi()
        self._out(p)
        yield from self._run("", "make", "cc -O -o hello hello.c", think=1.2)
        yield 2.2  # a 486 takes its time
        self._out(p)
        yield from self._run(p, "./hello", "hello, world\n" * 3, think=0.9)
        yield from self._logout()

    def _rogue(self):
        p = "darkstar:~$ "
        yield from self._login("dave", ROGUE_MOTD, p)
        yield from self._run(p, "ls /usr/games", GAMES, typo=3)
        yield from self._run("", "rogue", "Hello dave, just a moment while I dig the dungeon...",
                             think=1.8)
        yield 1.5
        yield from self._dungeon()
        self._out(p)
        yield from self._logout()

    def _admin(self):
        p = "darkstar:~$ "
        yield from self._login("lisa", ADMIN_MOTD, p)
        yield from self._run(p, "uname -a", UNAME, typo=2)
        yield from self._run(p, "free", FREE, think=1.4)
        yield from self._run(p, "cal", CAL, think=1.6)
        yield from self._run(p, "ps", PS, think=1.2)
        yield from self._logout("exit")

    def _irix(self):
        p = "darkstar:~$ "
        q = "indy 1% "
        yield from self._login("kim", IRIX_MOTD, p)
        yield from self._run("", "telnet indy", think=1.4, wait=0.8)
        yield from self._send(TELNET_INDY)
        yield 1.0
        yield from self._type("kim")
        self._out("Password:")
        yield 0.9
        yield from self._type("x" * 7, echo=False)
        self._out("\r\n")
        yield 1.4  # IRIX takes a moment
        yield from self._send(INDY_MOTD)
        self._out(q)
        yield from self._run(q, "hinv", HINV, think=1.4, wait=0.9)
        yield from self._run(q, "uname -a", "IRIX indy 5.1 11161203 IP22 mips", think=1.6)
        yield from self._run(p, "exit", "Connection closed by foreign host.", think=1.8)
        yield from self._logout()

    def _solaris(self):
        p = "darkstar:~$ "
        q = "sparky% "
        yield from self._login("lisa", SUN_MOTD, p)
        yield from self._run("", "rlogin sparky", typo=4, think=1.4, wait=0.8)
        self._out("Password:")
        yield 0.9
        yield from self._type("x" * 8, echo=False)
        self._out("\r\n")
        yield 1.2
        yield from self._send(SUN_LOGIN)
        self._out(q)
        yield from self._run(q, "uname -a", "SunOS sparky 5.3 Generic sun4m sparc", think=1.3)
        yield from self._run(q, "psrinfo -v", PSRINFO, think=1.4, wait=0.6)
        yield from self._run(q, "prtconf | grep Memory", "Memory size: 64 Megabytes",
                             think=1.6, wait=0.9)
        yield from self._run(p, "exit", "Connection closed.", think=1.8)
        yield from self._logout()

    def _vi(self):
        size = sum(len(line.replace(" " * 8, "\t")) + 1 for line in HELLO_C)
        screen = [CLS]
        for row, line in enumerate(HELLO_C):
            screen.append(at(row + 1, 1) + line)
        for row in range(len(HELLO_C) + 1, ROWS):
            screen.append(at(row, 1) + "~")
        screen.append(at(ROWS, 1) + '"hello.c" %d lines, %d characters' % (len(HELLO_C), size))
        screen.append(at(1, 1))
        yield from self._send("".join(screen))
        yield 1.5

        # Search for the 10 and change it to 3.
        line = HELLO_C[EDIT_ROW - 1]
        col = line.index("10") + 1
        self._out(at(ROWS, 1) + " " * (COLS - 1) + at(ROWS, 1))
        yield from self._type("/10", enter=False)
        yield 0.3
        self._key("", echo=False)
        self._out(at(ROWS, 1) + "/10" + at(EDIT_ROW, col))
        yield 1.0
        yield from self._type("cw", echo=False, enter=False)
        self._out(at(EDIT_ROW, col + 1) + "$" + at(EDIT_ROW, col))
        yield 0.5
        yield from self._type("3", enter=False)
        yield 0.4
        self._key("", echo=False)  # Esc
        self._out(at(EDIT_ROW, col + 1) + "; " + at(EDIT_ROW, col))
        yield 1.2

        # Write and quit; the screen scrolls up under the shell prompt.
        self._out(at(ROWS, 1) + " " * (COLS - 1) + at(ROWS, 1))
        yield from self._type(":wq", enter=False)
        yield 0.3
        self._key("", echo=False)
        self._out(at(ROWS, 1) + '"hello.c" %d lines, %d characters' % (len(HELLO_C), size - 1))
        yield 0.4
        self._out("\r\n")


    def _dungeon(self):
        top, left, width, height = ROOM
        floor = {}
        rows = []
        for r in range(height):
            if r in (0, height - 1):
                line = "-" * width
            else:
                line = "|" + "." * (width - 2) + "|"
            rows.append(line)
            for c, ch in enumerate(line):
                floor[(top + r, left + c)] = ch
        door_top = (top, left + 15)
        door_side = (top + 4, left + width - 1)
        floor[door_top] = floor[door_side] = "+"
        for c in range(left + width, left + width + 8):
            floor[(top + 4, c)] = "#"
        items = {
            (top + 5, left + 5): "*",
            (top + 2, left + 19): "!",
            (top + 6, left + 21): "%",
        }
        me = [top + 1, left + 3]
        bat = [top + 4, left + 16]
        alive = True
        state = {"gold": 0, "hp": 12, "level": 1}

        def status():
            line = "Level:%d Gold:%d Hp:%d(12) Str:16(16) Arm:4 Exp:1/0" % (
                state["level"], state["gold"], state["hp"])
            return at(ROWS, 1) + line + " " * (COLS - 1 - len(line))

        def under(pos):
            return items.get(pos) or floor.get(pos, " ")

        def park():
            return at(me[0], me[1])

        def say(msg):
            return at(1, 1) + msg + " " * (COLS - 1 - len(msg))

        screen = [CLS]
        for r, line in enumerate(rows):
            screen.append(at(top + r, left) + line)
        screen.append(at(door_top[0], door_top[1]) + "+")
        screen.append(at(door_side[0], door_side[1]) + "+" + "#" * 8)
        for (r, c), ch in items.items():
            screen.append(at(r, c) + ch)
        screen.append(at(bat[0], bat[1]) + "B")
        screen.append(at(me[0], me[1]) + "@")
        screen.append(status() + park())
        yield from self._send("".join(screen))
        yield 1.2

        fight = ("you miss the bat", "the bat hit you", "you hit the bat",
                 "you have defeated the bat")
        for key in ROGUE_PATH:
            dr, dc = STEPS[key]
            new = (me[0] + dr, me[1] + dc)
            if alive and abs(bat[0] - me[0]) <= 1 and abs(bat[1] - me[1]) <= 1:
                # The bat found us: swing at it until it drops.
                for msg in fight:
                    toward = "hjkl"[random.randint(0, 3)]
                    yield from self._type(toward, echo=False, enter=False)
                    if msg == "the bat hit you":
                        state["hp"] = 9
                    out = say(msg) + status()
                    if msg.startswith("you have"):
                        alive = False
                        out += at(bat[0], bat[1]) + under(tuple(bat))
                    self._out(out + park())
                    yield 0.9
            if new == tuple(bat) and alive:
                continue
            yield from self._type(key, echo=False, enter=False)
            msg = ""
            got = items.pop(new, None)
            if got == "*":
                state["gold"] = 23
                msg = "you found 23 gold pieces"
            elif got == "!":
                msg = "you now have a blue potion (c)"
            elif got == "%":
                items[new] = got
                msg = "there is a staircase down here"
            out = at(me[0], me[1]) + under(tuple(me))
            me[0], me[1] = new
            out += at(me[0], me[1]) + "@"
            if alive and random.random() < 0.7:
                # Bats flutter: one step, mostly toward us.
                br = bat[0] + (me[0] > bat[0]) - (me[0] < bat[0])
                bc = bat[1] + (me[1] > bat[1]) - (me[1] < bat[1])
                if random.random() < 0.35:
                    br, bc = bat[0] + random.randint(-1, 1), bat[1] + random.randint(-1, 1)
                if (top < br < top + height - 1 and left < bc < left + width - 1
                        and (br, bc) != new):
                    out += at(bat[0], bat[1]) + under(tuple(bat))
                    bat[0], bat[1] = br, bc
                    out += at(br, bc) + "B"
            out += say(msg) if msg else at(1, 1) + " " * (COLS - 1)
            if got == "*":
                out += status()
            self._out(out + park())

        # Down the stairs to a smaller room, then quit.
        yield 1.0
        yield from self._type(">", echo=False, enter=False)
        state["level"] = 2
        room = [at(7, 20) + "-" * 14]
        for r in range(8, 13):
            room.append(at(r, 20) + "|" + "." * 12 + "|")
        room.append(at(13, 20) + "-" * 14 + at(10, 27) + "@" + at(9, 30) + "K")
        yield from self._send(CLS + "".join(room) + status() + at(10, 27))
        yield 2.0
        yield from self._type("Q", echo=False, enter=False)
        self._out(say("really quit?") + at(1, 14))
        yield 1.3
        yield from self._type("y", enter=False)
        yield 0.6
        yield from self._send(CLS + "\nYou quit with %d gold pieces\n" % state["gold"])

# Sound

RATE = 22050
MCLK = 15_000_000
DAC_DB = -20  # dB; the driver's own quiet default


class Sound:
    """Key clicks, bell, mains hum and relay thunk on the Fruit Jam's DAC.

    With no DAC, no library or no I2S pins every method does nothing."""

    def __init__(self):
        self._synth = None
        self._parts = []  # kept alive while playing; freed if setup fails
        self.error = None
        if not FX["sound"]:
            return
        try:
            self._open()
        except Exception as e:  # pylint: disable=broad-except
            self._fail(e)

    def _open(self):
        import audiobusio
        import audiomixer
        import board
        import digitalio
        import pwmio
        import synthio

        import adafruit_tlv320

        try:
            # Shared with the ESP32-C6, so something else may own it already.
            reset = digitalio.DigitalInOut(board.PERIPH_RESET)
            self._parts.append(reset)
            reset.switch_to_output(False)
            time.sleep(0.1)
            reset.value = True
            time.sleep(0.05)
        except ValueError:
            pass

        mclk = pwmio.PWMOut(board.I2S_MCLK, frequency=MCLK, duty_cycle=2**15)
        self._parts.append(mclk)
        dac = adafruit_tlv320.TLV320DAC3100(board.I2C())
        dac.configure_clocks(sample_rate=RATE, bit_depth=16, mclk_freq=MCLK)
        dac.headphone_output = True
        dac.speaker_output = True
        dac.dac_volume = DAC_DB
        self._dac = dac

        # I2S starts only after the DAC is set up.
        i2s = audiobusio.I2SOut(board.I2S_BCLK, board.I2S_WS, board.I2S_DIN)
        self._parts.append(i2s)
        # About 46 ms per half buffer, to ride out slow frames.
        mixer = audiomixer.Mixer(
            voice_count=1,
            buffer_size=4096,
            channel_count=1,
            bits_per_sample=16,
            samples_signed=True,
            sample_rate=RATE,
        )
        self._parts.append(mixer)
        synth = synthio.Synthesizer(sample_rate=RATE, channel_count=1)
        self._parts.append(synth)

        sine = array.array("h", [int(28000 * math.sin(i * math.pi / 64)) for i in range(128)])
        hum = array.array(
            "h",
            [
                int(
                    15000 * math.sin(i * math.pi / 64)
                    + 8000 * math.sin(i * math.pi / 32)
                    + 4000 * math.sin(i * math.pi / 16)
                )
                for i in range(128)
            ],
        )
        hiss = array.array("h", [random.randint(-28000, 28000) for _ in range(512)])

        def pluck(seconds):
            return synthio.Envelope(
                attack_time=0.001, decay_time=seconds, release_time=seconds, sustain_level=0
            )

        def note(hz, wave, amplitude, envelope):
            return synthio.Note(hz, waveform=wave, amplitude=amplitude, envelope=envelope)

        tick, knock = pluck(0.012), pluck(0.03)
        # Three slightly different keys; each is a tick over a small knock.
        self._clicks = tuple(
            (note(hz, hiss, 0.16, tick), note(hz * 7, sine, 0.12, knock)) for hz in (29, 34, 40)
        )
        self._bell = (note(988, sine, 0.22, pluck(0.5)), note(1976, sine, 0.06, pluck(0.25)))
        self._thunk = (note(62, sine, 0.6, pluck(0.22)), note(21, hiss, 0.14, pluck(0.05)))
        self._hum = note(
            60,
            hum,
            0.05,
            synthio.Envelope(attack_time=0.6, decay_time=0, release_time=0.4, sustain_level=1.0),
        )

        i2s.play(mixer)
        mixer.voice[0].play(synth)
        self._synth = synth

    def _fail(self, error):
        self.error = error
        self._synth = None
        while self._parts:
            try:
                self._parts.pop().deinit()
            except Exception:  # pylint: disable=broad-except
                pass

    def _press(self, notes):
        if self._synth:
            try:
                self._synth.press(notes)
            except Exception as e:  # pylint: disable=broad-except
                self._fail(e)

    def click(self):
        """One key press."""
        if self._synth:
            self._press(random.choice(self._clicks))

    def bell(self):
        """Terminal bell."""
        if self._synth:
            self._press(self._bell)

    def thunk(self):
        """Power switch or degauss relay."""
        if self._synth:
            self._press(self._thunk)

    def hum(self, on):
        """Faint mains hum, on or off."""
        if self._synth:
            if on:
                self._press(self._hum)
            else:
                self._synth.release(self._hum)
