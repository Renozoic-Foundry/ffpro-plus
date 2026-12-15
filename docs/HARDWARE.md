# Hardware

ffpro-plus is only the code. The parts come from Stern's Premium/LE machine. The facts below come from Stern's Foo
Fighters Pro and Premium/LE manuals. Check them against your own manuals: your manual and Stern's parts list are
the authority, not this page.

## The two outputs this project drives

| Part | Driver output | Connector (LE) | LE wire | Coil |
|---|---|---|---|---|
| Outlane up post (ball deflector) | node 8, output 8 (8-DR-8) | node 8 CN7-2, power CN7-1 | YEL-RED, power GRY-ORG | 26-1200 (no diode, "-ND" type per the LE manual) |
| Overlord magnet | node 9, output 0 (9-DR-0) | node 9 CN8-5, power CN8 pins 1-4 | BRN-RED, power GRY-BRN | magnet 511-5065-ND |

On a Pro both driver pins are present on the boards but unused. The Pro program has no coil of its own on either,
so the game never drives them. The library checks that at every start and refuses to drive an output the game uses.

- **Post assembly:** Ball Deflector Assembly 500-7081-02, at the bottom of the left outlane (LE manual).
- **Post power:** on a Pro, the node 8 CN7-1 power pin already feeds another coil and there is no spare 48 V pin on
  node 8. Owners have fed the post's power from a neighbouring coil's power lug. Follow the LE manual's
  wiring and Stern's fusing.
- **Magnet:** the LE's magnet sits under the Overlord. The Pro's playfield may need the LE's mounting. Check your
  own playfield before buying.

## What the library sends

| Part | Command |
|---|---|
| Post | 255/255 power for 64 ms, then 64/255 for 2000 ms, once per save (the LE's own command) |
| Magnet | full-power pulses of 96 to 300 ms in the LE's patterns: up to four pulses within about 1.5 s |

Each command goes to the driver board as one command that the board ends by itself. See the safety limits in the
README.
