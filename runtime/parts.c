/* ffpro-plus runtime: the Premium/LE Overdrive post and Overlord magnet behaviour on a Pro (1.05.0, 1.06.0).
 *
 * What the Premium/LE does, and so what this does (found by reading the LE 1.05.0 and Pro 1.05.0 programs side by
 * side, then the 1.06.0 ones against them, and tested in an emulator and on a machine fitted with the LE parts):
 *
 * OVERDRIVE POST. When the left outlane's Overdrive save is lit and a ball rolls down the left outlane, the Pro serves
 * a new ball (its "Overdrive save"). The LE instead fires the up-post under the outlane for 2 s and opens a 5 s window
 * for the player to bounce the ball back into play and hit a "recovery" shot, and if the post cannot be used it falls
 * back to the Pro's way. So the hook at the Pro's left outlane handler runs the LE's post branch with the Pro's own
 * routines and returns into the Pro's handler at the matching place. Two more parts of the LE's window behaviour:
 * the left flipper during the window does not launch a ball (on the Pro it does, because its save served one), and
 * the LE's recovery shots give the Overdrive recovery award.
 *
 * OVERLORD MAGNET. The Pro's Overlord routines keep every light show and every pause of the LE's, minus the magnet
 * pulses. The LE starts magnet patterns at 20 places: 19 tied to a light show (each started from exactly one place in
 * both programs), 2 of those before their show, and 1 in the Overlord rule (three spots in its shot handler). While a
 * pattern runs, the LE's Overlord ignores hits (it waits for the pattern's process, LE_MAGNET_PROCESS, which the Pro still asks
 * about but never runs): without that, the magnet moving a captured ball counts as more hits.
 * SPDX-License-Identifier: MIT */
#include "ffpro.h"

#define call0(a) ((u32 (*)(void))(unsigned long)(a))()

/* ======== the Overdrive post ======================================================================================= */
#define POST_PULSE_PWR 255u              /* the LE's post command: 255 for 64 ms, then 64 for 2000 ms */
#define POST_PULSE_MS 64u
#define POST_HOLD_PWR 64u
#define POST_HOLD_MS 2000u

static u32 saves, served_back, plain, recoveries, launches_held;

static int in_multiball(void)
{
    u32 obj = call0(FN_GETTER);
    u32 fn = *(const u32 *)(unsigned long)(*(const u32 *)(unsigned long)obj + 0xc8u);
    return ((int (*)(u32))(unsigned long)fn)(obj) != 0;
}

static int post_veto(u32 *regs)
{
    u32 a, b;
    if (regs[5] != AT_LEFT_OUTLANE) return 0;          /* every other caller: the getter as written */
    if (!set.post_on) { say("post: Overdrive save at the left outlane, the post is switched off: the Pro's own save"); return 0; }
    a = call0(FN_SAVING_A);
    b = call0(FN_SAVING_B);
    if (b) {                                           /* the LE: no post while a ball is being served */
        if (a) {
            plain++;
            say("post: Overdrive at the left outlane, no post (a=%u b=%u): the handler's plain path", a, b);
            regs[5] = GO_PLAIN;
            return 1;
        }
        ((u32 (*)(u32, u32, u32, u32, u32, u32))(unsigned long)FN_SERVE)(0, 0, 0, SERVE_KIND_SAVE, 0, 0);
        served_back++;
        say("post: Overdrive at the left outlane, no post (a=%u b=%u): served back as the LE does", a, b);
        regs[5] = GO_SERVED;
        return 1;
    }
    if (!coil_drive(POST_NODE, POST_OUT, POST_PULSE_PWR, POST_PULSE_MS, POST_HOLD_PWR, POST_HOLD_MS, "post")) {
        say("post: not fired: the Pro's own Overdrive save instead");
        return 0;
    }
    saves++;
    if (set.comp_secs) {
        if (!in_multiball())
            ((u32 (*)(u32, u32, u32))(unsigned long)FN_BALL_SAVE)(5, set.comp_secs * GAME_TICKS_PER_S, 0x7d);
        else if (set.comp_mball)
            ((u32 (*)(u32, u32, u32, u32, u32, u32))(unsigned long)FN_SERVE)(0, 0, set.comp_secs * GAME_TICKS_PER_S, 0x7d, 0, 0);
    }
    ((u32 (*)(u32, u32, u32, u32, u32))(unsigned long)FN_EFFECT)(EFFECT_OVERDRIVE, 7, 0, 0, 7500);
    ((void (*)(u32, u32, u32, u32))(unsigned long)FN_TIMER_SET)(TIMER_OVERDRIVE, OVERDRIVE_TICKS, 0, 0);
    say("post: Overdrive save %u by the post (a=%u)", saves, a);
    regs[5] = GO_POST_DONE;
    return 1;
}

