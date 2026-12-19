"""Advanced mode: everything on one page, to use in any order. SPDX-License-Identifier: MIT"""
from __future__ import annotations

import os
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import ffpro_plus as fp
import history
import sdcard
import theme
import words
from common import IMAGE_TYPES, TITLE, card_image_name, describe_info, free_line, output_name


class Advanced(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.info = None
        self.disks: list = []
        self.last_output = None
        self.build()

    def section(self, title: str):
        f = ttk.LabelFrame(self, text=f" {title} ", padding=(12, 8))
        f.pack(fill="x", pady=(0, 10))
        return f

    def build(self):
        self.disk_box = None
        note = ttk.Frame(self, style="Notice.TFrame", padding=(12, 6))
        note.pack(fill="x", pady=(0, 10))
        theme.link(note, words.HARDWARE_LINK, words.HARDWARE_URL, "NoticeLink.TLabel").pack(side="right", padx=(12, 0))
        theme.para(note, words.HARDWARE_SHORT, "Notice.TLabel").pack(side="left", fill="x", expand=True)
        if sdcard.SUPPORTED:
            f0 = self.section("SD card")
            row = ttk.Frame(f0)
            row.pack(fill="x")
            self.disk_var = tk.StringVar()
            self.disk_box = theme.tip(ttk.Combobox(row, textvariable=self.disk_var, state="readonly"),
                                      words.TIPS["cards"])
            self.disk_box.pack(side="left", fill="x", expand=True)
            self.disk_box.bind("<<ComboboxSelected>>", lambda _e: self.sync())
            self.refresh_button = theme.tip(ttk.Button(row, text="Refresh", command=self.refresh_cards),
                                            words.TIPS["refresh"])
            self.refresh_button.pack(side="left", padx=(8, 0))
            row = ttk.Frame(f0)
            row.pack(fill="x", pady=(8, 0))
            self.read_button = theme.tip(ttk.Button(row, text="Read card to an image...", command=self.read_clicked),
                                         words.TIPS["read"])
            self.read_button.pack(side="left")
            self.write_button = theme.tip(ttk.Button(row, text="Write an image to the card...",
                                                     command=self.write_clicked), words.TIPS["write"])
            self.write_button.pack(side="left", padx=8)
            self.card_info = theme.para(f0, "", "Muted.TLabel")
            self.card_info.pack(fill="x", pady=(6, 0))
            self.after(300, self.refresh_cards)

        f1 = self.section("1. Card image")
        row = ttk.Frame(f1)
        row.pack(fill="x")
        self.src = tk.StringVar()
        e = theme.tip(ttk.Entry(row, textvariable=self.src), words.TIPS["pick"])
        e.pack(side="left", fill="x", expand=True)
        e.bind("<Return>", lambda _e: self.inspect())
        ttk.Button(row, text="Browse...", command=self.browse_src).pack(side="left", padx=(8, 0))
        self.src_info = theme.para(f1, "No image chosen yet.", "Body.TLabel")
        self.src_info.pack(fill="x", pady=(6, 0))

        f2 = self.section("2. Factory settings")
        grid = ttk.Frame(f2)
        grid.pack(fill="x")
        self.post_on = tk.BooleanVar(value=True)
        self.magnet_on = tk.BooleanVar(value=True)
        self.secs = tk.StringVar(value="0")
        self.mball = tk.BooleanVar(value=False)
        post = ttk.Checkbutton(grid, text="Overdrive post on", variable=self.post_on, command=self.sync)
        magnet = ttk.Checkbutton(grid, text="Overlord magnet on", variable=self.magnet_on)
        post.grid(row=0, column=0, sticky="w")
        theme.info(grid, words.TIPS["post"]).grid(row=0, column=1, sticky="w", padx=6)
        magnet.grid(row=0, column=2, sticky="w", padx=(24, 0))
        theme.info(grid, words.TIPS["magnet"]).grid(row=0, column=3, sticky="w", padx=6)
        srow = ttk.Frame(grid)
        srow.grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Label(srow, text="Compensation ball save:").pack(side="left")
        self.secs_box = ttk.Spinbox(srow, from_=0, to=15, width=4, textvariable=self.secs, command=self.sync)
        self.secs_box.pack(side="left", padx=6)
        self.secs_box.bind("<KeyRelease>", lambda _e: self.sync())
        ttk.Label(srow, text="s").pack(side="left")
        theme.info(srow, words.TIPS["comp"]).pack(side="left", padx=6)
        self.mball_box = ttk.Checkbutton(srow, text="in multiball too", variable=self.mball)
        self.mball_box.pack(side="left", padx=(16, 0))
        theme.info(srow, words.TIPS["mball"]).pack(side="left", padx=6)
        self.le_button = theme.tip(ttk.Button(srow, text="Premium/LE settings", command=self.le_defaults),
                                   words.TIPS["le"])
        self.le_button.pack(side="left", padx=(16, 0))
        theme.tip(ttk.Label(grid, text="What are factory settings? \u24d8", style="Muted.TLabel", cursor="question_arrow"),
                  words.TIPS["factory"]).grid(row=0, column=4, sticky="e", padx=(24, 0))
        self.settings_widgets = [post, magnet, self.secs_box, self.mball_box, self.le_button]

        f3 = self.section("3. New image")
        row = ttk.Frame(f3)
        row.pack(fill="x")
        self.dst = tk.StringVar()
        self.dst.trace_add("write", lambda *_a: self.sync())
        theme.tip(ttk.Entry(row, textvariable=self.dst), words.TIPS["save_as"]).pack(side="left", fill="x",
                                                                                     expand=True)
        ttk.Button(row, text="Save as...", command=self.browse_dst).pack(side="left", padx=(8, 0))
        self.dst_info = theme.para(f3, "", "Muted.TLabel")
        self.dst_info.pack(fill="x", pady=(6, 0))
        act = ttk.Frame(f3)
        act.pack(fill="x", pady=(8, 0))
        self.go = ttk.Button(act, text="Patch", style="Accent.TButton", command=self.start)
        self.go.pack(side="left")
        self.unpatch_button = theme.tip(ttk.Button(act, text="Make stock copy", command=lambda: self.start("unpatch")),
                                        words.TIPS["unpatch"])
        self.sync()

    # ---- state -------------------------------------------------------------------------------------------------
    def images_changed(self):
        pass

    def what(self) -> str | None:
        if not self.info:
            return None
        return "patch" if self.info["state"] == "stock" else "update"

    def factory(self) -> dict:
        secs = self.secs.get().strip() or "0"
        if not secs.isdigit() or not 0 <= int(secs) <= 15:
            raise fp.Refused("the compensation ball save time is a whole number of seconds, 0 to 15")
        return fp.factory_settings(self.post_on.get(), self.magnet_on.get(), int(secs),
                                   self.mball.get() and int(secs) > 0)

    def le_defaults(self):
        self.set_factory(fp.LE_FACTORY)

    def set_factory(self, f: dict):
        self.post_on.set(f["post_on"])
        self.magnet_on.set(f["magnet_on"])
        self.secs.set(str(f["comp_secs"]))
        self.mball.set(f["comp_mball"])
        self.sync()

    def dst_check(self) -> tuple[bool, str]:
        if not self.info:
            return False, ""
        dst = self.dst.get().strip().strip('"')
        if not dst:
            return False, "Choose a name for the new image."
        if os.path.exists(dst):
            return False, "A file with this name exists already: choose another name (nothing is overwritten)."
        if os.path.abspath(dst) == os.path.abspath(self.info["path"]):
            return False, "The new image must be a new file."
        return free_line(dst, self.info["end"])

    def sync(self):
        busy = self.app.busy
        for w in self.settings_widgets:
            w.configure(state="disabled" if busy or not self.info else "normal")
        if not busy and self.info:
            secs = self.secs.get().strip()
            self.secs_box.configure(state="normal" if self.post_on.get() else "disabled")
            self.mball_box.configure(state="normal" if self.post_on.get() and secs.isdigit() and int(secs) > 0
                                     else "disabled")
        ok, line = self.dst_check()
        self.dst_info.configure(text=line, style="Muted.TLabel" if ok or not line else "Bad.TLabel")
        what = self.what()
        self.go.configure(text="Update with these settings" if what == "update" else "Patch",
                          state="normal" if ok and not busy else "disabled")
        if what == "update":
            self.unpatch_button.pack(side="left", padx=8)
            self.unpatch_button.configure(state="normal" if ok and not busy else "disabled")
        else:
            self.unpatch_button.pack_forget()
        if self.disk_box is not None:
            can = bool(self.chosen_disk()) and sdcard.is_admin() and not busy
            for b in (self.read_button, self.write_button):
                b.configure(state="normal" if can else "disabled")
            self.disk_box.configure(state="disabled" if busy else "readonly")
            self.refresh_button.configure(state="disabled" if busy else "normal")

    # ---- the card ----------------------------------------------------------------------------------------------
    def refresh_cards(self):
        if self.app.busy or self.disk_box is None:
            return
        paths = (self.src.get().strip().strip('"'), self.dst.get().strip().strip('"'))
        self.disks, hidden = self.app.cards(paths)
        labels = [d.label for d in self.disks]
        keep = self.disk_var.get()
        self.disk_box.configure(values=labels)
        self.disk_var.set(keep if keep in labels else labels[0] if len(labels) == 1 else "")
        others = f" ({hidden} other disk{'s' if hidden != 1 else ''} not shown: not cards, or holding Windows or " \
                 "your images.)" if hidden else ""
        if not self.disks:
            msg = "No card found. Put the card in a card reader, then press Refresh." + others
        elif not self.disk_var.get():
            msg = "Choose the card." + others
        else:
            msg = "Check that this is the card you mean: a USB stick looks the same to Windows." + others
        if not sdcard.is_admin():
            msg += "\n" + words.ADMIN_NEEDED + " Use Restart as administrator, at the top."
        self.card_info.configure(text=msg)
        self.sync()

    def chosen_disk(self):
        return next((d for d in self.disks if d.label == self.disk_var.get()), None)

    def read_clicked(self):
        disk = self.chosen_disk()
        if not disk or self.app.busy:
            return
        name = card_image_name()
        p = filedialog.asksaveasfilename(title="Save the card as", initialdir=os.path.dirname(name),
                                         initialfile=os.path.basename(name), defaultextension=".img",
                                         filetypes=IMAGE_TYPES, confirmoverwrite=False)
        if not p:
            return
        p = os.path.normpath(p)
        if os.path.exists(p):
            messagebox.showerror(TITLE, f"{p} exists already: choose a new name (nothing is overwritten).")
            return

        def done(ok, r):
            if ok:
                self.src.set(p)
                self.inspect()
                messagebox.showinfo(TITLE, f"The card is saved and checked:\n\n{p}\n\n({r['card']})\n\nIt is now "
                                           "chosen as your card image. Keep it: it's your way back.")
        self.app.read_card(disk, p, done)

    def write_clicked(self):
        disk = self.chosen_disk()
        if not disk or self.app.busy:
            return
        start = self.last_output if self.last_output and os.path.isfile(self.last_output) else \
            self.src.get().strip().strip('"')
        p = filedialog.askopenfilename(title="The image to write to the card", filetypes=IMAGE_TYPES,
                                       initialdir=os.path.dirname(start) or None,
                                       initialfile=os.path.basename(start) or None)
        if not p:
            return

        def done(ok, r):
            if ok:
                self.refresh_cards()
                messagebox.showinfo(TITLE, f"The card is written and read back ({r['image']}).\n\nWindows may now "
                                           "offer to format some of the card's partitions: always choose Cancel. Eject "
                                           "the card, then put it in the machine.")
        self.app.write_card(disk, os.path.normpath(p), done)

    # ---- the image ---------------------------------------------------------------------------------------------
    def open_image(self, path: str):
        self.src.set(path)
        self.inspect()

    def browse_src(self):
        start = history.documents()
        p = filedialog.askopenfilename(title="Your card image", filetypes=IMAGE_TYPES,
                                       initialdir=start if os.path.isdir(start) else None)
        if p:
            self.src.set(os.path.normpath(p))
            self.inspect()

    def inspect(self):
        path = self.src.get().strip().strip('"')
        if not path or self.app.busy:
            return
        self.info = None
        self.src_info.configure(text="Reading the image...", style="Body.TLabel")
        self.sync()
        self.app.inspect_image(path, self.inspected)

    def inspected(self, info, why):
        if why:
            self.src_info.configure(text=f"Can't use this image: {why}", style="Bad.TLabel")
            return
        self.info = info
        lines = [describe_info(info) + "."]
        if info["end"] < info["size"]:
            lines.append(f"Its partitions end at {info['end'] / 1e9:.2f} GB; the {(info['size'] - info['end']) / 1e9:.2f}"
                         " GB after them is unused card space and is not copied.")
        if info["state"] == "patched":
            lines.append(f"Up to date (ffpro-plus {fp.VERSION})." if info["current"] else
                         f"Made with an older ffpro-plus: Update makes a copy with {fp.VERSION}.")
            f = info["factory"]
            if f is None and info["legacy_parts"]:
                f = fp.factory_settings(info["legacy_parts"]["post"], info["legacy_parts"]["magnet"], 0, False)
            self.set_factory(f or fp.LE_FACTORY)
        self.src_info.configure(text=" ".join(lines), style="Body.TLabel")
        self.dst.set(output_name(info["path"], self.what()))
        self.sync()

    def browse_dst(self):
        cur = self.dst.get()
        p = filedialog.asksaveasfilename(title="New image", initialdir=os.path.dirname(cur) or None,
                                         initialfile=os.path.basename(cur) or None, defaultextension=".img",
                                         filetypes=IMAGE_TYPES, confirmoverwrite=False)
        if p:
            self.dst.set(os.path.normpath(p))

    def start(self, what: str | None = None):
        if not self.info or self.app.busy:
            return
        what = what or self.what()
        try:
            f = self.factory() if what != "unpatch" else None
        except fp.Refused as e:
            messagebox.showerror(TITLE, str(e))
            return
        src = self.info["path"]
        dst = self.dst.get().strip().strip('"')
        if what == "unpatch" and os.path.basename(dst) == os.path.basename(output_name(src, "update")):
            dst = output_name(src, "unpatch")

        def done(ok, r):
            if not ok:
                return
            self.last_output = dst
            body = ("The stock copy is ready:" if what == "unpatch" else "The new image is ready and checked:") + \
                   f"\n\n{dst}\n{describe_info(r)}"
            if what != "unpatch" and sdcard.SUPPORTED:
                body += "\n\nTo put it on a spare card, use Write an image to the card, at the top."
            self.dst.set(output_name(src, self.what()))
            if messagebox.askyesno(TITLE, body + "\n\nOpen its folder?"):
                subprocess.Popen(["explorer", "/select,", os.path.normpath(dst)])
        self.app.change_image(src, dst, what, f, done)
