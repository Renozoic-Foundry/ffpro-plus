#!/usr/bin/env python3
"""ffpro-plus patcher: adds the Premium/LE Overdrive post and Overlord magnet code to a copy of a
Stern Foo Fighters PRO 1.05.0 or 1.06.0 SD card image.

    python3 ffpro_plus.py                                   (asks for everything)
    python3 ffpro_plus.py check  IMAGE
    python3 ffpro_plus.py patch  IMAGE OUTPUT [--post on|off] [--magnet on|off] [--comp-secs 0..15]
                                              [--comp-mball yes|no]
    python3 ffpro_plus.py unpatch IMAGE OUTPUT

What it changes, on the card's system partition only:
  * adds /usr/local/ffpro-plus/ (the runtime library, this card's factory settings, a note)
  * makes /etc/init.d/game_monitor, Stern's start-up script, a copy of that script taken from YOUR image, whose one
    line that starts the game also loads the library into the game. On a card the machine has updated itself it is a
    link into /spk/packages; on Stern's downloadable image it is the script itself, and a copy of the original is kept
    in the folder.
Nothing on the game partition, the settings (/data) or the logs (/dump) partitions changes, nothing is decrypted,
and the input image is only read. `unpatch` puts Stern's script (or the link) back and removes the folder.

Pure Python 3.8+ standard library: Windows, macOS and Linux alike.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ext2fs import S_IFLNK, S_IFMT, S_IFREG, Ext, ExtError  # noqa: E402

VERSION = "1.0.0"
RELEASE_TIME = 1797120000          # file times written onto the card (fixed, so a patch is reproducible)

HERE = os.path.dirname(os.path.abspath(__file__))
PAYLOAD = os.environ.get("FFPRO_PLUS_PAYLOAD") or os.path.join(os.path.dirname(HERE), "payload")

# The game programs this release knows, by the SHA-256 of /foo_fighters_pro/game on the game partition.
KNOWN_GAMES = {
    "a0c4df719036ea6173eb5f36a0454c90d022b349dfb77146892e940fa1f970b3": "Foo Fighters Pro 1.05.0",
    "8fc118482cb9af4cf20a0f9adf0f981dbcc597834c5d1786fb79c6b17483024b": "Foo Fighters Pro 1.06.0",
}
SUPPORTED = " or ".join(n.split()[-1] for n in KNOWN_GAMES.values())     # "1.05.0 or 1.06.0"
GAME_FILE = "/foo_fighters_pro/game"
MONITOR = "/etc/init.d/game_monitor"
MONITOR_TARGET = "../../spk/packages/spike-2_7_0/etc/init.d/game_monitor"
MONITOR_SCRIPT = "/spk/packages/spike-2_7_0/etc/init.d/game_monitor"
STOCK_SCRIPT_SHA256 = {"a0e8d52cd7c5e97ceabd6585a587ede239893eb0496fa473a4aa55c1eef42f93"}
GAME_LINE = b"\n\t$1\n"

DIR = "/usr/local/ffpro-plus"
LIB = DIR + "/ffpro-plus.so"
CFG = DIR + "/ffpro-plus.cfg"
NOTE = DIR + "/README.txt"
ORIG = DIR + "/game_monitor.stern"     # Stern's script, kept when it was a file (a downloadable image), for unpatch
MARK = b"# ffpro-plus:"

CHUNK = 16 << 20


class Refused(Exception):
    pass


def say(*a) -> None:
    print(*a, flush=True)


# ---- the image ------------------------------------------------------------------------------------------------
def partitions(f) -> list[tuple[int, int, int]]:
    """(number, byte offset, byte length) of every MBR partition, logical ones too."""
    f.seek(0)
    mbr = f.read(512)
    if len(mbr) != 512 or mbr[510:512] != b"\x55\xaa":
        raise Refused("this file has no MBR partition table: is it a whole SD card image (.raw/.img)?")
    out = []
    for i in range(4):
        e = mbr[446 + 16 * i:462 + 16 * i]
        t, (start, n) = e[4], struct.unpack("<II", e[8:16])
        if t == 0xEE:
            raise Refused("this is a GPT disk, not a Spike 2 card image")
        if t in (0x05, 0x0F, 0x85) and n:
            ebr, num = start, 5
            for _ in range(64):
                f.seek(ebr * 512)
                b = f.read(512)
                if len(b) != 512 or b[510:512] != b"\x55\xaa":
                    break
                s1, n1 = struct.unpack("<II", b[454:462])
                if n1:
                    out.append((num, (ebr + s1) * 512, n1 * 512))
                    num += 1
                s2, n2 = struct.unpack("<II", b[470:478])
                if not n2:
                    break
                ebr = start + s2
        elif t and n:
            out.append((i + 1, start * 512, n * 512))
    return out


class Card:
    """The partitions of a Spike 2 image that matter here, opened read-only."""

    def __init__(self, path: str, f=None, size: int | None = None):
        """path, or an open reader `f` (seek/read: an SD card, see sdcard.py) of `size` bytes, named `path`."""
        self.path = path
        self.f = f or open(path, "rb")
        self.size = size if f else os.path.getsize(path)
        self.parts = partitions(self.f)
        # Everything the card uses ends with its last partition. A card bigger than Stern's layout (a 32 GB card
        # read whole, say) has unused space after that, which is not copied: the new image ends here.
        self.end = max((off + ln for _, off, ln in self.parts), default=0)
        if self.end > self.size:
            raise Refused(f"this image is shorter than its own partition table says ({self.size / 1e9:.2f} GB of "
                          f"{self.end / 1e9:.2f} GB): it was not read completely. Read the card again.")
        self.system = self.game = None
        for num, off, ln in self.parts:
            if off + ln > self.size:
                continue
            try:
                fs = Ext(self.f, off)
            except ExtError:
                continue
            if self.game is None and fs.exists(GAME_FILE):
                self.game = (num, off, ln)
            elif self.system is None and fs.exists("/etc/init.d") and fs.exists(MONITOR):
                self.system = (num, off, ln)
        if not self.game:
            raise Refused(f"no game partition with {GAME_FILE}: not a Foo Fighters Pro card image")
        if not self.system:
            raise Refused("no Spike 2 system partition found in this image")

    def close(self) -> None:
        self.f.close()

    def game_sha256(self) -> str:
        fs = Ext(self.f, self.game[1])
        return hashlib.sha256(fs.read_file(fs.inode(fs.lookup(GAME_FILE)))).hexdigest()

    def sysfs(self) -> Ext:
        return Ext(self.f, self.system[1])

    def state(self) -> str:
        """'stock', 'patched' or a reason it is neither."""
        fs = self.sysfs()
        raw = fs.inode(fs.lookup(MONITOR))
        kind = fs.mode(raw) & S_IFMT
        if kind == S_IFLNK:
            tgt = fs.read_file(raw).decode("utf-8", "replace")
            if tgt != MONITOR_TARGET:
                return f"game_monitor links to {tgt!r}, not Stern's script"
            if fs.exists(DIR):
                return f"game_monitor is stock but {DIR} exists (a half-removed patch?)"
            return "stock"
        if kind == S_IFREG:
            body = fs.read_file(raw)
            if MARK in body:
                return "patched"
            if hashlib.sha256(body).hexdigest() in STOCK_SCRIPT_SHA256:     # Stern's downloadable image
                if fs.exists(DIR):
                    return f"game_monitor is stock but {DIR} exists (a half-removed patch?)"
                return "stock"
            return "game_monitor is a file of someone else's (another mod, or PAD): remove that first"
        return "game_monitor is neither a link nor a file"


# The card's factory settings: the Premium/LE's own factory values unless the owner chooses others. The post and
# magnet code are always installed; these say how the game starts (and what RESET FACTORY SETTINGS goes back to).
LE_FACTORY = {"post_on": True, "magnet_on": True, "comp_secs": 0, "comp_mball": False}


def factory_settings(post_on: bool = True, magnet_on: bool = True, comp_secs: int = 0, comp_mball: bool = False) -> dict:
    if not 0 <= int(comp_secs) <= 15:
        raise Refused("the compensation ball save time is 0 to 15 seconds")
    return {"post_on": bool(post_on), "magnet_on": bool(magnet_on), "comp_secs": int(comp_secs),
            "comp_mball": bool(comp_mball)}


def describe(f: dict) -> str:
    save = f"{f['comp_secs']} s" + (" (in multiball too)" if f["comp_mball"] and f["comp_secs"] else "")
    return (f"post {'on' if f['post_on'] else 'off'}, magnet {'on' if f['magnet_on'] else 'off'}, "
            f"compensation ball save {save if f['comp_secs'] else 'off'}")


def read_settings(fs: Ext) -> dict:
    try:
        text = fs.read_file(fs.inode(fs.lookup(CFG))).decode()
    except (FileNotFoundError, ExtError):
        return {}
    out = {}
    for line in text.splitlines():
        k, _, v = line.partition(" ")
        if k and not k.startswith("#"):
            out[k] = v.strip()
    return out


def settings_of(s: dict) -> dict | None:
    """The factory settings in a card's cfg (read_settings), or None for a 0.2 card (which had none)."""
    if "post_on" not in s:
        return None
    return factory_settings(s.get("post_on") == "1", s.get("magnet_on") == "1", int(s.get("comp_secs", "0")),
                            s.get("comp_mball") == "1")


