"""Tests for the patcher on a synthetic card (no Stern files needed). Run from the project root:
    python3 -m unittest discover -s tests -v

PortableCardTest runs on any OS with Python 3: it uses the committed card in tests/data (see synthcard.py).
PatcherTest builds a fresh card and checks with e2fsck, so it needs Linux tools (e2fsprogs and fdisk) and is skipped
elsewhere.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import synthcard  # noqa: E402  (puts patcher/ on the path)
import ext2fs  # noqa: E402
import ffpro_plus  # noqa: E402

TOOLS = synthcard.have_tools("e2fsck", "debugfs")
E2FSCK = bool(shutil.which("e2fsck"))
T = synthcard.T


def fsck(img, off, length):
    part = img + ".part"
    with open(img, "rb") as f, open(part, "wb") as o:
        f.seek(off)
        o.write(f.read(length))
    r = subprocess.run(["e2fsck", "-fn", part], capture_output=True, text=True)
    os.remove(part)
    return r.returncode, r.stdout + r.stderr


def same_outside(test, a_path, b_path, p2):
    """Everything outside the system partition is byte for byte the same."""
    with open(a_path, "rb") as a, open(b_path, "rb") as b:
        test.assertEqual(os.path.getsize(a_path), os.path.getsize(b_path))
        for lo, hi in ((0, p2[0]), (p2[0] + p2[1], os.path.getsize(a_path))):
            a.seek(lo)
            b.seek(lo)
            while lo < hi:
                n = min(hi - lo, 1 << 20)
                test.assertEqual(a.read(n), b.read(n), f"differs near byte {lo}")
                lo += n


class PortableCardTest(unittest.TestCase):
    """The committed card: patch, read back with the patcher's own reader, unpatch. No outside tools."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.card = os.path.join(self.d, "card.raw")
        self.p2 = synthcard.unpack(self.card)
        self.undo = synthcard.register()

    def tearDown(self):
        self.undo()
        shutil.rmtree(self.d)

    def check_patched(self, path, factory=None):
        f = factory or ffpro_plus.LE_FACTORY
        c = ffpro_plus.Card(path)
        try:
            self.assertEqual(c.state(), "patched")
            fs = c.sysfs()
            self.assertEqual(fs.check_counts(), [])
            self.assertEqual(ffpro_plus.read_settings(fs), {k: str(int(v)) for k, v in f.items()})
            lib = fs.read_file(fs.inode(fs.lookup(ffpro_plus.LIB)))
            self.assertEqual(lib, ffpro_plus.load_payload()[0])
            body = fs.read_file(fs.inode(fs.lookup(ffpro_plus.MONITOR)))
            self.assertIn(b"LD_PRELOAD=/usr/local/ffpro-plus/ffpro-plus.so $1", body)
            self.assertEqual(body.count(b"\t$1\n"), 1)
        finally:
            c.close()

    def test_card_is_stock(self):
        c = ffpro_plus.Card(self.card)
        try:
            self.assertEqual(c.state(), "stock")
        finally:
            c.close()

    def test_patch_each_choice_then_unpatch(self):
        """Every choice installs the same library; only the factory settings file differs."""
        for f in (dict(ffpro_plus.LE_FACTORY), ffpro_plus.factory_settings(True, False, 7, True),
                  ffpro_plus.factory_settings(False, True, 0, False), ffpro_plus.factory_settings(False, False, 15, False)):
            with self.subTest(**f):
                tag = "".join(str(int(v)) for v in f.values())
                out = os.path.join(self.d, f"plus-{tag}.raw")
                back = os.path.join(self.d, f"stock-{tag}.raw")
                self.assertEqual(ffpro_plus.run_change(self.card, out, "patch", f), 0)
                self.check_patched(out, f)
                with open(out + ".ffpro-plus.json", encoding="utf-8") as r:
                    self.assertEqual(__import__("json").load(r)["factory_settings"], f)
                same_outside(self, self.card, out, self.p2)
                if E2FSCK:
                    rc, text = fsck(out, *self.p2)
                    self.assertEqual(rc, 0, text)
                self.assertEqual(ffpro_plus.run_change(out, back, "unpatch"), 0)
                c = ffpro_plus.Card(back)
                try:
                    self.assertEqual(c.state(), "stock")
                    fs = c.sysfs()
                    self.assertEqual(fs.check_counts(), [])
                    self.assertFalse(fs.exists(ffpro_plus.DIR))
                finally:
                    c.close()
                same_outside(self, self.card, back, self.p2)

    def old_patch(self, out, lib=b"an older library", cfg=None):
        """A patched image as an older release made it: another library, and (cfg) its own settings file."""
        real = (ffpro_plus.load_payload, ffpro_plus.settings_text)
        ffpro_plus.load_payload = lambda: (lib, __import__("hashlib").sha256(lib).hexdigest())
        if cfg is not None:
            ffpro_plus.settings_text = lambda f: cfg
        try:
            ffpro_plus.run_change(self.card, out, "patch")
        finally:
            ffpro_plus.load_payload, ffpro_plus.settings_text = real

    def test_image_info(self):
        i = ffpro_plus.image_info(self.card)
        self.assertEqual((i["state"], i["current"], i["factory"]), ("stock", False, None))
        new = os.path.join(self.d, "new.raw")
        f = ffpro_plus.factory_settings(False, True, 4, True)
        ffpro_plus.run_change(self.card, new, "patch", f)
        i = ffpro_plus.image_info(new)
        self.assertEqual((i["state"], i["current"], i["factory"]), ("patched", True, f))
        old = os.path.join(self.d, "old.raw")
        self.old_patch(old)
        i = ffpro_plus.image_info(old)
        self.assertEqual((i["state"], i["current"]), ("patched", False))
        v02 = os.path.join(self.d, "v02.raw")
        self.old_patch(v02, cfg=b"post 1\nmagnet 0\n")
        i = ffpro_plus.image_info(v02)
        self.assertEqual((i["current"], i["factory"], i["legacy_parts"]), (False, None, {"post": True, "magnet": False}))

    def test_update_an_older_patch_in_one_copy(self):
        old = os.path.join(self.d, "old.raw")
        self.old_patch(old, cfg=b"post 1\nmagnet 1\n")
        new = os.path.join(self.d, "new.raw")
        f = ffpro_plus.factory_settings(True, False, 9, False)
        self.assertEqual(ffpro_plus.run_change(old, new, "update", f), 0)
        self.check_patched(new, f)
        self.assertTrue(ffpro_plus.image_info(new)["current"])
        same_outside(self, self.card, new, self.p2)
        if E2FSCK:
            rc, text = fsck(new, *self.p2)
            self.assertEqual(rc, 0, text)
        back = os.path.join(self.d, "back.raw")
        ffpro_plus.run_change(new, back, "unpatch")
        same_outside(self, self.card, back, self.p2)
        self.assertEqual(ffpro_plus.image_info(back)["state"], "stock")
        with self.assertRaises(ffpro_plus.Refused):                      # update needs a patched image
            ffpro_plus.run_change(self.card, os.path.join(self.d, "x.raw"), "update", f)

    def test_update_changes_only_the_factory_settings(self):
        a = os.path.join(self.d, "a.raw")
        b = os.path.join(self.d, "b.raw")
        ffpro_plus.run_change(self.card, a, "patch")
        f = ffpro_plus.factory_settings(False, False, 0, False)
        ffpro_plus.run_change(a, b, "update", f)
        self.check_patched(b, f)

    def make_download_layout(self, path):
        """Turn the card into the layout of Stern's downloadable image: game_monitor is Stern's script itself (a
        file), and there is no package copy of it to read (it is removed, so the patcher can't be using it)."""
        with open(path, "r+b") as f:
            fs = ext2fs.Ext(f, self.p2[0], writable=True)
            script = fs.read_file(fs.inode(fs.lookup(ffpro_plus.MONITOR_SCRIPT)))
            fs.replace_with_file(ffpro_plus.MONITOR, script, T, 0o755)
            fs.remove(ffpro_plus.MONITOR_SCRIPT, T)
            fs.commit()
        return script

    def monitor(self, path):
        c = ffpro_plus.Card(path)
        try:
            fs = c.sysfs()
            raw = fs.inode(fs.lookup(ffpro_plus.MONITOR))
            return fs.mode(raw) & ext2fs.S_IFMT, fs.read_file(raw), fs.exists(ffpro_plus.ORIG)
        finally:
            c.close()

    def test_sterns_downloadable_image_layout(self):
        """Stern's downloadable image keeps game_monitor as a file: it is stock, patches, and unpatches back to the
        same file (kept in the folder meanwhile); update works on it too."""
        script = self.make_download_layout(self.card)
        self.assertEqual(self.monitor(self.card), (ext2fs.S_IFREG, script, False))
        self.assertEqual(ffpro_plus.image_info(self.card)["state"], "stock")
        out, back, upd = (os.path.join(self.d, n) for n in ("plus.raw", "back.raw", "upd.raw"))
        self.assertEqual(ffpro_plus.run_change(self.card, out, "patch"), 0)
        self.check_patched(out)
        kind, body, kept = self.monitor(out)
        self.assertTrue(kept)
        self.assertEqual(body, ffpro_plus.new_monitor(script))
        same_outside(self, self.card, out, self.p2)
        f = ffpro_plus.factory_settings(True, False, 2, False)
        self.assertEqual(ffpro_plus.run_change(out, upd, "update", f), 0)
        self.check_patched(upd, f)
        self.assertTrue(self.monitor(upd)[2])
        self.assertEqual(ffpro_plus.run_change(upd, back, "unpatch"), 0)
        self.assertEqual(self.monitor(back), (ext2fs.S_IFREG, script, False))
        self.assertEqual(ffpro_plus.image_info(back)["state"], "stock")
        c = ffpro_plus.Card(back)
        try:
            self.assertFalse(c.sysfs().exists(ffpro_plus.DIR))
            self.assertEqual(c.sysfs().check_counts(), [])
        finally:
            c.close()
        same_outside(self, self.card, back, self.p2)
        for p in (out, upd, back):
            if E2FSCK:
                rc, text = fsck(p, *self.p2)
                self.assertEqual(rc, 0, text)

    def test_a_machine_updated_card_still_unpatches_to_the_link(self):
        """A card the machine has updated (game_monitor a link): no copy is kept, unpatch puts the link back."""
        out, back = os.path.join(self.d, "plus.raw"), os.path.join(self.d, "back.raw")
        ffpro_plus.run_change(self.card, out, "patch")
        self.assertFalse(self.monitor(out)[2])
        ffpro_plus.run_change(out, back, "unpatch")
        kind, body, kept = self.monitor(back)
        self.assertEqual((kind, body.decode()), (ext2fs.S_IFLNK, ffpro_plus.MONITOR_TARGET))

    def test_a_foreign_script_is_refused(self):
        """game_monitor as a file that is not Stern's script (another mod): neither stock nor patched."""
        with open(self.card, "r+b") as f:
            fs = ext2fs.Ext(f, self.p2[0], writable=True)
            fs.replace_with_file(ffpro_plus.MONITOR, b"#!/bin/sh\nexec something-else $1\n", T, 0o755)
            fs.commit()
        with self.assertRaises(ffpro_plus.Refused):
            ffpro_plus.run_change(self.card, os.path.join(self.d, "x.raw"), "patch")

    def test_knows_both_game_versions(self):
        self.assertIn("Foo Fighters Pro 1.05.0", ffpro_plus.KNOWN_GAMES.values())
        self.assertIn("Foo Fighters Pro 1.06.0", ffpro_plus.KNOWN_GAMES.values())
        self.assertEqual(ffpro_plus.SUPPORTED, "1.05.0 or 1.06.0")

    def test_patching_twice_is_refused(self):
        out = os.path.join(self.d, "plus.raw")
        self.assertEqual(ffpro_plus.run_change(self.card, out, "patch"), 0)
        with self.assertRaises(ffpro_plus.Refused):
            ffpro_plus.run_change(out, os.path.join(self.d, "again.raw"), "patch")

    def test_refuses_unknown_game(self):
        ffpro_plus.KNOWN_GAMES.clear()
        with self.assertRaises(ffpro_plus.Refused) as e:
            ffpro_plus.run_change(self.card, os.path.join(self.d, "x.raw"), "patch")
        self.assertFalse(os.path.exists(os.path.join(self.d, "x.raw")))
        self.assertIn("look for a newer ffpro-plus release", str(e.exception))      # not "go back to 1.05.0"

    def test_refuses_output_same_as_input(self):
        with self.assertRaises(ffpro_plus.Refused):
            ffpro_plus.run_change(self.card, self.card, "patch")

    def test_unused_card_space_is_not_copied(self):
        """A card bigger than Stern's layout, read whole: the new image stops at the last partition's end."""
        big = os.path.join(self.d, "big.img")
        shutil.copy(self.card, big)
        with open(big, "ab") as f:
            f.write(b"\xa5" * (3 << 20))                # what a bigger card holds after the partitions
        out = os.path.join(self.d, "plus.img")
        self.assertEqual(ffpro_plus.run_change(big, out, "patch"), 0)
        self.assertEqual(os.path.getsize(out), os.path.getsize(self.card))
        self.check_patched(out)
        same_outside(self, self.card, out, self.p2)
        with open(out + ".ffpro-plus.json", encoding="utf-8") as r:
            rec = __import__("json").load(r)
        self.assertEqual((rec["input_bytes"], rec["copied_bytes"]),
                         (os.path.getsize(big), os.path.getsize(self.card)))

    def test_a_stopped_copy_leaves_no_output(self):
        """Stopped part way (Ctrl+C, or Cancel in the app): the unfinished image is deleted."""
        out = os.path.join(self.d, "plus.raw")

        def stop(stage, done, total):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            ffpro_plus.run_change(self.card, out, "patch", progress=stop)
        self.assertFalse(os.path.exists(out))

    def test_progress_reports_each_stage(self):
        seen = set()
        out = os.path.join(self.d, "plus.raw")
        ffpro_plus.run_change(self.card, out, "patch", progress=lambda stage, done, total: seen.add(stage))
        self.assertEqual(seen, {"copying", "checking the copy", "hashing"})

    def test_refuses_an_image_cut_short(self):
        short = os.path.join(self.d, "short.img")
        shutil.copy(self.card, short)
        os.truncate(short, os.path.getsize(self.card) - (1 << 20))
        with self.assertRaisesRegex(ffpro_plus.Refused, "not read completely"):
            ffpro_plus.run_change(short, os.path.join(self.d, "x.img"), "patch")
        self.assertFalse(os.path.exists(os.path.join(self.d, "x.img")))

    def run_interactive(self, answers, free=None):
        """Run the patcher's questions with these answers; `free` stands in for the free-space reading."""
        import builtins
        answers, said = list(answers), []
        real_input, real_free, real_say = builtins.input, ffpro_plus.shutil_free, ffpro_plus.say
        builtins.input = lambda prompt="": (said.append(prompt), answers.pop(0))[1]
        ffpro_plus.say = lambda *a: said.append(" ".join(str(x) for x in a))
        if free:
            ffpro_plus.shutil_free = free
        try:
            rc = ffpro_plus.interactive()
        finally:
            builtins.input, ffpro_plus.shutil_free, ffpro_plus.say = real_input, real_free, real_say
        self.assertEqual(answers, [], "not every answer was asked for")
        return rc, "\n".join(said)

    def test_interactive_helps_find_the_image_and_takes_a_quoted_path(self):
        rc, text = self.run_interactive([os.path.join(self.d, "nope.img"), f'"{self.card}"', "", ""])
        self.assertEqual(rc, 0)
        self.assertIn('"Image File" box', text)
        self.assertIn("No file at", text)
        self.check_patched(os.path.join(self.d, "card-ffpro-plus.raw"))

    def test_interactive_chooses_the_factory_settings(self):
        # not the LE's: post on, magnet off, a 20 s answer refused, then 6 s, in multiball too
        rc, text = self.run_interactive([self.card, "n", "", "n", "20", "6", "y", ""])
        self.assertEqual(rc, 0)
        self.assertIn("0 to 15", text)
        self.check_patched(os.path.join(self.d, "card-ffpro-plus.raw"), ffpro_plus.factory_settings(True, False, 6, True))
        self.assertIn("factory settings: post on, magnet off, compensation ball save 6 s (in multiball too)", text)

    def test_interactive_post_off_skips_the_ball_save_questions(self):
        rc, text = self.run_interactive([self.card, "n", "n", "", ""])
        self.assertEqual(rc, 0)
        self.check_patched(os.path.join(self.d, "card-ffpro-plus.raw"), ffpro_plus.factory_settings(False, True, 0, False))

    def test_interactive_checks_space_before_any_other_question(self):
        other = os.path.join(self.d, "roomy")
        os.mkdir(other)
        free = lambda path: (10 << 30) if os.path.abspath(path) == os.path.abspath(other) else 1
        rc, text = self.run_interactive([self.card, other, "", ""], free)
        self.assertEqual(rc, 0)
        self.assertLess(text.index("Not enough room"), text.index("Premium/LE's factory settings"))
        self.check_patched(os.path.join(other, "card-ffpro-plus.raw"))


