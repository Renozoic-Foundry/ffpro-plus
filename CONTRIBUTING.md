# Contributing to ffpro-plus

Thanks for helping. Reports from owners who have fitted the parts are the most useful help: say which parts you
fitted, what you saw, and attach `/dump/ffpro-plus.log` from the card.

For a change bigger than a fix, please open an issue first so we can agree on the approach.

## What may go in the repository

ffpro-plus works on Stern's program without containing any of it.

**Allowed:**
- addresses and structure offsets in the game program;
- hashes, CRC-32s and build ids that identify a program or a place in it;
- event, process and shot numbers;
- short labels and menu captions;
- plain-language descriptions of how the game behaves.

**Never:**
- Stern's code bytes, disassembly listings or decompiled code;
- art, sound or video;
- decrypted or extracted files, game programs, card images or partitions;
- manuals;
- signing or validation secrets;
- anyone's card data (settings, audits, high scores, logs).

The test card in `tests/data` is synthetic. Its "game" is a made-up file and its start-up script is a stand-in
written for this project. `.gitignore` keeps card images out; don't force them in.

## What you need

| Task | Windows 11 | macOS | Linux |
|---|---|---|---|
| Run the patcher | Python 3 | Python 3 | Python 3 |
| Portable tests | Python 3 | Python 3 | Python 3 |
| Build the library, all tests | WSL (Ubuntu) | a Linux VM or container | see below |

On Debian or Ubuntu (and Ubuntu in WSL):

```sh
sudo apt install python3 gcc-arm-linux-gnueabihf qemu-user e2fsprogs fdisk
```

- `gcc-arm-linux-gnueabihf` brings the ARM cross-compiler and the ARM C library that the runtime tests link against.
- `qemu-user` (or `qemu-user-static`) runs ARM programs on a PC.
- `e2fsprogs` and `fdisk` build and check the test cards.

The patcher itself uses only Python's standard library.

## Building the library

```sh
sh runtime/build.sh
```

This builds `payload/ffpro-plus.so` from `runtime/` and writes its SHA-256 and the compiler version to
`payload/manifest.json`.

- The library links no C library (see `runtime/sys.c`), so the card's old system libraries don't matter.
- Warnings are errors.
- The build is reproducible: the same compiler version always gives the same bytes, so anyone can check a released
  library against the source. The current one was built with `arm-linux-gnueabihf-gcc` 13.3.0 (Ubuntu 24.04).
- Commit the library and the manifest together: the patcher refuses a library whose hash doesn't match the manifest.

## Running the tests

From the project root:

```sh
python3 -m unittest discover -s tests -v
```

On Windows outside WSL, use `py -m unittest discover -s tests -v`. Tests whose tools are missing are skipped, not
failed.

**`tests/test_patcher.py`, `PortableCardTest`** (any OS, Python only) works on the committed synthetic card. It:
- patches it with several choices of factory settings and reads the result back;
- unpatches it and checks that everything outside the system partition is byte for byte the same;
- checks the patcher refuses an unknown game, a card that is already patched, and an output that is the input.

