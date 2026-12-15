/* A stand-in "game" for the runtime tests (written for this project; it holds nothing of Stern's).
 *
 *   stand_in <library> [sites file]
 *
 * It maps memory where the Foo Fighters Pro program's code sits (0x80000-0x700000), fills it with a pattern, writes
 * the words listed in the sites file ("address word0 word1" per line, hex), loads the library with dlopen (which runs
 * its start-up code) and prints every word that changed. The test builds it twice: once with the game's build id and
 * once with another, and runs it under qemu-arm.
 * SPDX-License-Identifier: MIT */
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>

#ifndef MAP_FIXED_NOREPLACE
#define MAP_FIXED_NOREPLACE 0x100000
#endif

#define LO 0x00080000u
#define HI 0x00700000u
#define FILL 0xe7f000f0u /* a permanently undefined instruction */

int main(int argc, char **argv)
{
    uint32_t *code, *copy, n = (HI - LO) / 4, i, changed = 0;
    void *lib;
    if (argc < 2) { fprintf(stderr, "usage: stand_in <library> [sites file]\n"); return 2; }
    code = mmap((void *)LO, HI - LO, PROT_READ | PROT_WRITE | PROT_EXEC,
                MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (code != (uint32_t *)LO) { printf("map failed\n"); return 2; }
    for (i = 0; i < n; i++) code[i] = FILL;
    if (argc > 2) {
        FILE *f = fopen(argv[2], "r");
        unsigned long a, w0, w1;
        if (!f) { printf("no sites file\n"); return 2; }
        while (fscanf(f, "%lx %lx %lx", &a, &w0, &w1) == 3) {
            if (a < LO || a + 8 > HI || (a & 3)) { printf("site 0x%lx outside the map\n", a); return 2; }
            code[(a - LO) / 4] = (uint32_t)w0;
            code[(a - LO) / 4 + 1] = (uint32_t)w1;
        }
        fclose(f);
    }
    copy = malloc(HI - LO);
    if (!copy) return 2;
    memcpy(copy, code, HI - LO);
    lib = dlopen(argv[1], RTLD_NOW);
    if (!lib) { printf("dlopen failed: %s\n", dlerror()); return 3; }
    for (i = 0; i < n; i++)
        if (code[i] != copy[i]) {
            if (changed < 64) printf("changed 0x%08x %08x %08x\n", LO + i * 4, copy[i], code[i]);
            changed++;
        }
    printf("words changed: %u\n", changed);
    return 0;
}