def image_info(path: str) -> dict:
    """What an image is, for the app: game, state, sizes and, when patched, its factory settings and whether it has
    this release's library ("current")."""
    card = identify(path)
    try:
        st = card.state()
        info = {"path": path, "game": card.game_name, "state": st, "end": card.end, "size": card.size,
                "factory": None, "legacy_parts": None, "current": False}
        if st == "patched":
            fs = card.sysfs()
            s = read_settings(fs)
            info["factory"] = settings_of(s)
            if info["factory"] is None:
                info["legacy_parts"] = {"post": s.get("post") == "1", "magnet": s.get("magnet") == "1"}
            try:
                lib = fs.read_file(fs.inode(fs.lookup(LIB)))
            except (FileNotFoundError, ExtError):
                lib = b""
            info["current"] = hashlib.sha256(lib).hexdigest() == load_payload()[1] and info["factory"] is not None
        return info
    finally:
        card.close()


# ---- what goes onto the card ----------------------------------------------------------------------------------
def load_payload() -> tuple[bytes, str]:
    with open(os.path.join(PAYLOAD, "manifest.json"), encoding="utf-8") as m:
        man = json.load(m)
    with open(os.path.join(PAYLOAD, man["library"]), "rb") as lf:
        lib = lf.read()
    got = hashlib.sha256(lib).hexdigest()
    if got != man["sha256"]:
        raise Refused(f"payload/{man['library']} does not match payload/manifest.json (sha256 {got}): "
                      "re-download the release")
    if lib[:4] != b"\x7fELF" or lib[18] != 40:
        raise Refused("the payload library is not an ARM ELF file")
    return lib, got


