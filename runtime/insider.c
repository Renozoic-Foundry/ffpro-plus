/* ffpro-plus runtime: keep a patched game's scores off Insider Connected.
 *
 * A Pro with the LE's post and magnet saves balls a stock Pro cannot, so its games are not stock Pro games. Like the
 * Pinball Asset Decryptor's gate for modified cards (MIT; see THIRD_PARTY.md), this holds back the reports that would
 * put those games on Stern's leaderboards and achievements: the game session (start, update, end: players and
 * scores), the high-score table, the game-event stream, and the achievement list query (without the list the game
 * has nothing to award). The game builds each report and asks a routine to begin the message; that routine answers
 * "could not begin", the game logs a failed message and plays on. Logins, the heartbeat, audits and the rest of
 * Insider Connected are untouched.
 * SPDX-License-Identifier: MIT */
#include "ffpro.h"

static const char *const BLOCKED[] = {
    "/api/v3/game/session_",              /* session_start, session_update, session_end */
    "/api/v1/game/high_score_events",     /* the high-score table */
    "/ingest/v1/game/game_events",        /* the event stream (achievements) */
    0
};
static char endpoint[96];
static u32 held[4];

static int header_veto(u32 *regs)                      /* r1 = the endpoint path of the request being built */
{
    const char *s = (const char *)(unsigned long)regs[1];
    u32 i = 0;
    if (s && s[0] == '/')
        for (; s[i] && i < sizeof endpoint - 1; i++) endpoint[i] = s[i];
    endpoint[i] = 0;
    return 0;
}

static int begin_veto(u32 *regs)                       /* r2 = the message type */
{
    u32 i, n;
    if (regs[2] == ACHIEVEMENT_QUERY) {
        n = ++held[3];
        if (n == 1 || !(n & 15)) say("insider: the achievement query is not sent (%u)", n);
        regs[0] = 1;
        return 1;
    }
    for (i = 0; BLOCKED[i]; i++)
        if (str_word(endpoint, BLOCKED[i])) {
            n = ++held[i];
            if (n == 1 || !(n & 15)) say("insider: %s is not sent (%u)", endpoint, n);
            endpoint[0] = 0;
            regs[0] = 1;
            return 1;
        }
    return 0;
}

int insider_install(void)
{
    /* Both sites are checked before either is hooked: half a gate is never left in place. */
    if (!hook_check(SITE_AGENT_HEADER) || !hook_check(SITE_AGENT_BEGIN)) return 0;
    return hook_veto(SITE_AGENT_HEADER, header_veto, 0) && hook_veto(SITE_AGENT_BEGIN, begin_veto, 1);
}
