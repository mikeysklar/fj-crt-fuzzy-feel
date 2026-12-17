# fj-crt-fuzzy-feel

Fruit Jam turns any DVI monitor into 1993.

![Fruit Jam CRT demo](media/demo.gif)

Full size stills for blogs and posts, 1600x960, free to use:

| | |
|---|---|
| [![REPL](media/stills/01-repl-import-code.jpg)](media/stills/01-repl-import-code.jpg) Plain DVI REPL, `import code` | [![Linux boot](media/stills/02-linux-0.99pl13-boot.jpg)](media/stills/02-linux-0.99pl13-boot.jpg) 486 booting Linux 0.99pl13 |
| [![vi](media/stills/03-vt220-vi.jpg)](media/stills/03-vt220-vi.jpg) DEC VT220, `vi hello.c` | [![IRIX](media/stills/04-televideo-irix-hinv.jpg)](media/stills/04-televideo-irix-hinv.jpg) TeleVideo 925, IRIX `hinv` |
| [![rogue](media/stills/05-adm3a-rogue.jpg)](media/stills/05-adm3a-rogue.jpg) ADM-3A, `rogue` | [![Solaris](media/stills/06-qume-solaris.jpg)](media/stills/06-qume-solaris.jpg) Qume QVT-102, Solaris 2.3 |
| [![DOS](media/stills/07-msdos-mem.jpg)](media/stills/07-msdos-mem.jpg) PC VGA, MS-DOS 6.00 `mem` | |

CircuitPython on an Adafruit Fruit Jam draws old terminals over DVI: phosphor glow, slow fade, scanlines, flicker and serial line speed. It loops through about 5 minutes of sessions from 1993.

| Terminal | Session |
|---|---|
| PC VGA | AMIBIOS, LILO, Slackware Linux 0.99pl13 boot, or MS-DOS 6.00 |
| DEC VT100 | `mail` on a Slackware box |
| DEC VT220 | `vi hello.c`, `make`, `./hello` |
| TeleVideo 925 | `telnet` to an SGI Indy, IRIX 5.1 `hinv` |
| Lear Siegler ADM-3A | `rogue` at 1200 baud |
| Qume QVT-102 | `rlogin` to a SPARCstation, Solaris 2.3 |
| Wyse 50 | `free`, `cal`, `ps` |

The PC alternates between Linux and DOS each time around.

## Install

**Easy way:** hold BOOT, tap RESET, and drag `fj-crt-fuzzy-feel.uf2` onto the `RP2350` drive. It installs CircuitPython 11.0.0 and the demo together.

This replaces everything on `CIRCUITPY`. Back it up first.

**Already on CircuitPython 11:** copy the contents of `CIRCUITPY/` to the board.

Plug a monitor into the DVI port. Headphones or a speaker on the audio jack play the keyboard clicks and bells.

## Editing on the board

Press Ctrl-C in the serial console before you save files to `CIRCUITPY`, then run `import displayio; displayio.release_displays()`. Writing to the drive while the demo's display is running crashed the board twice in testing.

## Rebuilding the UF2

```sh
pip install folder2uf2
folder2uf2 --board adafruit_fruit_jam \
  --combine tools/adafruit-circuitpython-adafruit_fruit_jam-en_US-11.0.0.uf2 \
  -o fj-crt-fuzzy-feel.uf2 CIRCUITPY
```

## How it looks like a CRT

- Text is drawn at 318x240 in a 6x12 font, 53 columns by 20 rows.
- Each changed row is softened sideways and given a halo: shrink to half size, smear, grow back, and screen-blend onto the text.
- A second bitmap holds the phosphor, which fades towards the new picture rather than jumping to it.
- The screen is split into 4-pixel bands, each with its own palette for scanlines, flicker and the bright line under the beam.

Inspired by [cool-retro-term](https://github.com/Swordfish90/cool-retro-term).

## License

MIT-0, see [LICENSE](LICENSE). The bundled `adafruit_tlv320` and `adafruit_bus_device` libraries keep their own MIT license.