static int outlanes_flip_veto(u32 *regs)
{
    if (!set.post_on) return 0;                         /* post off: the Pro's own (as the LE with the post disabled) */
    if (((u32 (*)(u32))(unsigned long)FN_TIMER_GET)(TIMER_OVERDRIVE) && (regs[1] & 1u))
        say("post: left flipper in the Overdrive window: no launch (%u)", ++launches_held);
    return 1;
}

static int outlanes_shot_veto(u32 *regs)
{
    u32 obj = regs[0], lo = regs[2], hi = regs[3];
    const u32 *mask;
    if (!set.post_on) return 0;
    mask = (const u32 *)(unsigned long)(obj + call0(FN_PLAYER) * 8u + 0x30u);
    if ((lo & mask[0]) | (hi & mask[1])) return 0;     /* the rule's own shot: the Pro's handler as written */
    if (in_multiball() || !((u32 (*)(u32))(unsigned long)FN_TIMER_GET)(TIMER_OVERDRIVE) || !(lo & LE_RECOVERY_SHOTS))
        return 0;
    ((void (*)(u32))(unsigned long)FN_RECOVERY)(obj);
    recoveries++;
    if (set.comp_secs) ((void (*)(void))(unsigned long)FN_END_BALL_SAVE)();
    say("post: Overdrive recovery shot %u (shot bits 0x%08x:%08x)%s", recoveries, hi, lo,
        set.comp_secs ? ", the compensation ball save ended" : "");
    return 0;                                          /* the Pro's handler goes on (not its shot: it returns) */
}

int post_test(void)                                    /* the service menu's TEST FIRE OUTLANE UP POST */
{
    return coil_test(POST_NODE, POST_OUT, POST_PULSE_PWR, POST_PULSE_MS, POST_HOLD_PWR, POST_HOLD_MS, "test: the post");
}

void post_install(void)
{
    say("post: left outlane hook %s; flipper in the window %s; recovery shot %s",
        hook_veto(SITE_GETTER, post_veto, 0) ? "installed" : "NOT INSTALLED",
        hook_veto(SITE_OUTLANES_FLIP, outlanes_flip_veto, 0) ? "installed" : "NOT INSTALLED",
        hook_veto(SITE_OUTLANES_SHOT, outlanes_shot_veto, 0) ? "installed" : "NOT INSTALLED");
}

/* ======== the Overlord magnet ====================================================================================== */
/* The LE's patterns (game ticks; 62 to the second). Each step: wait, then one pulse at full power. */
#define TICK_MS(t) ((u32)(t) * 1000u / GAME_TICKS_PER_S)
struct step { u16 after_ticks; u8 power; u16 ms; };
static const struct step P0[] = { {0, 255, 128}, {15, 255, 96}, {17, 0, 0} };
static const struct step P5[] = { {0, 255, 300}, {25, 255, 128}, {15, 255, 128}, {15, 255, 128}, {30, 0, 0} };
static const struct { const struct step *s; u32 n; } PAT[8] = { [0] = { P0, 3 }, [5] = { P5, 5 }, [7] = { P5, 5 } };

/* light show id -> the LE's pattern and its delay after the show starts */
struct trig { u16 after_ticks; u8 pattern; };          /* the show ids: G->magnet_shows, in this order */
static const struct trig SHOWS[MAGNET_SHOWS] = {
    /* 1.05.0's ids: 0x86, 0x87, 0x8b, 0x8c, 0x8e, 0x98, 0x99, 0x9b, 0x9c, 0x9d */
    {0, 5}, {0, 5}, {0, 5}, {0, 5}, {0, 5}, {0, 5}, {0, 5}, {0, 5}, {0, 5}, {0, 5},
    /* 0x7f, 0x9a, 0x8d */
    {103, 7}, {191, 5}, {128, 5},
    /* 0x8f three times, 0x82 three times */
    {0, 5}, {35, 5}, {105, 5}, {0, 5}, {35, 5}, {105, 5},
};

static struct { u32 due; u8 pattern, used; u16 why; } waiting[8];
static struct { int on; u8 pattern; u32 step, next; u16 why; } run;
static u32 started, dropped, held;

static void ask(u32 pattern, u32 after_ticks, u32 why)
{
    u32 i;
    if (!set.magnet_on) return;
    for (i = 0; i < 8; i++)
        if (!waiting[i].used) {
            waiting[i].used = 1;
            waiting[i].pattern = (u8)pattern;
            waiting[i].due = ms_now() + TICK_MS(after_ticks);
            waiting[i].why = (u16)why;
            return;
        }
    say("magnet: pattern %u for 0x%x dropped: eight waiting already", pattern, why);
}

