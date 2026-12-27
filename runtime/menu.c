/* ffpro-plus runtime: the operator's settings in the service menu, at the end of Feature Adjustments.
 *
 * The Premium/LE has these as feature adjustments: DISABLE OUTLANE UP POST, OVERDRIVE COMPENSATION BALL SAVE TIME,
 * OVERDRIVE COMP. BALL SAVE IN MBALL and DISABLE OVERLORD MAGNET (factory values: no, 0 s, no, no). The Pro has none
 * of them, and the numbers the LE gives them are other settings on the Pro. So the rows here are numbered after the
 * Pro's own last adjustment (252): 253 and up, all of them on every patched card, in this order:
 *     #93 DISABLE OUTLANE UP POST, #94 OVERDRIVE COMPENSATION BALL SAVE TIME, #95 OVERDRIVE COMP. BALL SAVE IN MBALL,
 *     #96 DISABLE OVERLORD MAGNET (the LE's four);
 *     #97 STOCK PRO MODE (AFTER RESTART), ours alone (the LE has no such setting). Its value is kept at once but read
 *         only at start-up (main.c), so a session is never part stock, part modified;
 *     #98 TEST FIRE OUTLANE UP POST, #99 TEST FIRE OVERLORD MAGNET: set to YES, outside a game, to fire the part once
 *         (the post: the LE's 2 s command; the magnet: one pulse). They always read NO and are never saved. A Pro has
 *         no coil record for either output, so the service menu's own coil tests can't list them.
 * Each row's factory value (RESET FACTORY SETTINGS, and the value a new patch starts with) is this card's own, chosen
 * when it was patched (main.c).
 *
 * How the game keeps its adjustments (read from the Pro 1.05.0 program; the same in 1.06.0): a fixed table of 44-byte records, one per
 * adjustment number, a count, and the values in its non-volatile memory, saved to the card as a map keyed by each
 * caption. If that table or its count changed, the game would rebuild and migrate the operator's whole map at the next
 * start, and a mistake there stops the game at boot. So this file changes NONE of it: not the table, not either copy
 * of the count, not the read-only data, not the non-volatile values. Our records, captions and values live in
 * this library, our numbers stay outside the game's count, and the values are kept in our own small file
 * (SETTINGS_PATH, the same "name value" lines main.c reads at start). Everything in the game that walks all its
 * adjustments (the map it saves, its validity check, its reports) never sees ours, so nothing of the operator's is
 * ever migrated, whether the patch is installed, removed, or a dual card switches between its entries.
 *
 * The hooks (each is at a function's first instruction; each lets every other number or registry through at once):
 *   registry lookup   The menu finds an adjustment's record by asking a generic "element <n> of registry <r>"
 *                     routine, used by every registry in the game (hot: the check is two compares). For the
 *                     adjustment registry and one of our numbers it answers our record.
 *   value             "the value of adjustment <n>": ours answers our value.
 *   factory value     "the factory value of adjustment <n>": ours answers the card's factory value.
 *   set               "adjustment <n> := <v>" (the menu's edit): ours checks the range, keeps the value, applies it
 *                     to the running parts and rewrites our file. The game's own announcements of a change are not
 *                     sent for ours (no part of the game listens for our numbers).
 *   reset all         RESET FACTORY SETTINGS calls it: ours go back to the card's factory values as well, and the
 *                     game's own reset runs as written. The game also calls it while it starts on a new or migrated
 *                     memory; before its first periodic service ours are left alone (they are not in that memory).
 *   Feature page      The menu's Feature Adjustments entry opens the generic adjustment page with the range
 *                     154..245. Ours opens the same page with a list instead: 154..245 and then our numbers. The page
 *                     takes either form (another page of the game's uses a list); every row is drawn and edited
 *                     through the lookup, value, factory value and set routines above, its minimum, maximum, step and
 *                     display type come from the record, and its caption from the record's language captions.
 * Read from the program, not run yet: for our numbers the page's per-row "may this row be shown" questions (the
 * game's handlers each name a few of its own numbers and answer yes to the rest; the built-in check answers yes for
 * every number above 122) all say yes.
 * SPDX-License-Identifier: MIT */
#include "ffpro.h"

struct adj_record {                     /* the game's 44-byte adjustment record */
    u32 *live;                          /* the value: u32, then a check byte (~ the sum of its 4 bytes) */
    u32 factory, min, max, step, shown_step;
    const char *caption;
    const char *const *captions;        /* one caption per menu language (5), then 0 */
    const char *help;
    u16 type, pad;
    u32 flags;
};
typedef char record_is_44_bytes[sizeof(struct adj_record) == 44 ? 1 : -1];

enum row_kind { ROW_POST_OFF, ROW_COMP_SECS, ROW_COMP_MBALL, ROW_MAGNET_OFF, ROW_STOCK, ROW_TEST_POST, ROW_TEST_MAGNET };
#define MAX_ROWS 7u