def new_monitor(stock: bytes) -> bytes:
    if hashlib.sha256(stock).hexdigest() not in STOCK_SCRIPT_SHA256 or stock.count(GAME_LINE) != 1:
        raise Refused("Stern's start-up script on this card is not the one this release knows")
    block = (b"\n\t# ffpro-plus: load the Premium/LE parts library into the game only (undo: ffpro_plus.py unpatch)\n"
             b"\tif [ -f " + LIB.encode() + b" ]; then\n"
             b"\t\tLD_PRELOAD=" + LIB.encode() + b" $1\n"
             b"\telse\n"
             b"\t\t$1\n"
             b"\tfi\n")
    return stock.replace(GAME_LINE, block)


def settings_text(f: dict) -> bytes:
    return (f"# ffpro-plus {VERSION}: this card's factory settings, chosen when it was patched.\n"
            f"# They apply at the first start-up and after RESET FACTORY SETTINGS; the service menu changes them.\n"
            f"post_on {int(f['post_on'])}\n"
            f"magnet_on {int(f['magnet_on'])}\n"
            f"comp_secs {int(f['comp_secs'])}\n"
            f"comp_mball {int(f['comp_mball'])}\n").encode()


NOTE_TEXT = ("ffpro-plus: Premium/LE Overdrive post and Overlord magnet code for a Foo Fighters Pro.\n"
             "Not made, approved or supported by Stern Pinball. Source and instructions: see the project's README.\n"
             "To make this card stock again: ffpro_plus.py unpatch, or write Stern's own image.\n").encode()


