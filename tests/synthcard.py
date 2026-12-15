"""A synthetic Spike 2 style SD card for the tests. It holds nothing of Stern's: the "game" is a made-up file and the
start-up script is a stand-in written for this project.

    python3 tests/synthcard.py          rebuild tests/data/synthetic-card.img.gz (Linux: mke2fs, debugfs, sfdisk)

Layout, as on a Spike 2 card: an MBR with p1 a blank FAT-type partition, p2 an ext3 system partition (1 KiB blocks,
128-byte inodes) holding /etc/init.d/game_monitor as a symlink to the start-up script, and p3 an ext4 game partition
holding /foo_fighters_pro/game. The build is repeatable: fixed UUIDs, hash seed, disk id and file times.
"""
import gzip
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "patcher"))
import ffpro_plus  # noqa: E402

IMAGE = os.path.join(HERE, "data", "synthetic-card.img.gz")
STOCK_SCRIPT = (b"#!/bin/sh\n\n# a stand-in for the game's start-up script\nwhile [ true ] ;\ndo\n\t$1\n"
                b"\tsleep 1\ndone\n")
FAKE_GAME = b"\x7fELF" + bytes(range(256)) * 400
T = 1797120000                                   # a file time (ext3 reads a small deletion time as an orphan link)
TOOLS = ("mke2fs", "debugfs", "sfdisk")
P1 = (8192, 16384)                               # sectors: start, count
P2_START = 24576


def have_tools(*extra):
    return all(shutil.which(t) for t in TOOLS + extra)


def register(patcher=ffpro_plus):
    """Let the patcher accept the fake game and the stand-in script. Returns an undo function."""
    known, stock = dict(patcher.KNOWN_GAMES), set(patcher.STOCK_SCRIPT_SHA256)
    patcher.KNOWN_GAMES[hashlib.sha256(FAKE_GAME).hexdigest()] = "test game"
    patcher.STOCK_SCRIPT_SHA256.add(hashlib.sha256(STOCK_SCRIPT).hexdigest())

    def undo():
        patcher.KNOWN_GAMES.clear()
        patcher.KNOWN_GAMES.update(known)
        patcher.STOCK_SCRIPT_SHA256.clear()
        patcher.STOCK_SCRIPT_SHA256.update(stock)
    return undo


def _run(*cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


def _paths(top):
    yield "/"
    for base, dirs, files in os.walk(top):
        for n in sorted(dirs + files):
            yield "/" + os.path.relpath(os.path.join(base, n), top).replace(os.sep, "/")


def _fix_times(img, top, env):
    """mke2fs -d copies each file's access and change times from the build machine: set every time to T."""
    cmds = os.path.join(os.path.dirname(img), "times.cmd")
    with open(cmds, "w") as f:
        for path in _paths(top):
            for field in ("atime", "ctime", "mtime"):
                f.write(f'sif "{path}" {field} {T}\n')
    _run("debugfs", "-w", "-f", cmds, img, env=env)
    os.remove(cmds)


def make_card(d, p2_size="16M", p3_size="8M"):
    """Build the card in directory d. Returns (path, (p2 byte offset, p2 byte length))."""
    sysroot = os.path.join(d, "sys")
    script_dir = os.path.join(sysroot, "spk/packages/spike-2_7_0/etc/init.d")
    os.makedirs(script_dir)
    os.makedirs(os.path.join(sysroot, "etc/init.d"))
    os.makedirs(os.path.join(sysroot, "usr/local/bin"))
    with open(os.path.join(script_dir, "game_monitor"), "wb") as f:
        f.write(STOCK_SCRIPT)
    os.chmod(os.path.join(script_dir, "game_monitor"), 0o755)
    os.symlink(ffpro_plus.MONITOR_TARGET, os.path.join(sysroot, "etc/init.d/game_monitor"))
    for i in range(40):                                  # neighbours in init.d, as on a card
        os.symlink(f"../../spk/packages/spike-2_7_0/etc/init.d/s{i:02d}", os.path.join(sysroot, f"etc/init.d/s{i:02d}"))
    gameroot = os.path.join(d, "game")
    os.makedirs(os.path.join(gameroot, "foo_fighters_pro"))
    with open(os.path.join(gameroot, "foo_fighters_pro/game"), "wb") as f:
        f.write(FAKE_GAME)
    env = dict(os.environ, E2FSPROGS_FAKE_TIME=str(T))
    p2, p3 = os.path.join(d, "p2.img"), os.path.join(d, "p3.img")
    _run("mke2fs", "-q", "-F", "-t", "ext3", "-b", "1024", "-I", "128", "-O", "^metadata_csum,^64bit",
         "-U", "5f1e0c4e-2b7a-4d6e-9a51-000000000002", "-E", "hash_seed=5f1e0c4e-2b7a-4d6e-9a51-0000000000a2",
         "-d", sysroot, p2, p2_size, env=env)
    _run("mke2fs", "-q", "-F", "-t", "ext4", "-b", "4096", "-O", "^metadata_csum,^64bit",
         "-U", "5f1e0c4e-2b7a-4d6e-9a51-000000000003", "-E", "hash_seed=5f1e0c4e-2b7a-4d6e-9a51-0000000000a3",
         "-d", gameroot, p3, p3_size, env=env)
    _fix_times(p2, sysroot, env)
    _fix_times(p3, gameroot, env)
    card = os.path.join(d, "card.raw")
    s2, n2 = P2_START, os.path.getsize(p2) // 512
    s3, n3 = s2 + n2, os.path.getsize(p3) // 512
    with open(card, "wb") as f:
        f.truncate((s3 + n3) * 512)
    _run("sfdisk", "-q", card, input=(f"label: dos\nlabel-id: 0x5f1e0c4e\n{P1[0]},{P1[1]},c\n"
                                      f"{s2},{n2},83\n{s3},{n3},83\n").encode())
    with open(card, "r+b") as f:
        for path, start in ((p2, s2), (p3, s3)):
            f.seek(start * 512)
            with open(path, "rb") as src:
                f.write(src.read())
    os.remove(p2)
    os.remove(p3)
    return card, (s2 * 512, n2 * 512)


def unpack(dest):
    """Write the committed card to the file dest (any OS: needs only Python). Returns (p2 offset, p2 length)."""
    with gzip.open(IMAGE, "rb") as src, open(dest, "wb") as out:
        shutil.copyfileobj(src, out, 1 << 20)
    with open(dest, "rb") as f:
        p2 = [p for p in ffpro_plus.partitions(f) if p[0] == 2][0]
    return p2[1], p2[2]


def main():
    if not have_tools():
        sys.exit("needs mke2fs, debugfs and sfdisk (Linux, or WSL on Windows)")
    d = tempfile.mkdtemp()
    try:
        card, _ = make_card(d)
        os.makedirs(os.path.dirname(IMAGE), exist_ok=True)
        with open(card, "rb") as src, open(IMAGE, "wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as gz:
                shutil.copyfileobj(src, gz, 1 << 20)
        with open(card, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        print(f"{IMAGE}: {os.path.getsize(IMAGE)} bytes; the card inside: {os.path.getsize(card)} bytes, sha256 {sha}")
    finally:
        shutil.rmtree(d)


if __name__ == "__main__":
    main()
