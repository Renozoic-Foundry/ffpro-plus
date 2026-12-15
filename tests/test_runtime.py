"""Safety tests for the runtime library (payload/ffpro-plus.so), run under qemu-arm. No Stern files needed.

A stand-in program (tests/runtime/stand_in.c) maps memory where the game's code would be, loads the library and
reports every word that changed. The library must change nothing unless it is in the game's exact build AND each
place it hooks holds the bytes recorded for it. The last test makes stand-in sites that pass the library's checks
(their CRC-32 is forged to the recorded value) to show the test does see a hook when one is made.

Needs (Linux, or WSL on Windows): arm-linux-gnueabihf-gcc and its C library (Debian/Ubuntu: gcc-arm-linux-gnueabihf)
and qemu-arm or qemu-arm-static (qemu-user or qemu-user-static). Skipped when they are missing.
    python3 -m unittest tests.test_runtime -v        (from the project root)
"""
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIBRARY = os.path.join(ROOT, "payload", "ffpro-plus.so")
GAME_H = os.path.join(ROOT, "runtime", "game.h")
STAND_IN = os.path.join(HERE, "runtime", "stand_in.c")
CC = shutil.which("arm-linux-gnueabihf-gcc")
QEMU = shutil.which("qemu-arm") or shutil.which("qemu-arm-static")
ARM_ROOT = "/usr/arm-linux-gnueabihf"                 # the cross C library: ld-linux-armhf.so.3 and libc
READY = bool(CC and QEMU and os.path.isdir(os.path.join(ARM_ROOT, "lib")) and os.path.exists(LIBRARY))
LDR_PC = 0xe51ff004                                   # what a hook puts in a site's first word


def game_h():
    text = open(GAME_H, encoding="utf-8").read()
    build_id = bytes(int(h, 16) for h in re.search(r'GAME_BUILD_ID\s+"((?:\\x[0-9a-fA-F]{2})+)"', text)
                     .group(1).split("\\x")[1:])
    sites = {m.group(1): (int(m.group(2), 16), int(m.group(3), 16))
             for m in re.finditer(r"#define SITE_(\w+)\s+(0x[0-9a-fA-F]+)u,\s*(0x[0-9a-fA-F]+)u", text)}
    return build_id, sites


def movable(w):
    """The library's own rule (runtime/hook.c movable()): no instruction that uses the program counter."""
    return not ((w & 0x0F7F0000) == 0x051F0000 or (w & 0x0E000000) == 0x0A000000
                or ((w & 0x0C000000) == 0 and (w & 0x000F0000) == 0x000F0000)
                or ((w & 0x0000F000) == 0x0000F000 and (w & 0x0C000000) == 0)
                or (w & 0x0C10F000) == 0x0410F000 or (w & 0x0E108000) == 0x08108000)


def forge(crc):
    """Two movable instruction words whose CRC-32 is crc. CRC-32 is affine over GF(2), so for a chosen first word the
    second follows from 32 linear equations; first words are tried until the second is movable too."""
    for imm in range(0x1000):
        w0 = 0xe3a00000 | imm                           # mov r0, #...
        head = struct.pack("<I", w0)
        base = zlib.crc32(head + b"\0\0\0\0")
        cols = [zlib.crc32(head + struct.pack("<I", 1 << i)) ^ base for i in range(32)]
        rows, want = [], crc ^ base                     # solve sum(x_i * cols[i]) = want
        for bit in range(32):
            rows.append(([(cols[i] >> bit) & 1 for i in range(32)], (want >> bit) & 1))
        x = solve(rows)
        if x is None:
            continue
        w1 = sum(b << i for i, b in enumerate(x))
        if movable(w0) and movable(w1):
            assert zlib.crc32(struct.pack("<II", w0, w1)) == crc
            return w0, w1
    raise AssertionError("no movable pair found")


def solve(rows):
    rows = [(list(a), b) for a, b in rows]
    n, piv = 32, []
    r = 0
    for c in range(n):
        p = next((i for i in range(r, len(rows)) if rows[i][0][c]), None)
        if p is None:
            continue
        rows[r], rows[p] = rows[p], rows[r]
        for i in range(len(rows)):
            if i != r and rows[i][0][c]:
                rows[i] = ([x ^ y for x, y in zip(rows[i][0], rows[r][0])], rows[i][1] ^ rows[r][1])
        piv.append(c)
        r += 1
    if any(not any(a) and b for a, b in rows):
        return None
    x = [0] * n
    for i, c in enumerate(piv):
        x[c] = rows[i][1]
    return x


