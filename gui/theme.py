"""The app's look: the Sun Valley theme (sv-ttk, MIT) when it is installed, Windows' own otherwise; text styles; and
tooltips. SPDX-License-Identifier: MIT"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

ACCENT = "#005fb8"
MUTED = "#5f6368"
GOOD = "#0f7b0f"
BAD = "#c42b1c"
WARN = "#9d5d00"
NOTICE_BG = "#e8f1fb"


def apply(root: tk.Tk) -> bool:
    """Style the window. True when the modern theme is in use."""
    st = ttk.Style(root)
    try:
        import sv_ttk
        sv_ttk.set_theme("light", root)
        modern = True
    except Exception:  # noqa: BLE001 - not installed, or an older Tk: Windows' own look
        modern = False
        try:
            st.theme_use("vista")
        except tk.TclError:
            pass
    fams = set(tkfont.families(root))
    base = "Segoe UI" if "Segoe UI" in fams else "TkDefaultFont"
    semi = "Segoe UI Semibold" if "Segoe UI Semibold" in fams else base
    # The theme fills Tk's option database (*foreground and the like) for classic widgets; a ttk label would take
    # those as its own options, overriding its style. An empty value keeps the style in charge.
    # sv-ttk repaints Tk's option database (tk_setPalette) at every <<ThemeChanged>>, and Tk sends one after each
    # style change; a ttk label would take those colours as its own, over its style. The theme never changes here,
    # so: once is enough. The themed widgets take their looks from the styles; the few classic ones are set here.
    if modern:
        root.tk.call("configure_colors")
        root.bind_class("Tk", "<<ThemeChanged>>", "")
    root.option_clear()
    root.option_add("*Text.background", "#ffffff")
    root.option_add("*Text.foreground", "#1c1c1c")
    root.option_add("*Canvas.background", st.lookup("TFrame", "background") or "#fafafa")
    root.option_add("*Toplevel.background", st.lookup("TFrame", "background") or "#fafafa")
    st.configure("AccentBar.TFrame", background=ACCENT)
    tkfont.nametofont("TkDefaultFont").configure(family=base, size=10)
    tkfont.nametofont("TkTextFont").configure(family=base, size=10)
    st.configure("TLabel", font=(base, 10))
    st.configure("Title.TLabel", font=(semi, 18))
    st.configure("Sub.TLabel", font=(base, 10), foreground=MUTED)
    st.configure("Heading.TLabel", font=(semi, 15))
    st.configure("Body.TLabel", font=(base, 10))
    st.configure("Muted.TLabel", font=(base, 9), foreground=MUTED)
    st.configure("Good.TLabel", font=(semi, 11), foreground=GOOD)
    st.configure("Bad.TLabel", font=(semi, 10), foreground=BAD)
    st.configure("Warn.TLabel", font=(base, 10), foreground=WARN)
    st.configure("Strong.TLabel", font=(semi, 10))
    st.configure("Choice.TLabel", font=(semi, 12))
    st.configure("Step.TLabel", font=(base, 9), foreground=MUTED)
    st.configure("StepOn.TLabel", font=(semi, 9), foreground=ACCENT)
    st.configure("StepDone.TLabel", font=(base, 9), foreground=GOOD)
    st.configure("Info.TLabel", font=(base, 11), foreground=ACCENT)
    st.configure("Link.TLabel", font=(base, 10, "underline"), foreground=ACCENT)
    st.configure("Notice.TFrame", background=NOTICE_BG)
    for name, font, fg in (("Notice.TLabel", (base, 10), "#1c1c1c"), ("NoticeTitle.TLabel", (semi, 11), "#1c1c1c"),
                           ("NoticeLink.TLabel", (base, 10, "underline"), ACCENT)):
        st.configure(name, font=font, foreground=fg, background=NOTICE_BG)
    st.configure("NoticeBar.TFrame", background=ACCENT)
    if not modern:
        st.configure("Card.TFrame", relief="solid", borderwidth=1)
        st.configure("Accent.TButton", font=(semi, 10))
    return modern


def para(parent, text: str = "", style: str = "Body.TLabel", **kw) -> ttk.Label:
    """A paragraph that wraps to its width."""
    lab = ttk.Label(parent, text=text, style=style, justify="left", **kw)

    def wrap(e):
        w = max(e.width - 4, 200)
        if int(str(lab.cget("wraplength") or 0)) != w:
            lab.configure(wraplength=w)
    lab.bind("<Configure>", wrap)
    return lab


class Tooltip:
    """Explains a widget when the pointer rests on it."""

    def __init__(self, widget, text: str, wrap: int = 380):
        self.widget, self.text, self.wrap = widget, text, wrap
        self.tip = self.job = None
        widget.bind("<Enter>", self.schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def schedule(self, _e=None):
        self.cancel()
        self.job = self.widget.after(450, self.show)

    def cancel(self):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None

    def show(self):
        self.job = None
        if self.tip or not self.widget.winfo_viewable():
            return
        x = self.widget.winfo_rootx() + 12
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self.tip = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.attributes("-topmost", True)
        tk.Label(tw, text=self.text, justify="left", wraplength=self.wrap, bg="#2b2b2b", fg="#ffffff",
                 font=("Segoe UI", 9), padx=10, pady=7).pack()
        tw.update_idletasks()
        sw = self.widget.winfo_screenwidth()
        tw.wm_geometry(f"+{min(x, sw - tw.winfo_width() - 8)}+{y}")

    def hide(self, _e=None):
        self.cancel()
        if self.tip:
            self.tip.destroy()
            self.tip = None


def tip(widget, text: str):
    Tooltip(widget, text)
    return widget


def info(parent, text: str) -> ttk.Label:
    """A small (i) that explains the thing beside it."""
    lab = ttk.Label(parent, text="ⓘ", style="Info.TLabel", cursor="question_arrow")
    Tooltip(lab, text)
    return lab


def link(parent, text: str, url: str, style: str = "Link.TLabel") -> ttk.Label:
    """Text that opens a web page in the browser."""
    import webbrowser
    lab = ttk.Label(parent, text=text, style=style, cursor="hand2")
    lab.bind("<Button-1>", lambda _e: webbrowser.open(url))
    Tooltip(lab, url)
    return lab


def notice(parent, title: str, text: str, link_text: str, url: str) -> ttk.Frame:
    """A highlighted box: an accent bar on the left, a title, a paragraph and a link."""
    box = ttk.Frame(parent, style="Notice.TFrame")
    ttk.Frame(box, style="NoticeBar.TFrame", width=4).pack(side="left", fill="y")
    inner = ttk.Frame(box, style="Notice.TFrame", padding=(14, 10))
    inner.pack(side="left", fill="both", expand=True)
    if title:
        ttk.Label(inner, text=title, style="NoticeTitle.TLabel").pack(anchor="w")
    para(inner, text, "Notice.TLabel").pack(fill="x", pady=(2, 4))
    link(inner, link_text, url, "NoticeLink.TLabel").pack(anchor="w")
    return box
