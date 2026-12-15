/* ffpro-plus runtime: system calls, memory and string helpers, number formatting and the log. Ours.
 * SPDX-License-Identifier: MIT */
#include "sys.h"

/* ---- system calls (ARM EABI) ---------------------------------------------------------------------------------- */
static inline long sc(long n, long a, long b, long c)
{
    register long r0 __asm__("r0") = a;
    register long r1 __asm__("r1") = b;
    register long r2 __asm__("r2") = c;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
    return r0;
}

long sys_read(int fd, void *buf, u32 n) { return sc(3, fd, (long)buf, (long)n); }
long sys_write(int fd, const void *buf, u32 n) { return sc(4, fd, (long)buf, (long)n); }
long sys_open(const char *path, int flags, int mode) { return sc(5, (long)path, flags, mode); }
long sys_close(int fd) { return sc(6, fd, 0, 0); }
long sys_unlink(const char *path) { return sc(10, (long)path, 0, 0); }
long sys_lseek(int fd, long off, int whence) { return sc(19, fd, off, whence); }
long sys_rename(const char *from, const char *to) { return sc(38, (long)from, (long)to, 0); }
long sys_readlink(const char *path, char *buf, u32 n) { return sc(85, (long)path, (long)buf, (long)n); }
long sys_fsync(int fd) { return sc(118, fd, 0, 0); }
long sys_mprotect(void *addr, u32 len, int prot) { return sc(125, (long)addr, (long)len, prot); }
void sys_cacheflush(void *from, void *to) { sc(0x0f0002, (long)from, (long)to, 0); }

static u32 t0_s, t0_ms, t0_set;
u32 ms_now(void)
{
    struct { long s, ns; } ts = { 0, 0 };
    u32 now;
    sc(263, 1 /* CLOCK_MONOTONIC */, (long)&ts, 0);
    now = (u32)ts.ns / 1000000u;
    if (!t0_set) { t0_s = (u32)ts.s; t0_ms = now; t0_set = 1; }
    return ((u32)ts.s - t0_s) * 1000u + now - t0_ms;
}

/* ---- memory and strings (gcc may call these itself) ----------------------------------------------------------- */
void *memcpy(void *d, const void *s, u32 n)
{
    u8 *a = d;
    const u8 *b = s;
    while (n--) *a++ = *b++;
    return d;
}

void *memset(void *d, int c, u32 n)
{
    u8 *a = d;
    while (n--) *a++ = (u8)c;
    return d;
}

int memcmp(const void *a, const void *b, u32 n)
{
    const u8 *x = a, *y = b;
    for (; n; n--, x++, y++)
        if (*x != *y) return *x < *y ? -1 : 1;
    return 0;
}

u32 str_len(const char *s)
{
    u32 n = 0;
    while (s[n]) n++;
    return n;
}

const char *str_word(const char *s, const char *w)
{
    while (*w && *s == *w) s++, w++;
    return *w ? 0 : s;
}

u32 crc32(const void *p, u32 n)
{
    const u8 *b = p;
    u32 c = 0xffffffffu;
    while (n--) {
        u32 k;
        c ^= *b++;
        for (k = 0; k < 8; k++) c = (c >> 1) ^ (0xedb88320u & (0u - (c & 1u)));
    }
    return ~c;
}

