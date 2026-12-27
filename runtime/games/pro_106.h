/* ffpro-plus runtime: Stern's Foo Fighters Pro 1.06.0 (see game.h for what each field is).
 * Ported from 1.05.0 by reading the Pro 1.06.0 program against the Pro 1.05.0 one, and the Premium/LE 1.06.0 program
 * against the LE 1.05.0 one:
 *   - every function holding a site, return point or routine matched by its instructions (branch targets and
 *     address-building values masked), exactly or aligned instruction by instruction, and every routine confirmed
 *     through all its callers; each site's two instructions are the 1.05.0 ones (an id or address may differ);
 *   - each data address through every place that builds it (6 to 40 places each, all agreeing);
 *   - the numbers through the calls that pass them: the game events from 0x0d up and the light shows from 0x03 up are
 *     1.05.0's + 2 (two of each were added), the Overdrive effect + 1, the LE's magnet process 0x135 -> 0x136 (in the
 *     Pro and in the LE), the Feature page title + 2;
 *   - the LE 1.06.0 post branch, magnet patterns, magnet calls (the same 20, each with the same show) and Overlord
 *     rule are the LE 1.05.0 ones but for those ids: nothing new to carry over;
 *   - the same in both builds (game.h's shared facts): the 253 adjustment records (captions, values, ranges, types),
 *     the Feature page's 154..245, the mode bits every test of them uses, the coil records, the Overdrive window and
 *     timer, the serve and ball save kinds, the recovery shot bits and the achievement query's message type.
 * New in 1.06.0 and checked: the adjustment page announces each change as two new events (0x0d, 0x0e) with the
 * number and values; the only handlers (of 0x0d) look for two of the game's own numbers and pass the rest.
 * Included once, by games.c.
 * SPDX-License-Identifier: MIT */
{
    .name = "Foo Fighters Pro 1.06.0",
    .build_id = "\xaf\x79\x12\x4c\x23\xcb\x30\x8a\xa4\xa2\x98\x1a\x39\x02\xe3\x72\x53\xc4\x67\xee",
    .tick          = { 0x0044a860u, 0xf3d0e99eu },
    .dispatch      = { 0x00414db4u, 0xfe19464du },
    .agent_header  = { 0x00538570u, 0x0b52e619u },
    .agent_begin   = { 0x00542f54u, 0x11911996u },
    .getter        = { 0x0016f7c0u, 0x6c08acadu },
    .outlanes_flip = { 0x00170cd0u, 0xe067b259u },
    .outlanes_shot = { 0x001709a0u, 0xf50d6b9bu },
    .show_start    = { 0x001f2f2cu, 0x9099f612u },
    .mech_80       = { 0x0008ce48u, 0x4494a8c4u },
    .mech_81       = { 0x0008cebcu, 0x4494a8c4u },
    .proc_exists   = { 0x0042c7b8u, 0xc4a95e8cu },
    .rule_1        = { 0x00179894u, 0xc0cb7350u },
    .rule_2        = { 0x00179b68u, 0xe892bdfeu },
    .rule_3        = { 0x00179c7cu, 0xd09acbedu },
    .reg_lookup    = { 0x00448cc4u, 0xbcee3973u },
    .adj_get       = { 0x0025f988u, 0xc4915edcu },
    .adj_default   = { 0x0025f8e8u, 0xbe3719ebu },
    .adj_set       = { 0x0025fef8u, 0x62e65568u },
    .adj_reset_all = { 0x0026024cu, 0x10a46d79u },
    .feature_page  = { 0x000bab00u, 0x75421157u },
    .at_left_outlane = 0x0017128cu,
    .go_post_done    = 0x001712c4u,
    .go_served       = 0x0017134cu,
    .go_plain        = 0x00171224u,
    .fn_saving_a      = 0x00361ae0u,
    .fn_saving_b      = 0x00361b20u,
    .fn_serve         = 0x00361e38u,
    .fn_ball_save     = 0x0027f16cu,
    .fn_end_ball_save = 0x0027f038u,
    .fn_effect        = 0x0008be64u,
    .fn_timer_set     = 0x0023707cu,
    .fn_timer_get     = 0x00237040u,
    .fn_player        = 0x0042f004u,
    .fn_recovery      = 0x00170a68u,
    .fn_coil_fire     = 0x00515a78u,
    .fn_coil_off      = 0x005116b4u,
    .fn_adj_page      = 0x001e1424u,
    .data_coil_table  = 0x03c16e44u,
    .data_coil_count  = 0x03c53104u,
    .data_cur_player  = 0x03b8f658u,
    .data_mode_mask   = 0x03c27f1eu,
    .reg_adjustments  = 0x0064be98u,
    .event_ball_end = 0x36u, .event_tilt = 0xc9u, .event_game_over = 0x49u,
    .effect_overdrive  = 0xd5u,
    .le_magnet_process = 0x136u,
    .msg_feature_adj   = 0xcdfu,
    .magnet_shows = { 0x88, 0x89, 0x8d, 0x8e, 0x90, 0x9a, 0x9b, 0x9d, 0x9e, 0x9f, 0x81, 0x9c, 0x8f,
                      0x91, 0x91, 0x91, 0x84, 0x84, 0x84 },
}
