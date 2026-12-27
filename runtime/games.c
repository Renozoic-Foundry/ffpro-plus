/* ffpro-plus runtime: the builds this release knows, one table each (in games/), chosen by the build id.
 * SPDX-License-Identifier: MIT */
#include "ffpro.h"

static const struct game_build GAMES[] = {
#include "games/pro_105.h"
    ,
#include "games/pro_106.h"
};

const struct game_build *G;

int game_select(const u8 *build_id)
{
    u32 i;
    for (i = 0; i < sizeof GAMES / sizeof GAMES[0]; i++)
        if (!memcmp(build_id, GAMES[i].build_id, 20)) {
            G = &GAMES[i];
            return 1;
        }
    return 0;
}
