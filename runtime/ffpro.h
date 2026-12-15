/* ffpro-plus runtime: what the parts share. SPDX-License-Identifier: MIT */
#ifndef FFP_H
#define FFP_H
#include "sys.h"
#include "hook.h"
#include "game.h"

#define VERSION "0.2.0"
#define CFG_PATH "/usr/local/ffpro-plus/ffpro-plus.cfg"      /* what the patcher installed (read-only on a machine) */
#define SETTINGS_PATH "/dump/ffpro-plus.settings"            /* the operator's values (the service menu writes it) */
#define LOG_PATH "/dump/ffpro-plus.log"

struct settings {
    u32 post_installed, magnet_installed;   /* from the patcher */
    u32 post_on, magnet_on;                 /* the operator's (the LE's DISABLE ... settings, inverted) */
    u32 comp_secs, comp_mball;              /* the LE's OVERDRIVE COMPENSATION BALL SAVE TIME and IN MBALL */
    u32 stock;                              /* STOCK PRO MODE as the operator last set it (takes effect at start-up) */
    u32 stock_running;                      /* stock mode as this start-up read it: fixed until the next start-up */
};
extern struct settings set;

int in_game(void);

/* coils.c: spare outputs, with the board ending each command itself */
#define POST_NODE 8u
#define POST_OUT 8u
#define MAG_NODE 9u
#define MAG_OUT 0u
void coils_check(void);
int coil_spare(u32 node, u32 out);
int coil_drive(u32 node, u32 out, u32 pulse_pwr, u32 pulse_ms, u32 hold_pwr, u32 hold_ms, const char *what);
void coils_all_off(const char *why);

/* parts.c */
void post_install(void);
void magnet_install(void);
void magnet_tick(void);
void magnet_clear(const char *why);

/* insider.c */
int insider_install(void);

/* menu.c: the operator's settings as rows at the end of the service menu's Feature Adjustments */
void menu_install(void);

/* main.c: how many times the game's periodic service has run (0 while the game is still starting up) */
u32 service_ticks(void);

#endif
