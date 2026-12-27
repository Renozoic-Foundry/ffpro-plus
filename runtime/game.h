/* ffpro-plus runtime: where things are in the Foo Fighters Pro programs this release knows.
 *
 * Every value here and in games/ is a fact about Stern's Foo Fighters Pro programs, found by this project by reading
 * each Pro program side by side with the Premium/LE program of the same version. No part of Stern's programs is
 * copied here: addresses, numbers, and for each hooked site a CRC-32 of its 8 bytes, checked before the site is
 * touched. Each known build has its own table (games/pro_<version>.h), chosen at start-up by the running program's
 * GNU build id (games.c); in any other program or build the library does nothing at all.
 * SPDX-License-Identifier: MIT */
#ifndef FFP_GAME_H
#define FFP_GAME_H

struct site { u32 at, crc; };                  /* an instruction address and the CRC-32 of the 8 bytes there */

#define MAGNET_SHOWS 19u                       /* the light shows the LE's magnet patterns go with (parts.c) */

struct game_build {
    const char *name;
    const char *build_id;                      /* 20 bytes */
    /* ---- hooked sites -------------------------------------------------------------------------------------------- */
    struct site tick;           /* the game's periodic service: our tick runs first */
    struct site dispatch;       /* the game's event dispatch, r0 = the event id */
    struct site agent_header;   /* Insider Connected: a request's header, r1 = its endpoint path */
    struct site agent_begin;    /* Insider Connected: a message begins, r2 = its type; non-zero answer = "could not
                                   begin" (the game drops it and plays on) */
    struct site getter;         /* the Overdrive post: the rule-state getter; the left outlane handler calls it where
                                   the LE asks its DISABLE OUTLANE UP POST setting */
    struct site outlanes_flip;  /* the outlanes rule's flipper handler */
    struct site outlanes_shot;  /* inside the outlanes rule's shot handler, args still in r0-r3 */
    struct site show_start;     /* the Overlord magnet: light show start, r0 = show id */
    struct site mech_80;        /* two Overlord mechanism routines (the LE pulses first) */
    struct site mech_81;
    struct site proc_exists;    /* "does process <r0> exist" */
    struct site rule_1;         /* three places in the Overlord rule's shot handler where the LE runs magnet */
    struct site rule_2;         /* pattern 0 (watched only; r4:r5 = the shot bits) */
    struct site rule_3;
    struct site reg_lookup;     /* the service menu: element <r1> of the registry record <r0> (every registry) */
    struct site adj_get;        /* adjustment <r0>: its value */
    struct site adj_default;    /* adjustment <r0>: its factory value */
    struct site adj_set;        /* adjustment <r0> := <r1> */
    struct site adj_reset_all;  /* every adjustment back to its factory value */
    struct site feature_page;   /* the service menu's Feature Adjustments entry: opens its page */
    /* ---- where the post's hook returns into the Pro's left outlane handler ------------------------------------- */
    u32 at_left_outlane;        /* the getter's return address when the left outlane handler calls it */
    u32 go_post_done;           /* the handler's "save done" path (the LE's after its post fires) */
    u32 go_served;              /* the handler's "ball served back" path */
    u32 go_plain;               /* the handler's plain drain path */
    /* ---- the game's routines we call (the getter's is getter.at) ------------------------------------------------- */
    u32 fn_saving_a;            /* () -> a ball is being saved/served (A) */
    u32 fn_saving_b;            /* () -> (B) */
    u32 fn_serve;               /* serve / ball save (6 args) */
    u32 fn_ball_save;           /* ball save (kind, ticks, 0x7d) */
    u32 fn_end_ball_save;       /* end the running ball save */
    u32 fn_effect;              /* display effect (id, ..., time) */
    u32 fn_timer_set;           /* countdown timer set (id, ticks, 0, 0) */
    u32 fn_timer_get;           /* countdown timer read (id) */
    u32 fn_player;              /* () -> the current player's index */
    u32 fn_recovery;            /* the Overdrive recovery award (rule object) */
    u32 fn_coil_fire;           /* node bus: fire(node, &spec); the board ends the command itself */
    u32 fn_coil_off;            /* node bus: off(node, coil) */
    u32 fn_adj_page;            /* adjustment page (list, first, last, extra first, extra last, title) */
    /* ---- the game's data we read --------------------------------------------------------------------------------- */
    u32 data_coil_table;        /* pointer to the coil records */
    u32 data_coil_count;        /* their number */
    u32 data_cur_player;        /* u8: 1..4 in a game */
    u32 data_mode_mask;         /* u16: busy bits MODE_MASK_BUSY (attract, tilt, ...) */
    u32 reg_adjustments;        /* the registry record of the adjustment table (the game's ADJ_COUNT entries) */
    /* ---- numbers that differ between builds ---------------------------------------------------------------------- */
    u32 event_ball_end, event_tilt, event_game_over;
    u32 effect_overdrive;       /* the Overdrive display effect */
    u32 le_magnet_process;      /* the LE runs each magnet pattern as this process; the Pro still asks for it */
    u32 msg_feature_adj;        /* the Feature Adjustments page's title message */
    u16 magnet_shows[MAGNET_SHOWS];  /* light show ids, in the order of parts.c's SHOWS */
};

