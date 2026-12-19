"""What the app remembers between runs, in %APPDATA%\\ffpro-plus\\app.json: the mode last used, and the images it
made (so the cleanup can offer exactly those, and nothing else). SPDX-License-Identifier: MIT"""
from __future__ import annotations

import json
import os
import time

STATE_DIR = os.environ.get("FFPRO_PLUS_STATE") or os.path.join(
    os.environ.get("APPDATA") or os.path.expanduser("~"), "ffpro-plus")


def _file() -> str:
    return os.path.join(STATE_DIR, "app.json")


def load() -> dict:
    try:
        with open(_file(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(d: dict) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = _file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, _file())


def get(key: str, default=None):
    return load().get(key, default)


def put(key: str, value) -> None:
    d = load()
    d[key] = value
    try:
        save(d)
    except OSError:
        pass                                           # remembering is a convenience, never a reason to stop


def _same(a: str, b: str) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def record(path: str, kind: str, what: str = "") -> None:
    """kind: "read" (read from a card), "patched" or "stock" (made from another image)."""
    d = load()
    made = [m for m in d.get("made", []) if not _same(m.get("path", ""), path)]
    made.append({"path": os.path.abspath(path), "kind": kind, "what": what, "size": os.path.getsize(path),
                 "time": time.time()})
    d["made"] = made
    try:
        save(d)
    except OSError:
        pass


def is_stock(m: dict) -> bool:
    return m["kind"] == "stock" or (m["kind"] == "read" and ", stock" in m.get("what", ""))


def made() -> list:
    """The images the app made that are still there, unchanged in size, newest first."""
    out = []
    for m in load().get("made", []):
        p = m.get("path", "")
        try:
            if os.path.isfile(p) and os.path.getsize(p) == m.get("size"):
                out.append(m)
        except OSError:
            pass
    return sorted(out, key=lambda m: -m.get("time", 0))


def forget(paths) -> None:
    d = load()
    d["made"] = [m for m in d.get("made", []) if not any(_same(m.get("path", ""), p) for p in paths)]
    try:
        save(d)
    except OSError:
        pass


def documents() -> str:
    """Where new images go when there is no better place: Documents\\ffpro-plus."""
    return os.path.join(os.path.expanduser("~"), "Documents", "ffpro-plus")