def monitor_is_file(fs: Ext) -> bool:
    """True when Stern's start-up script is a file at MONITOR (a downloadable image), False when MONITOR is a link to
    it (a card the machine has updated)."""
    return fs.mode(fs.inode(fs.lookup(MONITOR))) & S_IFMT == S_IFREG


def apply_patch(fs: Ext, lib: bytes, f: dict) -> None:
    as_file = monitor_is_file(fs)
    stock = fs.read_file(fs.inode(fs.lookup(MONITOR if as_file else MONITOR_SCRIPT)))
    script = new_monitor(stock)
    fs.mkdir(DIR, RELEASE_TIME)
    fs.write_file(LIB, lib, RELEASE_TIME, 0o644)
    fs.write_file(CFG, settings_text(f), RELEASE_TIME, 0o644)
    fs.write_file(NOTE, NOTE_TEXT, RELEASE_TIME, 0o644)
    if as_file:
        fs.write_file(ORIG, stock, RELEASE_TIME, 0o644)
    fs.replace_with_file(MONITOR, script, RELEASE_TIME, 0o755)


def apply_unpatch(fs: Ext) -> None:
    when = RELEASE_TIME
    if fs.exists(ORIG):                                # it was Stern's file: put it back as it was
        stock = fs.read_file(fs.inode(fs.lookup(ORIG)))
        if hashlib.sha256(stock).hexdigest() not in STOCK_SCRIPT_SHA256:
            raise Refused(f"{ORIG} on this card is not Stern's start-up script: not unpatching")
        fs.replace_with_file(MONITOR, stock, when, 0o755)
    else:                                              # a 0.2/0.3 patch, or a card the machine had updated
        fs.replace_with_symlink(MONITOR, MONITOR_TARGET, when)
    for p in (LIB, CFG, NOTE, ORIG):
        if fs.exists(p):
            fs.remove(p, when)
    fs.rmdir(DIR, when)


def verify_patch(fs: Ext, lib: bytes, f: dict) -> None:
    def body(p):
        return fs.read_file(fs.inode(fs.lookup(p)))
    if body(LIB) != lib or body(CFG) != settings_text(f) or body(NOTE) != NOTE_TEXT:
        raise Refused("a written file did not read back as written")
    if MARK not in body(MONITOR) or fs.mode(fs.inode(fs.lookup(MONITOR))) & S_IFMT != S_IFREG:
        raise Refused("the start-up script did not read back as written")
    if fs.exists(ORIG) and hashlib.sha256(body(ORIG)).hexdigest() not in STOCK_SCRIPT_SHA256:
        raise Refused("the kept copy of Stern's start-up script did not read back as written")


def verify_unpatch(fs: Ext) -> None:
    raw = fs.inode(fs.lookup(MONITOR))
    kind = fs.mode(raw) & S_IFMT
    if kind == S_IFLNK:
        ok = fs.read_file(raw).decode() == MONITOR_TARGET
    else:
        ok = kind == S_IFREG and hashlib.sha256(fs.read_file(raw)).hexdigest() in STOCK_SCRIPT_SHA256
    if not ok or fs.exists(DIR):
        raise Refused("the card did not read back as stock")


