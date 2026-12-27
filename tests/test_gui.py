"""The Windows app (gui/), its window hidden, on the synthetic card. The card layer is replaced by a file standing in
for a card: no disk is opened. Skipped without tkinter or a display.
Run from the project root: python -m unittest discover -s tests -v"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "patcher"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "gui"))
import synthcard  # noqa: E402
import ffpro_plus  # noqa: E402
import sdcard  # noqa: E402

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox
    tk.Tk().destroy()
    HAVE_TK = True
except Exception:  # noqa: BLE001 - no tkinter, or no display
    HAVE_TK = False


class NamesTest(unittest.TestCase):
    def setUp(self):
        import common
        self.common = common
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_output_names(self):
        v = ffpro_plus.VERSION
        j = lambda name: os.path.join(self.d, name)  # noqa: E731
        open(j("card.img"), "w").close()
        self.assertEqual(self.common.output_name(j("card.img"), "patch"), j(f"card-ffpro-plus-{v}.img"))
        open(j(f"card-ffpro-plus-{v}.img"), "w").close()
        self.assertEqual(self.common.output_name(j(f"card-ffpro-plus-{v}.img"), "update"),
                         j(f"card-ffpro-plus-{v}-2.img"), "never the image itself")
        self.assertEqual(self.common.output_name(j(f"card-ffpro-plus-{v}.img"), "unpatch"), j("card-stock.img"))
        self.assertEqual(self.common.output_name(j("card-ffpro-plus-0.2.0.raw"), "update"),
                         j(f"card-ffpro-plus-{v}.raw"))


@unittest.skipUnless(HAVE_TK, "needs tkinter and a display")
class AppTest(unittest.TestCase):
    def setUp(self):
        import history
        import ffpro_plus_gui as gui
        self.gui, self.history = gui, history
        self.d = tempfile.mkdtemp()
        self.real_state, history.STATE_DIR = history.STATE_DIR, os.path.join(self.d, "state")
        self.card = os.path.join(self.d, "card.img")
        synthcard.unpack(self.card)
        self.undo = synthcard.register()
        self.end = ffpro_plus.image_info(self.card)["end"]
        self.said, self.answers = [], []
        self.real = (messagebox.showerror, messagebox.askyesno, messagebox.showinfo, filedialog.asksaveasfilename,
                     filedialog.askopenfilename, ffpro_plus.say, sdcard.list_disks, sdcard.is_admin, sdcard.open_disk,
                     sdcard.relaunch_as_admin)
        messagebox.showerror = lambda title, text, **k: self.said.append(("error", text))
        messagebox.showinfo = lambda title, text, **k: self.said.append(("info", text))

        def ask(title, text, **k):
            self.said.append(("ask", text))
            return self.answers.pop(0) if self.answers else False
        messagebox.askyesno = ask
        self.sd = os.path.join(self.d, "sd.bin")                  # the fake card
        with open(self.sd, "wb") as f:
            f.write(b"\xaa" * (os.path.getsize(self.card) + (8 << 20)))
        self.disk = sdcard.Disk(number=99, size=os.path.getsize(self.sd), model="Test Card", bus="SD")
        other = sdcard.Disk(number=0, size=10 ** 12, model="System", bus="NVMe", why_not="holds Windows")
        self.admin, self.opened = True, []
        sdcard.list_disks = lambda protect=(): [other, self.disk]
        sdcard.is_admin = lambda: self.admin
        sdcard.relaunch_as_admin = lambda args: self.fail("no relaunch in tests")

        def open_disk(disk, write=False, protect=()):
            self.assertIs(disk, self.disk)
            self.opened.append(write)
            return sdcard.FileDevice(self.sd, write=write, size=disk.size)
        sdcard.open_disk = open_disk
        self.root = tk.Tk()
        self.root.withdraw()

    def start(self, mode="guided"):
        self.app = self.gui.App(self.root, mode)
        self.root.update()
        return self.app

    def tearDown(self):
        (messagebox.showerror, messagebox.askyesno, messagebox.showinfo, filedialog.asksaveasfilename,
         filedialog.askopenfilename, ffpro_plus.say, sdcard.list_disks, sdcard.is_admin, sdcard.open_disk,
         sdcard.relaunch_as_admin) = self.real
        try:
            self.root.after_cancel(self.app.timer)
            self.root.destroy()
        except (tk.TclError, AttributeError):
            pass
        self.history.STATE_DIR = self.real_state
        self.undo()
        shutil.rmtree(self.d)

    def wait(self, until, seconds=60):
        end = time.time() + seconds
        while time.time() < end:
            self.root.update()
            if until():
                return
            time.sleep(0.02)
        self.fail(f"timed out; said: {self.said}")

    def guided_at(self, name):
        self.wait(lambda: self.app.guided.page_name == name and not self.app.busy)

    def card_holds(self, path):
        with open(path, "rb") as a, open(self.sd, "rb") as b:
            return a.read(self.end) == b.read(self.end)

    # ---- guided ----
    def test_guided_stock_image_to_a_written_card(self):
        g = self.start().guided
        self.assertEqual(g.page_name, "start")
        g.check(self.card)
        self.guided_at("options")
        g.magnet_on.set(False)
        g.secs.set("3")
        g.options_changed()
        self.assertEqual(g.summary.cget("text"), "")                  # nothing wrong, nothing said
        g.secs.set("99")
        g.options_changed()
        self.assertIn("0 to 15", g.summary.cget("text"))
        g.secs.set("3")
        g.options_changed()
        g.create()
        self.guided_at("patched")
        info = ffpro_plus.image_info(g.output)
        self.assertTrue(info["current"])
        self.assertEqual(info["factory"], ffpro_plus.factory_settings(True, False, 3, False))
        self.assertEqual([m["kind"] for m in self.history.made()], ["patched"])
        g.page_write(g.output, lambda: None)
        self.assertEqual(g.disk_var.get(), self.disk.label, "the one card is chosen")
        self.answers = [True]
        g.do_write()
        self.guided_at("finish")
        self.assertEqual(self.opened, [False, True])
        self.assertIn("It holds now: no pinball partition table", [t for k, t in self.said if k == "ask"][0])
        self.assertTrue(self.card_holds(g.output))

    def test_guided_an_up_to_date_image_goes_to_writing(self):
        out = os.path.join(self.d, "plus.img")
        ffpro_plus.run_change(self.card, out, "patch")
        g = self.start().guided
        g.check(out)
        self.guided_at("current")
        g.page_write(out, g.page_current)
        self.guided_at("write")

    def test_guided_change_the_settings_of_a_patched_image(self):
        out = os.path.join(self.d, "plus.img")
        ffpro_plus.run_change(self.card, out, "patch")
        g = self.start().guided
        g.check(out)
        self.guided_at("current")
        g.change_settings()
        self.guided_at("options")
        self.assertEqual(g.action, "update")
        g.post_on.set(False)
        g.options_changed()
        g.create()
        self.guided_at("patched")
        self.assertEqual(ffpro_plus.image_info(g.output)["factory"], ffpro_plus.factory_settings(False, True, 0, False))
        self.assertNotEqual(g.output, out)

    def test_guided_an_older_patch_is_updated(self):
        old = os.path.join(self.d, "old.img")
        real = (ffpro_plus.load_payload, ffpro_plus.settings_text)
        ffpro_plus.load_payload = lambda: (b"old", hashlib.sha256(b"old").hexdigest())
        ffpro_plus.settings_text = lambda f: b"post 1\nmagnet 0\n"
        try:
            ffpro_plus.run_change(self.card, old, "patch")
        finally:
            ffpro_plus.load_payload, ffpro_plus.settings_text = real
        g = self.start().guided
        g.check(old)
        self.guided_at("old")
        g.change_settings()
        self.guided_at("options")
        self.assertFalse(g.magnet_on.get(), "the 0.2 card's parts become the starting settings")
        g.create()
        self.guided_at("patched")
        self.assertTrue(ffpro_plus.image_info(g.output)["current"])

    def test_guided_not_a_card_image(self):
        bad = os.path.join(self.d, "notes.img")
        with open(bad, "wb") as f:
            f.write(b"\0" * 4096)
        g = self.start().guided
        g.check(bad)
        self.guided_at("problem")

    def test_guided_read_the_card(self):
        with open(self.card, "rb") as a, open(self.sd, "r+b") as b:      # the card holds a stock card
            b.write(a.read())
        g = self.start().guided
        g.page_read()
        g.read_dst = os.path.join(self.d, "read.img")
        g.do_read()
        self.guided_at("options")
        self.assertEqual(g.info["path"], os.path.join(self.d, "read.img"))
        self.assertEqual([(m["kind"], m["what"]) for m in self.history.made()], [("read", "test game, stock")])

    def test_guided_without_administrator_rights(self):
        self.admin = False
        g = self.start().guided
        read = [w for w, _ in g.controls if str(w.cget("text")).startswith("Read the card")][0]
        self.assertTrue(read.instate(["disabled"]))

    def test_both_modes_say_who_the_app_is_for_and_link_the_hardware_guide(self):
        import webbrowser
        import words
        opened = []
        real, webbrowser.open = webbrowser.open, lambda url, *a, **k: opened.append(url)
        try:
            app = self.start()

            def texts(w):
                out = []
                for c in w.winfo_children():
                    if c.winfo_class() == "TLabel":
                        out.append((str(c.cget("text")), c))
                    out += texts(c)
                return out
            for view, want in ((app.guided, words.HARDWARE_NOTE), (app.adv, words.HARDWARE_SHORT)):
                found = dict(texts(view))
                self.assertIn(want, found)
                found[words.HARDWARE_LINK].event_generate("<Button-1>")
            self.assertEqual(opened, [words.HARDWARE_URL] * 2)
            self.assertTrue(words.HARDWARE_URL.startswith("https://github.com/Renozoic-Foundry/ffpro-plus/"))
        finally:
            webbrowser.open = real

    def test_mode_is_remembered(self):
        self.start("advanced")
        self.assertEqual(self.history.get("mode"), "advanced")

    # ---- advanced ----
    def test_advanced_patch_update_and_stock_copy(self):
        a = self.start("advanced").adv
        a.open_image(self.card)
        self.wait(lambda: a.info is not None)
        self.assertEqual(a.go.cget("text"), "Patch")
        a.magnet_on.set(False)
        self.answers = [False]                                          # don't open the folder
        a.start()
        self.wait(lambda: not self.app.busy and any(k == "ask" for k, _ in self.said))
        patched = a.last_output
        self.assertTrue(ffpro_plus.image_info(patched)["current"])
        a.open_image(patched)
        self.wait(lambda: a.info is not None and a.info["path"] == patched)
        self.assertEqual(a.go.cget("text"), "Update with these settings")
        self.assertFalse(a.magnet_on.get(), "a patched image's settings are shown")
        self.assertTrue(a.unpatch_button.winfo_manager())
        self.answers = [False]
        a.start("unpatch")
        self.wait(lambda: not self.app.busy and len([k for k, _ in self.said if k == "ask"]) == 2)
        self.assertEqual(ffpro_plus.image_info(a.last_output)["state"], "stock")
        self.assertEqual(sorted(m["kind"] for m in self.history.made()), ["patched", "stock"])

    def test_advanced_cancel_deletes_the_unfinished_image(self):
        a = self.start("advanced").adv
        a.open_image(self.card)
        self.wait(lambda: a.info is not None)
        out = a.dst.get()
        real = self.app.progress

        def press_cancel(stage, done, total):
            self.app.cancel.set()
            real(stage, done, total)
        self.app.progress = press_cancel
        a.start()
        self.wait(lambda: not self.app.busy and self.said)
        self.assertEqual(self.said[0][0], "error")
        self.assertIn("Cancelled", self.said[0][1])
        self.assertFalse(os.path.exists(out))
        self.assertEqual(self.history.made(), [])

    def test_advanced_an_existing_output_name_is_not_offered(self):
        a = self.start("advanced").adv
        a.open_image(self.card)
        self.wait(lambda: a.info is not None)
        open(a.dst.get(), "w").close()
        a.sync()
        self.assertIn("exists already", a.dst_info.cget("text"))
        self.assertTrue(a.go.instate(["disabled"]))

    def test_a_declined_write_leaves_the_card_alone(self):
        self.start("advanced")
        done = []
        self.answers = [False]
        self.app.write_card(self.disk, self.card, lambda ok, r: done.append((ok, r)))
        self.wait(lambda: done)
        self.assertEqual(done, [(False, None)])
        self.assertEqual(self.opened, [False])
        with open(self.sd, "rb") as b:
            self.assertEqual(set(b.read()), {0xaa})

    def test_a_cancelled_write_says_the_card_is_blank(self):
        self.start("advanced")
        real = self.app.progress

        def press_cancel(stage, done, total):
            if stage == "writing the card":
                self.app.cancel.set()
            real(stage, done, total)
        self.app.progress = press_cancel
        self.answers = [True]
        done = []
        self.app.write_card(self.disk, self.card, lambda ok, r: done.append(ok))
        self.wait(lambda: done)
        err = [t for k, t in self.said if k == "error"]
        self.assertTrue(err and "left blank" in err[0], self.said)
        with open(self.sd, "rb") as b:
            self.assertEqual(b.read(512), bytes(512))

    # ---- cleanup ----
    def test_cleanup_deletes_only_what_was_made_and_asks_twice_for_stock(self):
        import cleanup
        self.start()
        stock = os.path.join(self.d, "read.img")
        plus = os.path.join(self.d, "plus.img")
        mine = os.path.join(self.d, "mine.img")                         # not made by the app: never listed
        for p in (stock, plus, mine):
            with open(p, "wb") as f:
                f.write(b"x" * 1000)
        with open(plus + ".ffpro-plus.json", "w") as f:
            json.dump({}, f)
        self.history.record(stock, "read", "Foo Fighters Pro 1.05.0, stock")
        self.history.record(plus, "patched", "Foo Fighters Pro 1.05.0 with ffpro-plus")
        dlg = cleanup.CleanupDialog(self.app)
        self.assertEqual(sorted(os.path.basename(m["path"]) for m, _ in dlg.items), ["plus.img", "read.img"])
        for _, v in dlg.items:
            v.set(True)
        self.answers = [True, False]                    # yes to deleting, no to deleting the stock image
        dlg.delete()
        self.assertTrue(os.path.exists(stock) and os.path.exists(plus), "nothing goes unless both are confirmed")
        for _, v in dlg.items:
            v.set(True)
        self.answers = [True, True]
        dlg.delete()
        self.assertFalse(os.path.exists(stock) or os.path.exists(plus) or os.path.exists(plus + ".ffpro-plus.json"))
        self.assertTrue(os.path.exists(mine))
        self.assertEqual(self.history.made(), [])
        dlg.destroy()

    def test_cleanup_skips_a_file_changed_since(self):
        p = os.path.join(self.d, "plus.img")
        with open(p, "wb") as f:
            f.write(b"x" * 1000)
        self.history.record(p, "patched")
        with open(p, "ab") as f:
            f.write(b"more")
        self.assertEqual(self.history.made(), [])


if __name__ == "__main__":
    unittest.main()
