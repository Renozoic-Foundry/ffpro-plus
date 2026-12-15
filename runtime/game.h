/* ffpro-plus runtime: where things are in Foo Fighters Pro 1.05.0.
 *
 * Every value here is a fact about one program, the game file of Stern's Foo Fighters Pro 1.05.0 (GNU build id below),
 * found by this project by reading that program side by side with the Premium/LE 1.05.0 program. No part of Stern's
 * program is copied here: addresses, numbers, and for each hooked site a CRC-32 of its 8 bytes, checked before the
 * site is touched. The library does nothing at all unless the running program's build id is this one.
 * SPDX-License-Identifier: MIT */
#ifndef FFP_GAME_H
#define FFP_GAME_H

#define GAME_NAME "Foo Fighters Pro 1.05.0"
#define GAME_BUILD_ID "\x5b\x1a\xe5\x12\x99\x8e\x10\x02\x2e\x4a\xd7\x0e\x7c\xc2\x25\xe4\xf7\xc6\x85\x1b"

/* ---- hooked sites: address, CRC-32 of the 8 bytes there ---------------------------------------------------------- */
#define SITE_TICK          0x003003fcu, 0x130f9eadu  /* the game's periodic service: our tick runs first */
#define SITE_DISPATCH      0x001a2c5cu, 0xbc3c4130u  /* the game's event dispatch, r0 = the event id */
#define SITE_AGENT_HEADER  0x00532ed8u, 0x0b52e619u  /* Insider Connected: a request's header, r1 = its endpoint path */
#define SITE_AGENT_BEGIN   0x0053d844u, 0x11911996u  /* Insider Connected: a message begins, r2 = its type; non-zero
                                                        answer = "could not begin" (the game drops it and plays on) */
/* the Overdrive post */
#define SITE_GETTER        0x0016fcd8u, 0x8fb86c1fu  /* the rule-state getter; the left outlane handler calls it where
                                                        the LE asks its DISABLE OUTLANE UP POST setting */
#define SITE_OUTLANES_FLIP 0x001711e8u, 0xe067b259u  /* the outlanes rule's flipper handler */
#define SITE_OUTLANES_SHOT 0x00170eb8u, 0xf50d6b9bu  /* inside the outlanes rule's shot handler, args still in r0-r3 */
/* the Overlord magnet */
#define SITE_SHOW_START    0x002c38e4u, 0x9099f612u  /* light show start, r0 = show id */
#define SITE_MECH_80       0x0008ce40u, 0x4494a8c4u  /* two Overlord mechanism routines (the LE pulses first) */
#define SITE_MECH_81       0x0008ceb4u, 0x4494a8c4u
#define SITE_PROC_EXISTS   0x00366fb8u, 0x3e1de880u  /* "does process <r0> exist" */
#define SITE_RULE_1        0x00179d98u, 0xc0cb7350u  /* three places in the Overlord rule's shot handler where the LE */
#define SITE_RULE_2        0x0017a06cu, 0xe892bdfeu  /* runs magnet pattern 0 (watched only; r4:r5 = the shot bits) */
#define SITE_RULE_3        0x0017a180u, 0xd09acbedu

/* the service menu: our rows at the end of Feature Adjustments (menu.c) */
#define SITE_REG_LOOKUP    0x0045863cu, 0xbcee3973u  /* element <r1> of the registry record <r0> (every registry) */
#define SITE_ADJ_GET       0x0029e44cu, 0xc4915edcu  /* adjustment <r0>: its value */
#define SITE_ADJ_DEFAULT   0x0029e3acu, 0xbe3719ebu  /* adjustment <r0>: its factory value */
#define SITE_ADJ_SET       0x0029e9bcu, 0x62e65568u  /* adjustment <r0> := <r1> */
#define SITE_ADJ_RESET_ALL 0x0029ed10u, 0x1af66bf8u  /* every adjustment back to its factory value */
#define SITE_FEATURE_PAGE  0x000baad8u, 0x75421157u  /* the service menu's Feature Adjustments entry: opens its page */

