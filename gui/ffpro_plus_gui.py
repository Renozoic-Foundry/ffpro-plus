"""ffpro-plus for Windows: read the machine's SD card, patch it, and write it to a spare card, in one window.

    python gui/ffpro_plus_gui.py [IMAGE] [--advanced] [--no-admin-prompt]
    gui/build_exe.ps1                     build gui/dist/ffpro-plus.exe (one file, Python not needed to run it)

Two modes: Guided (guided.py) walks through each step; Advanced (advanced.py) shows everything on one page. Both use
the jobs here, which run the patcher (patcher/ffpro_plus.py) and the card reader and writer (patcher/sdcard.py) with
their checks. Reading or writing a card needs administrator rights, so the app offers to restart with them at start.
SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import os
import queue
import sys
import threading
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):                      # the one-file exe: payload/ is unpacked beside the code
    os.environ.setdefault("FFPRO_PLUS_PAYLOAD", os.path.join(sys._MEIPASS, "payload"))
else:
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "patcher"))
sys.path.insert(0, HERE)

import tkinter as tk  # noqa: E402
from tkinter import messagebox, ttk  # noqa: E402
from tkinter.scrolledtext import ScrolledText  # noqa: E402

import ffpro_plus as fp  # noqa: E402
import history  # noqa: E402
from common import TITLE, describe_info  # noqa: E402
import sdcard  # noqa: E402
import theme  # noqa: E402
import words  # noqa: E402
from ext2fs import ExtError  # noqa: E402

STAGES = {"copying": "Copying the image", "checking the copy": "Checking the copy against your image",
          "hashing": "Fingerprinting the new image", "reading the card": "Reading the card",
          "checking the image against the card": "Reading the card again to check the copy",
          "checking the image": "Checking the image", "writing the card": "Writing the card",
          "checking the card": "Reading the card back to check it"}
BLANK_NOTE = ("\n\nThe card was left blank at its start, so it won't start a machine. Write it again before you use "
              "it.")
class Stop(Exception):
    """Cancel was pressed."""


# ---- the window -----------------------------------------------------------------------------------------------
class App:
    def __init__(self, root: tk.Tk, mode: str | None = None):
        self.root = root
        self.q: queue.Queue = queue.Queue()
        self.busy = False
        self.cancel = threading.Event()
        self.closing = False
        self.stage_start = (None, 0.0)
        self.views = []
        self.more_bars = []                              # (progress bar, label) on a guided page
        root.title(TITLE)
        self.modern = theme.apply(root)
        k = root.winfo_fpixels("1i") / 96                # the display's scaling (125 %, 150 % ...)
        h = min(int(800 * k), root.winfo_screenheight() - int(90 * k))
        root.geometry(f"{int(920 * k)}x{h}")
        root.minsize(int(780 * k), min(int(620 * k), h))
        self.build()
        self.timer = root.after(100, self.pump)
        root.protocol("WM_DELETE_WINDOW", self.close)
        fp.say = self.log                               # the patcher's messages go to the details
        self.set_mode(mode or history.get("mode", "guided"))

    def build(self):
        r = self.root
        head = ttk.Frame(r, padding=(20, 14, 20, 10))
        head.pack(fill="x")
        left = ttk.Frame(head)
        left.pack(side="left", fill="x", expand=True)
        ttk.Label(left, text="ffpro-plus", style="Title.TLabel").pack(anchor="w")
        ttk.Label(left, text=words.APP_LINE, style="Sub.TLabel").pack(anchor="w")
        right = ttk.Frame(head)
        right.pack(side="right", anchor="n")
        seg = ttk.Frame(right)
        seg.pack(anchor="e")
        self.mode_var = tk.StringVar()
        for text, val in (("Guided", "guided"), ("Advanced", "advanced")):
            b = ttk.Radiobutton(seg, text=text, value=val, variable=self.mode_var,
                                command=lambda: self.set_mode(self.mode_var.get()),
                                style="Toggle.TButton" if self.modern else "TRadiobutton")
            b.pack(side="left", padx=(0 if val == "guided" else 4, 0))
            theme.tip(b, words.TIPS["mode"])
        tools = ttk.Frame(right)
        tools.pack(anchor="e", pady=(8, 0))
        self.cleanup_button = theme.tip(ttk.Button(tools, text="Clean up images...", command=self.open_cleanup),
                                        words.TIPS["cleanup"])
        self.cleanup_button.pack(side="right")
        if sdcard.SUPPORTED and not sdcard.is_admin():
            self.admin_button = theme.tip(ttk.Button(tools, text="Restart as administrator",
                                                     command=self.restart_as_admin), words.ADMIN_NEEDED)
            self.admin_button.pack(side="right", padx=8)
        ttk.Frame(r, height=3, style="AccentBar.TFrame").pack(fill="x")

        foot = ttk.Frame(r, padding=(20, 4, 20, 12))
        foot.pack(fill="x", side="bottom")                  # packed first, so it always has its room
        self.body = ttk.Frame(r, padding=(20, 12, 20, 4))
        self.body.pack(fill="both", expand=True)
        row = ttk.Frame(foot)
        row.pack(fill="x")
        self.stage = ttk.Label(row, text="", style="Muted.TLabel")
        self.stage.pack(side="left")
        self.details_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row, text="Show details", variable=self.details_var, command=self.sync_details).pack(
            side="right")
        self.stop = ttk.Button(row, text="Cancel", command=self.cancel.set, state="disabled")
        self.stop.pack(side="right", padx=8)
        self.bar = ttk.Progressbar(foot, maximum=1000)
        self.bar.pack(fill="x", pady=(6, 0))
        self.text = ScrolledText(foot, height=7, font=("Consolas", 9), state="disabled", wrap="word",
                                 relief="flat", borderwidth=1)

        import advanced
        import guided
        self.guided = guided.Guided(self.body, self)
        self.adv = advanced.Advanced(self.body, self)
        self.views = [self.guided, self.adv]

    def set_mode(self, mode: str):
        mode = "advanced" if mode == "advanced" else "guided"
        self.mode_var.set(mode)
        self.mode = mode
        for v in self.views:
            v.pack_forget()
        (self.adv if mode == "advanced" else self.guided).pack(fill="both", expand=True)
        history.put("mode", mode)

    def sync_details(self):
        if self.details_var.get():
            self.text.pack(fill="both", expand=False, pady=(8, 0))
        else:
            self.text.pack_forget()

    def close(self):
        """Closing during a job cancels it first, so no unfinished image (or card) is left without a word."""
        if not self.busy:
            self.root.destroy()
            return
        if messagebox.askyesno(TITLE, "A job is running. Stop it? An unfinished image is deleted; an unfinished card "
                                      "is left blank.", icon="warning"):
            self.cancel.set()
            self.closing = True

    # ---- plumbing ----------------------------------------------------------------------------------------------
    def log(self, *a):
        self.q.put(("log", " ".join(str(x) for x in a)))

    def pump(self):
        try:
            while True:
                kind, *data = self.q.get_nowait()
                if kind == "log":
                    self.text.configure(state="normal")
                    self.text.insert("end", data[0] + "\n")
                    self.text.see("end")
                    self.text.configure(state="disabled")
                elif kind == "progress":
                    stage, done, total = data
                    if self.stage_start[0] != stage:
                        self.stage_start = (stage, time.time())
                    secs = time.time() - self.stage_start[1]
                    extra = ""
                    if secs > 3 and done:
                        rate = done / secs
                        left = (total - done) / max(rate, 1)
                        extra = f"  ·  {rate / 1e6:.0f} MB/s  ·  about {max(1, round(left / 60))} min left"
                    line = f"{STAGES.get(stage, stage)}: {done / 1e9:.1f} of {total / 1e9:.1f} GB{extra}"
                    self.stage.configure(text=line)
                    self.bar["value"] = 1000 * done / max(total, 1)
                    for bar, lab in self.more_bars:
                        if bar.winfo_exists():
                            bar["value"] = 1000 * done / max(total, 1)
                            lab.configure(text=line)
                elif kind == "call":
                    data[0](*data[1:])
        except queue.Empty:
            pass
        self.timer = self.root.after(100, self.pump)

    def in_ui(self, fn, *args):
        self.q.put(("call", fn, *args))

    def run_job(self, title: str, first: str, work, done):
        """work(progress) runs in a thread; done(ok, result or exception) runs in the window afterwards."""
        self.busy = True
        self.cancel.clear()
        self.stop.configure(state="normal")
        self.bar["value"] = 0
        self.stage.configure(text=first)
        self.stage_start = (None, 0.0)
        self.log(f"--- {time.strftime('%H:%M:%S')} {title}")
        self.sync_views()

        def thread():
            try:
                r = work(self.progress)
            except BaseException as e:  # noqa: BLE001 - every failure is reported in the window
                if not isinstance(e, (Stop, fp.Refused, ExtError, OSError)):
                    self.log(traceback.format_exc())
                self.in_ui(self.job_done, done, False, e)
            else:
                self.in_ui(self.job_done, done, True, r)
        threading.Thread(target=thread, daemon=True).start()

    def progress(self, stage, done, total):
        if self.cancel.is_set():
            raise Stop()
        self.q.put(("progress", stage, done, total))

    def job_done(self, done, ok, r):
        self.busy = False
        if self.closing:
            self.root.destroy()
            return
        self.stop.configure(state="disabled")
        self.stage.configure(text="Done." if ok else "Stopped.")
        self.bar["value"] = 1000 if ok else 0
        self.sync_views()
        done(ok, r)

    def sync_views(self):
        self.cleanup_button.configure(state="disabled" if self.busy else "normal")
        for v in self.views:
            v.sync()

    def failed(self, e, cancelled: str, note: str = ""):
        if isinstance(e, Stop):
            why = cancelled
        elif isinstance(e, (fp.Refused, ExtError, OSError)):
            why = str(e)
            why = why[0].upper() + why[1:] if why else why
        else:
            why = f"Unexpected error: {e}"
        self.log(f"stopped: {why}{note}".replace("\n\n", " "))
        messagebox.showerror(TITLE, why + note)

    def images_changed(self):
        for v in self.views:
            v.images_changed()

    # ---- the jobs both modes use -------------------------------------------------------------------------------
    def inspect_image(self, path: str, cb):
        """cb(info, None) or cb(None, why), in the window."""
        def work():
            try:
                if not os.path.isfile(path):
                    raise fp.Refused(f"there is no file at {path}")
                self.in_ui(cb, fp.image_info(path), None)
            except (fp.Refused, ExtError, OSError) as e:
                why = str(e)
                self.in_ui(cb, None, why[0].upper() + why[1:])
            except Exception as e:  # noqa: BLE001
                self.log(traceback.format_exc())
                self.in_ui(cb, None, f"Unexpected error: {e}")
        threading.Thread(target=work, daemon=True).start()

    def cards(self, protect=()) -> tuple[list, int]:
        """(the cards offered, how many other disks were left out)."""
        try:
            every = sdcard.list_disks(protect=tuple(p for p in protect if p))
        except OSError as e:
            self.log(f"listing the disks failed: {e}")
            return [], 0
        offered = [d for d in every if not d.why_not]
        return offered, len(every) - len(offered)

    def read_card(self, disk, dst: str, done):
        os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)

        def work(progress):
            dev = sdcard.open_disk(disk, write=False, protect=(dst,))
            try:
                return sdcard.read_card(dev, dst, progress)
            finally:
                dev.close()

        def finish(ok, r):
            if ok:
                history.record(dst, "read", r["card"])
                self.images_changed()
            else:
                self.failed(r, "Cancelled. The card was only read; the unfinished image was deleted.")
            done(ok, r)
        self.run_job(f"read the card {disk.label} into {dst}", "Reading the card...", work, finish)

    def change_image(self, src: str, dst: str, what: str, f: dict | None, done):
        os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)

        def work(progress):
            fp.run_change(src, dst, what, f, progress=progress)
            return fp.image_info(dst)

        def finish(ok, r):
            if ok:
                history.record(dst, "stock" if what == "unpatch" else "patched", describe_info(r))
                self.images_changed()
            else:
                self.failed(r, "Cancelled. Nothing was kept (the unfinished image was deleted).")
            done(ok, r)
        verb = {"patch": "Creating the patched image", "update": "Creating the updated image",
                "unpatch": "Creating the stock copy"}[what]
        self.run_job(f"{what}: {src} -> {dst}", f"{verb}...", work, finish)

    def show_progress(self, parent):
        """A large progress bar and line on a page, following the job."""
        lab = ttk.Label(parent, text="Starting...", style="Strong.TLabel")
        lab.pack(anchor="w", pady=(18, 6))
        bar = ttk.Progressbar(parent, maximum=1000)
        bar.pack(fill="x")
        self.more_bars = [(bar, lab)]

    def write_card(self, disk, image: str, done, started=None):
        """Look at the card, show what it holds and ask, then write. done(ok, result); (False, None) if declined.
        started() is called when the writing starts."""
        def look(progress):
            i = fp.image_info(image)
            dev = sdcard.open_disk(disk, write=False, protect=(image,))
            try:
                return i, sdcard.what_is(dev)
            finally:
                dev.close()

        def looked(ok, r):
            if not ok:
                self.failed(r, "Cancelled.")
                done(False, r)
                return
            info, now = r
            if not messagebox.askyesno(
                    TITLE, f"Write this image:\n\n    {os.path.basename(image)}\n    {describe_info(info)}\n\n"
                           f"onto this card:\n\n    {disk.label}\n    It holds now: {now}\n\nEverything on the card "
                           "is replaced. Is this your SPARE card, not your original?", icon="warning", default="no"):
                self.log("not written: the card was not confirmed")
                done(False, None)
                return

            def work(progress):
                dev = sdcard.open_disk(disk, write=True, protect=(image,))
                try:
                    return sdcard.write_card(dev, image, progress)
                finally:
                    dev.close()

            def finish(ok, r2):
                if not ok:
                    note = BLANK_NOTE if getattr(r2, "card_blank", False) else "\n\nThe card was not changed."
                    self.failed(r2, "Cancelled.", note)
                done(ok, r2)
            if started:
                started()
            self.run_job(f"write {image} onto the card {disk.label}", "Getting the card ready...", work, finish)
        self.run_job(f"look at the card {disk.label}", "Looking at the card...", look, looked)

    # ---- tools -------------------------------------------------------------------------------------------------
    def restart_as_admin(self, image: str | None = None):
        if self.busy:
            return
        args = ([image] if image and os.path.isfile(image) else []) + (["--advanced"] if self.mode == "advanced"
                                                                       else [])
        if sdcard.relaunch_as_admin(args + ["--no-admin-prompt"]):
            self.root.destroy()
        else:
            messagebox.showerror(TITLE, "Windows did not start ffpro-plus as administrator.")

    def open_cleanup(self):
        if self.busy:
            return
        import cleanup
        cleanup.CleanupDialog(self)

    def open_image(self, path: str):
        """An image given at start (dropped on the exe's icon)."""
        (self.adv if self.mode == "advanced" else self.guided).open_image(path)


def self_check(report: str) -> int:
    """--self-check REPORT: write what this build carries (version, library hash) to REPORT, for the build checks."""
    import json
    try:
        lib, sha = fp.load_payload()
        try:
            import sv_ttk  # noqa: F401
            modern = True
        except ImportError:
            modern = False
        out = {"version": fp.VERSION, "library_sha256": sha, "library_bytes": len(lib), "ok": True,
               "cards": sdcard.SUPPORTED, "theme": "sun-valley" if modern else "windows"}
    except Exception as e:  # noqa: BLE001
        out = {"version": fp.VERSION, "ok": False, "error": str(e)}
    with open(report, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    return 0 if out["ok"] else 1


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--self-check":
        sys.exit(self_check(args[1]))
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    flags = {a for a in args if a.startswith("--")}
    files = [a for a in args if not a.startswith("--")]
    root = tk.Tk()
    root.withdraw()
    if sdcard.SUPPORTED and not sdcard.is_admin() and "--no-admin-prompt" not in flags:
        if messagebox.askyesno(TITLE, words.ADMIN_PROMPT, parent=root):
            if sdcard.relaunch_as_admin(files + sorted(flags) + ["--no-admin-prompt"]):
                root.destroy()
                return
            messagebox.showinfo(TITLE, "Windows did not start ffpro-plus as administrator, so it works with image "
                                       "files only for now.", parent=root)
    root.deiconify()
    app = App(root, "advanced" if "--advanced" in flags else None)
    if files and os.path.isfile(files[0]):              # an image dropped on the exe's icon
        root.after(200, app.open_image, os.path.normpath(files[0]))
    root.mainloop()


if __name__ == "__main__":
    main()