/* ---- formatting ----------------------------------------------------------------------------------------------- */
int fmt(char *out, u32 cap, const char *f, va_list ap)
{
    u32 n = 0;
#define PUT(ch) do { if (n + 1 < cap) out[n] = (char)(ch); n++; } while (0)
    for (; *f; f++) {
        char tmp[12];
        u32 width = 0, len = 0, base = 10, v;
        int zero = 0, neg = 0;
        const char *s;
        if (*f != '%') { PUT(*f); continue; }
        f++;
        if (*f == '0') { zero = 1; f++; }
        while (*f >= '0' && *f <= '9') width = width * 10 + (u32)(*f++ - '0');
        if (*f == 'l') f++;
        switch (*f) {
        case 's':
            for (s = va_arg(ap, const char *), s = s ? s : "(null)"; *s; s++) PUT(*s);
            continue;
        case 'c': PUT(va_arg(ap, int)); continue;
        case '%': PUT('%'); continue;
        case 'd': { int x = va_arg(ap, int); neg = x < 0; v = neg ? 0u - (u32)x : (u32)x; break; }
        case 'x': base = 16; v = va_arg(ap, u32); break;
        case 'u': v = va_arg(ap, u32); break;
        default: PUT('?'); continue;
        }
        do { tmp[len++] = "0123456789abcdef"[v % base]; v /= base; } while (v && len < sizeof tmp);
        if (neg) PUT('-');
        while (width > len + (u32)neg) { PUT(zero ? '0' : ' '); width--; }
        while (len) PUT(tmp[--len]);
    }
    if (cap) out[n < cap ? n : cap - 1] = 0;
#undef PUT
    return (int)n;
}

/* ---- the log: /dump/ffpro-plus.log, one line per event, kept under 2 MB (the older half in .1) ---------------- */
#define LOG_MAX (2u << 20)
static int log_fd = -1;
static u32 log_bytes;
static const char *log_path;

void log_open(const char *path)
{
    long end;
    log_path = path;
    log_fd = (int)sys_open(path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (log_fd < 0) return;
    end = sys_lseek(log_fd, 0, 2);
    log_bytes = end > 0 ? (u32)end : 0;
}

static void log_rotate(void)
{
    char old[96];
    u32 n = str_len(log_path);
    if (n + 3 > sizeof old) return;
    memcpy(old, log_path, n);
    memcpy(old + n, ".1", 3);
    sys_close(log_fd);
    sys_rename(log_path, old);
    log_fd = (int)sys_open(log_path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    log_bytes = 0;
}

void say(const char *f, ...)
{
    char line[320];
    u32 ms = ms_now(), sec = ms / 1000u, frac = ms % 1000u, k = 0, dl = 0, cap = sizeof line - 1;
    char d[12];
    va_list ap;
    if (log_fd < 0) return;
    line[k++] = '[';                                        /* "[   123.456] " */
    do { d[dl++] = (char)('0' + sec % 10u); sec /= 10u; } while (sec);
    while (dl + k < 7) line[k++] = ' ';
    while (dl) line[k++] = d[--dl];
    line[k++] = '.';
    line[k++] = (char)('0' + frac / 100u);
    line[k++] = (char)('0' + frac / 10u % 10u);
    line[k++] = (char)('0' + frac % 10u);
    line[k++] = ']';
    line[k++] = ' ';
    va_start(ap, f);
    k += (u32)fmt(line + k, cap - k, f, ap);
    va_end(ap);
    if (k > cap - 1) k = cap - 1;
    line[k++] = '\n';
    if (log_bytes + k > LOG_MAX) log_rotate();
    if (log_fd >= 0 && sys_write(log_fd, line, k) > 0) log_bytes += k;
}

long read_file(const char *path, char *buf, u32 cap)
{
    long fd = sys_open(path, O_RDONLY, 0), n = 0, r;
    if (fd < 0 || !cap) return -1;
    while ((u32)n < cap - 1 && (r = sys_read((int)fd, buf + n, cap - 1 - (u32)n)) > 0) n += r;
    sys_close((int)fd);
    buf[n] = 0;
    return n;
}

int write_file_atomic(const char *path, const char *data, u32 n)
{
    char tmp[96];
    u32 pl = str_len(path);
    long fd;
    if (pl + 5 > sizeof tmp) return 0;
    memcpy(tmp, path, pl);
    memcpy(tmp + pl, ".new", 5);
    fd = sys_open(tmp, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return 0;
    if (sys_write((int)fd, data, n) != (long)n) { sys_close((int)fd); sys_unlink(tmp); return 0; }
    sys_fsync((int)fd);
    sys_close((int)fd);
    return sys_rename(tmp, path) == 0;
}

/* gcc's division helpers call these on a division by zero; ours just answer 0 (no C library to raise a signal) */
int __aeabi_idiv0(int r) { (void)r; return 0; }
long long __aeabi_ldiv0(long long r) { (void)r; return 0; }