# ---- copying --------------------------------------------------------------------------------------------------
def copy_image(src: str, dst: str, skip: tuple[int, int], total: int, progress=None) -> tuple[str, list]:
    """Copy the first `total` bytes of src (up to the end of its last partition) to dst. Returns their sha256 and
    the sha256 of each region outside `skip` (the partition about to change), to compare the copy with afterwards."""
    whole = hashlib.sha256()
    regions = [(0, skip[0]), (skip[0] + skip[1], total)]
    region_h = [hashlib.sha256(), hashlib.sha256()]
    done, t0, last = 0, time.time(), 0.0
    with open(src, "rb") as i, open(dst, "xb") as o:
        while done < total:
            b = i.read(min(CHUNK, total - done))
            if not b:
                break
            whole.update(b)
            for (a, z), h in zip(regions, region_h):
                lo, hi = max(a, done), min(z, done + len(b))
                if lo < hi:
                    h.update(b[lo - done:hi - done])
            o.write(b)
            done += len(b)
            if progress:
                progress("copying", done, total)
            elif time.time() - last > 2:
                last = time.time()
                rate = done / max(last - t0, 0.001) / 1e6
                print(f"\r  copying: {done / 1e9:6.2f} of {total / 1e9:.2f} GB  ({rate:.0f} MB/s)  ", end="",
                      flush=True)
        o.flush()
        os.fsync(o.fileno())
    if not progress:
        print(f"\r  copied {total / 1e9:.2f} GB in {time.time() - t0:.0f} s{' ' * 30}", flush=True)
    if done != total:
        raise Refused("the image got shorter while it was copied")
    return whole.hexdigest(), [(a, z, h.hexdigest()) for (a, z), h in zip(regions, region_h)]


def hash_range(path: str, a: int, z: int, progress=None, label: str = "checking") -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(a)
        left = z - a
        while left > 0:
            b = f.read(min(CHUNK, left))
            if not b:
                break
            h.update(b)
            left -= len(b)
            if progress:
                progress(label, z - a - left, z - a)
    return h.hexdigest()


def file_sha256(path: str, progress=None) -> str:
    return hash_range(path, 0, os.path.getsize(path), progress, "hashing")


# ---- commands -------------------------------------------------------------------------------------------------
def identify(path: str, f=None, size: int | None = None) -> Card:
    card = Card(path, f, size)
    sha = card.game_sha256()
    game = KNOWN_GAMES.get(sha)
    if not game:
        card.close()
        raise Refused(f"the game program on this card (sha256 {sha[:16]}...) is not one this release knows: it "
                      f"patches Foo Fighters Pro {SUPPORTED} only. If the machine runs newer code from Stern, look "
                      "for a newer ffpro-plus release.")
    card.game_name = game
    return card


def change(fs: Ext, what: str, lib: bytes | None, f: dict) -> None:
    if what in ("unpatch", "update"):
        apply_unpatch(fs)
    if what in ("patch", "update"):
        apply_patch(fs, lib, f)


def cmd_check(path: str) -> int:
    card = identify(path)
    st = card.state()
    say(f"{path}\n  game: {card.game_name}\n  system partition: p{card.system[0]}  game partition: p{card.game[0]}")
    say(f"  state: {st}")
    say(f"  size: {card.size / 1e9:.2f} GB; the partitions end at {card.end / 1e9:.2f} GB, so a new image is "
        f"{card.end / 1e9:.2f} GB" + (" (the rest is unused card space)" if card.end < card.size else ""))
    if st == "patched":
        s = read_settings(card.sysfs())
        if "post_on" in s:
            say("  factory settings: " + describe(factory_settings(s.get("post_on") == "1", s.get("magnet_on") == "1",
                                                                    int(s.get("comp_secs", "0")), s.get("comp_mball") == "1")))
        else:
            say(f"  an ffpro-plus 0.2 card: installed post {'yes' if s.get('post') == '1' else 'no'}, "
                f"magnet {'yes' if s.get('magnet') == '1' else 'no'}")
    card.sysfs()._check_writable()
    say("  the system partition is one the patcher can write")
    card.close()
    return 0