@unittest.skipUnless(READY, "needs arm-linux-gnueabihf-gcc, its C library, qemu-arm and payload/ffpro-plus.so")
class RuntimeSafetyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp()
        cls.build_id, cls.sites = game_h()
        other = bytes(b ^ 0xff for b in cls.build_id)
        cls.game = cls.compile("stand_in_game", cls.build_id)
        cls.other = cls.compile("stand_in_other", other)
        cls.lib = os.path.join(cls.d, "ffpro-plus.so")
        shutil.copy(LIBRARY, cls.lib)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d)

    @classmethod
    def compile(cls, name, build_id):
        out = os.path.join(cls.d, name)
        # linked at 16 MB, clear of the range it maps for the game's code (qemu puts a PIE program at 4 MB)
        subprocess.run([CC, "-O1", "-Wall", "-no-pie", "-Wl,-Ttext-segment=0x01000000", "-o", out, STAND_IN, "-ldl",
                        f"-Wl,--build-id=0x{build_id.hex()}"],
                       check=True, capture_output=True)
        return out

    def run_stand_in(self, program, sites=()):
        """Run under qemu with a guest root that has /dump and the installed settings. Returns (changed words,
        the library's log text)."""
        root = tempfile.mkdtemp(dir=self.d)
        os.symlink(os.path.join(ARM_ROOT, "lib"), os.path.join(root, "lib"))
        os.makedirs(os.path.join(root, "dump"))
        log = os.path.join(root, "dump/ffpro-plus.log")
        open(log, "w").close()                         # qemu -L sends a path to the guest root only if it exists
        os.makedirs(os.path.join(root, "usr/local/ffpro-plus"))
        with open(os.path.join(root, "usr/local/ffpro-plus/ffpro-plus.cfg"), "w") as f:
            f.write("post 1\nmagnet 1\n")
        args = [QEMU, "-L", root, program, self.lib]
        if sites:
            path = os.path.join(root, "sites.txt")
            with open(path, "w") as f:
                for addr, (w0, w1) in sites:
                    f.write(f"{addr:x} {w0:x} {w1:x}\n")
            args.append(path)
        r = subprocess.run(args, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = re.search(r"words changed: (\d+)", r.stdout)
        self.assertIsNotNone(m, r.stdout + r.stderr)
        changed = [tuple(int(v, 16) for v in l.split()[1:]) for l in r.stdout.splitlines() if l.startswith("changed ")]
        self.assertEqual(len(changed), min(int(m.group(1)), 64))
        with open(log, encoding="utf-8", errors="replace") as f:
            return changed, f.read()

    def site(self, name):
        addr, crc = self.sites[name]
        return addr, forge(crc)

    def test_another_program_is_left_alone(self):
        changed, log = self.run_stand_in(self.other)
        self.assertEqual(changed, [])
        self.assertEqual(log, "", "the library wrote to its log in a program that is not the game")

    def test_another_program_is_left_alone_even_with_matching_sites(self):
        changed, log = self.run_stand_in(self.other, [self.site("AGENT_HEADER"), self.site("AGENT_BEGIN")])
        self.assertEqual(changed, [])
        self.assertEqual(log, "")

    def test_game_build_with_other_bytes_is_left_alone(self):
        changed, log = self.run_stand_in(self.game)
        self.assertEqual(changed, [])
        self.assertIn("NOTHING is hooked", log)

    def test_half_the_insider_gate_hooks_nothing(self):
        for name in ("AGENT_HEADER", "AGENT_BEGIN"):
            with self.subTest(only=name):
                changed, log = self.run_stand_in(self.game, [self.site(name)])
                self.assertEqual(changed, [], log)
                self.assertIn("NOTHING is hooked", log)

    def test_matching_sites_are_hooked(self):
        """The control: with both Insider sites passing the checks, exactly those two sites change."""
        header, begin = self.site("AGENT_HEADER"), self.site("AGENT_BEGIN")
        changed, log = self.run_stand_in(self.game, [header, begin])
        self.assertEqual(sorted(a for a, _, _ in changed), sorted([header[0], header[0] + 4, begin[0], begin[0] + 4]), log)
        for addr, _ in (header, begin):
            first = [new for a, _, new in changed if a == addr][0]
            self.assertEqual(first, LDR_PC)
        self.assertIn("kept off Insider Connected", log)
        self.assertIn("tick: NOT HOOKED", log)


if __name__ == "__main__":
    unittest.main()
