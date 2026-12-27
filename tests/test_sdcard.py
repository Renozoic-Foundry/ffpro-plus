"""Card reading and writing (patcher/sdcard.py), on files standing in for cards. No disk is ever opened: the Windows
tests list the disks (a question to Windows, no access) and use the unbuffered Windows I/O on temporary files.
Run from the project root: python -m unittest discover -s tests -v"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "patcher"))
import synthcard  # noqa: E402
import ffpro_plus  # noqa: E402
import sdcard  # noqa: E402

TAIL = 8 << 20                                         # the "card" is this much bigger than the image


class Stop(Exception):
    pass


class Recording(sdcard.FileDevice):
    """A card that remembers where it was written, and can damage one write."""

    def __init__(self, *a, damage_at=None, **k):
        super().__init__(*a, **k)
        self.writes, self.damage_at = [], damage_at

    def write(self, off, data):
        self.writes.append((off, len(data), bytes(data[:8])))
        if self.damage_at is not None and off <= self.damage_at < off + len(data):
            data = bytearray(data)
            data[self.damage_at - off] ^= 0x40
            self.damage_at = None
        super().write(off, data)


class Twice(sdcard.FileDevice):
    """A card that reads differently the second time."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.reads = 0

    def read(self, off, n):
        b = super().read(off, n)
        if off == 0 and n == sdcard.CHUNK:                 # the copy's reads, not the look at what's on it
            self.reads += 1
            if self.reads == 2:
                b = b[:100] + bytes([b[100] ^ 1]) + b[101:]
        return b


class CardJobTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.img = os.path.join(self.d, "card.img")
        synthcard.unpack(self.img)
        self.undo = synthcard.register()
        c = ffpro_plus.identify(self.img)
        self.end = c.end
        c.close()
        with open(self.img, "rb") as f:
            self.data = f.read(self.end)
        self.said = []
        self.real_say, ffpro_plus.say = ffpro_plus.say, lambda *a: self.said.append(" ".join(map(str, a)))

    def tearDown(self):
        ffpro_plus.say = self.real_say
        self.undo()
        shutil.rmtree(self.d)

    def blank_card(self, size=None, fill=b"\xaa"):
        p = os.path.join(self.d, f"sd{len(os.listdir(self.d))}.bin")
        with open(p, "wb") as f:
            f.write(fill * (self.end + TAIL if size is None else size))
        return p

    def read_file(self, p, n=None):
        with open(p, "rb") as f:
            return f.read(n)

    # ---- writing ----
    def test_write_then_read_back(self):
        sd = self.blank_card()
        dev = Recording(sd, write=True)
        r = sdcard.write_card(dev, self.img, opener=sdcard.FileDevice)
        dev.close()
        got = self.read_file(sd)
        self.assertEqual(got[:self.end], self.data)
        self.assertEqual(got[self.end:], b"\xaa" * TAIL, "the card after the image's end is left alone")
        self.assertEqual(r["bytes"], self.end)
        # the first sector is blanked first and written last, and never in between
        self.assertEqual(dev.writes[0][:2], (0, 512))
        self.assertEqual(dev.writes[0][2], bytes(8))
        self.assertEqual(dev.writes[-1][:2], (0, 512))
        self.assertEqual(dev.writes[-1][2], self.data[:8])
        self.assertFalse([w for w in dev.writes[1:-1] if w[0] < 512])

        out = os.path.join(self.d, "back.img")
        dev = sdcard.FileDevice(sd)
        r = sdcard.read_card(dev, out, opener=sdcard.FileDevice)
        dev.close()
        self.assertEqual(self.read_file(out), self.data, "reading stops at the end of the last partition")
        self.assertEqual(r["card"], "test game, stock")

    def test_a_stopped_write_leaves_the_card_blank(self):
        sd = self.blank_card()
        dev = sdcard.FileDevice(sd, write=True)
        calls = []

        def stop(stage, done, total):
            calls.append(stage)
            if stage == "writing the card" and calls.count(stage) == 2:
                raise Stop()
        with self.assertRaises(Stop) as e:
            sdcard.write_card(dev, self.img, progress=stop, opener=sdcard.FileDevice)
        dev.close()
        self.assertTrue(e.exception.card_blank)
        self.assertEqual(self.read_file(sd, 512), bytes(512))

    def test_stopped_before_writing_leaves_the_card_alone(self):
        sd = self.blank_card()
        dev = sdcard.FileDevice(sd, write=True)

        def stop(stage, done, total):
            raise Stop()
        with self.assertRaises(Stop) as e:
            sdcard.write_card(dev, self.img, progress=stop, opener=sdcard.FileDevice)
        dev.close()
        self.assertFalse(getattr(e.exception, "card_blank", False))
        self.assertEqual(self.read_file(sd), b"\xaa" * (self.end + TAIL))

    def test_a_card_that_reads_back_wrong_is_blanked(self):
        sd = self.blank_card()
        dev = Recording(sd, write=True, damage_at=self.end // 2)
        with self.assertRaises(sdcard.CardError) as e:
            sdcard.write_card(dev, self.img, opener=sdcard.FileDevice)
        dev.close()
        self.assertIn("doesn't read back", str(e.exception))
        self.assertTrue(e.exception.card_blank)
        self.assertEqual(self.read_file(sd, 512), bytes(512))

    def test_refuses_a_card_too_small(self):
        sd = self.blank_card(size=self.end - 512)
        dev = sdcard.FileDevice(sd, write=True)
        with self.assertRaises(sdcard.CardError) as e:
            sdcard.write_card(dev, self.img, opener=sdcard.FileDevice)
        dev.close()
        self.assertIn("needs a card of at least", str(e.exception))
        self.assertEqual(self.read_file(sd, 512), b"\xaa" * 512)

    def test_refuses_an_image_that_is_not_the_game(self):
        notcard = self.blank_card(size=1 << 20, fill=b"\0")
        sd = self.blank_card()
        dev = sdcard.FileDevice(sd, write=True)
        with self.assertRaises(ffpro_plus.Refused):
            sdcard.write_card(dev, notcard, opener=sdcard.FileDevice)
        dev.close()
        self.assertEqual(self.read_file(sd, 512), b"\xaa" * 512)

    def test_writes_a_patched_image(self):
        patched = os.path.join(self.d, "plus.img")
        ffpro_plus.run_change(self.img, patched, "patch", progress=lambda *a: None)
        sd = self.blank_card()
        dev = sdcard.FileDevice(sd, write=True)
        r = sdcard.write_card(dev, patched, opener=sdcard.FileDevice)
        dev.close()
        self.assertIn("patched", r["image"])
        self.assertEqual(self.read_file(sd, self.end), self.read_file(patched, self.end))

    # ---- reading ----
    def test_read_refuses_an_existing_file(self):
        out = os.path.join(self.d, "taken.img")
        open(out, "w").close()
        dev = sdcard.FileDevice(self.img)
        with self.assertRaises(sdcard.CardError):
            sdcard.read_card(dev, out, opener=sdcard.FileDevice)
        dev.close()
        self.assertEqual(os.path.getsize(out), 0)

    def test_a_card_read_differently_twice_leaves_no_image(self):
        out = os.path.join(self.d, "back.img")
        dev = Twice(self.img)
        try:
            with self.assertRaises(sdcard.CardError) as e:
                sdcard.read_card(dev, out, opener=sdcard.FileDevice)
        finally:
            dev.close()
        self.assertIn("differs from the card", str(e.exception))
        self.assertFalse(os.path.exists(out))

    def test_a_stopped_read_leaves_no_image(self):
        out = os.path.join(self.d, "back.img")
        dev = sdcard.FileDevice(self.img)

        def stop(stage, done, total):
            raise Stop()
        with self.assertRaises(Stop):
            sdcard.read_card(dev, out, progress=stop, opener=sdcard.FileDevice)
        dev.close()
        self.assertFalse(os.path.exists(out))

    def test_read_refuses_a_card_without_a_partition_table(self):
        dev = sdcard.FileDevice(self.blank_card(size=1 << 20, fill=b"\0"))
        with self.assertRaises(ffpro_plus.Refused):
            sdcard.read_card(dev, os.path.join(self.d, "x.img"), opener=sdcard.FileDevice)
        dev.close()
        self.assertFalse(os.path.exists(os.path.join(self.d, "x.img")))

    def test_any_card_can_be_read_and_says_what_it_is(self):
        other = self.blank_card(size=4 << 20, fill=b"\0")
        with open(other, "r+b") as f:                     # one partition, 1..3 MiB, nothing in it
            f.seek(446)
            f.write(bytes([0, 0, 0, 0, 0x83, 0, 0, 0]) + (2048).to_bytes(4, "little") + (4096).to_bytes(4, "little"))
            f.seek(510)
            f.write(b"\x55\xaa")
        out = os.path.join(self.d, "other.img")
        dev = sdcard.FileDevice(other)
        r = sdcard.read_card(dev, out, opener=sdcard.FileDevice)
        dev.close()
        self.assertIn("not a Foo Fighters Pro 1.05.0 or 1.06.0 card", r["card"])
        self.assertEqual(os.path.getsize(out), 3 << 20)


@unittest.skipUnless(sdcard.SUPPORTED, "Windows only")
class WindowsTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_unbuffered_reads_match_the_file(self):
        p = os.path.join(self.d, "f.bin")
        data = os.urandom(3 * sdcard.CHUNK + 4096 * 3 + 512)         # ends inside a 4096-byte sector
        with open(p, "wb") as f:
            f.write(data)
        h = sdcard.open_image(p)
        try:
            self.assertEqual(h.read(0, len(data)), data)
            self.assertEqual(h.read(sdcard.CHUNK, 8192), data[sdcard.CHUNK:sdcard.CHUNK + 8192])
            self.assertEqual(h.read(len(data) - 512 - 4096, 4608), data[-4608:])
        finally:
            h.close()

    def test_unbuffered_writes_then_card_jobs_on_a_file(self):
        """write_card and read_card through the Windows unbuffered I/O, on a file in place of the card."""
        img = os.path.join(self.d, "card.img")
        synthcard.unpack(img)
        undo = synthcard.register()
        say, ffpro_plus.say = ffpro_plus.say, lambda *a: None
        try:
            c = ffpro_plus.identify(img)
            end = c.end
            c.close()
            sd = os.path.join(self.d, "sd.bin")
            with open(sd, "wb") as f:
                f.write(b"\xaa" * (end + TAIL))
            dev = sdcard.WinHandle(sd, end + TAIL, 4096, write=True)
            try:
                sdcard.write_card(dev, img)
            finally:
                dev.close()
            with open(img, "rb") as a, open(sd, "rb") as b:
                self.assertEqual(a.read(end), b.read(end))
            dev = sdcard.WinHandle(sd, end + TAIL, 4096)
            try:
                r = sdcard.read_card(dev, os.path.join(self.d, "back.img"))
            finally:
                dev.close()
            self.assertEqual(os.path.getsize(os.path.join(self.d, "back.img")), end)
            self.assertIn("stock", r["card"])
        finally:
            ffpro_plus.say = say
            undo()

    def test_listing_never_offers_the_windows_disk(self):
        disks = sdcard.list_disks(protect=(self.d,))
        self.assertTrue(disks, "Windows has at least one disk")
        sysdisk = [d for d in disks if d.why_not == "holds Windows"]
        self.assertTrue(sysdisk, [d.label for d in disks])
        for d in disks:
            if os.path.splitdrive(self.d)[0].upper() in d.letters:
                self.assertIsNotNone(d.why_not)
        with self.assertRaises(sdcard.CardError):                    # refused before anything is opened
            sdcard.open_disk(sysdisk[0], write=True)


if __name__ == "__main__":
    unittest.main()