@unittest.skipUnless(TOOLS, "needs mke2fs, e2fsck, debugfs and sfdisk (Linux)")
class PatcherTest(unittest.TestCase):
    """A freshly built card, checked with e2fsck."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.card, self.p2 = synthcard.make_card(self.d, p2_size="40M", p3_size="16M")
        self.undo = synthcard.register()

    def tearDown(self):
        self.undo()
        shutil.rmtree(self.d)

    def test_patch_then_unpatch(self):
        out, back = os.path.join(self.d, "plus.raw"), os.path.join(self.d, "stock.raw")
        f = ffpro_plus.factory_settings(True, False, 3, False)
        self.assertEqual(ffpro_plus.run_change(self.card, out, "patch", f), 0)
        rc, text = fsck(out, *self.p2)
        self.assertEqual(rc, 0, text)
        c = ffpro_plus.Card(out)
        self.assertEqual(c.state(), "patched")
        fs = c.sysfs()
        self.assertEqual(ffpro_plus.read_settings(fs), {"post_on": "1", "magnet_on": "0", "comp_secs": "3", "comp_mball": "0"})
        body = fs.read_file(fs.inode(fs.lookup(ffpro_plus.MONITOR)))
        self.assertIn(b"LD_PRELOAD=/usr/local/ffpro-plus/ffpro-plus.so $1", body)
        self.assertEqual(body.count(b"\t$1\n"), 1)            # the else branch keeps the stock line
        c.close()
        with self.assertRaises(ffpro_plus.Refused):           # patching twice is refused
            ffpro_plus.run_change(out, os.path.join(self.d, "again.raw"), "patch")
        self.assertEqual(ffpro_plus.run_change(out, back, "unpatch"), 0)
        rc, text = fsck(back, *self.p2)
        self.assertEqual(rc, 0, text)
        c = ffpro_plus.Card(back)
        self.assertEqual(c.state(), "stock")
        c.close()
        same_outside(self, self.card, back, self.p2)

    def test_ext2_writer_big_files_and_growing_dirs(self):
        work = os.path.join(self.d, "work.raw")
        shutil.copy(self.card, work)
        big = os.urandom(700 * 1024)                           # past the single indirect block (268 KiB)
        with open(work, "r+b") as f:
            fs = ext2fs.Ext(f, self.p2[0], writable=True)
            fs.mkdir("/usr/local/t", T)
            fs.write_file("/usr/local/t/big", big, T)
            for i in range(120):                               # the directory needs more blocks
                fs.write_file(f"/usr/local/t/file-with-a-long-name-{i:03d}", b"x" * i, T)
            for i in range(0, 120, 3):
                fs.remove(f"/usr/local/t/file-with-a-long-name-{i:03d}", T)
            self.assertEqual(fs.check_counts(), [])
            fs.commit()
        rc, text = fsck(work, *self.p2)
        self.assertEqual(rc, 0, text)
        with open(work, "rb") as f:
            fs = ext2fs.Ext(f, self.p2[0])
            self.assertEqual(fs.read_file(fs.inode(fs.lookup("/usr/local/t/big"))), big)
            names = fs.listdir(fs.inode(fs.lookup("/usr/local/t")))
            self.assertEqual(len(names), 2 + 1 + 80)

    def test_writer_refuses_extents(self):
        with open(self.card, "rb") as f:
            p3 = [p for p in ffpro_plus.partitions(f) if p[0] == 3][0]
            with self.assertRaises(ext2fs.ExtError):
                ext2fs.Ext(f, p3[1], writable=True)


if __name__ == "__main__":
    unittest.main()
