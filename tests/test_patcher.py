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

    def check_patched(self, path, post, magnet):
        c = ffpro_plus.Card(path)
        try:
            self.assertEqual(c.state(), "patched")
            fs = c.sysfs()
            self.assertEqual(fs.check_counts(), [])
            self.assertEqual(ffpro_plus.read_settings(fs), {"post": "1" if post else "0", "magnet": "1" if magnet else "0"})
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
        for post, magnet in ((True, True), (True, False), (False, True)):
            with self.subTest(post=post, magnet=magnet):
                tag = f"{int(post)}{int(magnet)}"
                out = os.path.join(self.d, f"plus-{tag}.raw")
                back = os.path.join(self.d, f"stock-{tag}.raw")
                self.assertEqual(ffpro_plus.run_change(self.card, out, "patch", post, magnet), 0)
                self.check_patched(out, post, magnet)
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

    def test_patching_twice_is_refused(self):
        out = os.path.join(self.d, "plus.raw")
        self.assertEqual(ffpro_plus.run_change(self.card, out, "patch"), 0)
        with self.assertRaises(ffpro_plus.Refused):
            ffpro_plus.run_change(out, os.path.join(self.d, "again.raw"), "patch")

    def test_refuses_unknown_game(self):
        ffpro_plus.KNOWN_GAMES.clear()
        with self.assertRaises(ffpro_plus.Refused):
            ffpro_plus.run_change(self.card, os.path.join(self.d, "x.raw"), "patch")
        self.assertFalse(os.path.exists(os.path.join(self.d, "x.raw")))

    def test_refuses_output_same_as_input(self):
        with self.assertRaises(ffpro_plus.Refused):
            ffpro_plus.run_change(self.card, self.card, "patch")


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
        self.assertEqual(ffpro_plus.run_change(self.card, out, "patch", True, False), 0)
        rc, text = fsck(out, *self.p2)
        self.assertEqual(rc, 0, text)
        c = ffpro_plus.Card(out)
        self.assertEqual(c.state(), "patched")
        fs = c.sysfs()
        self.assertEqual(ffpro_plus.read_settings(fs), {"post": "1", "magnet": "0"})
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