#define CAP_POST "DISABLE OUTLANE UP POST"
#define CAP_SECS "OVERDRIVE COMPENSATION BALL SAVE TIME"
#define CAP_MBALL "OVERDRIVE COMP. BALL SAVE IN MBALL"
#define CAP_MAGNET "DISABLE OVERLORD MAGNET"
#define CAP_STOCK "STOCK PRO MODE (AFTER RESTART)"
#define CAP_TEST_POST "TEST FIRE OUTLANE UP POST"
#define CAP_TEST_MAGNET "TEST FIRE OVERLORD MAGNET"
static const char *const langs_post[6] = { CAP_POST, CAP_POST, CAP_POST, CAP_POST, CAP_POST, 0 };
static const char *const langs_secs[6] = { CAP_SECS, CAP_SECS, CAP_SECS, CAP_SECS, CAP_SECS, 0 };
static const char *const langs_mball[6] = { CAP_MBALL, CAP_MBALL, CAP_MBALL, CAP_MBALL, CAP_MBALL, 0 };
static const char *const langs_magnet[6] = { CAP_MAGNET, CAP_MAGNET, CAP_MAGNET, CAP_MAGNET, CAP_MAGNET, 0 };
static const char *const langs_stock[6] = { CAP_STOCK, CAP_STOCK, CAP_STOCK, CAP_STOCK, CAP_STOCK, 0 };
static const char *const langs_test_post[6] = { CAP_TEST_POST, CAP_TEST_POST, CAP_TEST_POST, CAP_TEST_POST, CAP_TEST_POST, 0 };
static const char *const langs_test_magnet[6] = { CAP_TEST_MAGNET, CAP_TEST_MAGNET, CAP_TEST_MAGNET, CAP_TEST_MAGNET,
                                                  CAP_TEST_MAGNET, 0 };
static const char no_help[] = "";

static struct { u32 value; u32 check; } live[MAX_ROWS] __attribute__((aligned(8)));
static struct adj_record rec[MAX_ROWS] __attribute__((aligned(4)));
static enum row_kind kind[MAX_ROWS];
static u32 rows;                                       /* how many of ours (0 until installed) */
static u16 feature_list[FEATURE_LAST - FEATURE_FIRST + 1u + MAX_ROWS + 1u];
static u32 changes, rejected;

/* ---- values ------------------------------------------------------------------------------------------------------ */
static void store(u32 i, u32 v)
{
    const u8 *b = (const u8 *)&live[i].value;
    live[i].value = v;
    live[i].check = (u8)~(u8)(b[0] + b[1] + b[2] + b[3]);   /* the game's own check: ~ the byte sum */
}

static void apply(u32 i)
{
    u32 v = live[i].value;
    switch (kind[i]) {
    case ROW_POST_OFF: set.post_on = !v; break;
    case ROW_COMP_SECS: set.comp_secs = v; break;
    case ROW_COMP_MBALL: set.comp_mball = v; break;
    case ROW_MAGNET_OFF: set.magnet_on = !v; break;
    case ROW_STOCK: set.stock = v; break;              /* kept for the next start-up; this one keeps stock_running */
    case ROW_TEST_POST: case ROW_TEST_MAGNET: break;   /* never kept */
    }
}

static u32 put(char *out, u32 cap, const char *f, ...)
{
    va_list ap;
    int n;
    va_start(ap, f);
    n = fmt(out, cap, f, ap);
    va_end(ap);
    return (u32)n < cap ? (u32)n : cap - 1u;
}

static void persist(const char *why)
{
    char buf[192];
    u32 n = put(buf, sizeof buf, "post_on %u\nmagnet_on %u\ncomp_secs %u\ncomp_mball %u\nstock %u\nfactory %u\n",
                set.post_on ? 1u : 0u, set.magnet_on ? 1u : 0u, set.comp_secs, set.comp_mball ? 1u : 0u,
                set.stock ? 1u : 0u, factory_code());
    int ok = write_file_atomic(SETTINGS_PATH, buf, n);
    say("menu: %s: post %s, magnet %s, compensation ball save %u s%s, stock Pro mode %s%s; %s %s", why,
        set.post_on ? "on" : "OFF", set.magnet_on ? "on" : "OFF", set.comp_secs,
        set.comp_mball ? " (in multiball too)" : "", set.stock ? "ON" : "off",
        set.stock != set.stock_running ? " (from the next start-up)" : "", ok ? "kept in" : "COULD NOT WRITE",
        SETTINGS_PATH);
}

/* ---- the hooks --------------------------------------------------------------------------------------------------- */
static int lookup_veto(u32 *regs)                      /* r0 = registry record, r1 = index */
{
    u32 i;
    if (regs[0] != REG_ADJUSTMENTS) return 0;
    i = regs[1] - ADJ_COUNT;
    if (i >= rows) return 0;
    regs[0] = (u32)(unsigned long)&rec[i];
    return 1;
}

static int get_veto(u32 *regs)                         /* r0 = adjustment number */
{
    u32 i = regs[0] - ADJ_COUNT;
    if (i >= rows) return 0;
    regs[0] = live[i].value;
    return 1;
}

static int factory_veto(u32 *regs)
{
    u32 i = regs[0] - ADJ_COUNT;
    if (i >= rows) return 0;
    regs[0] = rec[i].factory;
    return 1;
}

