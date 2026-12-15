"""A small, careful reader/writer for the ext2/ext3 file systems on a Stern Spike 2 SD card image.

Pure Python 3 standard library, so the patcher runs the same on Windows, macOS and Linux with nothing else installed.

It writes only what the patcher needs (make a directory, add a file, swap a directory entry, remove a file, make a
fast symlink) and only on file systems it fully understands: ext2/ext3 with block maps, 128- or 256-byte inodes,
no metadata checksums, no extents, no 64-bit, no flex_bg, a clean journal. Anything else is refused before a byte is
written. It can READ ext4 extent files too (the game partition), never write them.

Every write is collected per block and checked afterwards by reading it back.
"""
from __future__ import annotations

import struct

S_IFMT, S_IFDIR, S_IFREG, S_IFLNK = 0o170000, 0o040000, 0o100000, 0o120000
FT_REG, FT_DIR, FT_LNK = 1, 2, 7

# feature bits
COMPAT_OK = 0x1 | 0x4 | 0x8 | 0x10 | 0x20          # dir_prealloc, has_journal, ext_attr, resize_inode, dir_index
INCOMPAT_FILETYPE, INCOMPAT_RECOVER, INCOMPAT_EXTENTS = 0x2, 0x4, 0x40
RO_COMPAT_WRITE_OK = 0x1 | 0x2                     # sparse_super, large_file
INDEX_FL, EXTENTS_FL = 0x1000, 0x80000


class ExtError(Exception):
    pass


