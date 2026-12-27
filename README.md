# ffpro-plus

Premium/LE **Overdrive post** and **Overlord magnet** behaviour for a Stern **Foo Fighters Pro** running game code
**1.05.0** or **1.06.0**, for owners who have fitted the Premium/LE parts to their Pro.

**It is only for a Pro modified to add the Overdrive post, the Overlord magnet, or both.** Without at least one of
them fitted and wired, it adds nothing to the game. How to add them: [docs/HARDWARE.md](docs/HARDWARE.md).

The patcher takes an image of your own Foo Fighters Pro SD card and writes a new image with this project's
small runtime library added. Your image is only read. On Windows, the ffpro-plus app also reads and writes the SD
cards, step by step: see [the user guide](docs/USER-GUIDE.md). The command-line patcher runs on Windows 11, macOS and
Linux and needs nothing but Python 3.

> **Not made, approved or supported by Stern Pinball, Inc.** "Stern", "Foo Fighters" and related names belong to their
> owners and are used here only to say what this works with. This project contains none of Stern's code, artwork,
> sound or text, and decrypts nothing. You need your own copy of the game code. Use it at your own risk: see
> [Safety](#safety). Games played on a patched card are not reported to Insider Connected: see
> [Insider Connected](#insider-connected).

**Status: 1.0.0.** Tested on a Foo Fighters Pro with the Premium/LE parts fitted, running 1.05.0 and 1.06.0. Please
report what you find in [Issues](https://github.com/Renozoic-Foundry/ffpro-plus/issues).

## What it does

With the parts fitted and this installed, the Pro behaves the way Stern's Premium/LE code does:

- **Overdrive post.** When the Overdrive save is lit and the ball drains down the left outlane, the up-post fires to
  bounce the ball back into play, instead of the Pro serving a new ball. Then, as on the LE:
  - you have about 5 seconds to make a recovery shot for the Overdrive award;
  - the left flipper does not launch an extra ball during that window;
  - if the post can't be used, the Pro's own save runs.
- **Overlord magnet.** The magnet fires at the moments and in the patterns the LE uses: 20 places in the code, with
  the LE's timing. While a magnet pattern runs, the Overlord ignores hits, as on the LE. Otherwise the magnet moving a
  captured ball would count as extra hits.

You choose at install time whether to install the post code, the magnet code, or both. Each installed part can also be
switched off later (see [Settings](#settings)).

## Insider Connected

> **Games played on a patched card are not reported to Stern's Insider Connected.**
>
> On principle, games played on modified game code shouldn't be reported as stock games. The point isn't an
> advantage: the Pro's own Overdrive save is a sure thing, since it serves a new ball from the trough, while the post
> can miss. It's that a patched card isn't running the game Stern shipped. So ffpro-plus deliberately holds back the
> game's score reports. While a patched card is in the machine:
>
> - **Not sent:** game sessions (players and scores), high scores and game events. Games played on the patched card
>   don't appear on Insider Connected leaderboards or player profiles.
> - **Not earned:** Insider achievements. The game's request for the achievement list is not sent, so the game has
>   nothing to award.
> - **Unchanged:** everything else. The machine stays connected, players can still log in, and the machine still keeps
>   its own high-score table and audits.
>
> The block can't be switched off on its own: whenever the post or magnet code runs, the block runs too. If it can't
> be installed, the library hooks nothing at all and the game runs as stock. Stern isn't blocking anything here: the
> block is this project's choice, and it follows the practice of the Pinball Asset Decryptor.
>
> To use Insider Connected fully again, set **STOCK PRO MODE** to YES in the service menu and restart the machine
> (see [Settings](#settings)), put a stock card back in, or [unpatch](#undo) your image.

## What you need

- A Foo Fighters **Pro** running **1.05.0** or **1.06.0**. The patcher checks the exact program and refuses anything
  else.
- The Premium/LE parts fitted and wired. See [docs/HARDWARE.md](docs/HARDWARE.md). With the code installed but no
  parts fitted, the game drives two unused outputs, and nothing should happen.
- An image (`.raw` or `.img`) of your card, and room on your computer for a second one (about 16 GB).
- A spare SD card at least as large as your original, so the original card can stay untouched as your way back.
- On Windows, the ffpro-plus app (`ffpro-plus.exe`, see step 2). Anywhere else, or to use the command line,
  Python 3.8 or newer: <https://www.python.org/downloads/>. macOS and most Linux systems may already have `python3`.
- A USB SD card reader. On Windows the ffpro-plus app reads and writes the cards itself. Elsewhere, a card writer
  program such as Raspberry Pi Imager or balenaEtcher (both free).

## The Windows app

On Windows, `ffpro-plus.exe` does all of the steps below in one window, with no command line: it reads your card,
patches the image and writes a spare card. **[The user guide](docs/USER-GUIDE.md)** shows it screen by screen. Get
it from a release (or build it from `gui/` with `gui\build_exe.ps1`). Windows SmartScreen may warn about an unsigned
program the first time: choose **More info**, then **Run anyway**.

- At start it offers to restart as administrator: Windows lets only administrators read and write SD cards. Choose
  **No** to work with image files only; **Restart as administrator** at the top right offers it again.
- **Guided** walks you through it: read the card (or pick an image you have), choose your settings, create
  the patched image, write it to a spare card. An image that already has this version goes straight to writing; an
  image from an older version is offered an update. Rest the pointer on anything, or on an (i), for an
  explanation.
- **Advanced** shows everything on one page, to use in any order: read a card, patch, update a patched image (with
  new factory settings), make a stock copy, write a card.
- **Clean up images...** lists the images the app made (about 15.5 GB each), to delete the ones you no longer need.
  Only images the app made are listed, nothing is deleted without asking, and deleting a stock image (your way back
  to the original game) asks a second time.

The app runs the same checks as the command line. **Cancel** stops a job: an unfinished image is deleted, and an
unfinished card is left blank (the app says so; write it again).

## Steps

### 1. Make an image of your card

Power the machine off and take out its SD card. Reading **your own** card keeps your settings, audits and high scores,
which live on the card. (Stern's downloadable 1.05.0 or 1.06.0 image works too, but starts with factory settings.)

- **Windows, with the ffpro-plus app:** put the card in the reader, start the app as administrator, and choose
  **Read the card...** (in Advanced, **Read card to an image...**). The app reads the card up to the end of
  its last partition, then reads it again to check the image. A card is about 15.5 GB: allow 5 to 15 minutes,
  depending on the reader.
- **Windows, with Win32 Disk Imager:** in the **Image File** box, choose a folder and a file name ending in `.img`.
  Pick the card's drive, tick **Read Only Allocated Partitions**, and press **Read** (never **Write** here). Note
  the path in the Image File box: the patcher asks for it. Without the tick, a card bigger than 16 GB is read whole.
  That works, but the image is the card's full size, and the patcher copies only Stern's 15.5 GB of it anyway.
- **macOS:** `diskutil list` to find the card (for example `/dev/disk4`), then
  `sudo dd if=/dev/rdisk4 of=foo-pro-1.05.img bs=4m` (use **your** disk number: the wrong one reads the wrong disk).
- **Linux:** `lsblk` to find the card (for example `/dev/sdb`), then
  `sudo dd if=/dev/sdb of=foo-pro-1.05.img bs=4M status=progress`.

### 2. Patch the image

**Windows, without a command line:** in the app, choose your image (or drop it onto the exe's icon), choose how the
parts start, and create the patched image. See [The Windows app](#the-windows-app).

**The command line, on any system:** download this project (the green **Code** button, then **Download ZIP**, or a
release) and unzip it. Open a terminal (Windows: **Terminal** or **Command Prompt**) in the `patcher` folder and run:

| System | Command |
|---|---|
| Windows | `py ffpro_plus.py` |
| macOS / Linux | `python3 ffpro_plus.py` |

It asks for your image first: the file you saved in step 1 (in Win32 Disk Imager, the path in the **Image File**
box). The easiest way to give it is to drag the file from File Explorer or Finder onto the terminal window and press
Enter. It then checks the image and makes sure there's room for the new one (about 15.5 GB, beside your image unless
you choose another folder), before asking for this card's factory settings and what to call the new image. Or give
it everything at once:

```
python3 ffpro_plus.py check foo-pro-1.05.img
python3 ffpro_plus.py patch foo-pro-1.05.img foo-pro-1.05-plus.img
python3 ffpro_plus.py patch foo-pro-1.05.img foo-pro-1.05-plus.img --post on --magnet off --comp-secs 3 --comp-mball no
python3 ffpro_plus.py update foo-pro-1.05-plus.img foo-pro-1.05-plus-new.img --magnet on
```

`update` makes a copy of a patched image with this release and the factory settings given: an unpatch and a patch
in one copy, for moving a card to a new release or changing its factory settings.

The code for both parts always goes onto the card. The **factory settings** only choose how the card starts and what
**RESET FACTORY SETTINGS** goes back to:

| Setting | Option | Premium/LE factory setting |
|---|---|---|
| The Overdrive post on | `--post on/off` | on |
| The Overlord magnet on | `--magnet on/off` | on |
| Overdrive compensation ball save, seconds (0 = none) | `--comp-secs 0..15` | 0 |
| The compensation ball save in multiball too | `--comp-mball yes/no` | no |

All four can be changed later on the machine (see [Settings](#settings)). A part whose parts aren't fitted yet can
start switched off, and be switched on in the service menu once they are.

The patcher:
1. checks that the image is a Foo Fighters Pro 1.05.0 or 1.06.0 card;
2. rehearses every change in memory;
3. copies the image;
4. makes the changes on the copy;
5. reads them back;
6. compares the rest of the copy with your image.

If anything doesn't match, it deletes the unfinished output and stops. It also writes a small `.ffpro-plus.json`
record of what it did beside the new image.

### 3. Write the new image to a spare card

Keep your original card as it is, and write to a **spare** card.

- **Windows, with the ffpro-plus app:** after creating the patched image, choose **Write it to an SD card** (in
  Advanced, **Write an image to the card...**). Take the original card out, put the spare card in the reader, press
  **Refresh** and choose it. Before writing, the app shows the card's model and size and what it holds now, and asks you to confirm.
  It then writes, reads the card back and compares it with the image. Allow 15 to 30 minutes. If Windows then offers
  to format any of the card's partitions, choose **Cancel**: Windows can't read the machine's Linux partitions, and
  formatting would wipe them.
- **Elsewhere:** in Raspberry Pi Imager choose **Use custom** (in balenaEtcher, **Flash from file**), pick the new
  image, pick the spare card, and write.

How the app keeps a write safe:
- it offers only cards (an SD or MMC slot, or removable media in a USB reader, up to 128 GB), never the disk Windows
  is on or the one holding the image. A USB stick looks like a card to Windows, so check the name and size;
- it locks the card's volumes so nothing else writes to it meanwhile, and refuses a card whose lock switch is set;
- it blanks the card's partition table first and writes it last. A write that is stopped or fails leaves a card
  that won't start a machine, rather than one that looks good and isn't. The app says so; write the card again;
- it reads everything back without Windows' cache. A card that doesn't read back what was written is blanked again.

### 4. First power-on

Put the new card in and power on. Before a game, fire each part from the service menu to check its wiring:
**Adjustments → Feature Adjustments**, press **Minus** once to wrap to the end of the list, and set
**TEST FIRE OVERLORD MAGNET** (the last row) or **TEST FIRE OUTLANE UP POST** (the one before it) to YES. Each press
fires the part once, as the LE's code does, and the row goes back to NO. Then start a game and check:
- **Post:** let a ball go down the left outlane with the Overdrive save lit. The post should come up, and no second
  ball should be served.
- **Magnet:** in Overlord play, the magnet pulses, and a captured ball doesn't rack up extra Overlord hits.

The library writes what it does to `/dump/ffpro-plus.log` on the card, which helps if something looks wrong.

## Settings

Both parts can be switched on and off on the machine, like on the Premium/LE. Open the service menu:
**Adjustments → Feature Adjustments**, then press **Minus** once to wrap to the end of the list. The new rows follow
the Pro's own rows, as Feature Adjustments #93 to #99:

| Row | | Values | Factory |
|---|---|---|---|
| #93 | DISABLE OUTLANE UP POST | NO / YES | as chosen when patching (LE: NO) |
| #94 | OVERDRIVE COMPENSATION BALL SAVE TIME | NO BALL SAVES, 0:01 to 0:15 | as chosen (LE: NO BALL SAVES) |
| #95 | OVERDRIVE COMP. BALL SAVE IN MBALL | NO / YES | as chosen (LE: NO) |
| #96 | DISABLE OVERLORD MAGNET | NO / YES | as chosen (LE: NO) |
| #97 | STOCK PRO MODE (AFTER RESTART) | NO / YES | NO |
| #98 | TEST FIRE OUTLANE UP POST | press YES to fire | NO |
| #99 | TEST FIRE OVERLORD MAGNET | press YES to fire | NO |

- With the post switched off, an Overdrive save at the left outlane is the Pro's own save, as on a stock Pro.
- With the magnet switched off, the Overlord plays as on a stock Pro.
- The compensation ball save starts when the post comes up and ends at the recovery shot. In multiball it is given
  only when the MBALL row is YES. NO BALL SAVES is the LE's factory setting.
- **STOCK PRO MODE** makes the machine a stock Pro again without changing cards. After a restart with it set to YES,
  the library installs none of its game changes: no post, no magnet and no Insider Connected block. The game plays
  and reports to Insider Connected as a stock Pro, including the request for the achievement list. Only these rows
  stay, so you can set it back to NO. The change takes effect at the next power-on, never in the middle of a session,
  so no game is ever partly modified.
- **TEST FIRE** fires the part once, only outside a game, and with the same limits as in a game. It works even
  when the part is switched off, so wiring can be checked before the part is switched on. The row is never saved; it
  goes back to NO.
- Other changes apply at once. All of them are kept across power cycles.
- **Utilities → Resets → RESET FACTORY SETTINGS** sets these rows back to this card's factory settings (the ones
  chosen when patching) too. The difficulty presets (Install Easy, Medium, ...) leave them alone.
- The first start-up after patching applies the card's factory settings once. After that the operator's values are
  kept, until the card is patched again with different factory settings.

The values live in their own file on the card (`/dump/ffpro-plus.settings`). Stern's own settings are not touched,
so going back to a stock card leaves your settings, audits and high scores as they were.

## Undo

Put your original card back. Or make a stock copy of a patched image:
`python3 ffpro_plus.py unpatch foo-pro-1.05-plus.img foo-pro-1.05-stock.img`.

## Updating to a new release

To move a card you've been playing to a new release without losing its settings, audits and high scores:

1. Read the patched card in your machine to an image (step 1).
2. Update it with the **new** release: in the app, open the image and choose **Update it** (Guided) or
   **Update with these settings** (Advanced); on the command line,
   `python3 ffpro_plus.py update my-card.img my-card-new.img`.
3. Write the new image to a card (step 3).

Updating changes only the system partition, so everything else on the card carries over, including this project's
own settings in `/dump`. If the new patch's factory settings differ from the old one's (and when moving
from 0.2, which had none), the new factory settings apply once at the first start-up; STOCK PRO MODE is kept.

## When Stern releases new game code

Each Stern release is a new program, and ffpro-plus knows each one it supports by its exact build. So:

- **If your machine updates itself** (over the network or from a USB stick), the update replaces the game program.
  It may leave this project's files on the card; that is safe, because the library checks the program's build at
  every start-up and does nothing at all in one it doesn't know. The machine then plays as a stock Pro, and the
  service menu shows no ffpro-plus rows. (If the card was patched by a release that already knows the new version,
  the post and magnet carry on.)
- **To get the post and magnet back**, wait for an ffpro-plus release that lists the new version, then read your card,
  patch it with that release (step 2), and write it to a card (step 3). The patcher refuses a game version it doesn't
  know, so it can't be used too early by mistake.
- **To stay on a version ffpro-plus supports**, don't take the update yet, or keep your patched card and use it in place
  of the updated one. A release that adds a version keeps the older ones it supported.

## Safety

- You are adding high-voltage (48 V) coils to a machine. Disconnect power before working on it, follow Stern's manual
  for the Premium/LE wiring, fuse as Stern does, and get help if unsure.
- The library drives each part only during a game (or for a TEST FIRE row, only outside one), as one command the
  driver board ends by itself. Limits:
  - no more than 1 s of full power in one pulse;
  - no more than 5 s on in any 10 s;
  - off at every ball end, tilt and game end.

  These limits are a safety net. They don't make faulty wiring safe.
- The library starts only in Stern's Foo Fighters Pro 1.05.0 and 1.06.0 programs, checked by the program's build
  id. It hooks a spot in the program only if a checksum of that spot matches. On any other code it does nothing.
- After a game update from Stern to a version this release doesn't know, the machine plays as a stock Pro. Patch the
  new version only when this project supports it (see
  [When Stern releases new game code](#when-stern-releases-new-game-code)).

## How it works

See [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md). In short:
- only the card's system partition changes;
- one folder is added: `/usr/local/ffpro-plus`;
- Stern's start-up script becomes a copy, taken from your own image, that loads the library into the game process.

Nothing on the game partition changes.

## Building the library yourself

`payload/ffpro-plus.so` is built from `runtime/` by `runtime/build.sh` with `arm-linux-gnueabihf-gcc` (Linux, or WSL
on Windows). The build is reproducible: the same compiler version gives the same file, whose SHA-256 is in
`payload/manifest.json`. The patcher refuses a library that doesn't match that file.

To build it and run the tests (patcher tests on any OS; filesystem and qemu safety tests on Linux or WSL), see
[CONTRIBUTING.md](CONTRIBUTING.md).

## Thanks

Thanks to David Vanderburgh's [Pinball Asset Decryptor](https://github.com/davidvanderburgh/pinball-asset-decryptor)
(PAD). Its Foo Fighters Pro 1.05 port data confirmed the game build and many of the addresses this project uses, its
Spike 2 emulator is where the library was tested before it went near a real machine, and its mode runtime inspired
the designs of the hooks, the coil limits and the Insider Connected block. ffpro-plus is a separate project and does
not need PAD to run.

## License

MIT; see [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md).
