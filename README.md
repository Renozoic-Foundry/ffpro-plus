# ffpro-plus

Premium/LE **Overdrive post** and **Overlord magnet** behaviour for a Stern **Foo Fighters Pro** running game code
**1.05.0**, for owners who have fitted the Premium/LE parts to their Pro.

The patcher takes an image of your own Foo Fighters Pro 1.05.0 SD card and writes a new image with this project's
small runtime library added. Your image is only read. It runs on Windows 11, macOS and Linux and needs nothing but
Python 3.

> **Not made, approved or supported by Stern Pinball, Inc.** "Stern", "Foo Fighters" and related names belong to their
> owners and are used here only to say what this works with. This project contains none of Stern's code, artwork,
> sound or text, and decrypts nothing. You need your own copy of the game code. Use it at your own risk: see
> [Safety](#safety). Games played on a patched card are not reported to Insider Connected: see
> [Insider Connected](#insider-connected).

**Status: 0.2.1, in testing.** It has been developed and tested on one machine. Please report what you find.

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

- A Foo Fighters **Pro** running **1.05.0**. The patcher checks the exact program and refuses anything else.
- The Premium/LE parts fitted and wired. See [docs/HARDWARE.md](docs/HARDWARE.md). With the code installed but no
  parts fitted, the game drives two unused outputs, and nothing should happen.
- An image (`.raw` or `.img`) of your card, and room on your computer for a second one (about 16 GB).
- A spare SD card at least as large as your original, so the original card can stay untouched as your way back.
- Python 3.8 or newer: <https://www.python.org/downloads/>. macOS and most Linux systems may already have `python3`.
- A card writer program, such as Raspberry Pi Imager or balenaEtcher (both free, on all three systems).

## Steps

### 1. Make an image of your card

Power the machine off and take out its SD card. Reading **your own** card keeps your settings, audits and high scores,
which live on the card. (Stern's downloadable 1.05.0 image works too, but starts with factory settings.)

- **Windows 11:** Win32 Disk Imager: in the **Image File** box, choose a folder and a file name ending in `.img`.
  Pick the card's drive, tick **Read Only Allocated Partitions**, and press **Read** (never **Write** here). Note
  the path in the Image File box: the patcher asks for it. Without the tick, a card bigger than 16 GB is read whole.
  That works, but the image is the card's full size, and the patcher copies only Stern's 15.5 GB of it anyway.
- **macOS:** `diskutil list` to find the card (for example `/dev/disk4`), then
  `sudo dd if=/dev/rdisk4 of=foo-pro-1.05.img bs=4m` (use **your** disk number: the wrong one reads the wrong disk).
- **Linux:** `lsblk` to find the card (for example `/dev/sdb`), then
  `sudo dd if=/dev/sdb of=foo-pro-1.05.img bs=4M status=progress`.

### 2. Patch the image

Download this project (the green **Code** button, then **Download ZIP**, or a release) and unzip it. Open a terminal
(Windows: **Terminal** or **Command Prompt**) in the `patcher` folder and run:

| System | Command |
|---|---|
| Windows | `py ffpro_plus.py` |
| macOS / Linux | `python3 ffpro_plus.py` |

It asks for your image first: the file you saved in step 1 (in Win32 Disk Imager, the path in the **Image File**
box). The easiest way to give it is to drag the file from File Explorer or Finder onto the terminal window and press
Enter. It then checks the image and makes sure there's room for the new one (about 15.5 GB, beside your image unless
you choose another folder), before asking which parts to install and what to call the new image. Or give it
everything at once:

```
python3 ffpro_plus.py check foo-pro-1.05.img
python3 ffpro_plus.py patch foo-pro-1.05.img foo-pro-1.05-plus.img --post yes --magnet yes
```

The patcher:
1. checks that the image is a Foo Fighters Pro 1.05.0 card;
2. rehearses every change in memory;
3. copies the image;
4. makes the changes on the copy;
5. reads them back;
6. compares the rest of the copy with your image.

If anything doesn't match, it deletes the unfinished output and stops. It also writes a small `.ffpro-plus.json`
record of what it did beside the new image.

### 3. Write the new image to a spare card

In Raspberry Pi Imager choose **Use custom** (in balenaEtcher, **Flash from file**), pick the new image, pick the
**spare** card, and write. Keep your original card as it is.

### 4. First power-on

Put the new card in, power on, and start a game. Then check:
- **Post:** let a ball go down the left outlane with the Overdrive save lit. The post should come up, and no second
  ball should be served.
- **Magnet:** in Overlord play, the magnet pulses, and a captured ball doesn't rack up extra Overlord hits.

The library writes what it does to `/dump/ffpro-plus.log` on the card, which helps if something looks wrong.

## Settings

What is installed is chosen when you patch. To change it, patch your original image again.

Each installed part can be switched off on the machine, like on the Premium/LE. Open the service menu:
**Adjustments → Feature Adjustments**, then press **Minus** once to wrap to the end of the list. The new rows follow
the Pro's own rows (with both parts installed, Feature Adjustments #93 to #97):

| Row | Values | Factory | Shown when |
|---|---|---|---|
| DISABLE OUTLANE UP POST | NO / YES | NO | the post code is installed |
| OVERDRIVE COMPENSATION BALL SAVE TIME | NO BALL SAVES, 0:01 to 0:15 | NO BALL SAVES | the post code is installed |
| OVERDRIVE COMP. BALL SAVE IN MBALL | NO / YES | NO | the post code is installed |
| DISABLE OVERLORD MAGNET | NO / YES | NO | the magnet code is installed |
| STOCK PRO MODE (AFTER RESTART) | NO / YES | NO | always |

- With the post switched off, an Overdrive save at the left outlane is the Pro's own save, as on a stock Pro.
- With the magnet switched off, the Overlord plays as on a stock Pro.
- The compensation ball save starts when the post comes up and ends at the recovery shot. In multiball it is given
  only when the MBALL row is YES. NO BALL SAVES is the LE's factory setting.
- **STOCK PRO MODE** makes the machine a stock Pro again without changing cards. After a restart with it set to YES,
  the library installs none of its game changes: no post, no magnet and no Insider Connected block. The game plays
  and reports to Insider Connected as a stock Pro, including the request for the achievement list. Only these rows
  stay, so you can set it back to NO. The change takes effect at the next power-on, never in the middle of a session,
  so no game is ever partly modified.
- Other changes apply at once. All of them are kept across power cycles.
- **Utilities → Resets → RESET FACTORY SETTINGS** sets these rows back to their factory values too. The difficulty
  presets (Install Easy, Medium, ...) leave them alone.

The values live in their own file on the card (`/dump/ffpro-plus.settings`). Stern's own settings are not touched,
so going back to a stock card leaves your settings, audits and high scores as they were.

## Undo

Put your original card back. Or make a stock copy of a patched image:
`python3 ffpro_plus.py unpatch foo-pro-1.05-plus.img foo-pro-1.05-stock.img`.

## Updating to a new release

The patcher won't patch an image that's already patched. To move a card you've been playing to a new release
without losing its settings, audits and high scores:

1. Read the patched card in your machine to an image (step 1).
2. Make a stock copy of that image with the **new** release's patcher:
   `python3 ffpro_plus.py unpatch my-card.img my-card-stock.img`.
3. Patch the stock copy (step 2) and write it to a card (step 3).

Unpatching and patching change only the system partition, so everything else on the card carries over, including
this project's own settings in `/dump`.

## Safety

- You are adding high-voltage (48 V) coils to a machine. Disconnect power before working on it, follow Stern's manual
  for the Premium/LE wiring, fuse as Stern does, and get help if unsure.
- The library drives each part only during a game, as one command the driver board ends by itself. Limits:
  - no more than 1 s of full power in one pulse;
  - no more than 5 s on in any 10 s;
  - off at every ball end, tilt and game end.

  These limits are a safety net. They don't make faulty wiring safe.
- The library starts only in Stern's Foo Fighters Pro 1.05.0 program, checked by the program's build id. It hooks a
  spot in the program only if a checksum of that spot matches. On any other code it does nothing.
- A game update from Stern replaces the patched files, which makes the machine stock again. Patch the new version
  only when this project supports it.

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
