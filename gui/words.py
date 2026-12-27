"""Every explanation the app shows, in one place, written for pinball owners rather than programmers.
SPDX-License-Identifier: MIT"""

APP_LINE = "Premium/LE Overdrive post and Overlord magnet for a Foo Fighters Pro 1.05.0 or 1.06.0"
NOT_STERN = ("Not made, approved or supported by Stern Pinball. Games played on a patched card are not reported to "
             "Insider Connected.")

ADMIN_PROMPT = ("Reading and writing SD cards needs administrator rights.\n\nRestart as administrator now?\n\n"
                "(No: work with image files only.)")
ADMIN_NEEDED = "Reading or writing an SD card needs administrator rights."
ADMIN_HINT = "To read or write a card, use Restart as administrator (top right)."

TIPS = {
    "read": "Copies your machine's SD card to a file on this computer (about 15.5 GB, 5 to 15 minutes). The card is "
            "only read.",
    "pick": "A card image (.img or .raw) made with this app or with Win32 Disk Imager. It is only read.",
    "post": "The up-post in the left outlane: an Overdrive save raises it instead of serving a new ball. Needs the "
            "post fitted. Not fitted yet? Leave it off; switch it on later in the service menu (#93).",
    "magnet": "The magnet at the Overlord grabs the ball during Overlord play. Needs the magnet fitted. Not fitted "
              "yet? Leave it off; switch it on later in the service menu (#96).",
    "comp": "A ball save for this many seconds after the post comes up. 0 = none, as on the Premium/LE.",
    "mball": "Give that ball save in multiball too. Off on the Premium/LE.",
    "le": "Post on, magnet on, no extra ball save: as Stern sets a Premium/LE.",
    "factory": "How the card starts, and what RESET FACTORY SETTINGS goes back to. Change them any time on the "
               "machine: Adjustments, Feature Adjustments #93 to #96.",
    "write": "Replaces everything on the card with the image (15 to 30 minutes, then checked). Use a spare card, "
             "never your original.",
    "cards": "Only SD cards in a reader are listed, never the Windows disk. A USB stick looks like a card to "
             "Windows: unplug USB sticks before writing.",
    "refresh": "Look for cards again after plugging one in or swapping cards.",
    "cleanup": "Delete images this app made (about 15.5 GB each). Keep at least one image of your original card.",
    "update": "Makes an updated copy with this version and these settings. Your image is only read.",
    "unpatch": "Makes a stock copy: Stern's game as it came, keeping your settings, audits and high scores.",
    "save_as": "Where the new image goes (needs about 15.5 GB free).",
    "mode": "Guided goes step by step. Advanced shows everything on one page.",
}

READ_STEPS = ("1.  Turn the machine off and take out its SD card.\n"
              "2.  Put the card in your card reader and choose it below.")
WRITE_STEPS = ("1.  Take your original card out and keep it safe.\n"
               "2.  Put a spare card (16 GB or more) in the reader and choose it below.")
AFTER_WRITE = ("1.  Eject the card. If Windows offers to format it, choose Cancel.\n"
               "2.  Put it in the machine and turn it on.\n"
               "3.  Test each part: Adjustments, Feature Adjustments, TEST FIRE (#98 post, #99 magnet).")

REPO_URL = "https://github.com/Renozoic-Foundry/ffpro-plus"
HARDWARE_URL = REPO_URL + "/blob/main/docs/HARDWARE.md"
HARDWARE_TITLE = "Only for a Pro with the Premium/LE parts added"
HARDWARE_NOTE = "Without the Overdrive post or the Overlord magnet fitted, this adds nothing to your game."
HARDWARE_SHORT = ("For a Foo Fighters Pro with the Premium/LE's Overdrive post and/or Overlord magnet added: without "
                  "them, this adds nothing to the game.")
HARDWARE_LINK = "How to add the parts"
