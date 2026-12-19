"""Guided mode: one step at a time, from the machine's card (or an image) to a patched spare card.

    start ── Read the card ──┐
          └─ Use an image ───┴─ check ─┬─ stock ──────────────── options ─ create ─ patched ─ write ─ finish
                                       ├─ patched, up to date ─── (write, or change settings: options)
                                       ├─ patched, older ──────── options (update)
                                       └─ not usable ──────────── problem
SPDX-License-Identifier: MIT"""
from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import filedialog, ttk

import ffpro_plus as fp
import history
import sdcard
import theme
import words
from common import IMAGE_TYPES, card_image_name, describe_info, free_line, friendly, output_name

STEPS = ("Card image", "Options", "Patched image", "Write card")


class Guided(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.info = None                                # image_info of the image being worked on
        self.action = "patch"
        self.output = None                              # the image to write
        self.write_back = self.page_start
        self.disks: list = []
        self.controls: list = []                        # (widget, when it may be used)
        self.read_ok = self.out_ok = self.options_ok = False
        self.disk_box = None
        self.post_on = tk.BooleanVar(value=True)
        self.magnet_on = tk.BooleanVar(value=True)
        self.secs = tk.StringVar(value="0")
        self.mball = tk.BooleanVar(value=False)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.step_labels = []
        for i, name in enumerate(STEPS):
            if i:
                ttk.Label(bar, text="  ›  ", style="Step.TLabel").pack(side="left")
            lab = ttk.Label(bar, text=f"{i + 1}  {name}", style="Step.TLabel")
            lab.pack(side="left")
            self.step_labels.append(lab)
        ttk.Separator(self).pack(fill="x", pady=(8, 0))
        self.page = ttk.Frame(self)
        self.page.pack(fill="both", expand=True, pady=(14, 0))
        self.page_start()

    # ---- page parts --------------------------------------------------------------------------------------------
    def new_page(self, step: int, heading: str, sub: str = ""):
        self.page_name = sys._getframe(1).f_code.co_name.replace("page_", "")   # which page is up (for the tests)
        for w in self.page.winfo_children():
            w.destroy()
        self.controls = []
        self.disk_box = None
        for i, lab in enumerate(self.step_labels):
            name = STEPS[i]
            if i < step:
                lab.configure(text=f"✓  {name}", style="StepDone.TLabel")
            elif i == step:
                lab.configure(text=f"{i + 1}  {name}", style="StepOn.TLabel")
            else:
                lab.configure(text=f"{i + 1}  {name}", style="Step.TLabel")
        ttk.Label(self.page, text=heading, style="Heading.TLabel").pack(anchor="w")
        if sub:
            theme.para(self.page, sub, "Sub.TLabel").pack(fill="x", pady=(4, 0))
        body = ttk.Frame(self.page)
        body.pack(fill="both", expand=True, pady=(14, 0))
        return body

    def control(self, w, when=lambda: True, tip: str | None = None):
        self.controls.append((w, when))
        if tip:
            theme.tip(w, tip)
        return w

    def button(self, parent, text, cmd, primary=False, when=lambda: True, tip=None, side="left", padx=(0, 8)):
        b = ttk.Button(parent, text=text, command=cmd, style="Accent.TButton" if primary else "TButton")
        b.pack(side=side, padx=padx)
        return self.control(b, when, tip)

    def nav(self):
        f = ttk.Frame(self.page)
        f.pack(side="bottom", fill="x", pady=(12, 4))
        return f

    def sync(self):
        for w, when in self.controls:
            try:
                ok = not self.app.busy and when()
                w.configure(state=("readonly" if isinstance(w, ttk.Combobox) else "normal") if ok else "disabled")
            except tk.TclError:
                pass

    def images_changed(self):
        pass

    def admin_note(self, parent, image=None):
        if sdcard.is_admin():
            return
        theme.para(parent, words.ADMIN_NEEDED + " Use Restart as administrator, at the top.", "Warn.TLabel").pack(
            fill="x", pady=(10, 0))

    def choice(self, parent, col, title, text, button, cmd, tip, when=lambda: True):
        card = ttk.Frame(parent, style="Card.TFrame", padding=18)
        card.grid(row=0, column=col, sticky="nsew", padx=(0, 12) if col == 0 else (0, 0))
        ttk.Label(card, text=title, style="Choice.TLabel").pack(anchor="w")
        theme.para(card, text, "Body.TLabel").pack(fill="x", pady=(6, 12))
        b = ttk.Button(card, text=button, style="Accent.TButton", command=cmd)
        b.pack(anchor="w", side="bottom")
        self.control(b, when, tip)
        theme.tip(card, tip)
        return card

    # ---- the card list -----------------------------------------------------------------------------------------
    def card_picker(self, parent, protect=()):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=(14, 0))
        ttk.Label(row, text="SD card:", style="Strong.TLabel").pack(side="left", padx=(0, 8))
        self.disk_var = tk.StringVar()
        self.disk_box = ttk.Combobox(row, textvariable=self.disk_var, state="readonly")
        self.disk_box.pack(side="left", fill="x", expand=True)
        self.disk_box.bind("<<ComboboxSelected>>", lambda _e: self.sync())
        self.control(self.disk_box, tip=words.TIPS["cards"])
        theme.info(row, words.TIPS["cards"]).pack(side="left", padx=(6, 0))
        self.button(row, "Refresh", lambda: self.refresh_cards(protect), side="left", padx=(8, 0),
                    tip=words.TIPS["refresh"])
        self.card_note = theme.para(parent, "", "Muted.TLabel")
        self.card_note.pack(fill="x", pady=(4, 0))
        self.refresh_cards(protect)

    def refresh_cards(self, protect=()):
        if not self.disk_box:
            return
        self.disks, hidden = self.app.cards(protect)
        labels = [d.label for d in self.disks]
        keep = self.disk_var.get()
        self.disk_box.configure(values=labels)
        self.disk_var.set(keep if keep in labels else labels[0] if len(labels) == 1 else "")
        if not self.disks:
            note = "No SD card found. Put the card in your card reader, then press Refresh."
        elif not self.disk_var.get():
            note = "Choose the card from the list."
        else:
            note = "Check that this is the card you mean."
        if hidden:
            note += f"  ({hidden} other disk{'s' if hidden != 1 else ''} not shown: not SD cards, or holding " \
                    "Windows or your images.)"
        self.card_note.configure(text=note)
        self.sync()

    def chosen_disk(self):
        return next((d for d in self.disks if d.label == self.disk_var.get()), None)

    # ---- 1: the image ------------------------------------------------------------------------------------------
    def page_start(self):
        self.info = self.output = None
        body = self.new_page(0, "Let's get your Foo Fighters Pro ready for the Premium/LE parts",
                             "ffpro-plus works on an image: a copy of your machine's SD card, saved as a file on "
                             "this computer. Where is yours?")
        theme.notice(body, words.HARDWARE_TITLE, words.HARDWARE_NOTE, words.HARDWARE_LINK,
                     words.HARDWARE_URL).pack(fill="x", pady=(0, 14))
        grid = ttk.Frame(body)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="c")
        grid.columnconfigure(1, weight=1, uniform="c")
        self.choice(grid, 0, "Read my machine's SD card",
                    "Make an image from the card in your machine. You need a USB SD card reader. The card is "
                    "only read, never changed.", "Read the card...", self.page_read, words.TIPS["read"],
                    when=lambda: sdcard.SUPPORTED and sdcard.is_admin())
        self.choice(grid, 1, "Use an image on this computer",
                    "Pick an image you made before (.img or .raw), with this app or with Win32 Disk Imager.",
                    "Choose an image...", self.pick, words.TIPS["pick"])
        if sdcard.SUPPORTED:
            self.admin_note(body)
        theme.para(body, words.NOT_STERN, "Muted.TLabel").pack(side="bottom", fill="x", pady=(10, 0))
        self.sync()

    def pick(self):
        start = history.documents()
        p = filedialog.askopenfilename(title="Choose your card image", filetypes=IMAGE_TYPES,
                                       initialdir=start if os.path.isdir(start) else None)
        if p:
            self.check(os.path.normpath(p))

    def open_image(self, path: str):
        if not self.app.busy:
            self.check(path)

    def page_read(self):
        body = self.new_page(0, "Read your machine's SD card")
        theme.para(body, words.READ_STEPS).pack(fill="x")
        self.read_dst = card_image_name()
        self.card_picker(body, protect=(self.read_dst,))
        row = ttk.Frame(body)
        row.pack(fill="x", pady=(16, 0))
        ttk.Label(row, text="Save as:", style="Strong.TLabel").pack(side="left", padx=(0, 8))
        self.dst_label = ttk.Label(row, text=self.read_dst)
        self.dst_label.pack(side="left", fill="x", expand=True)
        self.button(row, "Change...", self.change_read_dst, side="left", padx=(8, 0), tip=words.TIPS["save_as"])
        self.space = ttk.Label(body, text="", style="Muted.TLabel")
        self.space.pack(anchor="w", pady=(4, 0))
        self.update_read_space()
        self.admin_note(body)
        nav = self.nav()
        self.button(nav, "Back", self.page_start)
        self.button(nav, "Read the card", self.do_read, primary=True, side="right", padx=0,
                    when=lambda: bool(self.chosen_disk()) and sdcard.is_admin() and self.read_ok,
                    tip=words.TIPS["read"])
        self.sync()

    def update_read_space(self):
        self.read_ok, line = free_line(self.read_dst)
        self.space.configure(text=line, style="Muted.TLabel" if self.read_ok else "Bad.TLabel")
        self.sync()

    def change_read_dst(self):
        p = filedialog.asksaveasfilename(title="Save the card image as", defaultextension=".img",
                                         initialdir=os.path.dirname(self.read_dst),
                                         initialfile=os.path.basename(self.read_dst), filetypes=IMAGE_TYPES,
                                         confirmoverwrite=False)
        if p:
            p = os.path.normpath(p)
            self.read_dst = p if not os.path.exists(p) else self.read_dst
            self.dst_label.configure(text=self.read_dst)
            self.update_read_space()

    def do_read(self):
        disk = self.chosen_disk()
        if not disk:
            return
        dst = self.read_dst
        body = self.new_page(0, "Reading the card...", f"Into {dst}. The card is read twice, to make sure the "
                                                       "copy is perfect. You can keep using this computer meanwhile.")
        self.app.show_progress(body)

        def done(ok, r):
            if ok:
                self.check(dst)
            else:
                self.page_read()
        self.app.read_card(disk, dst, done)

    def check(self, path: str):
        body = self.new_page(0, "Checking the image...", path)
        pb = ttk.Progressbar(body, mode="indeterminate", length=280)
        pb.pack(anchor="w")
        pb.start(12)
        self.app.inspect_image(path, self.checked)

    def checked(self, info, why):
        if why:
            self.page_problem(why)
            return
        self.info = info
        if info["state"] == "stock":
            self.action = "patch"
            self.page_options()
        elif info["current"]:
            self.page_current()
        else:
            self.page_old()

    def page_problem(self, why: str):
        body = self.new_page(0, "This image can't be used")
        theme.para(body, why, "Bad.TLabel").pack(fill="x")
        theme.para(body, "ffpro-plus works with images of a Foo Fighters Pro card running code 1.05.0, whole (all "
                         "of the card's partitions). If your machine runs other code, update it to 1.05.0 with "
                         "Stern's update first.", "Body.TLabel").pack(fill="x", pady=(12, 0))
        nav = self.nav()
        self.button(nav, "Back to the start", self.page_start)
        self.button(nav, "Choose another image...", self.pick, primary=True, side="right", padx=0)
        self.sync()

    def page_current(self):
        i = self.info
        body = self.new_page(2, f"This image already has ffpro-plus {fp.VERSION}")
        ttk.Label(body, text="✓  Up to date", style="Good.TLabel").pack(anchor="w")
        theme.para(body, f"{os.path.basename(i['path'])}\n{describe_info(i)}", "Body.TLabel").pack(
            fill="x", pady=(6, 0))
        theme.para(body, "You can write it to an SD card now. Or make a copy with other factory settings.",
                   "Body.TLabel").pack(fill="x", pady=(14, 0))
        nav = self.nav()
        self.button(nav, "Start over", self.page_start)
        self.button(nav, "Change its factory settings...", self.change_settings, tip=words.TIPS["update"])
        self.button(nav, "Write it to an SD card", lambda: self.page_write(i["path"], self.page_current),
                    primary=True, side="right", padx=0, when=lambda: sdcard.SUPPORTED, tip=words.TIPS["write"])
        self.sync()

    def page_old(self):
        i = self.info
        body = self.new_page(0, "This image has an older ffpro-plus")
        theme.para(body, f"{os.path.basename(i['path'])}\n{describe_info(i)}", "Body.TLabel").pack(fill="x")
        theme.para(body, f"Make an updated copy with ffpro-plus {fp.VERSION}. Your image is only read, and the "
                         "card's settings, audits and high scores carry over.", "Body.TLabel").pack(
            fill="x", pady=(14, 0))
        nav = self.nav()
        self.button(nav, "Start over", self.page_start)
        self.button(nav, "Update it...", self.change_settings, primary=True, side="right", padx=0,
                    tip=words.TIPS["update"])
        self.sync()

    def change_settings(self):
        i = self.info
        self.action = "update"
        f = i["factory"]
        if f is None and i["legacy_parts"]:
            f = fp.factory_settings(i["legacy_parts"]["post"], i["legacy_parts"]["magnet"], 0, False)
        self.set_factory(f or fp.LE_FACTORY)
        self.page_options()

    # ---- 2: the options ----------------------------------------------------------------------------------------
    def set_factory(self, f: dict):
        self.post_on.set(f["post_on"])
        self.magnet_on.set(f["magnet_on"])
        self.secs.set(str(f["comp_secs"]))
        self.mball.set(f["comp_mball"])

    def factory(self) -> dict:
        secs = self.secs.get().strip() or "0"
        if not secs.isdigit() or not 0 <= int(secs) <= 15:
            raise fp.Refused("the extra ball save is a whole number of seconds, 0 to 15")
        return fp.factory_settings(self.post_on.get(), self.magnet_on.get(), int(secs),
                                   self.mball.get() and int(secs) > 0)

    def page_options(self):
        i = self.info
        update = self.action == "update"
        body = self.new_page(1, "Choose how the parts start",
                             "The code for both parts always goes onto the card. These settings choose how the card "
                             "starts. You can change them later on the machine, in the service menu.")
        box = ttk.Frame(body, style="Card.TFrame", padding=18)
        box.pack(fill="x")
        box.columnconfigure(1, weight=1)

        def row(r, widget, key):
            widget.grid(row=r, column=0, columnspan=2, sticky="w", pady=4)
            theme.info(box, words.TIPS[key]).grid(row=r, column=2, sticky="e", padx=(8, 0))
            self.control(widget, tip=words.TIPS[key])
        row(0, ttk.Checkbutton(box, text="Overdrive post (the up-post in the left outlane)", variable=self.post_on,
                               command=self.options_changed), "post")
        row(1, ttk.Checkbutton(box, text="Overlord magnet", variable=self.magnet_on, command=self.options_changed),
            "magnet")
        secs_row = ttk.Frame(box)
        ttk.Label(secs_row, text="Extra ball save after the post saves a ball:").pack(side="left")
        sb = ttk.Spinbox(secs_row, from_=0, to=15, width=4, textvariable=self.secs, command=self.options_changed)
        sb.pack(side="left", padx=8)
        sb.bind("<KeyRelease>", lambda _e: self.options_changed())
        ttk.Label(secs_row, text="seconds  (0 = none)", style="Muted.TLabel").pack(side="left")
        secs_row.grid(row=2, column=0, columnspan=2, sticky="w", pady=4)
        theme.info(box, words.TIPS["comp"]).grid(row=2, column=2, sticky="e", padx=(8, 0))
        self.control(sb, lambda: self.post_on.get(), words.TIPS["comp"])
        mb = ttk.Checkbutton(box, text="...in multiball too", variable=self.mball, command=self.options_changed)
        mb.grid(row=3, column=0, columnspan=2, sticky="w", pady=4, padx=(24, 0))
        theme.info(box, words.TIPS["mball"]).grid(row=3, column=2, sticky="e", padx=(8, 0))
        self.control(mb, lambda: self.post_on.get() and self.secs.get().strip() not in ("", "0"),
                     words.TIPS["mball"])
        le = ttk.Button(box, text="Use the Premium/LE's settings", command=self.le_defaults)
        le.grid(row=4, column=0, sticky="w", pady=(10, 0))
        self.control(le, tip=words.TIPS["le"])

        self.summary = ttk.Label(body, text="", style="Strong.TLabel")
        self.summary.pack(anchor="w", pady=(14, 0))
        self.out = output_name(i["path"], self.action)
        row2 = ttk.Frame(body)
        row2.pack(fill="x", pady=(10, 0))
        ttk.Label(row2, text="New image:", style="Strong.TLabel").pack(side="left", padx=(0, 8))
        self.out_label = ttk.Label(row2, text=self.out)
        self.out_label.pack(side="left", fill="x", expand=True)
        self.button(row2, "Change...", self.change_out, side="left", padx=(8, 0), tip=words.TIPS["save_as"])
        self.space = ttk.Label(body, text="", style="Muted.TLabel")
        self.space.pack(anchor="w", pady=(4, 0))
        theme.para(body, f"From {os.path.basename(i['path'])}, which is only read.", "Muted.TLabel").pack(
            fill="x", pady=(2, 0))

        nav = self.nav()
        self.button(nav, "Back", self.page_current if update and i["current"] else
                    self.page_old if update else self.page_start)
        self.button(nav, "Create the updated image" if update else "Create the patched image", self.create,
                    primary=True, side="right", padx=0, when=lambda: self.out_ok and self.options_ok,
                    tip=words.TIPS["update"] if update else None)
        self.update_space()
        self.options_changed()

    def options_changed(self):
        try:
            f = self.factory()
            self.options_ok = True
            self.summary.configure(text=f"The card will start with: {friendly(f)}.", style="Strong.TLabel")
        except fp.Refused as e:
            self.options_ok = False
            self.summary.configure(text=str(e)[0].upper() + str(e)[1:] + ".", style="Bad.TLabel")
        self.sync()

    def le_defaults(self):
        self.set_factory(fp.LE_FACTORY)
        self.options_changed()

    def update_space(self):
        self.out_ok, line = free_line(self.out, self.info["end"])
        self.space.configure(text=line, style="Muted.TLabel" if self.out_ok else "Bad.TLabel")
        self.sync()

    def change_out(self):
        p = filedialog.asksaveasfilename(title="Save the new image as", defaultextension=".img",
                                         initialdir=os.path.dirname(self.out), initialfile=os.path.basename(self.out),
                                         filetypes=IMAGE_TYPES, confirmoverwrite=False)
        if p:
            p = os.path.normpath(p)
            if not os.path.exists(p) and os.path.abspath(p) != os.path.abspath(self.info["path"]):
                self.out = p
            self.out_label.configure(text=self.out)
            self.update_space()

    # ---- 3: the patched image ----------------------------------------------------------------------------------
    def create(self):
        try:
            f = self.factory()
        except fp.Refused:
            return
        src, dst, what = self.info["path"], self.out, self.action
        body = self.new_page(2, "Creating the updated image..." if what == "update" else
                             "Creating the patched image...", "Your image is copied, the copy is changed, and then "
                             "everything is checked against your image. This takes a few minutes.")
        self.app.show_progress(body)

        def done(ok, r):
            if ok:
                self.page_patched(r)
            else:
                self.page_options()
        self.app.change_image(src, dst, what, f, done)

    def page_patched(self, info):
        self.output = info["path"]
        body = self.new_page(2, "Your patched image is ready")
        ttk.Label(body, text="✓  Created and checked", style="Good.TLabel").pack(anchor="w")
        theme.para(body, f"{info['path']}\n{describe_info(info)}", "Body.TLabel").pack(fill="x", pady=(6, 0))
        theme.para(body, "Next, write it to a spare SD card. Keep your original card as it is: it's your way back "
                         "to the stock game.", "Body.TLabel").pack(fill="x", pady=(14, 0))
        nav = self.nav()
        self.button(nav, "Finish without writing", lambda: self.page_finish(False))
        self.button(nav, "Write it to an SD card", lambda: self.page_write(info["path"], lambda: self.page_patched(
            info)), primary=True, side="right", padx=0, when=lambda: sdcard.SUPPORTED, tip=words.TIPS["write"])
        self.sync()

    # ---- 4: the card -------------------------------------------------------------------------------------------
    def page_write(self, image: str, back):
        self.output, self.write_back = image, back
        body = self.new_page(3, "Write the image to a spare SD card")
        theme.para(body, words.WRITE_STEPS).pack(fill="x")
        theme.para(body, f"Image: {os.path.basename(image)}", "Muted.TLabel").pack(fill="x", pady=(10, 0))
        self.card_picker(body, protect=(image,))
        self.admin_note(body, image)
        nav = self.nav()
        self.button(nav, "Back", back)
        self.button(nav, "Write the card", self.do_write, primary=True, side="right", padx=0,
                    when=lambda: bool(self.chosen_disk()) and sdcard.is_admin(), tip=words.TIPS["write"])
        self.sync()

    def do_write(self):
        disk = self.chosen_disk()
        if not disk:
            return
        image, back = self.output, self.write_back

        def done(ok, r):
            if ok:
                self.page_finish(True)
            elif r is not None:
                self.page_write(image, back)

        def started():
            body = self.new_page(3, "Writing the card...", f"{os.path.basename(image)} onto {disk.label}. Then the "
                                 "whole card is read back to check it. Leave the card in the reader until it's done.")
            self.app.show_progress(body)
        self.app.write_card(disk, image, done, started)

    def page_finish(self, written: bool):
        if written:
            body = self.new_page(4, "All done!")
            ttk.Label(body, text="✓  The card is written and checked", style="Good.TLabel").pack(anchor="w")
            theme.para(body, "Next:", "Strong.TLabel").pack(fill="x", pady=(14, 4))
            theme.para(body, words.AFTER_WRITE).pack(fill="x")
        else:
            body = self.new_page(3, "Your image is ready")
            theme.para(body, f"{self.output}\n\nTo write it later, start ffpro-plus, choose Use an image on this "
                             "computer, and pick it.", "Body.TLabel").pack(fill="x")
        nav = self.nav()
        self.button(nav, "Clean up images...", self.app.open_cleanup, tip=words.TIPS["cleanup"])
        self.button(nav, "Start again", self.page_start, primary=True, side="right", padx=0)
        self.sync()
