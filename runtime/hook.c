/* ffpro-plus runtime: hooks on the game's own code (ARM mode).
 *
 * The trampoline shapes follow the Pinball Asset Decryptor's mode runtime (hook_veto; MIT License, Copyright (c) 2026
 * David Vanderburgh; see THIRD_PARTY.md). Written for this project.
 *
 * A hook replaces the first two instructions at a site with a jump to a trampoline of ours. Before it does, the CRC-32
 * of those 8 bytes must be the value this project recorded for the site (so a wrong address or another build is never
 * hooked) and neither instruction may use the program counter (they are moved to run elsewhere).
 * SPDX-License-Identifier: MIT */
#include "hook.h"

#define POOL_WORDS 1024u                    /* 64 trampolines of 16 words */
static u32 pool[POOL_WORDS] __attribute__((aligned(4096)));
static u32 pool_used;
static int pool_ready;

static int movable(u32 w)
{
    if ((w & 0x0F7F0000u) == 0x051F0000u) return 0;                       /* ldr/str rX, [pc, #...] */
    if ((w & 0x0E000000u) == 0x0A000000u) return 0;                       /* b / bl */
    if ((w & 0x0C000000u) == 0 && (w & 0x000F0000u) == 0x000F0000u) return 0;   /* data processing on pc */
    if ((w & 0x0000F000u) == 0x0000F000u && (w & 0x0C000000u) == 0) return 0;   /* data processing into pc */
    if ((w & 0x0C10F000u) == 0x0410F000u) return 0;                       /* ldr pc, ... */
    if ((w & 0x0E108000u) == 0x08108000u) return 0;                       /* ldm/pop with pc */
    return 1;
}

int hook_check(u32 addr, u32 crc)
{
    const u32 *p = (const u32 *)(unsigned long)addr;
    return addr && crc32(p, 8) == crc && movable(p[0]) && movable(p[1]);
}

static u32 *site_ok(u32 addr, u32 crc)
{
    u32 *p = (u32 *)(unsigned long)addr;
    if (!hook_check(addr, crc)) return 0;
    if (pool_used + 16u > POOL_WORDS) return 0;
    if (!pool_ready) {
        if (sys_mprotect(pool, sizeof pool, PROT_RWX)) return 0;
        pool_ready = 1;
    }
    if (sys_mprotect((void *)(unsigned long)(addr & ~0xfffu), 0x2000, PROT_RWX)) return 0;
    return p;
}

static void arm(u32 *p, u32 *t)
{
    sys_cacheflush(t, t + 16);
    p[1] = (u32)(unsigned long)t;
    p[0] = 0xe51ff004u;                     /* ldr pc, [pc, #-4]: on to the word after it */
    sys_cacheflush(p, p + 2);
}

int hook_veto(u32 addr, u32 crc, veto_fn fn, int keep_r0)
{
    u32 *p = site_ok(addr, crc), *t;
    if (!p) return 0;
    t = pool + pool_used;
    t[0] = 0xe92d500fu;                     /* push {r0-r3, ip, lr} */
    t[1] = 0xe1a0000du;                     /* mov r0, sp: our routine gets the saved registers */
    t[2] = 0xe1a00000u;                     /* nop */
    t[3] = 0xe59fc020u;                     /* ldr ip, [pc, #32] -> t[13] */
    t[4] = 0xe12fff3cu;                     /* blx ip */
    t[5] = 0xe3500000u;                     /* cmp r0, #0 */
    t[6] = 0xe8bd500fu;                     /* pop {r0-r3, ip, lr} (the flags survive) */
    t[7] = keep_r0 ? 0xe1a00000u            /* nop: answer r0 as our routine left it in regs[0] */
                   : 0x13a00000u;           /* movne r0, #0 */
    t[8] = 0x112fff1eu;                     /* bxne lr: answered, back to the caller */
    t[9] = p[0];                            /* otherwise the two moved instructions ... */
    t[10] = p[1];
    t[11] = 0xe59ff004u;                    /* ... and on into the function: ldr pc, [pc, #4] -> t[14] */
    t[12] = 0u;
    t[13] = (u32)(unsigned long)fn;
    t[14] = addr + 8u;
    t[15] = 0u;
    pool_used += 16u;
    arm(p, t);
    return 1;
}

int hook_watch(u32 addr, u32 crc, watch_fn fn)
{
    u32 *p = site_ok(addr, crc), *t;
    if (!p) return 0;
    t = pool + pool_used;
    t[0] = 0xe92d5fffu;                     /* push {r0-r12, lr} */
    t[1] = 0xe10f4000u;                     /* mrs r4, apsr */
    t[2] = 0xe1a0500du;                     /* mov r5, sp */
    t[3] = 0xe3cdd007u;                     /* bic sp, sp, #7 (8-byte aligned for the call) */
    t[4] = 0xe1a00005u;                     /* mov r0, r5: the saved registers */
    t[5] = 0xe59fc01cu;                     /* ldr ip, [pc, #28] -> t[14] */
    t[6] = 0xe12fff3cu;                     /* blx ip (r4, r5 are kept by the call) */
    t[7] = 0xe1a0d005u;                     /* mov sp, r5 */
    t[8] = 0xe128f004u;                     /* msr apsr_nzcvq, r4: the flags back */
    t[9] = 0xe8bd5fffu;                     /* pop {r0-r12, lr} */
    t[10] = p[0];
    t[11] = p[1];
    t[12] = 0xe51ff004u;                    /* ldr pc, [pc, #-4] -> t[13] */
    t[13] = addr + 8u;
    t[14] = (u32)(unsigned long)fn;
    t[15] = 0u;
    pool_used += 16u;
    arm(p, t);
    return 1;
}
