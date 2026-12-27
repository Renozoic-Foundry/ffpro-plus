"""Read an SD card into an image, and write an image onto an SD card, on Windows, for the ffpro-plus app.

    python sdcard.py list          the disks Windows has, and which of them the app would offer as cards

Safety first:
  * Only cards are offered: disks on an SD or MMC bus, or removable media in a USB reader, of at most 128 GB. A disk
    holding Windows, or the image being read or written, is never offered.
  * The choice is checked again when the card is opened (by number, size and model), so a card swapped after the
    list was made is refused.
  * Writing first locks and dismounts every volume on the card, so nothing else writes to it meanwhile. A write
    protected card (its lock switch down) is refused.
  * The card's first sector (its partition table) is blanked first and written last. Until a write has finished, the
    card holds no partition table, so a half-written card never looks like a good one.
  * Everything is read back without Windows' cache and compared: the image twice, the card after writing, and the
    card twice when reading. A card that doesn't read back what was written is blanked again.
Reading or writing a card needs administrator rights; listing cards doesn't.

The copying (read_card, write_card) works on any "device": the Windows disk below, or a file standing in for a card
(FileDevice), which is how the tests run. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import hashlib
import os
import sys
import time
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ffpro_plus as fp  # noqa: E402

CHUNK = 4 << 20                       # bytes per read or write: a multiple of every sector size
MAX_CARD = 128 * 10 ** 9              # larger than this is no pinball SD card
WINDOW = 1 << 20                      # read-ahead for small reads (the file system reader)


class CardError(fp.Refused):
    pass


# ---- devices ------------------------------------------------------------------------------------------------------
class FileDevice:
    """A file standing in for a card (tests, and image files elsewhere than Windows). Same interface as WinHandle."""

    def __init__(self, path: str, write: bool = False, size: int | None = None, sector: int = 512):
        self.name = path
        self.f = open(path, "r+b" if write else "rb")
        self.size = os.path.getsize(path) if size is None else size
        self.sector = sector

    def read(self, off: int, n: int) -> bytes:
        self.f.seek(off)
        b = self.f.read(n)
        if len(b) != n:
            raise CardError(f"{self.name}: short read at byte {off}")
        return b

    def write(self, off: int, data: bytes) -> None:
        self.f.seek(off)
        self.f.write(data)

    def flush(self) -> None:
        self.f.flush()
        os.fsync(self.f.fileno())

    def close(self) -> None:
        self.f.close()


class Seekable:
    """A device as the seek/read file the image reader (ffpro_plus.Card) expects, with a little read-ahead."""

    def __init__(self, dev):
        self.dev, self.pos, self.win = dev, 0, (-1, b"")

    def seek(self, pos: int, whence: int = 0) -> int:
        self.pos = pos if whence == 0 else self.pos + pos if whence == 1 else self.dev.size + pos
        return self.pos

    def tell(self) -> int:
        return self.pos

    def read(self, n: int = -1) -> bytes:
        if n < 0:
            n = self.dev.size - self.pos
        out = bytearray()
        while n > 0 and self.pos < self.dev.size:
            start, data = self.win
            if not start <= self.pos < start + len(data):
                start = self.pos - self.pos % WINDOW
                data = self.dev.read(start, min(WINDOW, self.dev.size - start))
                self.win = (start, data)
            b = data[self.pos - start:self.pos - start + n]
            out += b
            self.pos += len(b)
            n -= len(b)
        return bytes(out)

    def close(self) -> None:
        pass                                           # the device is closed by whoever opened it


def card_end(dev) -> int:
    """Where the card's last partition ends: how much of it is the card's contents."""
    parts = fp.partitions(Seekable(dev))
    end = max((off + ln for _, off, ln in parts), default=0)
    if not end:
        raise CardError("this card has an empty partition table: it isn't a pinball machine's card")
    if end > dev.size:
        raise CardError(f"this card's partition table says it is {end / 1e9:.2f} GB, but the card has only "
                        f"{dev.size / 1e9:.2f} GB")
    if end % dev.sector:
        raise CardError("this card's last partition doesn't end on a sector boundary")
    return end


def what_is(dev) -> str:
    """A line saying what's on a card, or that it isn't a Foo Fighters Pro card this release knows."""
    try:
        if not fp.partitions(Seekable(dev)):
            return "no partitions (a blank card)"
    except fp.Refused:
        return "no pinball partition table (a blank card, or another kind of disk)"
    except OSError as e:
        return f"unreadable ({e})"
    try:
        card = fp.identify(dev.name, Seekable(dev), dev.size)
    except (fp.Refused, fp.ExtError, OSError):
        return f"not a Foo Fighters Pro {fp.SUPPORTED} card"
    try:
        st = card.state()
    finally:
        card.close()
    return f"{card.game_name}, {'stock' if st == 'stock' else 'patched with ffpro-plus' if st == 'patched' else st}"


def _hash(dev, end: int, progress, stage: str) -> str:
    h, off = hashlib.sha256(), 0
    while off < end:
        n = min(CHUNK, end - off)
        h.update(dev.read(off, n))
        off += n
        if progress:
            progress(stage, off, end)
    return h.hexdigest()


# ---- the two jobs -------------------------------------------------------------------------------------------------
def read_card(dev, dst: str, progress=None, opener=None) -> dict:
    """Copy the card up to the end of its last partition into the new file dst, then read the card again and compare
    it with the file (read back without the cache). The file is deleted if anything fails or is cancelled."""
    opener = opener or open_image
    if os.path.exists(dst):
        raise CardError(f"{dst} exists already: choose a new name (nothing is overwritten)")
    end = card_end(dev)
    what = what_is(dev)
    fp.say(f"the card: {what}; {end / 1e9:.2f} GB to read")
    ok, line = fp.space_check(end, dst)
    if not ok:
        raise CardError(line)
    h = hashlib.sha256()
    try:
        with open(dst, "xb") as o:
            off = 0
            while off < end:
                n = min(CHUNK, end - off)
                b = dev.read(off, n)
                h.update(b)
                o.write(b)
                off += n
                if progress:
                    progress("reading the card", off, end)
            o.flush()
            os.fsync(o.fileno())
        img = opener(dst)
        try:
            h2, off = hashlib.sha256(), 0
            while off < end:
                n = min(CHUNK, end - off)
                c = dev.read(off, n)
                h2.update(c)
                if img.read(off, n) != c:
                    raise CardError(f"the image differs from the card near {off / 1e9:.2f} GB: this computer's "
                                    "memory, disk or card reader changed it. Try again; if it repeats, try another "
                                    "card reader or USB port.")
                off += n
                if progress:
                    progress("checking the image against the card", off, end)
        finally:
            img.close()
        if h2.hexdigest() != h.hexdigest():
            raise CardError("the card read differently twice: try another card reader or USB port")
    except BaseException:
        if os.path.exists(dst):
            fp.say(f"Stopped: deleting the unfinished image {dst}")
            try:
                os.remove(dst)
            except OSError:
                pass
        raise
    fp.say(f"read {end / 1e9:.2f} GB into {dst}, checked against the card\n  sha256 {h.hexdigest()}")
    return {"bytes": end, "sha256": h.hexdigest(), "card": what}


def write_card(dev, src: str, progress=None, opener=None) -> dict:
    """Write the Foo Fighters Pro image src (stock or patched, a version this release knows) onto the card, up to the
    end of its last partition, and read it back. The card's first sector is blanked first and written last; if the
    job stops or the card doesn't read back right, the card is left blank there (exceptions carry card_blank = True)."""
    opener = opener or open_image
    card = fp.identify(src)
    try:
        end, st, game = card.end, card.state(), card.game_name
    finally:
        card.close()
    if st not in ("stock", "patched"):
        raise CardError(f"this image is {st!r}: only stock and patched Foo Fighters Pro {fp.SUPPORTED} images "
                        "are written")
    sec = dev.sector
    if end % sec:
        raise CardError(f"this image's last partition doesn't end on the card's {sec}-byte sectors")
    if end > dev.size:
        raise CardError(f"this image needs a card of at least {end / 1e9:.2f} GB; this one has {dev.size / 1e9:.2f} GB")
    fp.say(f"the image: {game}, {st}; {end / 1e9:.2f} GB to write")
    img = opener(src)
    blanked = False
    try:
        want = _hash(img, end, progress, "checking the image")
        dev.write(0, bytes(sec))
        dev.flush()
        blanked = True
        h, off, first = hashlib.sha256(), 0, b""
        while off < end:
            n = min(CHUNK, end - off)
            b = img.read(off, n)
            h.update(b)
            if off == 0:
                first = b[:sec]
                if n > sec:
                    dev.write(sec, b[sec:])
            else:
                dev.write(off, b)
            off += n
            if progress:
                progress("writing the card", off, end)
        if h.hexdigest() != want:
            raise CardError("the image read differently twice: this computer's memory or disk changed it. The card "
                            "was not finished. Test the PC's memory, then try again.")
        dev.flush()
        dev.write(0, first)
        dev.flush()
        got = _hash(dev, end, progress, "checking the card")
        if got != want:
            dev.write(0, bytes(sec))
            dev.flush()
            raise CardError("the card doesn't read back what was written, so it was blanked again (it won't start a "
                            "machine). Try another card, card reader or USB port.")
    except BaseException as e:
        if blanked:
            e.card_blank = True
        raise
    finally:
        img.close()
    fp.say(f"wrote {end / 1e9:.2f} GB and read it back from the card\n  sha256 {want}")
    return {"bytes": end, "sha256": want, "image": f"{game}, {st}"}


