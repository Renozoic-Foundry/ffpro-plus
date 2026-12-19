"""The cleanup window: the images this app made, to delete the ones no longer needed. Only images the app made (and
that haven't changed size since) are listed; nothing is deleted without a confirmation, and stock images (the way
back to the original game) need a second one. SPDX-License-Identifier: MIT"""
from __future__ import annotations

import os
import time
import tkinter as tk
from tkinter import messagebox, ttk

import history
import theme
import words

KINDS = {"read": "Read from an SD card", "patched": "Patched image", "stock": "Stock copy"}


def gb(n: int) -> str:
    return f"{n / 1e9:.1f} GB"


class CleanupDialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Clean up images")
        self.transient(app.root)
        self.minsize(640, 360)
        self.geometry("760x460")
        body = ttk.Frame(self, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Clean up images", style="Heading.TLabel").pack(anchor="w")
        theme.para(body, words.TIPS["cleanup"], "Sub.TLabel").pack(fill="x", pady=(4, 10))

        outer = ttk.Frame(body)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, highlightthickness=0, borderwidth=0)
        bar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        self.rows = ttk.Frame(canvas)
        self.rows.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        win = canvas.create_window((0, 0), window=self.rows, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        try:
            canvas.configure(background=ttk.Style().lookup("TFrame", "background"))
        except tk.TclError:
            pass

        foot = ttk.Frame(body)
        foot.pack(fill="x", pady=(12, 0))
        self.total = ttk.Label(foot, text="", style="Muted.TLabel")
        self.total.pack(side="left")
        ttk.Button(foot, text="Close", command=self.destroy).pack(side="right")
        self.delete_button = ttk.Button(foot, text="Delete selected", style="Accent.TButton", command=self.delete)
        self.delete_button.pack(side="right", padx=8)
        self.fill()
        self.grab_set()

    def fill(self):
        for w in self.rows.winfo_children():
            w.destroy()
        self.items = []
        made = history.made()
        if not made:
            theme.para(self.rows, "There are no images made by this app on this computer.", "Body.TLabel").pack(
                fill="x", pady=10)
        for m in made:
            var = tk.BooleanVar(value=False)
            row = ttk.Frame(self.rows, padding=(4, 6))
            row.pack(fill="x")
            ttk.Checkbutton(row, variable=var, command=self.sync).pack(side="left", anchor="n", padx=(0, 8))
            text = ttk.Frame(row)
            text.pack(side="left", fill="x", expand=True)
            ttk.Label(text, text=os.path.basename(m["path"]), style="Strong.TLabel").pack(anchor="w")
            what = KINDS.get(m["kind"], m["kind"])
            if m.get("what"):
                what += f": {m['what']}"
            when = time.strftime("%d %b %Y %H:%M", time.localtime(m.get("time", 0)))
            theme.para(text, what, "Muted.TLabel").pack(fill="x")
            ttk.Label(text, text=f"{gb(m['size'])}  ·  {when}  ·  {os.path.dirname(m['path'])}",
                      style="Muted.TLabel").pack(anchor="w")
            if history.is_stock(m):
                ttk.Label(text, text="A stock image: your way back to the original game. Keep at least one.",
                          style="Warn.TLabel").pack(anchor="w")
            ttk.Separator(self.rows).pack(fill="x")
            self.items.append((m, var))
        self.sync()

    def chosen(self) -> list:
        return [m for m, v in self.items if v.get()]

    def sync(self):
        c = self.chosen()
        self.delete_button.configure(state="normal" if c else "disabled")
        self.total.configure(text=f"{len(c)} selected, {gb(sum(m['size'] for m in c))}" if c else
                             f"{len(self.items)} image(s), {gb(sum(m['size'] for m, _ in self.items))}")

    def delete(self):
        c = self.chosen()
        if not c:
            return
        names = "\n".join(f"    {os.path.basename(m['path'])}  ({gb(m['size'])})" for m in c[:12])
        if len(c) > 12:
            names += f"\n    ... and {len(c) - 12} more"
        if not messagebox.askyesno("Delete images", f"Delete these images for good?\n\n{names}\n\nThis frees "
                                   f"{gb(sum(m['size'] for m in c))}. They don't go to the Recycle Bin.",
                                   icon="warning", default="no", parent=self):
            return
        stock = [m for m in c if history.is_stock(m)]
        if stock:
            left = [m for m in history.made() if history.is_stock(m) and m not in c]
            extra = ("" if left else "\n\nThey are the last stock images this app made. Without one (or your "
                     "original card) you can't go back to the original game.")
            if not messagebox.askyesno("Delete stock images", f"{len(stock)} of these are stock images: your way "
                                       f"back to the original game.{extra}\n\nDelete them too?", icon="warning",
                                       default="no", parent=self):
                return
        gone, failed = [], []
        for m in c:
            try:
                os.remove(m["path"])
                gone.append(m["path"])
                rec = m["path"] + ".ffpro-plus.json"
                if os.path.isfile(rec):
                    os.remove(rec)
            except OSError as e:
                failed.append(f"{os.path.basename(m['path'])}: {e.strerror or e}")
        history.forget(gone)
        for p in gone:
            self.app.log(f"deleted {p}")
        if failed:
            messagebox.showerror("Delete images", "Some images could not be deleted:\n\n" + "\n".join(failed),
                                 parent=self)
        self.fill()
        self.app.images_changed()