/* ---- where the post's hook returns into the Pro's left outlane handler ------------------------------------------ */
#define AT_LEFT_OUTLANE    0x001717a4u   /* the getter's return address when the left outlane handler calls it */
#define GO_POST_DONE       0x001717dcu   /* the handler's "save done" path (the LE's after its post fires) */
#define GO_SERVED          0x00171864u   /* the handler's "ball served back" path */
#define GO_PLAIN           0x0017173cu   /* the handler's plain drain path */

/* ---- the game's routines we call ------------------------------------------------------------------------------- */
#define FN_GETTER          0x0016fcd8u   /* () -> the rule-state object (hooked: see SITE_GETTER) */
#define FN_SAVING_A        0x003f00e8u   /* () -> a ball is being saved/served (A) */
#define FN_SAVING_B        0x003f0128u   /* () -> (B) */
#define FN_SERVE           0x003f0440u   /* serve / ball save (6 args) */
#define FN_BALL_SAVE       0x00463f30u   /* ball save (kind, ticks, 0x7d) */
#define FN_END_BALL_SAVE   0x00463dfcu   /* end the running ball save */
#define FN_EFFECT          0x0008be5cu   /* display effect (id, ..., time) */
#define FN_TIMER_SET       0x004587e0u   /* countdown timer set (id, ticks, 0, 0) */
#define FN_TIMER_GET       0x004587a4u   /* countdown timer read (id) */
#define FN_PLAYER          0x0042a448u   /* () -> the current player's index */
#define FN_RECOVERY        0x00170f80u   /* the Overdrive recovery award (rule object) */
#define FN_COIL_FIRE       0x005104a8u   /* node bus: fire(node, &spec); the board ends the command itself */
#define FN_COIL_OFF        0x0050c284u   /* node bus: off(node, coil) */
#define FN_ADJ_PAGE        0x0032abd4u   /* adjustment page (list, first, last, extra first, extra last, title) */

/* ---- the game's data we read ------------------------------------------------------------------------------------ */
#define DATA_COIL_TABLE    0x03c1392cu   /* pointer to the coil records */
#define DATA_COIL_COUNT    0x03c3d0e4u   /* their number */
#define COIL_REC_SIZE      0x70u
#define COIL_REC_NODE      0x24u         /* u8 */
#define COIL_REC_COIL      0x1au         /* u16 */
#define DATA_CUR_PLAYER    0x03b87a70u   /* u8: 1..4 in a game */
#define DATA_MODE_MASK     0x03c11dc2u   /* u16: busy bits 0x210 (attract, tilt, ...) */
#define MODE_MASK_BUSY     0x0210u
#define REG_ADJUSTMENTS    0x00644e88u   /* the registry record of the adjustment table (the game's 253 entries) */

/* ---- numbers ---------------------------------------------------------------------------------------------------- */
#define EVENT_BALL_END     0x34u
#define EVENT_TILT         0xc7u
#define EVENT_GAME_OVER    0x47u
#define TIMER_OVERDRIVE    0x1cu         /* the Overdrive "hold left flipper" window */
#define OVERDRIVE_TICKS    0x138u        /* the LE's window: 5 s */
#define EFFECT_OVERDRIVE   0xd4u
#define SERVE_KIND_SAVE    0xbbu
#define LE_RECOVERY_SHOTS  0x0020c4f7u   /* the LE's recovery shots (shot bits, low word) */
#define LE_MAGNET_PROCESS  0x135u        /* the LE runs each magnet pattern as this process; the Pro still asks for it */
#define ACHIEVEMENT_QUERY  28u           /* Insider Connected message type of the achievement list query */
#define GAME_TICKS_PER_S   62u
#define ADJ_COUNT          253u          /* the game's adjustments are 0..252; ours are numbered from here */
#define FEATURE_FIRST      154u          /* Feature Adjustments: the game's page shows 154..245 */
#define FEATURE_LAST       245u
#define MSG_FEATURE_ADJ    0xcddu        /* the page's title message */
#define ADJ_TYPE_YES_NO    9u            /* adjustment display types (the game's own) */
#define ADJ_TYPE_SECONDS   0x4cu

#endif
