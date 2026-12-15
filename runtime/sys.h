/* ffpro-plus runtime: the few things it needs from the kernel, with no C library.
 *
 * The library is loaded into Stern's game process (LD_PRELOAD) on a card whose C library is old (glibc 2.21). To
 * stay independent of it, the library links nothing: it makes its own system calls (ARM EABI: number in r7, svc 0)
 * and has its own memory, string and number-formatting helpers. SPDX-License-Identifier: MIT */
#ifndef FFP_SYS_H
#define FFP_SYS_H

typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;
typedef unsigned long long u64;
typedef __builtin_va_list va_list;
#define va_start(v, l) __builtin_va_start(v, l)
#define va_end(v) __builtin_va_end(v)
#define va_arg(v, t) __builtin_va_arg(v, t)

#define O_RDONLY 0
#define O_WRONLY 1
#define O_CREAT 0100
#define O_TRUNC 01000
#define O_APPEND 02000
#define PROT_RWX 7

long sys_open(const char *path, int flags, int mode);
long sys_read(int fd, void *buf, u32 n);
long sys_write(int fd, const void *buf, u32 n);
long sys_close(int fd);
long sys_lseek(int fd, long off, int whence);
long sys_rename(const char *from, const char *to);
long sys_unlink(const char *path);
long sys_fsync(int fd);
long sys_mprotect(void *addr, u32 len, int prot);
long sys_readlink(const char *path, char *buf, u32 n);
void sys_cacheflush(void *from, void *to);
u32 ms_now(void);                        /* milliseconds since the library started (monotonic) */

void *memcpy(void *d, const void *s, u32 n);
void *memset(void *d, int c, u32 n);
int memcmp(const void *a, const void *b, u32 n);
u32 str_len(const char *s);
const char *str_word(const char *s, const char *w);     /* s past the word w at its start, or 0 */
u32 crc32(const void *p, u32 n);

int fmt(char *out, u32 cap, const char *f, va_list ap);  /* %u %d %x %s %c %lu %%, widths like %08x */
void log_open(const char *path);
void say(const char *f, ...) __attribute__((format(printf, 1, 2)));
long read_file(const char *path, char *buf, u32 cap);    /* bytes read (buf NUL-ended), or -1 */
int write_file_atomic(const char *path, const char *data, u32 n);

#endif