# ---- Windows ------------------------------------------------------------------------------------------------------
@dataclass
class Volume:
    path: str                                          # \\?\Volume{...}, for CreateFile
    letters: list
    disks: list = field(default_factory=list)


@dataclass
class Disk:
    number: int
    size: int = 0
    sector: int = 512
    model: str = ""
    bus: str = "?"
    removable: bool = False
    volumes: list = field(default_factory=list)
    why_not: str | None = None                         # None: offered as a card

    @property
    def letters(self) -> list:
        return sorted({x for v in self.volumes for x in v.letters})

    @property
    def label(self) -> str:
        on = f", drive {' '.join(self.letters)}" if self.letters else ""
        return f"{self.model or 'Disk'} - {self.size / 1e9:.1f} GB ({self.bus}, disk {self.number}{on})"


BUSES = {1: "SCSI", 2: "ATAPI", 3: "ATA", 4: "FireWire", 5: "SSA", 6: "Fibre", 7: "USB", 8: "RAID", 9: "iSCSI",
         10: "SAS", 11: "SATA", 12: "SD", 13: "MMC", 14: "virtual", 15: "virtual file", 16: "Storage Spaces",
         17: "NVMe", 18: "SCM", 19: "UFS"}
CARD_BUSES = ("SD", "MMC")

