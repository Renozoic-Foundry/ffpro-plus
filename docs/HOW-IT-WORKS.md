# How it works

## On the card

A Spike 2 card has a small boot partition, a **system** partition (Linux, ext3), a **game** partition (Stern's
program and assets) and partitions for settings (`/data`) and logs (`/dump`). The patcher changes the system
partition only:

1. Adds `/usr/local/ffpro-plus/` with three files:
   - `ffpro-plus.so`, the runtime library;
   - `ffpro-plus.cfg`, this card's factory settings (see the README);
   - `README.txt`, a note.
2. Replaces `/etc/init.d/game_monitor`. On a stock card it is a link to Stern's start-up script, which runs the game in a
   loop. The patcher reads that script from your image and writes a copy in its place. In the copy, the one line that
   starts the game becomes:

   ```sh
   if [ -f /usr/local/ffpro-plus/ffpro-plus.so ]; then
       LD_PRELOAD=/usr/local/ffpro-plus/ffpro-plus.so $1
   else
       $1
   fi
   ```

   So the library is loaded into the game process only, and the game still starts if the library is missing.
   `unpatch` restores the link and removes the folder.

The patcher writes ext3 itself (`patcher/ext2fs.py`, pure Python) and refuses any file system it does not fully
understand. The tests check its output with Linux's `e2fsck`.

## In the game

`runtime/` is a small C library with no C-library dependency of its own. When it loads, it does the following:

1. Reads the running program's GNU build id from `/proc/self/exe`. Unless it is Foo Fighters Pro 1.05.0's, it
   stops there, before even opening its log.
2. Reads the card's factory settings and the operator's settings (`/dump/ffpro-plus.settings`). The settings file
   records which factory settings it was made under; when there is no file, or the card's factory settings have
   changed since (a new patch), the factory settings apply once and the file is written. If STOCK PRO MODE is on, it
   hooks only the service menu
   routines and the tick counter, and stops: no Insider gate, no post, no magnet. This setting is read only here, at
   start-up, so a session is either all stock or all modified.
3. Hooks a few spots in the game's code. Each hook first checks a CRC-32 of the 8 bytes it replaces against the value
   recorded in `runtime/game.h`, then moves those two instructions into a trampoline and jumps there.
   - The game's periodic service gives the library a tick, and the game's event dispatch tells it about ball ends,
     tilts and game ends.
   - The Insider Connected gate holds back the score reports (see the README).
   - The post: the Pro's left outlane handler, its outlanes-rule flipper and shot handlers.
   - The magnet: the light-show start (each of the LE's magnet moments goes with a show), two Overlord mechanism
     routines, three spots in the Overlord rule, and the "does process 0x135 exist" question the Overlord asks.
   - The service menu: the game's adjustment lookup, value, factory value, set and reset routines and its Feature
     Adjustments page, so the library's rows appear after the Pro's own (see `runtime/menu.c`). The two TEST FIRE
     rows are buttons: setting one to YES fires the part once (outside a game only) and leaves the value at NO.
4. Drives node 8 output 8 and node 9 output 0 through the game's own node-bus fire routine, within the limits in the
   README.

## Where the knowledge comes from

This project read Stern's Pro 1.05.0 and Premium/LE 1.05.0 programs side by side to find:
- where the Pro's code is the LE's with the post or magnet left out;
- what the LE does at each of those places.

The behaviour was then tested in an emulator and on a machine with the LE parts fitted. `runtime/game.h` records the
results as addresses and numbers. It holds no Stern code.
