"""Names, places and wording shared by the app's modes. SPDX-License-Identifier: MIT"""
from __future__ import annotations

import os
import re
import time

import ffpro_plus as fp
import history

TITLE = f"ffpro-plus {fp.VERSION}"
IMAGE_TYPES = [("SD card images", "*.img *.raw *.bin"), ("All files", "*.*")]
CARD_SIZE = 15.5e9                                    # what a Foo Fighters Pro card's partitions add up to


# ---- names and places -----------------------------------------------------------------------------------------
def output_name(src: str, what: str) -> str:
    """The new image's name: beside src, saying what it is, and never an existing file."""
    folder = os.path.dirname(os.path.abspath(src))
    base, ext = os.path.splitext(os.path.basename(src))
    base = re.sub(r"(-ffpro-plus(-\d+(\.\d+)*)?|-stock)(-\d+)?$", "", base) or "card"
    tag = "-stock" if what == "unpatch" else f"-ffpro-plus-{fp.VERSION}"
    return unique(os.path.join(folder, base + tag + (ext or ".img")))


def unique(path: str) -> str:
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{base}-{n}{ext}"):
        n += 1
    return f"{base}-{n}{ext}"


def card_image_name() -> str:
    return unique(os.path.join(history.documents(), f"foo-pro-card-{time.strftime('%Y-%m-%d')}.img"))


def free_line(path: str, need: float = CARD_SIZE) -> tuple[bool, str]:
    """Whether there is room for an image at path, as a sentence."""
    folder = os.path.dirname(os.path.abspath(path))
    probe = folder
    while not os.path.exists(probe) and os.path.dirname(probe) != probe:
        probe = os.path.dirname(probe)
    try:
        free = fp.shutil_free(probe)
    except OSError:
        return True, ""
    drive = os.path.splitdrive(folder)[0] or folder
    if free < need + 256e6:
        return False, f"Not enough room on {drive}: it has {free / 1e9:.1f} GB free and the image needs " \
                      f"{need / 1e9:.1f} GB. Choose another place."
    return True, f"{drive} has {free / 1e9:.1f} GB free; the image needs about {need / 1e9:.1f} GB."


def friendly(f: dict) -> str:
    """Factory settings in the app's words."""
    save = "no extra ball save"
    if f["post_on"] and f["comp_secs"]:
        save = f"{f['comp_secs']} s extra ball save" + (" (in multiball too)" if f["comp_mball"] else "")
    return (f"Overdrive post {'on' if f['post_on'] else 'off'}, Overlord magnet {'on' if f['magnet_on'] else 'off'}, "
            f"{save}")


def describe_info(i: dict) -> str:
    if i["state"] == "stock":
        return f"{i['game']}, stock (not patched)"
    if i["factory"]:
        return f"{i['game']} with ffpro-plus: {friendly(i['factory'])}"
    parts = [n for n, k in (("the post", "post"), ("the magnet", "magnet")) if (i["legacy_parts"] or {}).get(k)]
    return f"{i['game']} with ffpro-plus 0.2 ({' and '.join(parts) or 'no parts'} installed)"