if sys.platform == "win32":
    import ctypes
    import struct
    from ctypes import wintypes as W

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    HANDLE, INVALID = W.HANDLE, ctypes.c_void_p(-1).value
    for name, args, res in (
            ("CreateFileW", [W.LPCWSTR, W.DWORD, W.DWORD, W.LPVOID, W.DWORD, W.DWORD, HANDLE], HANDLE),
            ("ReadFile", [HANDLE, W.LPVOID, W.DWORD, ctypes.POINTER(W.DWORD), W.LPVOID], W.BOOL),
            ("WriteFile", [HANDLE, W.LPCVOID, W.DWORD, ctypes.POINTER(W.DWORD), W.LPVOID], W.BOOL),
            ("SetFilePointerEx", [HANDLE, ctypes.c_longlong, ctypes.POINTER(ctypes.c_longlong), W.DWORD], W.BOOL),
            ("DeviceIoControl", [HANDLE, W.DWORD, W.LPVOID, W.DWORD, W.LPVOID, W.DWORD, ctypes.POINTER(W.DWORD),
                                 W.LPVOID], W.BOOL),
            ("FlushFileBuffers", [HANDLE], W.BOOL),
            ("CloseHandle", [HANDLE], W.BOOL),
            ("VirtualAlloc", [W.LPVOID, ctypes.c_size_t, W.DWORD, W.DWORD], W.LPVOID),
            ("VirtualFree", [W.LPVOID, ctypes.c_size_t, W.DWORD], W.BOOL),
            ("FindFirstVolumeW", [W.LPWSTR, W.DWORD], HANDLE),
            ("FindNextVolumeW", [HANDLE, W.LPWSTR, W.DWORD], W.BOOL),
            ("FindVolumeClose", [HANDLE], W.BOOL),
            ("GetVolumePathNamesForVolumeNameW", [W.LPCWSTR, W.LPWSTR, W.DWORD, ctypes.POINTER(W.DWORD)], W.BOOL),
            ("GetVolumePathNameW", [W.LPCWSTR, W.LPWSTR, W.DWORD], W.BOOL),
            ("GetVolumeNameForVolumeMountPointW", [W.LPCWSTR, W.LPWSTR, W.DWORD], W.BOOL)):
        fn = getattr(k32, name)
        fn.argtypes, fn.restype = args, res

    GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
    SHARE_RW, OPEN_EXISTING = 3, 3
    NO_BUFFERING, WRITE_THROUGH = 0x20000000, 0x80000000
    IOCTL_STORAGE_QUERY_PROPERTY = 0x2D1400
    IOCTL_DISK_GET_DRIVE_GEOMETRY_EX = 0x700A0
    IOCTL_DISK_IS_WRITABLE = 0x70024
    IOCTL_DISK_UPDATE_PROPERTIES = 0x70140
    IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS = 0x560000
    FSCTL_LOCK_VOLUME, FSCTL_UNLOCK_VOLUME, FSCTL_DISMOUNT_VOLUME = 0x90018, 0x9001C, 0x90020
    ERROR_WRITE_PROTECT = 19

    def _open(path: str, access: int, flags: int = 0):
        h = k32.CreateFileW(path, access, SHARE_RW, None, OPEN_EXISTING, flags, None)
        if h in (None, INVALID):
            raise ctypes.WinError(ctypes.get_last_error())
        return h

    def _ioctl(h, code: int, inb: bytes = b"", outsize: int = 0) -> bytes:
        out = ctypes.create_string_buffer(outsize) if outsize else None
        src = ctypes.create_string_buffer(inb, len(inb)) if inb else None
        got = W.DWORD()
        if not k32.DeviceIoControl(h, code, src, len(inb), out, outsize, ctypes.byref(got), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return out.raw[:got.value] if out else b""

    class WinHandle:
        """A disk or a file, read and written around Windows' cache (FILE_FLAG_NO_BUFFERING): offsets and lengths
        are whole sectors, and what is read back really comes from the device."""

        def __init__(self, path: str, size: int, sector: int, write: bool = False):
            self.name, self.size, self.sector = path, size, sector
            self.h = _open(path, GENERIC_READ | (GENERIC_WRITE if write else 0),
                           NO_BUFFERING | (WRITE_THROUGH if write else 0))
            self.cap = CHUNK + sector
            self.buf = k32.VirtualAlloc(None, self.cap, 0x3000, 4)      # page aligned, so sector aligned
            if not self.buf:
                k32.CloseHandle(self.h)
                raise MemoryError("VirtualAlloc")

        def _seek(self, off: int) -> None:
            if off % self.sector:
                raise CardError(f"unaligned access at byte {off}")
            if not k32.SetFilePointerEx(self.h, off, None, 0):
                raise ctypes.WinError(ctypes.get_last_error())

        def read(self, off: int, n: int) -> bytes:
            out = bytearray()
            while n > 0:
                take = min(n, CHUNK)
                ask = -(-take // self.sector) * self.sector            # whole sectors; a file may end inside one
                self._seek(off)
                got = W.DWORD()
                if not k32.ReadFile(self.h, self.buf, ask, ctypes.byref(got), None):
                    raise ctypes.WinError(ctypes.get_last_error())
                if got.value < take:
                    raise CardError(f"{self.name}: short read at byte {off}")
                out += ctypes.string_at(self.buf, take)
                off, n = off + take, n - take
            return bytes(out)

        def write(self, off: int, data: bytes) -> None:
            view = memoryview(data)
            while len(view):
                take = min(len(view), CHUNK)
                if take % self.sector:
                    raise CardError(f"unaligned write of {take} bytes")
                self._seek(off)
                ctypes.memmove(self.buf, bytes(view[:take]), take)
                got = W.DWORD()
                if not k32.WriteFile(self.h, self.buf, take, ctypes.byref(got), None) or got.value != take:
                    raise ctypes.WinError(ctypes.get_last_error())
                off, view = off + take, view[take:]

        def flush(self) -> None:
            if not k32.FlushFileBuffers(self.h):
                raise ctypes.WinError(ctypes.get_last_error())

        def close(self) -> None:
            if self.h:
                k32.CloseHandle(self.h)
                k32.VirtualFree(self.buf, 0, 0x8000)
                self.h = None

    class WinDisk(WinHandle):
        """A card opened for reading or writing. For writing, every volume on it is locked and dismounted first,
        and stays locked until close()."""

        def __init__(self, disk: Disk, write: bool):
            self.locked = []
            try:
                if write:
                    for v in disk.volumes:
                        self.locked.append(_lock(v))
                super().__init__(rf"\\.\PhysicalDrive{disk.number}", disk.size, disk.sector, write)
            except BaseException:
                self._unlock()
                raise
            self.wrote = write
            if write:
                try:
                    _ioctl(self.h, IOCTL_DISK_IS_WRITABLE)
                except OSError as e:
                    self.close()
                    if getattr(e, "winerror", 0) == ERROR_WRITE_PROTECT:
                        raise CardError("the card is write-protected: slide the lock switch on its side up (away "
                                        "from LOCK), put it back and try again") from None
                    raise

        def _unlock(self):
            for h in self.locked:
                try:
                    _ioctl(h, FSCTL_UNLOCK_VOLUME)
                except OSError:
                    pass
                k32.CloseHandle(h)
            self.locked = []

        def close(self) -> None:
            if self.h and self.wrote:
                try:
                    _ioctl(self.h, IOCTL_DISK_UPDATE_PROPERTIES)      # Windows reads the new partition table
                except OSError:
                    pass
            super().close()
            self._unlock()

    def _lock(v: Volume):
        h = _open(v.path, GENERIC_READ | GENERIC_WRITE)
        for _ in range(20):
            try:
                _ioctl(h, FSCTL_LOCK_VOLUME)
                break
            except OSError:
                time.sleep(0.25)
        else:
            k32.CloseHandle(h)
            on = f" (drive {' '.join(v.letters)})" if v.letters else ""
            raise CardError(f"Windows is using the card{on}: close any window or program showing it, then try again")
        try:
            _ioctl(h, FSCTL_DISMOUNT_VOLUME)
        except OSError:
            _ioctl(h, FSCTL_UNLOCK_VOLUME)
            k32.CloseHandle(h)
            raise
        return h

    def _volumes() -> list:
        out, buf = [], ctypes.create_unicode_buffer(1024)
        fh = k32.FindFirstVolumeW(buf, 1024)
        if fh in (None, INVALID):
            return out
        try:
            while True:
                name = buf.value
                names, n = ctypes.create_unicode_buffer(4096), W.DWORD()
                letters = []
                if k32.GetVolumePathNamesForVolumeNameW(name, names, 4096, ctypes.byref(n)):
                    letters = [x.rstrip("\\") for x in names[:n.value].split("\0") if x]
                v = Volume(name.rstrip("\\"), letters)
                try:
                    h = _open(v.path, 0)
                    try:
                        ext = _ioctl(h, IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS, outsize=8 + 24 * 32)
                    finally:
                        k32.CloseHandle(h)
                    for i in range(struct.unpack_from("<I", ext)[0]):
                        v.disks.append(struct.unpack_from("<I", ext, 8 + 24 * i)[0])
                except OSError:
                    pass                                # no media, or not on a disk: not ours to worry about
                out.append(v)
                if not k32.FindNextVolumeW(fh, buf, 1024):
                    break
        finally:
            k32.FindVolumeClose(fh)
        return out

    def _volume_of(path: str) -> str | None:
        """The volume (\\\\?\\Volume{...}) a path is on."""
        p = os.path.abspath(path)
        while not os.path.exists(p) and os.path.dirname(p) != p:
            p = os.path.dirname(p)
        mount, vol = ctypes.create_unicode_buffer(1024), ctypes.create_unicode_buffer(1024)
        if not k32.GetVolumePathNameW(p, mount, 1024):
            return None
        if not k32.GetVolumeNameForVolumeMountPointW(mount.value, vol, 1024):
            return None
        return vol.value.rstrip("\\")

    def _disk(n: int, vols: list) -> Disk | None:
        try:
            h = _open(rf"\\.\PhysicalDrive{n}", 0)               # no access: a question, not a read
        except OSError:
            return None
        try:
            d = Disk(n)
            desc = _ioctl(h, IOCTL_STORAGE_QUERY_PROPERTY, bytes(12), 1024)
            d.removable = bool(desc[10])
            vend, prod = struct.unpack_from("<II", desc, 12)
            d.bus = BUSES.get(struct.unpack_from("<I", desc, 28)[0], "other")

            def text(off):
                if not off or off >= len(desc):
                    return ""
                z = desc.find(b"\0", off)
                return desc[off:z if z >= 0 else len(desc)].decode("ascii", "replace").strip()
            d.model = " ".join(x for x in (text(vend), text(prod)) if x)
            try:
                g = _ioctl(h, IOCTL_DISK_GET_DRIVE_GEOMETRY_EX, outsize=256)
                d.sector = struct.unpack_from("<I", g, 20)[0] or 512
                d.size = struct.unpack_from("<q", g, 24)[0]
            except OSError:
                d.size = 0                                       # a reader with no card in it
        finally:
            k32.CloseHandle(h)
        d.volumes = [v for v in vols if n in v.disks]
        return d

    def list_disks(protect: tuple = ()) -> list:
        """Every disk, with why_not set on those that aren't offered as cards. `protect`: paths (the images) whose
        disks are never offered."""
        vols = _volumes()
        windir = os.environ.get("SystemRoot") or os.environ.get("windir") or "C:\\Windows"
        sysvol = _volume_of(windir)
        keep = {_volume_of(p): p for p in protect if p}
        out = []
        for n in range(64):
            d = _disk(n, vols)
            if not d:
                continue
            paths = {v.path for v in d.volumes}
            if sysvol in paths:
                d.why_not = "holds Windows"
            elif any(v in paths for v in keep):
                d.why_not = "holds the image file"
            elif not d.size:
                d.why_not = "no card in it"
            elif not (d.bus in CARD_BUSES or (d.bus == "USB" and d.removable)):
                d.why_not = f"not a card ({d.bus} {'removable' if d.removable else 'fixed'} disk)"
            elif d.size > MAX_CARD:
                d.why_not = f"larger than {MAX_CARD // 10 ** 9} GB, so not a pinball machine's card"
            out.append(d)
        return out

    def open_disk(disk: Disk, write: bool = False, protect: tuple = ()):
        """Open a card from list_disks() after checking it is still the same card and still offered."""
        if disk.why_not:
            raise CardError(f"disk {disk.number} is not offered as a card: {disk.why_not}")
        now = next((d for d in list_disks(protect) if d.number == disk.number), None)
        if not now or (now.size, now.model) != (disk.size, disk.model):
            raise CardError("the card changed since the list was made: press Refresh and choose it again")
        if now.why_not:
            raise CardError(f"disk {disk.number} is no longer offered as a card: {now.why_not}")
        if not is_admin():
            raise CardError("reading or writing a card needs administrator rights: restart the app as administrator")
        return WinDisk(now, write)

    def open_image(path: str):
        """An image file, read around the cache (4096-byte alignment suits every Windows disk)."""
        return WinHandle(path, os.path.getsize(path), 4096)

    def is_admin() -> bool:
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except (AttributeError, OSError):
            return False

    def relaunch_as_admin(args: list) -> bool:
        """Start this program again with administrator rights (Windows asks the user). True if it started."""
        import subprocess
        if getattr(sys, "frozen", False):
            exe, params = sys.executable, subprocess.list2cmdline(args)
        else:
            exe, params = sys.executable, subprocess.list2cmdline([os.path.abspath(sys.argv[0])] + args)
        return ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1) > 32
else:
    def list_disks(protect: tuple = ()) -> list:
        return []

    def open_disk(disk, write=False, protect=()):
        raise CardError("reading and writing cards is only built for Windows so far")

    def open_image(path: str):
        return FileDevice(path)

    def is_admin() -> bool:
        return os.geteuid() == 0

    def relaunch_as_admin(args: list) -> bool:
        return False

SUPPORTED = sys.platform == "win32"


def main(argv: list) -> int:
    if argv[:1] != ["list"]:
        print(__doc__.split("\n\n")[1])
        return 2
    if not SUPPORTED:
        print("only on Windows so far")
        return 1
    for d in list_disks():
        print(f"{'CARD ' if not d.why_not else '     '}{d.label}" + (f"  - {d.why_not}" if d.why_not else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