**`tests/test_gui.py`** (any OS with tkinter and a display) drives the Windows app (`gui/`), its window hidden, on the
same card, with a file standing in for the SD card: every Guided path (stock, up to date, older version, not a card,
reading a card, writing one), Advanced (patch, update, stock copy, Cancel), a declined or cancelled card write, and
the cleanup (only the app's own images, two confirmations for a stock image).

**`tests/test_sdcard.py`** (any OS) runs the card reader and writer (`patcher/sdcard.py`) on files standing in for
cards: the write order (partition table blanked first, written last), stopping part way, a card that reads back
wrong, a card too small, a card that reads differently twice. On Windows it also runs the unbuffered Windows I/O on
temporary files and lists the disks, checking that the Windows disk is never offered. No test opens a disk: testing
on real cards is done by hand, with spare cards.

**`tests/test_patcher.py`, `PatcherTest`** (Linux) builds a fresh card and checks every result with `e2fsck`. It also
tests the filesystem writer on large files, growing directories and removals.

**`tests/test_runtime.py`** (Linux, qemu) loads the built library into a stand-in ARM program
(`tests/runtime/stand_in.c`). The stand-in maps memory where the game's code sits and reports every word that changed.
The library must change nothing:
- in a program with another build id, even if its bytes match;
- in the game's build when the bytes at a site are not the recorded ones;
- when only half of a change that must be made together (the Insider gate) can be made.

A control test forges sites that pass the checks, to show that the test does see a hook when one is made.

### The synthetic card

`tests/data/synthetic-card.img.gz` (about 40 KB; 36 MB unpacked) is built by `python3 tests/synthcard.py`, which
needs `mke2fs`, `debugfs` and `sfdisk`. The build is repeatable: fixed UUIDs, hash seed, disk id and file times. Only
rebuild it when the layout it models has to change, and say why in your pull request.

## Building the Windows app

`gui\build_exe.ps1` builds `gui\dist\ffpro-plus.exe` with PyInstaller and the Sun Valley theme (both pinned,
installed into `gui\build\venv`) and Python 3.13 (whose Tk 8.6 PyInstaller packs cleanly). It then runs the exe's
`--self-check`, which must report the library in `payload/manifest.json` and the theme. The exe isn't committed; it
goes out with releases.

The app's wording lives in `gui/words.py`: explanations and tooltips for pinball owners, not programmers. The user
guide, `docs/USER-GUIDE.md`, shows every screen; its screenshots (`docs/images/app/`) were taken of the app running on
the synthetic test card, with stand-in names (a `P:\Pinball` folder, a "Generic STORAGE DEVICE" card), so they hold
nobody's paths or user name. Retake the ones a change affects, the same way, and keep personal details out of them. To run the
app from the source tree: `py gui\ffpro_plus_gui.py` (`pip install sv-ttk` for the modern look).

## Testing beyond the unit tests

- **In an emulator.** The project's own testing used the Pinball Asset Decryptor's Spike 2 emulator on a Pro 1.05.0
  card. If you have that set up, run a game and read `/dump/ffpro-plus.log`. Every hook should say "hooked" or
  "installed", and both outputs should be reported spare.
- **On a machine.** This is the test that counts. Write a patched copy to a spare card (never your only card), check
  the service-menu rows, play, and send the log. Disconnect power before fitting or wiring anything.

## Supporting another game version

Each Stern release is a new program, so each needs its own addresses, and the runtime and patcher must recognise it.
The library holds one table per build and picks it by the program's build id at start-up, so a new version is added
alongside the old ones:
1. Add the program's SHA-256 to `KNOWN_GAMES` in `patcher/ffpro_plus.py`.
2. Copy the newest file in `runtime/games/` to a new one for the new build, add it to `GAMES[]` in
   `runtime/games.c`, and fill in its build id and every value: each hook site's address and CRC-32 (as Python's
   `zlib.crc32` of the 8 bytes at the site), the return points, the game routines, the data addresses, the event,
   effect, process and message numbers, and the magnet light-show ids. `runtime/game.h` lists what each one is.
3. Check that the new program's system partition (Stern's start-up script) is one the patcher knows
   (`STOCK_SCRIPT_SHA256`).
4. Run the tests: `tests/test_runtime.py` runs its safety tests once per table.
5. Show in the pull request how each value was found (the comment at the top of `runtime/games/pro_106.h` is an
   example) and how the result was tested.

## Rules for the runtime code

- **Safety:**
  - The library acts only in the exact programs it knows, by build id, and uses only that build's table.
  - Every hook checks the CRC-32 of its site first.
  - Changes that only make sense together check every site with `hook_check()` before hooking any of them.
- **Coils:** the library drives only outputs the Pro leaves unused, checks they are spare at the first game tick, and
  keeps to the limits in `runtime/coils.c`. Don't raise those limits without a reason from Stern's Premium/LE
  settings.
- **Stern's data:** settings of ours live in our own file in `/dump`. Stern's settings, audits and high scores are
  never written.
- **Log lines** say plainly what happened, for an owner reading them at the machine.

## Pull requests

Say:
- what changed and why;
- how you tested it: which tests, and whether in an emulator or on a machine (which game and code version);
- whether parts were written with an AI assistant. That's welcome; it helps reviewers know how it was checked.

By sending a pull request you agree that your change is released under the project's [MIT License](LICENSE).
