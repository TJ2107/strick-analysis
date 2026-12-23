import {
  parseUpcomingEvent,
  uniqueMatches,
  utcDateKey,
} from "./football.js";
import { createEspnFetch } from "./espn-fetch.js";
import { isEspnLeagueId } from "./leagues.js";

const DAYS_AHEAD_INCLUSIVE = 7;
export const SCOREBOARDS_PER_COMPETITION = DAYS_AHEAD_INCLUSIVE + 1;
const MAX_CONCURRENT_FETCHES = 6;
const MAX_SCOREBOARD_REQUESTS = 48;

export async function fetchScheduleGroup(
  requestedLeagueIds,
  fetchImpl = fetch,
  now = new Date(),
) {
  const leagueIds = String(requestedLeagueIds ?? "")
    .split(",")
    .map((leagueId) => leagueId.trim())
    .filter(Boolean);
  if (
    !leagueIds.length ||
    leagueIds.some((leagueId) => !isEspnLeagueId(leagueId))
  ) {
    throw new Error("leagues must contain valid ESPN league identifiers.");
  }
  if (leagueIds.length * SCOREBOARDS_PER_COMPETITION > MAX_SCOREBOARD_REQUESTS) {
    throw new Error(
      `This service group exceeds the ${MAX_SCOREBOARD_REQUESTS}-request Free-plan budget.`,
    );
  }

  const requests = leagueIds.flatMap((leagueId) =>
    Array.from({ length: DAYS_AHEAD_INCLUSIVE + 1 }, (_, offset) => ({
      leagueId,
      date: utcDateKey(now, offset),
    })),
  );
  const matches = [];
  const competitionCoverage = new Map(leagueIds.map((leagueId) => [
    leagueId,
    {
      league_id: leagueId,
      attempted_requests: 0,
      failed_requests: 0,
      fixtures: 0,
      error_summaries: [],
    },
  ]));
  let failedRequests = 0;

  for (let offset = 0; offset < requests.length; offset += MAX_CONCURRENT_FETCHES) {
    const batch = requests.slice(offset, offset + MAX_CONCURRENT_FETCHES);
    const results = await Promise.all(batch.map(async ({ leagueId, date }) => {
      const url = new URL(
        `https://site.api.espn.com/apis/site/v2/sports/soccer/${leagueId}/scoreboard`,
      );
      url.searchParams.set("dates", date);
      url.searchParams.set("limit", "100");

      try {
        const response = await fetchImpl(url, {
          signal: AbortSignal.timeout(10_000),
        });
        if (!response.ok) {
          throw new Error(`ESPN returned HTTP ${response.status}.`);
        }
        const scoreboard = await response.json();
        const leagueName = scoreboard.leagues?.[0]?.name;
        return {
          leagueId,
          events: (scoreboard.events ?? [])
            .map((event) => parseUpcomingEvent(
              event,
              leagueId,
              now.getTime(),
              leagueName,
            ))
            .filter(Boolean),
        };
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        console.error(`ESPN request failed for ${leagueId} on ${date}: ${message}`);
        return { leagueId, error: message };
      }
    }));

    for (const result of results) {
      const coverage = competitionCoverage.get(result.leagueId);
      coverage.attempted_requests += 1;
      if (result.error) {
        coverage.failed_requests += 1;
        failedRequests += 1;
        if (
          coverage.error_summaries.length < 2
          && !coverage.error_summaries.includes(result.error)
        ) {
          coverage.error_summaries.push(result.error);
        }
      } else {
        coverage.fixtures += result.events.length;
        matches.push(...result.events);
      }
    }
  }

  return {
    matches: uniqueMatches(matches),
    attempted_requests: requests.length,
    failed_requests: failedRequests,
    competition_coverage: [...competitionCoverage.values()],
  };
}

export default {
  async fetch(request, env) {
    try {
      const leagueIds = new URL(request.url).searchParams.get("leagues");
      const fetchEspn = createEspnFetch(env?.ESPN_EGRESS);
      return Response.json(await fetchScheduleGroup(leagueIds, fetchEspn));
    } catch (error) {
      console.error("Could not load ESPN fixtures:", error);
      return Response.json(
        {
          detail: error instanceof Error
            ? error.message
            : "Impossible de récupérer les calendriers ESPN.",
        },
        { status: 502 },
      );
    }
  },
};
