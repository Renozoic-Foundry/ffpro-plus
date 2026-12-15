# Hardware

ffpro-plus is only the code. The parts come from Stern's Premium/LE machine. The facts below come from Stern's Foo
Fighters Pro and Premium/LE manuals. Check them against your own manuals: your manual and Stern's parts list are
the authority, not this page.

## The two outputs this project drives

| Part | Driver output | Return (drive) wire | 48 V wire | Coil |
|---|---|---|---|---|
| Outlane up post (ball deflector) | node 8, output 8 (8-DR-8) | YEL-RED to node 8 CN7-2 | GRY-ORG from node 8 CN7-1 (see [Post power](#post-power)) | 26-1200, 090-5044-ND (no diode) |
| Overlord magnet | node 9, output 0 (9-DR-0) | BRN-RED to node 9 CN8-5 | GRY-BRN to node 9 CN8-4 | 22-650, magnet 511-5065-ND |

Sources: the LE manual's driver reference (section 3.2, page 12) for the wires and coils, and the Pro manual's driver
pinouts (sections 4.3 and 4.4, pages 28 and 29) for what's free on a Pro.

On a Pro, node 8 CN7-2, node 9 CN8-4 and node 9 CN8-5 are empty positions in connectors that are already plugged in.
Crimp .156" Trifurcon terminals on the new wires and insert them there. The Pro program has no coil of its own on
either output, so the game never drives them. The library checks that at every start and refuses to drive an output
the game uses.

- **Post assembly:** Ball Deflector Assembly 500-7081-02, at the bottom of the left outlane (LE manual).
- **Magnet:** the LE's magnet sits under the Overlord. The Pro's playfield may need the LE's mounting. Check your
  own playfield before buying.

For the parts one owner used, see [BOM.md](BOM.md).

## Post power

On the LE, the post takes its 48 V from node 8 CN7-1 (GRY-ORG), the pin that also feeds both upper-playfield flippers.
On the Pro the same pin feeds only the upper right flipper ("Up R Flip", 8-DR-7, return YEL-BRN on CN7-4). Adding the
post puts two coils on that pin, one fewer than the LE has. The post therefore stays on the circuit and fuse Stern
designed for it.

A connector position takes one wire, so the post's GRY-ORG wire joins the upper right flipper's GRY-ORG wire in one of
two ways. Turn the machine off first.

1. **Tap splice on the CN7-1 wire.** Clamp a tap splice onto the GRY-ORG wire that runs from node 8 CN7-1 to the upper
   right flipper, and connect the post's GRY-ORG wire to it. The run is short, and nothing is soldered at the flipper.
   Use a splice rated for 18 AWG wire and well above 48 V, and tug-test the joint. A loose tap can stop the upper
   right flipper as well as the post.
2. **Jumper to the flipper coil.** Run the post's GRY-ORG wire to the upper right flipper coil and solder it to the
   lug that already has the GRY-ORG wire. The joint is soldered. The flipper is farther up the playfield than the
   post, so the run is longer than with a tap.

Either way, join only the GRY-ORG wires. The flipper's other lug (YEL-BRN) is its drive return: wiring the post to it
would put the post in the flipper's drive circuit. The post coil (090-5044-ND) has no diode, so either of its lugs can
take the 48 V wire. The YEL-RED return goes on the other lug.

## What the library sends

| Part | Command |
|---|---|
| Post | 255/255 power for 64 ms, then 64/255 for 2000 ms, once per save (the LE's own command) |
| Magnet | full-power pulses of 96 to 300 ms in the LE's patterns: up to four pulses within about 1.5 s |

Each command goes to the driver board as one command that the board ends by itself. See the safety limits in the
README.
