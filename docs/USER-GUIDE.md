# ffpro-plus user guide

This guide shows how to use the ffpro-plus app on Windows, screen by screen. It's written for pinball owners: no
programming needed. (For the command line, on any system, see the [README](../README.md#steps).)

> **Is this for you?** ffpro-plus is for Foo Fighters **Pro** machines that have been **modified** to add the
> Premium/LE's **Overdrive post**, **Overlord magnet**, or both. It adds the code that drives those parts. Without at
> least one of them fitted and wired, it adds nothing to the game. How to add the parts:
> [HARDWARE.md](HARDWARE.md).

ffpro-plus is not made, approved or supported by Stern Pinball. Games played on a patched card are not reported to
Insider Connected.

## Contents

- [Before you start](#before-you-start)
- [Starting the app](#starting-the-app)
- [Guided mode, step by step](#guided-mode-step-by-step)
  - [1. Your card image](#1-your-card-image)
  - [2. Choose how the parts start](#2-choose-how-the-parts-start)
  - [3. Create the patched image](#3-create-the-patched-image)
  - [4. Write a spare SD card](#4-write-a-spare-sd-card)
  - [Images you've patched before](#images-youve-patched-before)
- [Advanced mode](#advanced-mode)
- [Cleaning up images](#cleaning-up-images)
- [On the machine](#on-the-machine)
- [Going back to the stock game](#going-back-to-the-stock-game)
- [Problems and messages](#problems-and-messages)

## Before you start

You need:
- a Foo Fighters Pro running code **1.05.0**, with the post and/or the magnet fitted and wired;
- a Windows PC with about **35 GB free**: each card image is about 15.5 GB, and you'll have two (your card's, and the
  patched one);
- a **USB SD card reader**;
- a **spare SD card** of 16 GB or more. Your original card stays untouched, as your way back;
- `ffpro-plus.exe`, from the project's [releases](https://github.com/Renozoic-Foundry/ffpro-plus/releases) (or built
  from the source: see [CONTRIBUTING](../CONTRIBUTING.md)).

It takes about 30 to 60 minutes, most of it waiting for the card reader.

## Starting the app

Double-click `ffpro-plus.exe`. The first time, Windows SmartScreen may warn about an unrecognised program (the app
isn't signed): choose **More info**, then **Run anyway**.

The app asks first whether to restart as administrator:

![The start-up question: restart as administrator?](images/app/01-admin-prompt.png)

Windows lets only administrators read and write SD cards, so choose **Yes** if you'll use the card reader, and
confirm Windows' own question that follows. Choose **No** to work with image files only; the **Restart as
administrator** button at the top of the window offers it again later.

The two buttons at the top right switch between **Guided** (step by step, for most people) and **Advanced**
(everything on one page). The app remembers your choice.

**Explanations everywhere:** rest the mouse pointer on a button, an option or an ⓘ for a short explanation of what it
does and what it needs.

## Guided mode, step by step

The bar under the title shows where you are: **Card image › Options › Patched image › Write card**. A ✓ marks the
steps you've done.

### 1. Your card image

![The first page: read the machine's SD card, or use an image on this computer](images/app/02-start.png)

ffpro-plus doesn't change your card directly. It works on an **image**: a copy of the whole card, saved as one file.

- **Read my machine's SD card**: makes the image from your card. Use this the first time. Your own card holds your
  settings, audits and high scores, and they all carry over. Needs administrator rights.
- **Use an image on this computer**: pick an image you made before (`.img` or `.raw`), with this app or with Win32
  Disk Imager. You can also drop an image onto the exe's icon to open it.

**Reading the card.** Turn the machine off, take the SD card out of the board in the backbox, and put it in your card
reader. Choose it in the list, check where the image will be saved, and press **Read the card**:

![Read your machine's SD card: the steps, the card list and where the image goes](images/app/03-read.png)

Only SD cards in a reader are listed, never the disk Windows is on. A USB stick looks the same as a card to Windows,
so check the name and size before you go on. Plugged in a reader after starting the app? Press **Refresh**.

![Reading the card, with progress and time left](images/app/04-reading.png)

The card is only read, never changed. The app reads it twice, to make sure the image is a perfect copy. This takes
about 5 to 15 minutes, depending on the reader. **Cancel** stops it and deletes the unfinished image.

The app then checks the image. A stock Foo Fighters Pro 1.05.0 image goes on to the options. Other images are
covered under [Images you've patched before](#images-youve-patched-before) and
[Problems and messages](#problems-and-messages).

### 2. Choose how the parts start

![Choose how the parts start: post, magnet, extra ball save](images/app/05-options.png)

The code for **both** parts always goes onto the card. These options only choose how the card **starts**: the
"factory settings" that **RESET FACTORY SETTINGS** in the service menu goes back to. You can change all of them
later, on the machine.

| Option | What it does |
|---|---|
| **Overdrive post** | When it's on, an Overdrive save at the left outlane raises the post to send the ball back into play, as on the Premium/LE, instead of serving a new ball the way the Pro does. Needs the post assembly fitted and wired. |
| **Overlord magnet** | The magnet at the Overlord grabs the ball during Overlord play, as on the Premium/LE. Needs the magnet fitted and wired. |
| **Extra ball save after the post saves a ball** | A ball save for this many seconds after the post comes up, so a ball that drains straight away comes back. 0 = none, as on the Premium/LE. |
| **...in multiball too** | Also give that ball save during multiball. Off on the Premium/LE. |
| **Use the Premium/LE's settings** | Sets everything as Stern sets it on a new Premium/LE: post on, magnet on, no extra ball save. |

Only fitted one of the parts so far? Switch the other one **off**: it can be switched on in the service menu once
it's fitted. Every ⓘ explains its option:

![An explanation shown for the Overdrive post](images/app/06-tooltip.png)

The line under the options sums up how the card will start. Below it are the new image's name (beside your image,
unless you press **Change...**) and whether there's room for it.

### 3. Create the patched image

Press **Create the patched image**:

![Creating the patched image, with progress](images/app/07-creating.png)

The app copies your image, makes the changes on the copy, reads them back, and checks the rest of the copy against
your image. Your image is only read. This takes a few minutes. **Cancel** stops it and deletes the unfinished copy.

![Your patched image is ready: created and checked](images/app/08-patched.png)

Press **Write it to an SD card** to go on, or **Finish without writing** to write it another time (open it again
later with **Use an image on this computer**).

### 4. Write a spare SD card

![Write the image to a spare SD card: the steps and the card list](images/app/09-write.png)

1. Take your **original** card out of the reader and keep it safe. It's your way back to the stock game.
2. Put a **spare** card of 16 GB or more in the reader. Everything on it will be replaced.
3. Press **Refresh**, choose the card, and press **Write the card**.

The app shows exactly what it's about to do, and asks you to confirm:

![Confirm: write this image onto this card?](images/app/10-confirm.png)

Check the card's name and size, and what it holds now: a new or spare card shows as blank or "another kind of disk",
while your machine's original card shows as a Foo Fighters Pro card. Not sure it's the right one? Choose **No**:
nothing is changed.

![Writing the card, with progress](images/app/11-writing.png)

The app writes the image, then reads the whole card back and compares it with the image. This takes about 15 to 30
minutes. Leave the card in the reader until it's done.

![All done: the card is written and checked, with the next steps](images/app/12-done.png)

**When Windows offers to format the card, choose Cancel.** Windows can't read the machine's Linux partitions and
calls them unformatted; formatting would wipe them. Then eject the card in Windows and see
[On the machine](#on-the-machine).

### Images you've patched before

Open a patched image and the app tells you what it holds.

**Made with this version**: it's ready to write. **Write it to an SD card**, or **Change its factory settings...** to
make a copy that starts differently:

![This image already has ffpro-plus 0.3.0: up to date](images/app/13-current.png)

**Made with an older version**: **Update it...** makes an updated copy, with the current code and the factory
settings you choose. The card's settings, audits and high scores carry over. This is also how to move a card you've
been playing to a new release: read the card in your machine, update the image, and write a spare card.

![This image has an older ffpro-plus: update it](images/app/14-old.png)

## Advanced mode

Advanced shows everything on one page, to use in any order:

![Advanced mode: SD card, card image, factory settings and new image on one page](images/app/15-advanced.png)

- **SD card**: choose a card, then **Read card to an image...** (saves the card as an image, and opens it below) or
  **Write an image to the card...** (asks which image, then confirms as in Guided mode).
- **1. Card image**: the image to work on. **Browse...** to choose one. The line below says what it is.
- **2. Factory settings**: how the new card starts, as in [Guided mode](#2-choose-how-the-parts-start). For a patched
  image, they start as that image's.
- **3. New image**: the name of the new image, and whether there's room for it.
- The buttons below depend on the image:
  - a stock image: **Patch**;
  - a patched image: **Update with these settings** (the current code, with the factory settings above), or
    **Make stock copy** (Stern's game as it came, keeping the card's settings, audits and high scores).

When a job finishes, the app offers to open the folder holding the new image.

## Cleaning up images

Card images are big: about 15.5 GB each. **Clean up images...** at the top lists the images this app made, to delete
the ones you no longer need:

![Clean up images: the images this app made, with what each one is](images/app/16-cleanup.png)

- Only images **this app made** are listed; images from elsewhere (and images changed since) never are.
- Tick the ones to delete and press **Delete selected**. The app asks first, and deleted images don't go to the
  Recycle Bin.
- A **stock** image is your way back to the original game. Deleting one asks a second time, with a stronger warning
  if it's your last one. Keep at least one image of your original card, or keep the original card itself.

## On the machine

Put the new card in the machine and power on. Before playing, fire each part from the service menu to check its
wiring: **Adjustments → Feature Adjustments**, press **Minus** once to jump to the end of the list, and set
**TEST FIRE OVERLORD MAGNET** (#99) or **TEST FIRE OUTLANE UP POST** (#98) to YES. Each press fires the part once.

Then play a game:
- **Post:** let a ball go down the left outlane with the Overdrive save lit. The post comes up, and no second ball is
  served.
- **Magnet:** in Overlord play, the magnet grabs the ball.

The rows that switch the parts on and off, and the other settings, are listed in the
[README's Settings section](../README.md#settings).

## Going back to the stock game

- Put your **original card** back in the machine, or
- write a **stock image** to a card: the image you read from your original card, or a stock copy made with
  **Make stock copy** in Advanced mode (it keeps the patched card's settings, audits and high scores).

## Problems and messages

| You see | What to do |
|---|---|
| **Read the card...** is greyed out, or "needs administrator rights" | Press **Restart as administrator** at the top, and say Yes to Windows' question. |
| Your card isn't in the list | Check that it's pushed fully into the reader, and press **Refresh**. A disk that isn't offered (the one Windows is on, a big hard disk) is counted in the note below the list. |
| "Windows is using the card" | Close any File Explorer window, or other program, showing the card, then try again. |
| "the card is write-protected" | Slide the little lock switch on the side of the card up, away from LOCK, and put the card back. |
| "the card read differently twice" | Try another card reader or USB port: the reader, the card or the cable isn't reading reliably. |
| "this image needs a card of at least ... GB" | Use a bigger spare card: some "16 GB" cards are a little smaller than others. |
| "not a Foo Fighters Pro 1.05.0 card" | ffpro-plus works only on the Foo Fighters **Pro** with code **1.05.0**. Update the machine to 1.05.0 with Stern's own update first. |
| "...exists already: choose a new name" | Nothing is ever overwritten. Choose another name with **Change...** or **Save as...**. |
| Not enough free space | Free some space, or save the new image on another drive with **Change...** or **Save as...**. |
| A write was cancelled or failed, and "the card was left blank" | The card was blanked on purpose, so it can't start a machine half-written. Write it again. |
| Windows offers to format the card | Choose **Cancel**. The card is fine: Windows just can't read the machine's partitions. |
| Something looks wrong on the machine | The card keeps a log at `/dump/ffpro-plus.log`. Put your original card back, and ask on the project's GitHub [issues](https://github.com/Renozoic-Foundry/ffpro-plus/issues). |

**Show details**, at the bottom right of the window, shows everything the app has done in this session, which is
useful when asking for help.
