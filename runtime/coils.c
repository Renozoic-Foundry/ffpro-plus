/* ffpro-plus runtime: driving the post (node 8 output 8) and the magnet (node 9 output 0).
 *
 * A Pro has no coil record on either output, so the game never sends them anything: they are "spare". A command goes
 * to the board through the game's own node-bus fire routine as one bounded command (pulse, then an optional hold),
 * which the board ends by itself when its time is up, so a command can never stay on because of us.
 *
 * The limits (the same as the Pinball Asset Decryptor's spare outputs, MIT; see THIRD_PARTY.md):
 *   only in a game (not attract, not tilted); powers 1..255; pulse 1..1000 ms; one command at most 5000 ms;
 *   per output at most 50 commands and at most 5000 ms on in any 10 s. Off at the end of every ball, a tilt and the
 *   end of the game. The post's command is 64 + 2000 ms, a magnet pulse at most 300 ms.
 * The service menu's TEST FIRE rows (menu.c) are the one exception to "only in a game": coil_test fires only when NO
 * game is being played, with the same powers, times and limits.
 * SPDX-License-Identifier: MIT */
#include "ffpro.h"

#define PULSE_MAX 1000u
#define CMD_MAX 5000u
#define WINDOW 10000u
#define ON_MAX 5000u
#define RING 50u

struct out {
    u32 node, out, spare, live, until, next;
    u32 at[RING], ms[RING];
};
static struct out outs[2] = { { .node = POST_NODE, .out = POST_OUT }, { .node = MAG_NODE, .out = MAG_OUT } };
static int checked;

/* An output is spare when the game has a coil record on its board and none on the output itself. */
void coils_check(void)
{
    const u8 *tab = *(const u8 *const *)(unsigned long)DATA_COIL_TABLE;
    u32 n = *(const u32 *)(unsigned long)DATA_COIL_COUNT, i, k;
    u32 board[2] = { 0, 0 }, taken[2] = { 0, 0 };
    if (!tab || n == 0 || n > 512) { say("coils: the game's coil table is not there (%u records): no outputs", n); checked = 1; return; }
    for (i = 0; i < n; i++) {
        const u8 *r = tab + i * COIL_REC_SIZE;
        u32 node = r[COIL_REC_NODE], coil = *(const u16 *)(r + COIL_REC_COIL);
        for (k = 0; k < 2; k++)
            if (node == outs[k].node) {
                board[k] = 1;
                if (coil == outs[k].out) taken[k] = 1;
            }
    }
    for (k = 0; k < 2; k++) {
        outs[k].spare = board[k] && !taken[k];
        say("coils: output %u:%u is %s", outs[k].node, outs[k].out,
            outs[k].spare ? "spare (ours to drive)" : taken[k] ? "the game's own: NOT driven" : "on no board the game has: NOT driven");
    }
    checked = 1;
}

static struct out *find(u32 node, u32 out)
{
    u32 k;
    for (k = 0; k < 2; k++)
        if (outs[k].node == node && outs[k].out == out) return &outs[k];
    return 0;
}

int coil_spare(u32 node, u32 out)
{
    struct out *o = find(node, out);
    return o && o->spare;
}

static const char *refusal(struct out *o, u32 pp, u32 pms, u32 hp, u32 hms, u32 now, int test)
{
    u32 i, on = 0, recent = 0;
    if (!checked || !o || !o->spare) return "not a spare output here";
    if (!test && !in_game()) return "no game is being played (attract or a tilt)";
    if (test && in_game()) return "a game is being played (a test fires only outside a game)";
    if (!pp || pp > 255 || hp > 255) return "a power is out of 1..255";
    if (!pms || pms > PULSE_MAX) return "the pulse is out of 1..1000 ms";
    if (pms + (hp ? hms : 0) > CMD_MAX) return "one command is longer than 5000 ms";
    for (i = 0; i < RING; i++) {
        if (!o->at[i] || now - o->at[i] >= WINDOW) continue;
        recent++;
        on += o->ms[i];
    }
    if (recent >= RING) return "50 commands in the last 10 s already";
    if (on + pms + (hp ? hms : 0) > ON_MAX) return "it would be on more than 5 s of the last 10 s";
    return 0;
}

static int drive(u32 node, u32 out, u32 pp, u32 pms, u32 hp, u32 hms, const char *what, int test)
{
    struct { u8 coil, pulse_pwr; u16 pulse_ms; u8 hold_pwr, pad; u16 hold_ms, x; } spec;
    struct out *o = find(node, out);
    u32 now = ms_now() | 1u, prev;
    const char *why;
    if (!hp) hms = 0;
    why = refusal(o, pp, pms, hp, hms, now, test);
    if (why) { say("%s: REFUSED on %u:%u - %s", what, node, out, why); return 0; }
    prev = (o->next + RING - 1) % RING;
    if (o->until > now && o->at[prev]) o->ms[prev] = now - o->at[prev];   /* replaced: it was on until now */
    spec.coil = (u8)out;
    spec.pulse_pwr = (u8)pp;
    spec.pulse_ms = (u16)pms;
    spec.hold_pwr = (u8)hp;
    spec.pad = 0;
    spec.hold_ms = (u16)hms;
    spec.x = 0;
    ((u32 (*)(u32, const void *))(unsigned long)FN_COIL_FIRE)(node, &spec);
    o->at[o->next] = now;
    o->ms[o->next] = pms + hms;
    o->next = (o->next + 1) % RING;
    o->until = now + pms + hms;
    o->live = 1;
    say("%s: fired %u:%u, %u/255 for %u ms then %u/255 for %u ms", what, node, out, pp, pms, hp, hms);
    return 1;
}

int coil_drive(u32 node, u32 out, u32 pp, u32 pms, u32 hp, u32 hms, const char *what)
{
    return drive(node, out, pp, pms, hp, hms, what, 0);
}

int coil_test(u32 node, u32 out, u32 pp, u32 pms, u32 hp, u32 hms, const char *what)
{
    if (!checked) coils_check();                       /* stock Pro mode: the tick never checked them */
    return drive(node, out, pp, pms, hp, hms, what, 1);
}

void coils_all_off(const char *why)
{
    u32 k, now = ms_now();
    for (k = 0; k < 2; k++) {
        struct out *o = &outs[k];
        if (!o->live) continue;
        ((u32 (*)(u32, u32))(unsigned long)FN_COIL_OFF)(o->node, o->out);
        if (o->until > now) {
            u32 prev = (o->next + RING - 1) % RING;
            o->ms[prev] = now - o->at[prev];
            say("coils: %u:%u OFF - %s", o->node, o->out, why);
        }
        o->until = 0;
        o->live = 0;
    }
}
