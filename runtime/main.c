/* ffpro-plus runtime: start-up, settings, the tick and the game's events.
 *
 * Loaded into the game process only (the patched start-up script sets LD_PRELOAD on the game's command). Even so it
 * first proves it is in Foo Fighters Pro 1.05.0: the running program's GNU build id must be the one in game.h. In any
 * other process or build it does nothing at all, not even open its log.
 *
 * STOCK PRO MODE (a service menu row) is read once, here at start-up. When it is on, only the service menu is hooked,
 * and the game plays and reports to Insider Connected as a stock Pro. A change to the row takes effect at the next
 * start-up, so a session is either all stock or all modified, and a modified game is never reported.
 * SPDX-License-Identifier: MIT */
#include "ffpro.h"

struct settings set = { 0, 0, 1, 1, 0, 0, 0, 0 };      /* the LE's factory values: post on, magnet on, 0 s, no; not stock */
static u32 ticks;
static int was_in_game;

int in_game(void)
{
    u8 player = *(volatile const u8 *)(unsigned long)DATA_CUR_PLAYER;
    u16 mask = *(volatile const u16 *)(unsigned long)DATA_MODE_MASK;
    return player >= 1 && player <= 4 && !(mask & MODE_MASK_BUSY);
}

/* ---- is this the program we know? ------------------------------------------------------------------------------ */
static int our_program(void)
{
    u8 h[0x400];
    long fd = sys_open("/proc/self/exe", O_RDONLY, 0), n;
    u32 phoff, phnum, i;
    if (fd < 0) return 0;
    n = sys_read((int)fd, h, sizeof h);
    sys_close((int)fd);
    if (n < 0x40 || memcmp(h, "\177ELF\1\1", 6) || *(u16 *)(h + 18) != 40) return 0;
    phoff = *(u32 *)(h + 28);
    phnum = *(u16 *)(h + 44);
    for (i = 0; i < phnum && phoff + (i + 1) * 32 <= (u32)n; i++) {
        const u8 *ph = h + phoff + i * 32;
        u32 off = *(const u32 *)(ph + 4), sz = *(const u32 *)(ph + 16), o;
        if (*(const u32 *)ph != 4 /* PT_NOTE */ || off + sz > (u32)n) continue;
        for (o = off; o + 12 <= off + sz;) {
            u32 nsz = *(const u32 *)(h + o), dsz = *(const u32 *)(h + o + 4), type = *(const u32 *)(h + o + 8);
            u32 desc = o + 12 + ((nsz + 3) & ~3u);
            if (type == 3 && nsz == 4 && !memcmp(h + o + 12, "GNU", 4) && dsz == 20 && desc + 20 <= off + sz)
                return !memcmp(h + desc, GAME_BUILD_ID, 20);
            o = desc + ((dsz + 3) & ~3u);
        }
    }
    return 0;
}

/* ---- settings: "name value" lines ----------------------------------------------------------------------------- */
static void read_settings(const char *path, int installed)
{
    char buf[512];
    const char *p, *v;
    if (read_file(path, buf, sizeof buf) < 0) { say("settings: %s not there: %s", path, installed ? "nothing installed" : "the LE's factory values"); return; }
    for (p = buf; *p;) {
        u32 x = 0, *to = 0;
        if (installed && (v = str_word(p, "post "))) to = &set.post_installed;
        else if (installed && (v = str_word(p, "magnet "))) to = &set.magnet_installed;
        else if (!installed && (v = str_word(p, "post_on "))) to = &set.post_on;
        else if (!installed && (v = str_word(p, "magnet_on "))) to = &set.magnet_on;
        else if (!installed && (v = str_word(p, "comp_secs "))) to = &set.comp_secs;
        else if (!installed && (v = str_word(p, "comp_mball "))) to = &set.comp_mball;
        else if (!installed && (v = str_word(p, "stock "))) to = &set.stock;
        if (to) {
            for (; *v >= '0' && *v <= '9'; v++) x = x * 10u + (u32)(*v - '0');
            *to = x;
        }
        while (*p && *p != '\n') p++;
        if (*p) p++;
    }
    if (set.comp_secs > 15) set.comp_secs = 15;
    set.stock = set.stock ? 1u : 0u;
}

/* ---- the game's periodic service and its events ---------------------------------------------------------------- */
static int tick_veto(u32 *regs)
{
    int now_in;
    (void)regs;
    if (set.stock_running) { ticks++; return 0; }      /* stock mode: only counted (the menu's reset needs to know) */
    if (!ticks++) coils_check();                      /* the game's tables exist by its first service */
    now_in = in_game();
    if (!now_in && was_in_game) {                      /* attract, a tilt, the end of the game */
        coils_all_off("not in a game");
        magnet_clear("not in a game");
    }
    was_in_game = now_in;
    if (now_in && set.magnet_installed) magnet_tick();
    return 0;
}

u32 service_ticks(void) { return ticks; }

static int dispatch_veto(u32 *regs)
{
    u32 id = regs[0];
    if (id == EVENT_BALL_END || id == EVENT_TILT || id == EVENT_GAME_OVER) {
        const char *why = id == EVENT_BALL_END ? "the ball ended" : id == EVENT_TILT ? "a tilt" : "the game ended";
        coils_all_off(why);
        magnet_clear(why);
    }
    return 0;
}

__attribute__((constructor)) static void ffpro_start(void)
{
    if (!our_program()) return;                        /* another program, or another build: stay out of the way */
    log_open(LOG_PATH);
    say("ffpro-plus %s in %s", VERSION, GAME_NAME);
    read_settings(CFG_PATH, 1);
    read_settings(SETTINGS_PATH, 0);
    say("installed: post %s, magnet %s; settings: post %s, magnet %s, compensation ball save %u s%s, stock Pro mode %s",
        set.post_installed ? "yes" : "no", set.magnet_installed ? "yes" : "no", set.post_on ? "on" : "OFF",
        set.magnet_on ? "on" : "OFF", set.comp_secs, set.comp_mball ? " (in multiball too)" : "",
        set.stock ? "ON" : "off");
    if (!set.post_installed && !set.magnet_installed) { say("nothing installed: nothing hooked"); return; }
    set.stock_running = set.stock;
    if (set.stock_running) {
        /* STOCK PRO MODE, read once here: the whole session is stock, so no game is ever part modified. Only what
         * the service menu needs is hooked, so the operator can switch back: no Insider gate, no post, no magnet. */
        say("STOCK PRO MODE: the post and magnet code and the Insider Connected block are not installed; the game "
            "plays and reports as a stock Pro; only the service menu rows are hooked");
        say("tick: %s", hook_veto(SITE_TICK, tick_veto, 0) ? "counted only"
                                                           : "NOT HOOKED (RESET FACTORY SETTINGS will not reset our rows)");
        menu_install();
        return;
    }
    if (!insider_install()) { say("insider: the gate could not be installed: NOTHING is hooked, the game runs stock"); return; }
    say("insider: game sessions, high scores, game events and the achievement query are kept off Insider Connected");
    if (!hook_veto(SITE_TICK, tick_veto, 0)) { say("tick: NOT HOOKED: nothing else is hooked either"); return; }
    say("events: %s", hook_veto(SITE_DISPATCH, dispatch_veto, 0) ? "hooked" : "NOT HOOKED (outputs still go off out of a game)");
    if (set.post_installed) post_install();
    if (set.magnet_installed) magnet_install();
    menu_install();                                    /* at least one part is installed (checked above) */
}
