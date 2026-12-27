"""Safety tests for the runtime library (payload/ffpro-plus.so), run under qemu-arm. No Stern files needed.

A stand-in program (tests/runtime/stand_in.c) maps memory where the game's code would be, loads the library and
reports every word that changed. The library must change nothing unless it is in one of the game builds it knows
(the tables in runtime/games/) AND each place it hooks holds the bytes recorded for it in THAT build's table. Every test runs once
per known build. The control tests make stand-in sites that pass the library's checks (their CRC-32 is forged to the
recorded value) to show the test does see a hook when one is made.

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
GAMES_DIR = os.path.join(ROOT, "runtime", "games")
STAND_IN = os.path.join(HERE, "runtime", "stand_in.c")
CC = shutil.which("arm-linux-gnueabihf-gcc")
QEMU = shutil.which("qemu-arm") or shutil.which("qemu-arm-static")
ARM_ROOT = "/usr/arm-linux-gnueabihf"                 # the cross C library: ld-linux-armhf.so.3 and libc
READY = bool(CC and QEMU and os.path.isdir(os.path.join(ARM_ROOT, "lib")) and os.path.exists(LIBRARY))
LDR_PC = 0xe51ff004                                   # what a hook puts in a site's first word


def known_builds():
    """(name, build id, {SITE: (address, crc)}) for each table in runtime/games/."""
    out = []
    for fn in sorted(os.listdir(GAMES_DIR)):
        if not fn.endswith(".h"):
            continue
        text = open(os.path.join(GAMES_DIR, fn), encoding="utf-8").read()
        name = re.search(r'\.name\s*=\s*"([^"]+)"', text).group(1)
        build_id = bytes(int(h, 16) for h in re.search(r'\.build_id\s*=\s*"((?:\\x[0-9a-fA-F]{2})+)"', text)
                         .group(1).split("\\x")[1:])
        sites = {m.group(1).upper(): (int(m.group(2), 16), int(m.group(3), 16))
                 for m in re.finditer(r"\.(\w+)\s*=\s*\{\s*(0x[0-9a-fA-F]+)u,\s*(0x[0-9a-fA-F]+)u\s*\}", text)}
        out.append((name, build_id, sites))
    return out


BUILDS = known_builds()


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


class TablesTest(unittest.TestCase):
    """The tables themselves (no qemu needed)."""

    def test_every_build_has_the_same_sites_and_distinct_ids(self):
        self.assertGreaterEqual(len(BUILDS), 2)
        names = set(BUILDS[0][2])
        self.assertEqual(len(names), 20)
        for name, build_id, sites in BUILDS:
            with self.subTest(build=name):
                self.assertEqual(set(sites), names)
                self.assertEqual(len(build_id), 20)
                for site, (addr, crc) in sites.items():
                    self.assertTrue(0x80000 <= addr < 0x700000 - 8 and addr % 4 == 0, site)
        self.assertEqual(len({b for _, b, _ in BUILDS}), len(BUILDS))


class RuntimeSafety:
    """Run for each known build (the subclasses below set BUILD)."""
    BUILD = None

    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp()
        cls.name, cls.build_id, cls.sites = cls.BUILD
        cls.others = [b for b in BUILDS if b[1] != cls.build_id]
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

    FACTORY = "post_on 1\nmagnet_on 1\ncomp_secs 0\ncomp_mball 0\n"

    def run_stand_in(self, program, sites=(), settings=None, factory=FACTORY):
        """Run under qemu with a guest root that has /dump and the card's factory settings (and the operator's
        settings file, if given). Returns (changed words, the library's log text)."""
        root = tempfile.mkdtemp(dir=self.d)
        os.symlink(os.path.join(ARM_ROOT, "lib"), os.path.join(root, "lib"))
        os.makedirs(os.path.join(root, "dump"))
        log = os.path.join(root, "dump/ffpro-plus.log")
        open(log, "w").close()                         # qemu -L sends a path to the guest root only if it exists
        if settings is not None:
            with open(os.path.join(root, "dump/ffpro-plus.settings"), "w") as f:
                f.write(settings)
        os.makedirs(os.path.join(root, "usr/local/ffpro-plus"))
        with open(os.path.join(root, "usr/local/ffpro-plus/ffpro-plus.cfg"), "w") as f:
            f.write(factory)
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
        self.assertIn(f"in {self.name}", log)

    def test_another_builds_sites_are_left_alone(self):
        """In this build, sites that pass the checks of ANOTHER known build's table (at its addresses) change nothing:
        a table is only ever used for its own build."""
        for name, _, sites in self.others:
            mine = {a for a, _ in self.sites.values()}
            theirs = [(sites[n][0], forge(sites[n][1])) for n in ("AGENT_HEADER", "AGENT_BEGIN")
                      if sites[n][0] not in mine]
            with self.subTest(other=name):
                self.assertTrue(theirs)
                changed, log = self.run_stand_in(self.game, theirs)
                self.assertEqual(changed, [], log)
                self.assertIn("NOTHING is hooked", log)

    # Sites of the Insider gate, the tick, the post and the magnet, all made to pass the library's checks.
    MODE_SITES = ("AGENT_HEADER", "AGENT_BEGIN", "TICK", "GETTER", "SHOW_START")

    def changed_sites(self, changed):
        starts = {self.sites[n][0]: n for n in self.MODE_SITES}
        return sorted(starts[a] for a, _, new in changed if a in starts and new == LDR_PC)

    def test_stock_mode_hooks_no_insider_gate_post_or_magnet(self):
        """STOCK PRO MODE: with every site passing, only the tick is hooked (it is counted, for the menu's reset)."""
        changed, log = self.run_stand_in(self.game, [self.site(n) for n in self.MODE_SITES],
                                         "post_on 1\nmagnet_on 1\ncomp_secs 0\ncomp_mball 0\nstock 1\n")
        self.assertEqual(self.changed_sites(changed), ["TICK"], log)
        self.assertEqual(len(changed), 2, log)         # the tick's two words, nothing else
        self.assertIn("STOCK PRO MODE", log)
        self.assertIn("stock Pro mode ON", log)
        self.assertNotIn("kept off Insider Connected", log)

    def test_stock_mode_off_hooks_them(self):
        """The control for the stock test: the same sites with stock mode off are all hooked."""
        changed, log = self.run_stand_in(self.game, [self.site(n) for n in self.MODE_SITES],
                                         "post_on 1\nmagnet_on 1\ncomp_secs 0\ncomp_mball 0\nstock 0\n")
        self.assertEqual(self.changed_sites(changed), sorted(self.MODE_SITES), log)
        self.assertIn("kept off Insider Connected", log)
        self.assertNotIn("STOCK PRO MODE", log)

    def test_parts_switched_off_by_default_are_still_installed(self):
        """0.3: the post and magnet code are always installed; the factory settings only switch them off."""
        changed, log = self.run_stand_in(self.game, [self.site(n) for n in self.MODE_SITES], None,
                                         "post_on 0\nmagnet_on 0\ncomp_secs 5\ncomp_mball 1\n")
        self.assertEqual(self.changed_sites(changed), sorted(self.MODE_SITES), log)
        self.assertIn("this card's factory settings: post OFF, magnet OFF, compensation ball save 5 s (in multiball too)",
                      log)
        self.assertIn("no service menu settings yet: the factory settings apply from this start-up", log)

    def test_the_operators_settings_win_over_the_same_factory_settings(self):
        """A settings file written under these factory settings (factory 31 = post off, magnet on, 3 s, in
        multiball) is the operator's: kept."""
        changed, log = self.run_stand_in(self.game, (), "post_on 1\nmagnet_on 0\ncomp_secs 0\ncomp_mball 0\nstock 0\n"
                                         "factory 31\n", "post_on 0\nmagnet_on 1\ncomp_secs 3\ncomp_mball 1\n")
        self.assertIn("settings (service menu): post on, magnet OFF, compensation ball save 0 s", log)
        self.assertNotIn("apply from this start-up", log)

    def test_new_factory_settings_apply_once(self):
        """A settings file from other factory settings (or from 0.2, with none) gives way to the card's, keeping
        only its STOCK PRO MODE."""
        for old in ("post_on 1\nmagnet_on 1\ncomp_secs 0\ncomp_mball 0\nstock 1\n",
                    "post_on 1\nmagnet_on 1\ncomp_secs 0\ncomp_mball 0\nstock 1\nfactory 4\n"):
            with self.subTest(old=old):
                changed, log = self.run_stand_in(self.game, (), old, "post_on 0\nmagnet_on 1\ncomp_secs 3\ncomp_mball 1\n")
                self.assertIn("the card's factory settings are new: the factory settings apply from this start-up", log)
                self.assertIn("stock Pro mode ON", log)


for _name, _bid, _sites in BUILDS:
    _cls = f"RuntimeSafetyTest_{re.sub(r'[^0-9A-Za-z]+', '_', _name.split()[-1])}"
    globals()[_cls] = unittest.skipUnless(READY, "needs arm-linux-gnueabihf-gcc, its C library, qemu-arm and "
                                                 "payload/ffpro-plus.so")(
        type(_cls, (RuntimeSafety, unittest.TestCase), {"BUILD": (_name, _bid, _sites)}))
del _name, _bid, _sites, _cls


if __name__ == "__main__":
    unittest.main()
