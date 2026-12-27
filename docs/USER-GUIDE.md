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
  - [2. Choose your settings](#2-choose-your-settings)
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
- a Foo Fighters Pro running code **1.05.0** or **1.06.0**, with the post and/or the magnet fitted and wired;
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

Choose **Yes** to read or write SD cards (Windows allows that only for administrators), and confirm Windows' own
question that follows. Choose **No** to work with image files only; **Restart as administrator**, at the top right,
offers it again later.

The two buttons at the top right switch between **Guided** (step by step, for most people) and **Advanced**
(everything on one page). The app remembers your choice.

Rest the mouse pointer on a button, an option or an ⓘ for a short explanation.

## Guided mode, step by step

The bar under the title shows the four steps: **Image › Settings › Patch › Write**. A ✓ marks the ones you've done.

### 1. Your card image

![Where's your game? On the machine's SD card, or in an image on this computer](images/app/02-start.png)

ffpro-plus works on an **image**: a copy of the whole SD card, saved as one file.

- **On my machine's SD card → Read the card...**: use this the first time. Your own card holds your settings, audits
  and high scores, and they all carry over. Needs administrator rights.
- **In an image on this computer → Choose an image...**: an image you made before (`.img` or `.raw`), with this app or
  with Win32 Disk Imager. You can also drop an image onto the exe's icon.

To read the card, turn the machine off, take out its SD card and put it in your card reader. Choose it in the list
and press **Read the card**:

![Read your SD card](images/app/03-read.png)

Only SD cards are listed, never the disk Windows is on. A USB stick looks like a card to Windows, so check the name
and size. Plugged the reader in after starting the app? Press **Refresh**.

![Reading the card](images/app/04-reading.png)

The card is only read, never changed. It's read twice, to make sure the copy is perfect: 5 to 15 minutes.

The app then checks the image. A stock Foo Fighters Pro 1.05.0 or 1.06.0 image goes on to the settings. For other images, see
[Images you've patched before](#images-youve-patched-before) and [Problems and messages](#problems-and-messages).

### 2. Choose your settings

![Choose your settings: post, magnet, extra ball save](images/app/05-options.png)

The code for **both** parts always goes onto the card. These settings only choose how the card **starts**, and what
**RESET FACTORY SETTINGS** in the service menu goes back to. You can change them all later, on the machine.

| Setting | What it does |
|---|---|
| **Overdrive post** | An Overdrive save at the left outlane raises the post to send the ball back into play, instead of serving a new ball. Needs the post fitted and wired. |
| **Overlord magnet** | The magnet grabs the ball during Overlord play. Needs the magnet fitted and wired. |
| **Extra ball save after a post save** | A ball save for this many seconds after the post comes up. 0 = none, as on the Premium/LE. |
| **...in multiball too** | Also give that ball save in multiball. Off on the Premium/LE. |
| **Premium/LE settings** | Post on, magnet on, no extra ball save: as Stern sets a Premium/LE. |

Only fitted one part so far? Switch the other **off**, and switch it on in the service menu once it's fitted. Rest
the pointer on an ⓘ for an explanation:

![An explanation shown for the Overdrive post](images/app/06-tooltip.png)

**Save as** is the new image's name, beside your image unless you press **Change...**. If there isn't room for it,
the app says so here.

### 3. Create the patched image

Press **Create the patched image**:

![Creating the patched image](images/app/07-creating.png)

The app copies your image, changes the copy, and checks it against your image. Your image is only read. **Cancel**
stops it and deletes the unfinished copy.

![Patched image ready](images/app/08-patched.png)

Press **Write it to an SD card**, or **Finish without writing** to write it another time (open it later with
**Choose an image...**).

### 4. Write a spare SD card

![Write a spare SD card](images/app/09-write.png)

1. Take your **original** card out and keep it safe: it's your way back to the stock game.
2. Put a **spare** card of 16 GB or more in the reader, press **Refresh**, choose it, and press **Write the card**.

The app shows what it's about to do and asks you to confirm:

![Confirm: write this image onto this card?](images/app/10-confirm.png)

Check the card's name and size, and what it holds now: a spare card shows as blank or "another kind of disk", while
your original card shows as a Foo Fighters Pro card. Not sure? Choose **No**: nothing is changed.

![Writing the card](images/app/11-writing.png)

The app writes the image, then reads the whole card back to check it: 15 to 30 minutes. Leave the card in the reader.

![All done: card written and checked](images/app/12-done.png)

**If Windows offers to format the card, choose Cancel.** Windows can't read the machine's partitions; formatting
would wipe them. Then see [On the machine](#on-the-machine).

### Images you've patched before

**Made with this version**: it's ready. **Write it to an SD card**, or **Change settings...** to make a copy that
starts differently.

![Ready to write: up to date](images/app/13-current.png)

**Made with an older version**: **Update it...** makes an updated copy with the current code and the settings you
choose. Your settings, audits and high scores carry over. This is also how to move a card you've been playing to a
new release: read the card, update the image, write a spare card.

![This image needs an update](images/app/14-old.png)

## Advanced mode

Advanced shows everything on one page, to use in any order:

![Advanced mode: SD card, card image, factory settings and new image on one page](images/app/15-advanced.png)

- **SD card**: choose a card, then **Read card to an image...** (saves the card as an image, and opens it below) or
  **Write an image to the card...** (asks which image, then confirms as in Guided mode).
- **1. Card image**: the image to work on. **Browse...** to choose one. The line below says what it is.
- **2. Factory settings**: how the new card starts, as in [Guided mode](#2-choose-your-settings). For a patched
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
| **Read the card...** is greyed out, or "needs administrator rights" | Press **Restart as administrator** at the top right, and say Yes to Windows' question. |
| Your card isn't in the list | Check that it's pushed fully into the reader, and press **Refresh**. A disk that isn't offered (the one Windows is on, a big hard disk) is counted in the note below the list. |
| "Windows is using the card" | Close any File Explorer window, or other program, showing the card, then try again. |
| "the card is write-protected" | Slide the little lock switch on the side of the card up, away from LOCK, and put the card back. |
| "the card read differently twice" | Try another card reader or USB port: the reader, the card or the cable isn't reading reliably. |
| "this image needs a card of at least ... GB" | Use a bigger spare card: some "16 GB" cards are a little smaller than others. |
| "not a Foo Fighters Pro 1.05.0 or 1.06.0 card" | ffpro-plus works only on the Foo Fighters **Pro** with code **1.05.0** or **1.06.0**. If the machine has newer code from Stern, look for a newer ffpro-plus release. |
| "...is not one this release knows" | The card has game code this release doesn't support yet. See "When Stern releases new game code" in the README. |
| "...exists already: choose a new name" | Nothing is ever overwritten. Choose another name with **Change...** or **Save as...**. |
| Not enough free space | Free some space, or save the new image on another drive with **Change...** or **Save as...**. |
| A write was cancelled or failed, and "the card was left blank" | The card was blanked on purpose, so it can't start a machine half-written. Write it again. |
| Windows offers to format the card | Choose **Cancel**. The card is fine: Windows just can't read the machine's partitions. |
| Something looks wrong on the machine | The card keeps a log at `/dump/ffpro-plus.log`. Put your original card back, and ask on the project's GitHub [issues](https://github.com/Renozoic-Foundry/ffpro-plus/issues). |

**Show details**, at the bottom right of the window, shows everything the app has done in this session, which is
useful when asking for help.