extern const struct game_build *G;             /* the running build's table (set before anything is hooked) */
int game_select(const u8 *build_id);           /* games.c: 1, and G set, if the build id is one we know */

/* The names the rest of the runtime uses. A site expands to "address, crc", as hook_veto()/hook_watch() take them. */
#define GAME_NAME          (G->name)
#define SITE_TICK          G->tick.at, G->tick.crc
#define SITE_DISPATCH      G->dispatch.at, G->dispatch.crc
#define SITE_AGENT_HEADER  G->agent_header.at, G->agent_header.crc
#define SITE_AGENT_BEGIN   G->agent_begin.at, G->agent_begin.crc
#define SITE_GETTER        G->getter.at, G->getter.crc
#define SITE_OUTLANES_FLIP G->outlanes_flip.at, G->outlanes_flip.crc
#define SITE_OUTLANES_SHOT G->outlanes_shot.at, G->outlanes_shot.crc
#define SITE_SHOW_START    G->show_start.at, G->show_start.crc
#define SITE_MECH_80       G->mech_80.at, G->mech_80.crc
#define SITE_MECH_81       G->mech_81.at, G->mech_81.crc
#define SITE_PROC_EXISTS   G->proc_exists.at, G->proc_exists.crc
#define SITE_RULE_1        G->rule_1.at, G->rule_1.crc
#define SITE_RULE_2        G->rule_2.at, G->rule_2.crc
#define SITE_RULE_3        G->rule_3.at, G->rule_3.crc
#define SITE_REG_LOOKUP    G->reg_lookup.at, G->reg_lookup.crc
#define SITE_ADJ_GET       G->adj_get.at, G->adj_get.crc
#define SITE_ADJ_DEFAULT   G->adj_default.at, G->adj_default.crc
#define SITE_ADJ_SET       G->adj_set.at, G->adj_set.crc
#define SITE_ADJ_RESET_ALL G->adj_reset_all.at, G->adj_reset_all.crc
#define SITE_FEATURE_PAGE  G->feature_page.at, G->feature_page.crc
#define AT_LEFT_OUTLANE    (G->at_left_outlane)
#define GO_POST_DONE       (G->go_post_done)
#define GO_SERVED          (G->go_served)
#define GO_PLAIN           (G->go_plain)
#define FN_GETTER          (G->getter.at)
#define FN_SAVING_A        (G->fn_saving_a)
#define FN_SAVING_B        (G->fn_saving_b)
#define FN_SERVE           (G->fn_serve)
#define FN_BALL_SAVE       (G->fn_ball_save)
#define FN_END_BALL_SAVE   (G->fn_end_ball_save)
#define FN_EFFECT          (G->fn_effect)
#define FN_TIMER_SET       (G->fn_timer_set)
#define FN_TIMER_GET       (G->fn_timer_get)
#define FN_PLAYER          (G->fn_player)
#define FN_RECOVERY        (G->fn_recovery)
#define FN_COIL_FIRE       (G->fn_coil_fire)
#define FN_COIL_OFF        (G->fn_coil_off)
#define FN_ADJ_PAGE        (G->fn_adj_page)
#define DATA_COIL_TABLE    (G->data_coil_table)
#define DATA_COIL_COUNT    (G->data_coil_count)
#define DATA_CUR_PLAYER    (G->data_cur_player)
#define DATA_MODE_MASK     (G->data_mode_mask)
#define REG_ADJUSTMENTS    (G->reg_adjustments)
#define EVENT_BALL_END     (G->event_ball_end)
#define EVENT_TILT         (G->event_tilt)
#define EVENT_GAME_OVER    (G->event_game_over)
#define EFFECT_OVERDRIVE   (G->effect_overdrive)
#define LE_MAGNET_PROCESS  (G->le_magnet_process)
#define MSG_FEATURE_ADJ    (G->msg_feature_adj)

/* ---- the same in every build this release knows (checked for each one: see games/) ----------------------------- */
#define COIL_REC_SIZE      0x70u
#define COIL_REC_NODE      0x24u         /* u8 */
#define COIL_REC_COIL      0x1au         /* u16 */
#define MODE_MASK_BUSY     0x0210u
#define TIMER_OVERDRIVE    0x1cu         /* the Overdrive "hold left flipper" window */
#define OVERDRIVE_TICKS    0x138u        /* the LE's window: 5 s */
#define SERVE_KIND_SAVE    0xbbu
#define LE_RECOVERY_SHOTS  0x0020c4f7u   /* the LE's recovery shots (shot bits, low word) */
#define ACHIEVEMENT_QUERY  28u           /* Insider Connected message type of the achievement list query */
#define GAME_TICKS_PER_S   62u
#define ADJ_COUNT          253u          /* the game's adjustments are 0..252; ours are numbered from here */
#define FEATURE_FIRST      154u          /* Feature Adjustments: the game's page shows 154..245 */
#define FEATURE_LAST       245u
#define ADJ_TYPE_YES_NO    9u            /* adjustment display types (the game's own) */
#define ADJ_TYPE_SECONDS   0x4cu

#endif