void magnet_clear(const char *why)
{
    u32 i, n = 0;
    for (i = 0; i < 8; i++) n += waiting[i].used, waiting[i].used = 0;
    if (run.on || n) say("magnet: %s: %s%u waiting dropped", why, run.on ? "the running pattern ended, " : "", n);
    run.on = 0;
}

void magnet_tick(void)
{
    u32 now = ms_now(), i;
    for (i = 0; i < 8; i++) {
        if (!waiting[i].used || (int)(now - waiting[i].due) < 0) continue;
        waiting[i].used = 0;
        if (run.on) {                                  /* the LE: one pattern at a time; this ask is dropped */
            dropped++;
            say("magnet: pattern %u for 0x%x dropped (pattern %u still running)", waiting[i].pattern, waiting[i].why,
                run.pattern);
            continue;
        }
        run.on = 1;
        run.pattern = waiting[i].pattern;
        run.step = 0;
        run.next = now;
        run.why = waiting[i].why;
        started++;
        say("magnet: pattern %u for 0x%x (start %u)", run.pattern, run.why, started);
    }
    while (run.on && (int)(now - run.next) >= 0) {
        const struct step *st;
        if (run.step >= PAT[run.pattern].n) { run.on = 0; break; }
        st = &PAT[run.pattern].s[run.step++];
        if (st->power) coil_drive(MAG_NODE, MAG_OUT, st->power, st->ms, 0, 0, "magnet");
        if (run.step >= PAT[run.pattern].n) { run.on = 0; break; }
        run.next += TICK_MS(PAT[run.pattern].s[run.step].after_ticks);
    }
    if (!run.on && held) {
        say("magnet: pattern %u for 0x%x done; the Overlord asked %u time(s) while it ran (held off, as the LE)",
            run.pattern, run.why, held);
        held = 0;
    }
}

/* While our pattern runs, "does process 0x135 exist" answers yes, as on the LE. */
static int proc_exists_veto(u32 *regs)
{
    if (regs[0] != LE_MAGNET_PROCESS || !run.on) return 0;
    held++;
    regs[0] = 1;
    return 1;
}

static int show_veto(u32 *regs)                        /* never refuses: the show starts as the game asked */
{
    u32 i;
    for (i = 0; i < MAGNET_SHOWS; i++)
        if (G->magnet_shows[i] == regs[0]) ask(SHOWS[i].pattern, SHOWS[i].after_ticks, regs[0]);
    return 0;
}

static int mech80_veto(u32 *regs) { (void)regs; ask(5, 0, 0x80); return 0; }
static int mech81_veto(u32 *regs) { (void)regs; ask(5, 0, 0x81); return 0; }

static void rule_1(const u32 *regs)                    /* stage 1: only a shot with bit 0x200000 */
{
    if (regs[4] & 0x200000u) { say("magnet: Overlord rule, stage 1 (shot 0x%08x:%08x)", regs[5], regs[4]); ask(0, 0, 0x101); }
}
static void rule_2(const u32 *regs) { say("magnet: Overlord rule, stage 3 (shot 0x%08x:%08x)", regs[5], regs[4]); ask(0, 0, 0x102); }
static void rule_3(const u32 *regs) { say("magnet: Overlord rule, site 3 (shot 0x%08x:%08x)", regs[5], regs[4]); ask(0, 0, 0x103); }

int magnet_test(void)                                  /* the service menu's TEST FIRE OVERLORD MAGNET */
{
    return coil_test(MAG_NODE, MAG_OUT, P0[0].power, P0[0].ms, 0, 0, "test: the magnet");   /* pattern 0's first pulse */
}

void magnet_install(void)
{
    say("magnet: light shows %s; mechanism 0x80 %s, 0x81 %s; the Overlord waits for the magnet %s",
        hook_veto(SITE_SHOW_START, show_veto, 0) ? "hooked" : "NOT HOOKED",
        hook_veto(SITE_MECH_80, mech80_veto, 0) ? "hooked" : "NOT HOOKED",
        hook_veto(SITE_MECH_81, mech81_veto, 0) ? "hooked" : "NOT HOOKED",
        hook_veto(SITE_PROC_EXISTS, proc_exists_veto, 1) ? "hooked" : "NOT HOOKED");
    say("magnet: Overlord rule spots 1 %s, 2 %s, 3 %s",
        hook_watch(SITE_RULE_1, rule_1) ? "watched" : "NOT WATCHED",
        hook_watch(SITE_RULE_2, rule_2) ? "watched" : "NOT WATCHED",
        hook_watch(SITE_RULE_3, rule_3) ? "watched" : "NOT WATCHED");
}
