"""Every explanation the app shows, in one place, written for pinball owners rather than programmers.
SPDX-License-Identifier: MIT"""

APP_LINE = "Premium/LE Overdrive post and Overlord magnet for a Foo Fighters Pro 1.05.0"
NOT_STERN = ("Not made, approved or supported by Stern Pinball. Games played on a patched card are not reported to "
             "Insider Connected.")

ADMIN_PROMPT = ("ffpro-plus can read your machine's SD card and write the new one for you. Windows only allows that "
                "for programs run as administrator.\n\nRestart ffpro-plus as administrator now?\n\n(Choose No to "
                "work with image files only. You can restart as administrator later.)")
ADMIN_NEEDED = "Reading or writing an SD card needs administrator rights."

TIPS = {
    "read": "Copies everything on your machine's SD card into one file on this computer: about 15.5 GB. The card "
            "itself is only read, never changed. You need a USB SD card reader. It takes about 5 to 15 minutes, "
            "and the card is read twice to make sure the copy is perfect.",
    "pick": "Use a card image you already have on this computer (.img or .raw): one this app made, or one made "
            "with Win32 Disk Imager. Your image is only read; the app always writes a new file.",
    "post": "The Premium/LE's up-post in the left outlane. When it's on, an Overdrive save at the left outlane "
            "raises the post to send the ball back into play, as on the Premium/LE, instead of serving a new ball "
            "the way the Pro does. Needs the post assembly fitted and wired. Not fitted yet? Turn it off for now, "
            "and turn it on later in the service menu (Feature Adjustment #93).",
    "magnet": "The Premium/LE's magnet at the Overlord, which grabs the ball during Overlord play. Needs the magnet "
              "fitted and wired. Not fitted yet? Turn it off for now, and turn it on later in the service menu "
              "(Feature Adjustment #96).",
    "comp": "Extra help when the post saves a ball: a ball save for this many seconds after the post comes up, so a "
            "ball that drains anyway is given back. 0 means no extra ball save, as on the Premium/LE.",
    "mball": "Also give that extra ball save during multiball. Off on the Premium/LE.",
    "le": "Set everything as Stern sets it on a new Premium/LE: post on, magnet on, no extra ball save.",
    "factory": "These are the settings the card starts with, and the ones RESET FACTORY SETTINGS in the service menu "
               "goes back to. The code for both parts always goes onto the card, so you can change any of this "
               "later on the machine: service menu, Adjustments, Feature Adjustments #93 to #96.",
    "write": "Replaces everything on the SD card with the image. Use a spare card of 16 GB or more, never your "
             "original card: keep that one as it is, as your way back. Writing takes about 15 to 30 minutes, and "
             "the whole card is read back afterwards to check it.",
    "cards": "Only SD cards in a card reader are listed, never the disk Windows is on. A USB stick looks the same as "
             "a card to Windows, so unplug any USB sticks before you write a card.",
    "refresh": "Look for card readers and cards again, after you plug one in or swap cards.",
    "cleanup": "Card images are big (about 15.5 GB each). This lists the images this app made, so you can delete "
               "the ones you no longer need. Keep at least one image of your original card.",
    "update": "Makes a new copy of this image with this version of ffpro-plus and the settings you choose. Your "
              "image is only read.",
    "unpatch": "Makes a stock copy of this patched image: Stern's game as it came, with your settings, audits and "
               "high scores kept.",
    "save_as": "Where the new image goes. It needs about 15.5 GB of free space.",
    "mode": "Guided walks you through every step. Advanced shows everything on one page.",
}

READ_STEPS = ("1.  Turn the machine off and take the SD card out of the board in the backbox.\n"
              "2.  Put the card in your card reader.\n"
              "3.  Choose it below and press Read the card.")
WRITE_STEPS = ("1.  Take your original card out of the reader, and keep it safe.\n"
               "2.  Put a spare SD card of 16 GB or more in the reader.\n"
               "3.  Choose it below and press Write the card.")
AFTER_WRITE = ("1.  Eject the card in Windows. If Windows offers to format any part of it, choose Cancel: Windows "
               "can't read the machine's partitions, and formatting would wipe them.\n"
               "2.  Put the card in the machine and turn it on.\n"
               "3.  Check the wiring: in the service menu, open Adjustments, Feature Adjustments, press Minus once to "
               "jump to the end, and set TEST FIRE OUTLANE UP POST (#98) or TEST FIRE OVERLORD MAGNET (#99) to YES. "
               "Each press fires the part once.\n"
               "4.  Play a game: an Overdrive save at the left outlane raises the post, and the magnet works in "
               "Overlord play.")

REPO_URL = "https://github.com/Renozoic-Foundry/ffpro-plus"
HARDWARE_URL = REPO_URL + "/blob/main/docs/HARDWARE.md"
HARDWARE_TITLE = "For Pros with the Premium/LE parts added"
HARDWARE_NOTE = ("This utility is for Foo Fighters Pro machines that have been modified to add the Premium/LE's "
                 "Overdrive post, Overlord magnet, or both. Without at least one of those parts fitted and wired, it "
                 "adds nothing to the game. How to add the parts is explained in the project on GitHub.")
HARDWARE_SHORT = ("For a Foo Fighters Pro with the Premium/LE's Overdrive post and/or Overlord magnet added: without "
                  "them, this adds nothing to the game.")
HARDWARE_LINK = "How to add the parts (GitHub)"