class Ext:
    """One ext2/3/4 file system at byte `offset` of an open image file."""

    def __init__(self, f, offset: int, writable: bool = False):
        self.f, self.off, self.writable = f, offset, writable
        f.seek(offset + 1024)
        sb = bytearray(f.read(1024))
        if len(sb) != 1024 or struct.unpack_from("<H", sb, 56)[0] != 0xEF53:
            raise ExtError("no ext2/3/4 file system here")
        self.sb = sb
        u = lambda o: struct.unpack_from("<I", sb, o)[0]
        h = lambda o: struct.unpack_from("<H", sb, o)[0]
        self.bs = 1024 << u(24)
        self.blocks, self.first_data = u(4), u(20)
        self.bpg, self.ipg, self.inodes = u(32), u(40), u(0)
        self.rev = u(76)
        self.isize = h(88) if self.rev >= 1 else 128
        self.compat, self.incompat, self.ro_compat = u(92), u(96), u(100)
        self.state = h(58)
        self.ngroups = (self.blocks - self.first_data + self.bpg - 1) // self.bpg
        if self.incompat & 0x80:                       # 64bit
            raise ExtError("64-bit ext4 is not supported")
        gdt = self.first_data + 1
        raw = self._read(gdt * self.bs, self.ngroups * 32)
        self.gd = [bytearray(raw[i * 32:(i + 1) * 32]) for i in range(self.ngroups)]
        self.gdt_block = gdt
        self.dirty: dict[int, bytes] = {}              # block number -> bytes written (for the read-back check)
        if writable:
            self._check_writable()

    # ---- raw access -------------------------------------------------------------------------------------------
    def _read(self, pos: int, n: int) -> bytes:
        self.f.seek(self.off + pos)
        b = self.f.read(n)
        if len(b) != n:
            raise ExtError(f"short read at {pos}")
        return b

    def block(self, n: int) -> bytes:
        if n in self.dirty:
            return self.dirty[n]
        if not 0 <= n < self.blocks:
            raise ExtError(f"block {n} out of range")
        return self._read(n * self.bs, self.bs)

    def put_block(self, n: int, data: bytes) -> None:
        if not self.writable:
            raise ExtError("opened read-only")
        if len(data) != self.bs or not self.first_data <= n < self.blocks:
            raise ExtError(f"bad block write {n}")
        self.dirty[n] = bytes(data)

    def _check_writable(self) -> None:
        why = []
        if self.compat & ~COMPAT_OK:
            why.append(f"compat features 0x{self.compat & ~COMPAT_OK:x}")
        if self.incompat & ~INCOMPAT_FILETYPE:
            why.append(f"incompat features 0x{self.incompat & ~INCOMPAT_FILETYPE:x}")
        if self.ro_compat & ~RO_COMPAT_WRITE_OK:
            why.append(f"ro_compat features 0x{self.ro_compat & ~RO_COMPAT_WRITE_OK:x}")
        if self.state != 1:
            why.append(f"state {self.state} (not cleanly unmounted, or errors recorded)")
        if self.isize not in (128, 256):
            why.append(f"inode size {self.isize}")
        if why:
            raise ExtError("this file system is not one the patcher will write: " + ", ".join(why))
        bad = self.check_counts()
        if bad:
            raise ExtError("the file system's free counts do not match its bitmaps (" + "; ".join(bad[:3]) + ")")

    # ---- group descriptors and bitmaps -------------------------------------------------------------------------
    def _gd(self, g: int, field: str) -> int:
        o, fmt = {"bbitmap": (0, "<I"), "ibitmap": (4, "<I"), "itable": (8, "<I"), "free_blocks": (12, "<H"),
                  "free_inodes": (14, "<H"), "used_dirs": (16, "<H")}[field]
        return struct.unpack_from(fmt, self.gd[g], o)[0]

    def _gd_add(self, g: int, field: str, delta: int) -> None:
        o = {"free_blocks": 12, "free_inodes": 14, "used_dirs": 16}[field]
        v = struct.unpack_from("<H", self.gd[g], o)[0] + delta
        if not 0 <= v <= 0xFFFF:
            raise ExtError("group descriptor count out of range")
        struct.pack_into("<H", self.gd[g], o, v)

    def _sb_add(self, o: int, delta: int) -> None:
        struct.pack_into("<I", self.sb, o, struct.unpack_from("<I", self.sb, o)[0] + delta)

    def group_blocks(self, g: int) -> int:
        return min(self.bpg, self.blocks - self.first_data - g * self.bpg)

    @staticmethod
    def _zeros(bm: bytes, n: int) -> int:
        full, rest = divmod(n, 8)
        z = sum(8 - bin(b).count("1") for b in bm[:full])
        if rest:
            z += sum(1 for i in range(rest) if not (bm[full] >> i) & 1)
        return z

    def check_counts(self) -> list[str]:
        """Group descriptor free counts against the bitmaps. Returns the mismatches (empty when all agree)."""
        bad = []
        for g in range(self.ngroups):
            fb = self._zeros(self.block(self._gd(g, "bbitmap")), self.group_blocks(g))
            fi = self._zeros(self.block(self._gd(g, "ibitmap")), self.ipg)
            if fb != self._gd(g, "free_blocks"):
                bad.append(f"group {g} free blocks {self._gd(g, 'free_blocks')} vs bitmap {fb}")
            if fi != self._gd(g, "free_inodes"):
                bad.append(f"group {g} free inodes {self._gd(g, 'free_inodes')} vs bitmap {fi}")
        return bad

    def _alloc_bit(self, bitmap_block: int, n: int, lo: int = 0) -> int:
        """Take the first free bit at or after `lo` (bits below `lo` are never taken)."""
        bm = bytearray(self.block(bitmap_block))
        for i in range(lo, n):
            if not (bm[i >> 3] >> (i & 7)) & 1:
                bm[i >> 3] |= 1 << (i & 7)
                self.put_block(bitmap_block, bm)
                return i
        return -1

    def _free_bit(self, bitmap_block: int, i: int) -> None:
        bm = bytearray(self.block(bitmap_block))
        if not (bm[i >> 3] >> (i & 7)) & 1:
            raise ExtError("freeing a bit that is already free")
        bm[i >> 3] &= ~(1 << (i & 7)) & 0xFF
        self.put_block(bitmap_block, bm)

    def alloc_block(self, goal_group: int = 0) -> int:
        for k in range(self.ngroups):
            g = (goal_group + k) % self.ngroups
            if self._gd(g, "free_blocks") == 0:
                continue
            i = self._alloc_bit(self._gd(g, "bbitmap"), self.group_blocks(g))
            if i >= 0:
                self._gd_add(g, "free_blocks", -1)
                self._sb_add(12, -1)
                n = self.first_data + g * self.bpg + i
                self.put_block(n, bytes(self.bs))
                return n
        raise ExtError("no free blocks")

    def free_block(self, n: int) -> None:
        g, i = divmod(n - self.first_data, self.bpg)
        self._free_bit(self._gd(g, "bbitmap"), i)
        self._gd_add(g, "free_blocks", 1)
        self._sb_add(12, 1)

    def alloc_inode(self, goal_group: int, is_dir: bool) -> int:
        first_ino = struct.unpack_from("<I", self.sb, 84)[0] if self.rev >= 1 else 11
        for k in range(self.ngroups):
            g = (goal_group + k) % self.ngroups
            if self._gd(g, "free_inodes") == 0:
                continue
            lo = max(0, first_ino - 1 - g * self.ipg)         # never a reserved inode (1..first_ino-1)
            i = self._alloc_bit(self._gd(g, "ibitmap"), self.ipg, lo) if lo < self.ipg else -1
            if i >= 0:
                self._gd_add(g, "free_inodes", -1)
                self._sb_add(16, -1)
                if is_dir:
                    self._gd_add(g, "used_dirs", 1)
                ino = g * self.ipg + i + 1
                self.put_inode(ino, bytes(self.isize))
                return ino
        raise ExtError("no free inodes")

    def free_inode(self, ino: int, was_dir: bool) -> None:
        g, i = divmod(ino - 1, self.ipg)
        self._free_bit(self._gd(g, "ibitmap"), i)
        self._gd_add(g, "free_inodes", 1)
        self._sb_add(16, 1)
        if was_dir:
            self._gd_add(g, "used_dirs", -1)

    # ---- inodes -----------------------------------------------------------------------------------------------
    def _inode_pos(self, ino: int) -> tuple[int, int]:
        if not 1 <= ino <= self.inodes:
            raise ExtError(f"inode {ino} out of range")
        g, i = divmod(ino - 1, self.ipg)
        byte = i * self.isize
        return self._gd(g, "itable") + byte // self.bs, byte % self.bs

    def inode(self, ino: int) -> bytearray:
        blk, o = self._inode_pos(ino)
        return bytearray(self.block(blk)[o:o + self.isize])

    def put_inode(self, ino: int, raw: bytes) -> None:
        blk, o = self._inode_pos(ino)
        b = bytearray(self.block(blk))
        b[o:o + self.isize] = raw[:self.isize].ljust(self.isize, b"\0")
        self.put_block(blk, b)

    @staticmethod
    def mode(raw) -> int:
        return struct.unpack_from("<H", raw, 0)[0]

    @staticmethod
    def size(raw) -> int:
        lo = struct.unpack_from("<I", raw, 4)[0]
        hi = struct.unpack_from("<I", raw, 108)[0] if Ext.mode(raw) & S_IFMT == S_IFREG else 0
        return lo | hi << 32

    @staticmethod
    def flags(raw) -> int:
        return struct.unpack_from("<I", raw, 32)[0]

    def file_blocks(self, raw) -> list[int]:
        """The data blocks of an inode in order (0 for a hole)."""
        n = (self.size(raw) + self.bs - 1) // self.bs
        if self.flags(raw) & EXTENTS_FL:
            return self._extent_blocks(bytes(raw[40:100]), n)
        ptr = list(struct.unpack_from("<15I", raw, 40))
        per = self.bs // 4
        out = ptr[:12]

        def walk(b: int, depth: int, want: int) -> list[int]:
            if b == 0:
                return [0] * want
            items = struct.unpack(f"<{per}I", self.block(b))
            if depth == 1:
                return list(items[:want])
            res: list[int] = []
            span = per ** (depth - 1)
            for x in items:
                if len(res) >= want:
                    break
                res += walk(x, depth - 1, min(span, want - len(res)))
            return res

        for depth, p in ((1, ptr[12]), (2, ptr[13]), (3, ptr[14])):
            if len(out) >= n:
                break
            out += walk(p, depth, min(per ** depth, n - len(out)))
        return out[:n]

    def _extent_blocks(self, node: bytes, n: int) -> list[int]:
        out = [0] * n

        def walk(node: bytes) -> None:
            magic, entries, _mx, depth = struct.unpack_from("<HHHH", node, 0)
            if magic != 0xF30A:
                raise ExtError("bad extent header")
            for k in range(entries):
                e = node[12 + 12 * k:24 + 12 * k]
                if depth == 0:
                    lblk, ln, hi, lo = struct.unpack("<IHHI", e)
                    if ln > 32768:                     # uninitialised: reads as zeros
                        continue
                    for j in range(ln):
                        if lblk + j < n:
                            out[lblk + j] = (hi << 32 | lo) + j
                else:
                    _l, lo, hi = struct.unpack_from("<IIH", e)
                    walk(self.block(hi << 32 | lo))

        walk(node)
        return out

    def read_file(self, raw) -> bytes:
        m = self.mode(raw) & S_IFMT
        size = self.size(raw)
        if m == S_IFLNK and size < 60 and struct.unpack_from("<I", raw, 28)[0] == 0:
            return bytes(raw[40:40 + size])               # a fast symlink keeps its target in the inode
        parts = [self.block(b) if b else bytes(self.bs) for b in self.file_blocks(raw)]
        return b"".join(parts)[:size]

    # ---- directories ------------------------------------------------------------------------------------------
    def entries(self, dir_raw):
        """(block index, offset, inode, rec_len, name, file_type) for every entry, free slots (inode 0) too."""
        for bi, b in enumerate(self.file_blocks(dir_raw)):
            data = self.block(b)
            o = 0
            while o < self.bs:
                ino, rec, nl, ft = struct.unpack_from("<IHBB", data, o)
                if rec < 8 or o + rec > self.bs:
                    raise ExtError("corrupt directory block")
                yield bi, o, ino, rec, data[o + 8:o + 8 + nl].decode("utf-8", "replace"), ft
                o += rec

    def listdir(self, dir_raw) -> dict[str, tuple[int, int]]:
        return {name: (ino, ft) for _bi, _o, ino, _r, name, ft in self.entries(dir_raw) if ino}

    def lookup(self, path: str) -> int:
        """The inode number of `path` (symlinks are not followed)."""
        ino = 2
        for part in [p for p in path.split("/") if p]:
            raw = self.inode(ino)
            if self.mode(raw) & S_IFMT != S_IFDIR:
                raise ExtError(f"not a directory on the way to {path}")
            hit = self.listdir(raw).get(part)
            if not hit:
                raise FileNotFoundError(path)
            ino = hit[0]
        return ino

    def exists(self, path: str) -> bool:
        try:
            self.lookup(path)
            return True
        except FileNotFoundError:
            return False

    def _split(self, path: str) -> tuple[int, str]:
        parent, _, name = path.rstrip("/").rpartition("/")
        if not name or len(name.encode()) > 255:
            raise ExtError(f"bad name in {path}")
        pino = self.lookup(parent or "/")
        if self.mode(self.inode(pino)) & S_IFMT != S_IFDIR:
            raise ExtError(f"{parent} is not a directory")
        return pino, name

    def _add_entry(self, dino: int, name: str, ino: int, ft: int) -> None:
        draw = self.inode(dino)
        if self.flags(draw) & INDEX_FL:
            raise ExtError("the parent directory is hash-indexed; the patcher does not write those")
        if name in self.listdir(draw):
            raise ExtError(f"{name} exists already")
        nb = name.encode()
        need = (8 + len(nb) + 3) & ~3
        blocks = self.file_blocks(draw)
        for bi, o, eino, rec, ename, _ft in self.entries(draw):
            used = ((8 + len(ename.encode()) + 3) & ~3) if eino else 0
            if rec - used >= need:
                data = bytearray(self.block(blocks[bi]))
                if eino:
                    struct.pack_into("<H", data, o + 4, used)
                    o2, rec2 = o + used, rec - used
                else:
                    o2, rec2 = o, rec
                struct.pack_into("<IHBB", data, o2, ino, rec2, len(nb), ft)
                data[o2 + 8:o2 + 8 + len(nb)] = nb
                self.put_block(blocks[bi], data)
                return
        # no room: give the directory one more block (direct pointers only)
        n = len(blocks)
        if n >= 12:
            raise ExtError("directory too big to grow here")
        g = (dino - 1) // self.ipg
        nbk = self.alloc_block(g)
        data = bytearray(self.bs)
        struct.pack_into("<IHBB", data, 0, ino, self.bs, len(nb), ft)
        data[8:8 + len(nb)] = nb
        self.put_block(nbk, data)
        struct.pack_into("<I", draw, 40 + 4 * n, nbk)
        struct.pack_into("<I", draw, 4, (n + 1) * self.bs)
        struct.pack_into("<I", draw, 28, struct.unpack_from("<I", draw, 28)[0] + self.bs // 512)
        self.put_inode(dino, draw)

    def _set_entry(self, dino: int, name: str, ino: int | None, ft: int = 0) -> int:
        """Point `name` at inode `ino` (None: remove the entry). Returns the inode it pointed at."""
        draw = self.inode(dino)
        blocks = self.file_blocks(draw)
        prev = None
        for bi, o, eino, rec, ename, _ft in self.entries(draw):
            if eino and ename == name:
                data = bytearray(self.block(blocks[bi]))
                if ino is not None:
                    struct.pack_into("<I", data, o, ino)
                    data[o + 7] = ft
                elif prev is not None and prev[0] == bi:
                    po, prec = prev[1], prev[2]
                    struct.pack_into("<H", data, po + 4, prec + rec)   # the previous entry takes its room
                else:
                    struct.pack_into("<I", data, o, 0)  # first entry in its block: mark it unused
                self.put_block(blocks[bi], data)
                return eino
            prev = (bi, o, rec)
        raise FileNotFoundError(name)

    # ---- making things ----------------------------------------------------------------------------------------
    def _new_inode(self, mode: int, when: int, links: int, goal: int, is_dir: bool) -> tuple[int, bytearray]:
        ino = self.alloc_inode(goal, is_dir)
        raw = bytearray(self.isize)
        struct.pack_into("<HHIIIIIHH", raw, 0, mode, 0, 0, when, when, when, 0, 0, links)
        if self.isize > 128:
            struct.pack_into("<H", raw, 128, 0)       # no extra inode fields
        return ino, raw

    def _store(self, raw: bytearray, data: bytes, goal: int) -> None:
        """Give an inode block-mapped data blocks holding `data` (up to double indirect)."""
        per = self.bs // 4
        n = (len(data) + self.bs - 1) // self.bs
        if n > 12 + per + per * per:
            raise ExtError("file too large")
        blocks = []
        for k in range(n):
            b = self.alloc_block(goal)
            self.put_block(b, data[k * self.bs:(k + 1) * self.bs].ljust(self.bs, b"\0"))
            blocks.append(b)
        meta = 0
        ptr = blocks[:12] + [0] * (12 - min(12, n))
        rest = blocks[12:]
        ind = dind = 0
        if rest:
            ind = self.alloc_block(goal)
            meta += 1
            self.put_block(ind, struct.pack(f"<{per}I", *(rest[:per] + [0] * (per - len(rest[:per])))))
            rest = rest[per:]
        if rest:
            dind = self.alloc_block(goal)
            meta += 1
            tops = []
            while rest:
                b = self.alloc_block(goal)
                meta += 1
                chunk = rest[:per]
                self.put_block(b, struct.pack(f"<{per}I", *(chunk + [0] * (per - len(chunk)))))
                tops.append(b)
                rest = rest[per:]
            self.put_block(dind, struct.pack(f"<{per}I", *(tops + [0] * (per - len(tops)))))
        struct.pack_into("<15I", raw, 40, *(ptr + [ind, dind, 0]))
        struct.pack_into("<I", raw, 4, len(data))
        struct.pack_into("<I", raw, 28, (n + meta) * (self.bs // 512))

    def mkdir(self, path: str, when: int, perm: int = 0o755) -> int:
        pino, name = self._split(path)
        g = (pino - 1) // self.ipg
        ino, raw = self._new_inode(S_IFDIR | perm, when, 2, g, True)
        b = self.alloc_block(g)
        data = bytearray(self.bs)
        struct.pack_into("<IHBB", data, 0, ino, 12, 1, FT_DIR)
        data[8:9] = b"."
        struct.pack_into("<IHBB", data, 12, pino, self.bs - 12, 2, FT_DIR)
        data[20:22] = b".."
        self.put_block(b, data)
        struct.pack_into("<I", raw, 40, b)
        struct.pack_into("<I", raw, 4, self.bs)
        struct.pack_into("<I", raw, 28, self.bs // 512)
        self.put_inode(ino, raw)
        self._add_entry(pino, name, ino, FT_DIR)
        praw = self.inode(pino)
        struct.pack_into("<H", praw, 26, struct.unpack_from("<H", praw, 26)[0] + 1)
        self.put_inode(pino, praw)
        return ino

    def _make_file_inode(self, data: bytes, when: int, perm: int, goal: int) -> int:
        ino, raw = self._new_inode(S_IFREG | perm, when, 1, goal, False)
        self._store(raw, data, goal)
        self.put_inode(ino, raw)
        return ino

    def write_file(self, path: str, data: bytes, when: int, perm: int = 0o644) -> int:
        pino, name = self._split(path)
        ino = self._make_file_inode(data, when, perm, (pino - 1) // self.ipg)
        self._add_entry(pino, name, ino, FT_REG)
        return ino

    def _make_symlink_inode(self, target: str, when: int, goal: int) -> int:
        t = target.encode()
        if len(t) >= 60:
            raise ExtError("only fast symlinks (targets under 60 bytes) are made here")
        ino, raw = self._new_inode(S_IFLNK | 0o777, when, 1, goal, False)
        raw[40:40 + len(t)] = t
        struct.pack_into("<I", raw, 4, len(t))
        self.put_inode(ino, raw)
        return ino

    def _release(self, ino: int, when: int) -> None:
        """Drop one link of a regular file or symlink; free it at zero."""
        raw = self.inode(ino)
        m = self.mode(raw) & S_IFMT
        if m not in (S_IFREG, S_IFLNK):
            raise ExtError("only files and symlinks are removed here")
        links = struct.unpack_from("<H", raw, 26)[0] - 1
        struct.pack_into("<H", raw, 26, max(links, 0))
        if links > 0:
            self.put_inode(ino, raw)
            return
        fast = m == S_IFLNK and struct.unpack_from("<I", raw, 28)[0] == 0
        if not fast:
            if self.flags(raw) & EXTENTS_FL:
                raise ExtError("will not free an extent-mapped file")
            for b in self.file_blocks(raw):
                if b:
                    self.free_block(b)
            per = self.bs // 4
            ptr = struct.unpack_from("<15I", raw, 40)
            if ptr[12]:
                self.free_block(ptr[12])
            if ptr[13]:
                for b in struct.unpack(f"<{per}I", self.block(ptr[13])):
                    if b:
                        self.free_block(b)
                self.free_block(ptr[13])
            if ptr[14]:
                raise ExtError("triple-indirect file")
        struct.pack_into("<I", raw, 20, max(when, self.inodes + 1))   # dtime (a small one reads as an orphan link)
        self.put_inode(ino, raw)
        self.free_inode(ino, False)

    def replace_with_file(self, path: str, data: bytes, when: int, perm: int = 0o755) -> None:
        """Make `path` (a file or symlink) a regular file holding `data`."""
        pino, name = self._split(path)
        ino = self._make_file_inode(data, when, perm, (pino - 1) // self.ipg)
        old = self._set_entry(pino, name, ino, FT_REG)
        self._release(old, when)

    def replace_with_symlink(self, path: str, target: str, when: int) -> None:
        pino, name = self._split(path)
        ino = self._make_symlink_inode(target, when, (pino - 1) // self.ipg)
        old = self._set_entry(pino, name, ino, FT_LNK)
        self._release(old, when)

    def remove(self, path: str, when: int) -> None:
        pino, name = self._split(path)
        old = self._set_entry(pino, name, None)
        self._release(old, when)

    def rmdir(self, path: str, when: int) -> None:
        pino, name = self._split(path)
        ino = self.lookup(path)
        raw = self.inode(ino)
        if self.mode(raw) & S_IFMT != S_IFDIR or set(self.listdir(raw)) - {".", ".."}:
            raise ExtError(f"{path} is not an empty directory")
        if self.flags(raw) & INDEX_FL:
            raise ExtError("hash-indexed directory")
        self._set_entry(pino, name, None)
        for b in self.file_blocks(raw):
            self.free_block(b)
        struct.pack_into("<H", raw, 26, 0)
        struct.pack_into("<I", raw, 20, max(when, self.inodes + 1))
        self.put_inode(ino, raw)
        self.free_inode(ino, True)
        praw = self.inode(pino)
        struct.pack_into("<H", praw, 26, struct.unpack_from("<H", praw, 26)[0] - 1)
        self.put_inode(pino, praw)

    # ---- commit -----------------------------------------------------------------------------------------------
    def commit(self) -> int:
        """Write the group descriptors, the superblock and every changed block; read each back. Returns blocks
        written."""
        if not self.writable:
            raise ExtError("opened read-only")
        gdt = b"".join(bytes(g) for g in self.gd)
        gdt_blocks = (len(gdt) + self.bs - 1) // self.bs
        for k in range(gdt_blocks):
            cur = bytearray(self.block(self.gdt_block + k))
            piece = gdt[k * self.bs:(k + 1) * self.bs]
            cur[:len(piece)] = piece
            self.dirty[self.gdt_block + k] = bytes(cur)
        writes = dict(self.dirty)
        for n, data in sorted(writes.items()):
            self.f.seek(self.off + n * self.bs)
            self.f.write(data)
        self.f.seek(self.off + 1024)
        self.f.write(bytes(self.sb))
        self.f.flush()
        self.dirty.clear()
        for n, data in sorted(writes.items()):              # read back what was written
            if self._read(n * self.bs, self.bs) != data:
                raise ExtError(f"block {n} did not read back as written")
        if self._read(1024, 1024) != bytes(self.sb):
            raise ExtError("the superblock did not read back as written")
        return len(writes)
