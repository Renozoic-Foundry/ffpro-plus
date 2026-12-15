/* ffpro-plus runtime: hooks on the game's code. SPDX-License-Identifier: MIT */
#ifndef FFP_HOOK_H
#define FFP_HOOK_H
#include "sys.h"

/* Whether a site holds the bytes recorded for it (CRC-32 of its 8 bytes) and both its instructions can be moved: the
 * checks a hook makes, without hooking. For changes that must be made all together or not at all. */
int hook_check(u32 addr, u32 crc);

/* A hook at a function's start. regs = the caller's r0, r1, r2, r3, ip, lr as saved. Our routine answers 0 to let the
 * function run as written, or non-zero to return to regs[5] (which it may change) at once, with r0 = 0 (keep_r0 = 0)
 * or r0 = regs[0] (keep_r0 = 1). */
typedef int (*veto_fn)(u32 *regs);
int hook_veto(u32 addr, u32 crc, veto_fn fn, int keep_r0);

/* An observing hook anywhere inside a function: regs[0..12] = r0..r12, regs[13] = lr. It changes nothing of the
 * game's. Only for a site nothing branches into the second word of (checked for every site this project uses). */
typedef void (*watch_fn)(const u32 *regs);
int hook_watch(u32 addr, u32 crc, watch_fn fn);

#endif
