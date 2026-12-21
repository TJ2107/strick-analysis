import {
  parseUpcomingEvent,
  uniqueMatches,
  utcDateKey,
} from "./football.js";

const DAYS_AHEAD_INCLUSIVE = 7;
const MAX_CONCURRENT_FETCHES = 6;
const MAX_SCOREBOARD_REQUESTS = 48;

export async function fetchScheduleGroup(
  env,
  fetchImpl = fetch,
  now = new Date(),
) {
  const leagueIds = String(env.LEAGUE_IDS ?? "")
    .split(",")
    .map((leagueId) => leagueId.trim())
    .filter(Boolean);
  if (
    !leagueIds.length ||
    leagueIds.some((leagueId) => !/^[a-z0-9.]+$/i.test(leagueId))
  ) {
    throw new Error("LEAGUE_IDS must contain valid ESPN league identifiers.");
  }
  if (leagueIds.length * (DAYS_AHEAD_INCLUSIVE + 1) > MAX_SCOREBOARD_REQUESTS) {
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
  const errors = [];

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
        return {
          leagueId,
          events: (scoreboard.events ?? [])
            .map((event) => parseUpcomingEvent(event, leagueId, now.getTime()))
            .filter(Boolean),
        };
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        console.error(`ESPN request failed for ${leagueId} on ${date}: ${message}`);
        return { leagueId, error: message };
      }
    }));

    for (const result of results) {
      if (result.error) {
        errors.push({ league: result.leagueId, detail: result.error });
      } else {
        matches.push(...result.events);
      }
    }
  }

  if (errors.length === requests.length) {
    throw new Error(`All ${requests.length} ESPN scoreboard requests failed.`);
  }

  return {
    matches: uniqueMatches(matches),
    attempted_requests: requests.length,
    failed_requests: errors.length,
  };
}

export default {
  async fetch(_request, env) {
    try {
      return Response.json(await fetchScheduleGroup(env));
    } catch (error) {
      console.error("Could not load ESPN fixtures:", error);
      return Response.json(
        { detail: "Impossible de récupérer les calendriers ESPN." },
        { status: 502 },
      );
    }
  },
};