static int set_veto(u32 *regs)                         /* r0 = adjustment number, r1 = the new value */
{
    u32 i = regs[0] - ADJ_COUNT, v = regs[1];
    if (i >= rows) return 0;
    if (v < rec[i].min || v > rec[i].max) {
        rejected++;
        say("menu: %s := %u refused (range %u..%u)", rec[i].caption, v, rec[i].min, rec[i].max);
        return 1;
    }
    if (kind[i] == ROW_TEST_POST || kind[i] == ROW_TEST_MAGNET) {
        if (v) kind[i] == ROW_TEST_POST ? post_test() : magnet_test();
        return 1;                                      /* the row stays NO */
    }
    if (v == live[i].value) return 1;
    store(i, v);
    apply(i);
    changes++;
    persist(rec[i].caption);
    return 1;
}

static int reset_all_veto(u32 *regs)
{
    u32 i, any = 0;
    if (!service_ticks()) { say("menu: the game resets its adjustments while starting: ours are kept"); return 0; }
    for (i = 0; i < rows; i++) {
        if (live[i].value != rec[i].factory) any = 1;
        store(i, rec[i].factory);
        apply(i);
    }
    if (any) persist("factory settings");
    return 0;                                          /* the game's own reset runs as written */
}

static int feature_page_veto(u32 *regs)
{
    regs[0] = ((u32 (*)(const u16 *, u32, u32, u32, u32, u32))(unsigned long)FN_ADJ_PAGE)(feature_list, 0, 0, 0, 0,
                                                                                          MSG_FEATURE_ADJ);
    return 1;                                          /* back to the menu with the page's answer, as the entry does */
}

/* ---- install ----------------------------------------------------------------------------------------------------- */
static void add_row(enum row_kind k, const char *caption, const char *const *captions, u32 max, u32 type, u32 factory,
                    u32 value)
{
    u32 i = rows;
    struct adj_record *r = &rec[i];
    if (i >= MAX_ROWS) return;
    r->live = &live[i].value;
    r->factory = factory > max ? max : factory;
    r->min = 0;
    r->max = max;
    r->step = 1;
    r->shown_step = 1;
    r->caption = caption;
    r->captions = captions;
    r->help = no_help;
    r->type = (u16)type;
    r->flags = 0;
    kind[i] = k;
    store(i, value > max ? max : value);
    apply(i);
    rows = i + 1u;
}

void menu_install(int save_now)
{
    u32 i, n = 0, nrows;
    int ok;
    add_row(ROW_POST_OFF, CAP_POST, langs_post, 1, ADJ_TYPE_YES_NO, !fac.post_on, !set.post_on);
    add_row(ROW_COMP_SECS, CAP_SECS, langs_secs, 15, ADJ_TYPE_SECONDS, fac.comp_secs, set.comp_secs);
    add_row(ROW_COMP_MBALL, CAP_MBALL, langs_mball, 1, ADJ_TYPE_YES_NO, fac.comp_mball, set.comp_mball);
    add_row(ROW_MAGNET_OFF, CAP_MAGNET, langs_magnet, 1, ADJ_TYPE_YES_NO, !fac.magnet_on, !set.magnet_on);
    add_row(ROW_STOCK, CAP_STOCK, langs_stock, 1, ADJ_TYPE_YES_NO, 0, set.stock);
    add_row(ROW_TEST_POST, CAP_TEST_POST, langs_test_post, 1, ADJ_TYPE_YES_NO, 0, 0);
    add_row(ROW_TEST_MAGNET, CAP_TEST_MAGNET, langs_test_magnet, 1, ADJ_TYPE_YES_NO, 0, 0);
    for (i = FEATURE_FIRST; i <= FEATURE_LAST; i++) feature_list[n++] = (u16)i;
    for (i = 0; i < rows; i++) feature_list[n++] = (u16)(ADJ_COUNT + i);
    feature_list[n] = 0;
    nrows = rows;
    rows = 0;                                          /* ours answer only once every routine they need is hooked */
    ok = hook_veto(SITE_REG_LOOKUP, lookup_veto, 1) && hook_veto(SITE_ADJ_GET, get_veto, 1)
         && hook_veto(SITE_ADJ_DEFAULT, factory_veto, 1) && hook_veto(SITE_ADJ_SET, set_veto, 0);
    if (!ok) { say("menu: an adjustment routine could NOT be hooked: no rows in the service menu (settings file only)"); return; }
    rows = nrows;
    if (!hook_veto(SITE_FEATURE_PAGE, feature_page_veto, 1)) {
        rows = 0;
        say("menu: the Feature Adjustments entry could NOT be hooked: no rows in the service menu (settings file only)");
        return;
    }
    say("menu: %u row(s) at the end of Feature Adjustments, numbers %u..%u; RESET FACTORY SETTINGS %s", rows,
        ADJ_COUNT, ADJ_COUNT + rows - 1u,
        hook_veto(SITE_ADJ_RESET_ALL, reset_all_veto, 0) ? "resets them too" : "does NOT reset them (not hooked)");
    if (save_now) persist("the card's factory settings");
}