def run_change(src: str, dst: str, what: str, factory: dict | None = None, verify_copy: bool = True,
               progress=None) -> int:
    """Write a copy of src to dst: "patch" (stock in, patched out), "unpatch" (patched in, stock out) or "update"
    (patched in, patched with this release and the given factory settings out: an unpatch and a patch in one copy).
    progress(stage, done, total) is called while the big copy and the checks run (the command line prints its own)."""
    if what not in ("patch", "unpatch", "update"):
        raise ValueError(what)
    f = factory_settings(**factory) if factory else dict(LE_FACTORY)
    if os.path.abspath(src) == os.path.abspath(dst):
        raise Refused("the output must be a new file (the input is never changed)")
    if os.path.exists(dst):
        raise Refused(f"{dst} exists already: choose a new name (nothing is overwritten)")
    card = identify(src)
    st = card.state()
    want = "stock" if what == "patch" else "patched"
    if st != want:
        card.close()
        raise Refused(f"this image is {st!r}; {what} needs a {want} image")
    lib = lib_sha = None
    if what != "unpatch":
        lib, lib_sha = load_payload()
    # a full rehearsal in memory on the input (opened read-only) before anything is written
    fs = card.sysfs()
    fs.writable = True
    fs._check_writable()
    change(fs, what, lib, f)
    if fs.check_counts():
        raise Refused("rehearsal: the free counts did not add up")
    system, end, size = card.system, card.end, card.size
    card.close()
    say(f"{card.game_name}: {what} rehearsed in memory, {len(fs.dirty)} blocks of p{system[0]} to change")

    ok, line = space_check(end, dst)
    if not ok:
        raise Refused(line)
    say(f"copying {src}\n     -> {dst}")
    if end < size:
        say(f"  (up to the end of the card's last partition: {end / 1e9:.2f} of {size / 1e9:.2f} GB. The rest is "
            "unused card space.)")
    try:
        src_sha, regions = copy_image(src, dst, (system[1], system[2]), end, progress)
        with open(dst, "r+b") as out:
            fs = Ext(out, system[1], writable=True)
            change(fs, what, lib, f)
            bad = fs.check_counts()
            if bad:
                raise Refused("free counts did not add up: " + "; ".join(bad[:3]))
            n = fs.commit()
            os.fsync(out.fileno())
        with open(dst, "rb") as out:
            fs = Ext(out, system[1])
            verify_unpatch(fs) if what == "unpatch" else verify_patch(fs, lib, f)
            if fs.check_counts():
                raise Refused("the written file system's counts do not add up")
        say(f"  wrote {n} blocks of p{system[0]} and read them back")
        if verify_copy:
            say("  checking the copy against the input outside the system partition (re-reads the output)...")
            for a, z, h in regions:
                if hash_range(dst, a, z, progress, "checking the copy") != h:
                    raise Refused(f"the copy differs from the input in bytes {a}..{z}: the PC's memory or disk "
                                  "changed it. Delete the output and run again; if it repeats, test the PC's RAM.")
        out_sha = file_sha256(dst, progress)
    except BaseException:
        if os.path.exists(dst):
            say(f"Stopped: deleting the unfinished output {dst}")
            try:
                os.remove(dst)
            except OSError:
                pass
        raise
    report = {"tool": f"ffpro-plus {VERSION}", "action": what, "game": card.game_name,
              "input": os.path.basename(src), "input_bytes": size, "copied_bytes": end,
              "input_sha256": src_sha, "output": os.path.basename(dst),
              "output_sha256": out_sha, "system_partition": system[0],
              "factory_settings": None if what == "unpatch" else f,
              "library_sha256": lib_sha}
    with open(dst + ".ffpro-plus.json", "w", encoding="utf-8") as r:
        json.dump(report, r, indent=2)
    if what != "unpatch":
        say(f"  this card's factory settings: {describe(f)}")
    say(f"done: {dst}\n  sha256 {out_sha}\n  record: {dst}.ffpro-plus.json")
    if what != "unpatch":
        say("Write it to an SD card with Raspberry Pi Imager or balenaEtcher, keep your original card safe, and see "
            "the README for the first-power-on checks.")
    return 0


def shutil_free(path: str):
    try:
        import shutil
        return shutil.disk_usage(path).free
    except OSError:
        return None


def space_check(need: int, dst: str) -> tuple[bool, str]:
    """Is there room for a new image of `need` bytes at dst? Returns (ok, a line saying so)."""
    folder = os.path.dirname(os.path.abspath(dst))
    if not os.path.isdir(folder):
        return False, f"the folder {folder} does not exist"
    free = shutil_free(folder)
    if free is None:
        return True, f"the new image needs {need / 1e9:.1f} GB (free space in {folder} could not be read)"
    if free < need + (64 << 20):
        return False, (f"not enough room in {folder}: the new image needs {need / 1e9:.1f} GB and there are "
                       f"{free / 1e9:.1f} GB free. Free some space there, or put the new image on another drive.")
    return True, f"the new image needs {need / 1e9:.1f} GB; {folder} has {free / 1e9:.1f} GB free"


def yes_no(v: str) -> bool:
    v = v.strip().lower()
    if v in ("y", "yes", "1", "on", "true"):
        return True
    if v in ("n", "no", "0", "off", "false"):
        return False
    raise argparse.ArgumentTypeError("yes or no")


def ask(prompt: str) -> str:
    return input(prompt).strip().strip('"').strip("'")


IMAGE_HELP = """\
Where is your card image? It is the file you saved in step 1 of the README:
  - Win32 Disk Imager (Windows): the path in its "Image File" box.
  - dd (macOS / Linux): the path after of= in the command you ran.
  - Any other program: the folder and file name you chose when you saved the image.
Tip: drag the file from File Explorer or Finder onto this window to paste its path, then press Enter.
     On Windows you can also right-click the file, choose "Copy as path", and paste it here.
"""


def ask_image() -> str | None:
    """Ask for the image until the path names a file; None if the user gives up (Enter alone)."""
    while True:
        p = os.path.expanduser(ask("Path of your card image (.img or .raw): "))
        if not p:
            return None
        if not os.path.exists(p) and "\\ " in p:        # a file dropped on the macOS Terminal: "My\ Card.img"
            p = p.replace("\\ ", " ")
        if os.path.isfile(p):
            return p
        say(f"  No file at {p}. Check the path and try again, or press Enter alone to stop.")


def ask_output(default: str, need: int) -> str | None:
    """Ask for the new image's name until it is new and its folder has room (Enter alone takes the default)."""
    while True:
        name = os.path.expanduser(ask(f"Name for the new image [{default}]: ")) or default
        if os.path.exists(name):
            say(f"  {name} exists already: choose another name (nothing is overwritten).")
            continue
        ok, line = space_check(need, name)
        if ok:
            return name
        say("  " + line)


def ask_factory() -> dict:
    """The card's factory settings. The code for both parts always goes in; these only say how the game starts."""
    say("The post and magnet code both go onto the card. Each can be switched on or off later in the service menu\n"
        "(Feature Adjustments #93 to #96). Choose how this card starts, and what RESET FACTORY SETTINGS goes back to.")
    if ask(f"Use the Premium/LE's factory settings ({describe(LE_FACTORY)})? [Y/n] ").lower() not in ("n", "no"):
        return dict(LE_FACTORY)
    post = ask("Overdrive post (left outlane up-post) on? [Y/n] ").lower() not in ("n", "no")
    magnet = ask("Overlord magnet on? [Y/n] ").lower() not in ("n", "no")
    secs = 0
    if post:
        while True:
            v = ask("Overdrive compensation ball save time, 0 (off) to 15 seconds [0]: ") or "0"
            if v.isdigit() and 0 <= int(v) <= 15:
                secs = int(v)
                break
            say("  A whole number of seconds, 0 to 15.")
    mball = secs > 0 and ask("Compensation ball save in multiball too? [y/N] ").lower() in ("y", "yes")
    return factory_settings(post, magnet, secs, mball)


def interactive() -> int:
    say(f"ffpro-plus {VERSION}: Premium/LE post and magnet code for a Foo Fighters Pro {SUPPORTED} card image.\n"
        "Your image is only read; a new, patched image is written beside it.\n")
    say(IMAGE_HELP)
    src = ask_image()
    if src is None:
        return 1
    card = identify(src)
    st, end, size = card.state(), card.end, card.size
    card.close()
    say(f"  {card.game_name}, {st}")
    if st not in ("stock", "patched"):
        raise Refused(f"this image can't be patched: {st}")
    if end < size:
        say(f"  The card's partitions end at {end / 1e9:.2f} GB. The {(size - end) / 1e9:.2f} GB after them is unused "
            "card space and is not copied.")

    # Room for the new image, before any other question. Default: beside the input image.
    base, ext = os.path.splitext(src)
    dst = f"{base}{'-stock' if st == 'patched' else '-ffpro-plus'}{ext or '.img'}"
    ok, line = space_check(end, dst)
    say("  " + line[0].upper() + line[1:] + ".")
    while not ok:
        folder = os.path.expanduser(ask("Folder for the new image, on a drive with room (Enter alone to stop): "))
        if not folder:
            return 1
        dst = os.path.join(folder, os.path.basename(dst))
        ok, line = space_check(end, dst)
        say("  " + line[0].upper() + line[1:] + ".")
    say("")

    if st == "patched":
        if ask("This image is patched already. Make a stock copy of it (unpatch)? [y/N] ").lower() not in ("y", "yes"):
            return 1
        dst = ask_output(dst, end)
        return 1 if dst is None else run_change(src, dst, "unpatch")
    f = ask_factory()
    dst = ask_output(dst, end)
    return 1 if dst is None else run_change(src, dst, "patch", f)


def main(argv: list[str]) -> int:
    if not argv:
        return interactive()
    ap = argparse.ArgumentParser(prog="ffpro_plus.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="say what an image is and whether it can be patched")
    c.add_argument("image")
    p = sub.add_parser("patch", help=f"write a patched copy of a stock {SUPPORTED} image")
    p.add_argument("image")
    p.add_argument("output")
    p.add_argument("--post", type=yes_no, default=True, help="the Overdrive post on at start (default on)")
    p.add_argument("--magnet", type=yes_no, default=True, help="the Overlord magnet on at start (default on)")
    p.add_argument("--comp-secs", type=int, default=0, metavar="0..15",
                   help="Overdrive compensation ball save time in seconds (default 0: off)")
    p.add_argument("--comp-mball", type=yes_no, default=False, help="the compensation ball save in multiball too (default no)")
    p.add_argument("--no-verify-copy", action="store_true", help="skip re-reading the copy (faster)")
    u = sub.add_parser("unpatch", help="write a stock copy of a patched image")
    u.add_argument("image")
    u.add_argument("output")
    up = sub.add_parser("update", help="write a copy of a patched image with this release and new factory settings")
    up.add_argument("image")
    up.add_argument("output")
    up.add_argument("--post", type=yes_no, default=True, help="the Overdrive post on at start (default on)")
    up.add_argument("--magnet", type=yes_no, default=True, help="the Overlord magnet on at start (default on)")
    up.add_argument("--comp-secs", type=int, default=0, metavar="0..15", help="compensation ball save seconds")
    up.add_argument("--comp-mball", type=yes_no, default=False, help="the ball save in multiball too (default no)")
    up.add_argument("--no-verify-copy", action="store_true", help="skip re-reading the copy (faster)")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        return cmd_check(a.image)
    if a.cmd in ("patch", "update"):
        f = factory_settings(a.post, a.magnet, a.comp_secs, a.comp_mball)
        return run_change(a.image, a.output, a.cmd, f, not a.no_verify_copy)
    return run_change(a.image, a.output, "unpatch")


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Refused, ExtError, FileNotFoundError) as e:
        print(f"\nStopped: {e}", file=sys.stderr)
        sys.exit(2)
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.", file=sys.stderr)
        sys.exit(130)
