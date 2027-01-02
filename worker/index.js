import { DurableObject } from "cloudflare:workers";
import { authorizeApiRequest } from "./auth.js";
import {
  applyMatchResultUpdates,
  analyzeFixtures,
  calculatePredictionMetrics,
  filterUpcomingMatches,
  getModelMetadata,
  mergeMatchHistory,
  parseMatchResult,
  pastMatchProposals,
  uniqueMatches,
} from "./football.js";
import {
  ESPN_LEAGUE_IDS,
  groupLeagueIds,
  isEspnLeagueId,
} from "./leagues.js";
import { createEspnFetch } from "./espn-fetch.js";
import { buildScheduleCoverage } from "./schedule-coverage.js";
import { SCOREBOARDS_PER_COMPETITION } from "./schedule-service.js";
import {
  parseCompletedMatchStats,
  parseSeasonRoster,
} from "./player-stats.js";

const CACHE_KEY = "matches-response";
const HISTORY_KEY = "match-history";
const LOCK_KEY = "refresh-lock";
const RESULT_SYNC_LOCK_KEY = "result-sync-lock";
const REFRESH_LOCK_TTL_MS = 120_000;
const MATCH_HISTORY_LIMIT = 500;
const MAX_SUBREQUESTS_PER_REQUEST = 50;
const CACHE_SUBREQUESTS_PER_REFRESH = 3;
const MAX_RESULT_SCOREBOARD_REQUESTS = 40;
const RESULT_RETRY_INTERVAL_MS = 6 * 60 * 60 * 1000;

export class StrickApiCache extends DurableObject {
  async archiveExpiredMatches() {
    return this.ctx.storage.transaction(async (transaction) => {
      const cached = await transaction.get(CACHE_KEY);
      const history = await transaction.get(HISTORY_KEY) ?? [];
      if (!cached || !Array.isArray(cached.matches)) {
        return history;
      }

      const expired = pastMatchProposals(cached.matches);
      const upcoming = filterUpcomingMatches(cached.matches);
      if (expired.length === 0 && upcoming.length === cached.matches.length) {
        return history;
      }

      const updatedHistory = expired.length
        ? mergeMatchHistory(history, expired, MATCH_HISTORY_LIMIT)
        : history;
      const updatedCache = {
        ...cached,
        matches: upcoming,
        count: upcoming.length,
      };
      await transaction.put(CACHE_KEY, updatedCache);
      if (expired.length > 0) {
        await transaction.put(HISTORY_KEY, updatedHistory);
      }
      return updatedHistory;
    });
  }

  async fetch(request) {
    const { pathname } = new URL(request.url);

    if (request.method === "GET" && pathname === "/cache") {
      const cachedResponse = await this.ctx.storage.get(CACHE_KEY);
      return Response.json(cachedResponse ?? {
        matches: [],
        count: 0,
        last_updated: null,
      });
    }

    if (request.method === "GET" && pathname === "/history") {
      const matches = await this.archiveExpiredMatches();
      return Response.json({ matches: [...matches].reverse(), count: matches.length });
    }

    if (request.method === "GET" && pathname === "/match-stats") {
      const matchId = new URL(request.url).searchParams.get("match_id") ?? "";
      if (!/^\d+$/.test(matchId)) {
        return Response.json({ detail: "Identifiant ESPN invalide." }, { status: 400 });
      }
      const history = await this.archiveExpiredMatches();
      const cachedResponse = await this.ctx.storage.get(CACHE_KEY);
      const matches = [
        ...(Array.isArray(cachedResponse?.matches) ? cachedResponse.matches : []),
        ...history,
      ];
      const match = matches.find((item) => String(item.match_id ?? "") === matchId);
      const cached = await this.ctx.storage.get(`player-stats:${matchId}`);
      return Response.json({ match: match ?? null, cached: cached ?? null });
    }

    if (request.method === "POST" && pathname === "/match-stats") {
      const payload = await request.json();
      if (
        !/^\d+$/.test(String(payload?.match_id ?? "")) ||
        !payload?.value ||
        typeof payload.value !== "object" ||
        !Number.isFinite(payload.expires_at)
      ) {
        return Response.json({ detail: "Cache de statistiques invalide." }, { status: 400 });
      }
      await this.ctx.storage.put(
        `player-stats:${payload.match_id}`,
        { value: payload.value, expires_at: payload.expires_at },
      );
      return new Response(null, { status: 204 });
    }

    if (request.method === "POST" && pathname === "/history/results") {
      const updates = await request.json();
      if (!Array.isArray(updates)) {
        return Response.json({ detail: "Liste de résultats invalide." }, { status: 400 });
      }
      const matches = await this.ctx.storage.transaction(async (transaction) => {
        const history = await transaction.get(HISTORY_KEY) ?? [];
        const updatedHistory = applyMatchResultUpdates(history, updates);
        await transaction.put(HISTORY_KEY, updatedHistory);
        return updatedHistory;
      });
      return Response.json({ matches, count: matches.length });
    }

    if (request.method === "POST" && pathname === "/history/results-lock") {
      const acquired = await this.ctx.storage.transaction(async (transaction) => {
        const lockedAt = await transaction.get(RESULT_SYNC_LOCK_KEY);
        if (lockedAt && Date.now() - lockedAt < REFRESH_LOCK_TTL_MS) {
          return false;
        }
        await transaction.put(RESULT_SYNC_LOCK_KEY, Date.now());
        return true;
      });
      return Response.json({ acquired });
    }

    if (request.method === "POST" && pathname === "/history/results-unlock") {
      await this.ctx.storage.delete(RESULT_SYNC_LOCK_KEY);
      return new Response(null, { status: 204 });
    }

    if (request.method === "POST" && pathname === "/lock") {
      await this.archiveExpiredMatches();
      const acquired = await this.ctx.storage.transaction(async (transaction) => {
        const lockedAt = await transaction.get(LOCK_KEY);
        if (lockedAt && Date.now() - lockedAt < REFRESH_LOCK_TTL_MS) {
          return false;
        }
        await transaction.put(LOCK_KEY, Date.now());
        return true;
      });
      return Response.json({ acquired });
    }

    if (request.method === "POST" && pathname === "/unlock") {
      await this.ctx.storage.delete(LOCK_KEY);
      return new Response(null, { status: 204 });
    }

    if (request.method === "POST" && pathname === "/cache") {
      const response = await request.json();
      await this.ctx.storage.put(CACHE_KEY, response);
      return new Response(null, { status: 204 });
    }

    return Response.json({ detail: "Route inconnue." }, { status: 404 });
  }
}

async function cacheRequest(env, pathname, body) {
  const stub = env.STRICK_CACHE.getByName("matches");
  return stub.fetch(new Request(`https://cache.internal${pathname}`, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  }));
}

async function readEspnJson(fetchEspn, url) {
  const response = await fetchEspn(url, { signal: AbortSignal.timeout(10_000) });
  if (!response.ok) {
    throw new Error(`ESPN returned HTTP ${response.status}.`);
  }
  return response.json();
}

async function fetchPlayerStats(env, matchId) {
  const cacheUrl = new URL("https://cache.internal/match-stats");
  cacheUrl.searchParams.set("match_id", matchId);
  const cacheResponse = await cacheRequest(
    env,
    `${cacheUrl.pathname}${cacheUrl.search}`,
  );
  const { match, cached } = await cacheResponse.json();
  if (!match) {
    return Response.json(
      { detail: "Match absent du cache ESPN." },
      { status: 404 },
    );
  }

  const leagueId = String(match.league_id ?? "");
  if (!isEspnLeagueId(leagueId)) {
    return Response.json(
      { detail: "Compétition ESPN invalide pour cette rencontre." },
      { status: 422 },
    );
  }
  const kickoff = Date.parse(match.kickoff_utc ?? "");
  if (!Number.isFinite(kickoff)) {
    return Response.json(
      { detail: "Date de rencontre ESPN invalide." },
      { status: 422 },
    );
  }
  const mode = kickoff > Date.now() ? "season" : "match";
  if (
    cached &&
    cached.expires_at > Date.now() &&
    cached.value?.mode === mode
  ) {
    return Response.json(cached.value, { headers: { "Cache-Control": "no-store" } });
  }

  const fetchEspn = createEspnFetch(env.ESPN_EGRESS);
  let stats;
  if (mode === "season") {
    const homeTeamId = String(match.home_team_id ?? "");
    const awayTeamId = String(match.away_team_id ?? "");
    if (!/^\d+$/.test(homeTeamId) || !/^\d+$/.test(awayTeamId)) {
      return Response.json(
        { detail: "Identifiants des équipes ESPN indisponibles." },
        { status: 422 },
      );
    }
    const teamRoster = (teamId) => {
      const url = new URL(
        `https://site.api.espn.com/apis/site/v2/sports/soccer/${leagueId}/teams/${teamId}/roster`,
      );
      return readEspnJson(fetchEspn, url);
    };
    const [homeRoster, awayRoster] = await Promise.all([
      teamRoster(homeTeamId),
      teamRoster(awayTeamId),
    ]);
    stats = {
      mode: "season",
      home_team: parseSeasonRoster(homeRoster, homeTeamId, match.home_team),
      away_team: parseSeasonRoster(awayRoster, awayTeamId, match.away_team),
    };
  } else {
    const url = new URL(
      `https://site.api.espn.com/apis/site/v2/sports/soccer/${leagueId}/summary`,
    );
    url.searchParams.set("event", matchId);
    stats = {
      mode: "match",
      ...parseCompletedMatchStats(await readEspnJson(fetchEspn, url)),
    };
  }

  const result = {
    ...stats,
    source: "ESPN",
    fetched_at: new Date().toISOString(),
  };
  const saveResponse = await cacheRequest(env, "/match-stats", {
    match_id: matchId,
    value: result,
    expires_at: Date.now() + 6 * 60 * 60 * 1000,
  });
  if (!saveResponse.ok) {
    throw new Error("Impossible d’enregistrer les statistiques ESPN du match.");
  }
  return Response.json(result, { headers: { "Cache-Control": "no-store" } });
}

function isValidMatchDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00.000Z`);
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

async function refreshMatches(env, selectedDate = null) {
  const services = [
    env.SCHEDULE_1,
    env.SCHEDULE_2,
    env.SCHEDULE_3,
    env.SCHEDULE_4,
    env.SCHEDULE_5,
    env.SCHEDULE_6,
  ];
  const scheduleGroups = groupLeagueIds(ESPN_LEAGUE_IDS);
  if (scheduleGroups.length + CACHE_SUBREQUESTS_PER_REFRESH > MAX_SUBREQUESTS_PER_REQUEST) {
    throw new Error("The ESPN catalog exceeds the Workers Free-plan subrequest budget.");
  }
  const matches = [];
  let successfulRequests = 0;
  const competitionReports = [];
  const scoreboardsPerCompetition = selectedDate
    ? 3
    : SCOREBOARDS_PER_COMPETITION;

  for (let offset = 0; offset < scheduleGroups.length; offset += services.length) {
    const groupResponses = await Promise.all(
      scheduleGroups.slice(offset, offset + services.length).map(async (leagueIds, index) => {
        const service = services[(offset + index) % services.length];
        const url = new URL("https://schedule.internal/fixtures");
        url.searchParams.set("leagues", leagueIds.join(","));
        if (selectedDate) url.searchParams.set("match_date", selectedDate);
        try {
          const response = await service.fetch(url);
          if (!response.ok) {
            const detail = await response.text();
            console.error(`Schedule worker failed (${response.status}): ${detail}`);
            return {
              matches: [],
              attempted_requests: leagueIds.length * scoreboardsPerCompetition,
              failed_requests: leagueIds.length * scoreboardsPerCompetition,
              competition_coverage: leagueIds.map((league_id) => ({
                league_id,
                attempted_requests: scoreboardsPerCompetition,
                failed_requests: scoreboardsPerCompetition,
                error_summaries: [`Calendrier ESPN indisponible (HTTP ${response.status}).`],
              })),
            };
          }
          const result = await response.json();
          if (!Array.isArray(result.competition_coverage)) {
            throw new Error(
              "Service de calendrier obsolète : redéployez-le pour activer le rapport de couverture.",
            );
          }
          return result;
        } catch (error) {
          console.error("Could not call a schedule worker:", error);
          return {
            matches: [],
            attempted_requests: leagueIds.length * scoreboardsPerCompetition,
            failed_requests: leagueIds.length * scoreboardsPerCompetition,
            competition_coverage: leagueIds.map((league_id) => ({
              league_id,
              attempted_requests: scoreboardsPerCompetition,
              failed_requests: scoreboardsPerCompetition,
              error_summaries: [
                error instanceof Error
                  ? error.message
                  : "Impossible de joindre le service de calendrier ESPN.",
              ],
            })),
          };
        }
      }),
    );

    for (const result of groupResponses) {
      const requestsSucceeded = result.attempted_requests - result.failed_requests;
      successfulRequests += requestsSucceeded;
      competitionReports.push(...result.competition_coverage);
      matches.push(...result.matches);
    }
  }

  if (successfulRequests === 0) {
    throw new Error("Tous les services de calendrier ESPN sont indisponibles.");
  }

  const upcomingMatches = filterUpcomingMatches(uniqueMatches(matches))
    .sort((first, second) =>
      Date.parse(first.kickoff_utc) - Date.parse(second.kickoff_utc),
    );
  const analyzedMatches = analyzeFixtures(upcomingMatches);
  const sourceCoverage = buildScheduleCoverage(
    ESPN_LEAGUE_IDS,
    competitionReports,
    analyzedMatches,
  );

  return {
    matches: analyzedMatches,
    count: analyzedMatches.length,
    last_updated: new Date().toISOString(),
    source_coverage: sourceCoverage,
  };
}

function resultScoreboardKey(match) {
  const leagueId = String(match.league_id ?? "");
  if (!isEspnLeagueId(leagueId)) return null;

  const kickoff = Date.parse(match.kickoff_utc ?? "");
  const date = Number.isFinite(kickoff)
    ? new Date(kickoff).toISOString().slice(0, 10)
    : String(match.match_date ?? "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return null;
  return { leagueId, date, key: `${leagueId}|${date}` };
}

async function syncHistoryResults(env, history) {
  const now = Date.now();
  const candidates = history.filter((match) => {
    if (["FINAL", "POSTPONED", "CANCELLED", "UNAVAILABLE"].includes(match.result_status)) {
      return false;
    }
    const checkedAt = Date.parse(match.result_checked_at ?? "");
    return !Number.isFinite(checkedAt) || now - checkedAt >= RESULT_RETRY_INTERVAL_MS;
  });
  const groups = new Map();
  const updates = [];

  for (const match of candidates) {
    if (!match.match_id) continue;
    const scoreboard = resultScoreboardKey(match);
    if (!scoreboard) {
      if (match.match_id) {
        updates.push({
          match_id: String(match.match_id),
          result_status: "UNAVAILABLE",
          result_checked_at: new Date(now).toISOString(),
          result_sync_error: "Identifiant ESPN de compétition ou date indisponible.",
        });
      }
      continue;
    }
    const group = groups.get(scoreboard.key) ?? { ...scoreboard, matches: [] };
    group.matches.push(match);
    groups.set(scoreboard.key, group);
  }

  const orderedGroups = [...groups.values()]
    .sort((first, second) => first.date.localeCompare(second.date))
    .slice(0, MAX_RESULT_SCOREBOARD_REQUESTS);
  const fetchEspn = orderedGroups.length
    ? createEspnFetch(env.ESPN_EGRESS)
    : fetch;

  for (let offset = 0; offset < orderedGroups.length; offset += 6) {
    const batch = orderedGroups.slice(offset, offset + 6);
    const results = await Promise.all(batch.map(async (group) => {
      const url = new URL(
        `https://site.api.espn.com/apis/site/v2/sports/soccer/${group.leagueId}/scoreboard`,
      );
      url.searchParams.set("dates", group.date.replaceAll("-", ""));
      url.searchParams.set("limit", "100");

      try {
        const response = await fetchEspn(url, { signal: AbortSignal.timeout(10_000) });
        if (!response.ok) {
          throw new Error(`ESPN returned HTTP ${response.status}.`);
        }
        const scoreboard = await response.json();
        const eventsById = new Map(
          (scoreboard.events ?? []).map((event) => [String(event.id ?? ""), event]),
        );
        return {
          group,
          updates: group.matches.map((match) => {
            const result = eventsById.get(String(match.match_id ?? ""));
            const parsed = result ? parseMatchResult(result) : null;
            return {
              match_id: String(match.match_id),
              ...(parsed ?? { result_status: "AWAITING_RESULT" }),
              result_checked_at: new Date(now).toISOString(),
              result_sync_error: null,
            };
          }),
        };
      } catch (error) {
        const detail = error instanceof Error ? error.message : String(error);
        console.error(
          `Could not synchronize ESPN results for ${group.leagueId} on ${group.date}: ${detail}`,
        );
        return {
          group,
          updates: group.matches.map((match) => ({
            match_id: String(match.match_id),
            result_checked_at: new Date(now).toISOString(),
            result_sync_error: detail,
          })),
        };
      }
    }));
    for (const result of results) updates.push(...result.updates);
  }

  if (updates.length) {
    const response = await cacheRequest(env, "/history/results", updates);
    if (!response.ok) {
      throw new Error("Impossible d’enregistrer les scores ESPN synchronisés.");
    }
  }

  const updatedHistory = applyMatchResultUpdates(history, updates);
  return {
    matches: updatedHistory,
    sync: {
      checked: updates.length,
      failed: updates.filter((match) => match.result_sync_error).length,
      completed: updatedHistory.filter((match) => match.result_status === "FINAL").length,
      pending: updatedHistory.filter((match) =>
        !["FINAL", "POSTPONED", "CANCELLED", "UNAVAILABLE"].includes(match.result_status),
      ).length,
    },
  };
}

async function handleApiRequest(request, env) {
  const { pathname } = new URL(request.url);

  if (pathname === "/api/health" && request.method === "GET") {
    const response = await cacheRequest(env, "/cache");
    if (!response.ok) {
      return Response.json(
        { status: "unavailable" },
        { status: 503, headers: { "Cache-Control": "no-store" } },
      );
    }
    const cached = await response.json();
    const updatedAt = Date.parse(cached.last_updated ?? "");
    return Response.json({
      status: "ok",
      last_updated: cached.last_updated ?? null,
      data_age_seconds: Number.isFinite(updatedAt)
        ? Math.max(0, Math.floor((Date.now() - updatedAt) / 1000))
        : null,
      matches_count: filterUpcomingMatches(cached.matches ?? []).length,
      source_coverage: cached.source_coverage ?? null,
      model: getModelMetadata(),
    }, { headers: { "Cache-Control": "no-store" } });
  }

  if (pathname === "/api/matches" && request.method === "GET") {
    const response = await cacheRequest(env, "/cache");
    const cached = await response.json();
    const matches = filterUpcomingMatches(cached.matches);
    return Response.json({
      ...cached,
      matches,
      count: matches.length,
    });
  }

  if (pathname === "/api/matches/history" && request.method === "GET") {
    const lockResponse = await cacheRequest(env, "/history/results-lock", {});
    const { acquired } = await lockResponse.json();
    const historyResponse = await cacheRequest(env, "/history");
    const history = await historyResponse.json();
    let synchronized = {
      matches: history.matches ?? [],
      sync: {
        checked: 0,
        failed: 0,
        completed: (history.matches ?? []).filter((match) =>
          match.result_status === "FINAL",
        ).length,
        pending: (history.matches ?? []).filter((match) =>
          !["FINAL", "POSTPONED", "CANCELLED", "UNAVAILABLE"].includes(match.result_status),
        ).length,
      },
    };
    if (acquired) {
      try {
        synchronized = await syncHistoryResults(env, history.matches ?? []);
      } finally {
        const unlockResponse = await cacheRequest(env, "/history/results-unlock", {});
        if (!unlockResponse.ok) {
          console.error("Could not release the ESPN results synchronization lock.");
        }
      }
    }
    return Response.json({
      matches: synchronized.matches,
      count: synchronized.matches.length,
      metrics: calculatePredictionMetrics(synchronized.matches),
      result_sync: synchronized.sync,
    });
  }

  const playerStatsMatch = pathname.match(/^\/api\/matches\/(\d+)\/stats$/);
  if (playerStatsMatch && request.method === "GET") {
    try {
      return await fetchPlayerStats(env, playerStatsMatch[1]);
    } catch (error) {
      console.error("Could not load ESPN player statistics:", error);
      return Response.json(
        { detail: "Impossible de récupérer les statistiques ESPN des joueurs." },
        { status: 502 },
      );
    }
  }

  if (pathname === "/api/matches/refresh" && request.method === "POST") {
    const matchDate = new URL(request.url).searchParams.get("match_date");
    if (matchDate && !isValidMatchDate(matchDate)) {
      return Response.json(
        { detail: "La date doit être une date valide au format AAAA-MM-JJ." },
        { status: 400 },
      );
    }

    const lockResponse = await cacheRequest(env, "/lock", {});
    const { acquired } = await lockResponse.json();
    if (!acquired) {
      return Response.json(
        { detail: "Une actualisation des matchs est déjà en cours." },
        { status: 409 },
      );
    }

    try {
      const result = await refreshMatches(env, matchDate);
      if (!result) {
        return Response.json(
          { detail: "Aucun match à venir n’a été trouvé. Réessayez plus tard." },
          { status: 503 },
        );
      }

      if (!matchDate) {
        const cacheResponse = await cacheRequest(env, "/cache", result);
        if (!cacheResponse.ok) {
          throw new Error("Impossible d’enregistrer les résultats actualisés.");
        }
      }
      return Response.json(result);
    } catch (error) {
      console.error("Match refresh failed:", error);
      return Response.json(
        {
          detail: "Impossible de récupérer ou d’analyser les matchs. Vérifiez la connexion puis réessayez.",
        },
        { status: 502 },
      );
    } finally {
      try {
        const unlockResponse = await cacheRequest(env, "/unlock", {});
        if (!unlockResponse.ok) {
          console.error("Could not release the match refresh lock.");
        }
      } catch (error) {
        console.error("Could not release the match refresh lock:", error);
      }
    }
  }

  return Response.json({ detail: "Route inconnue." }, { status: 404 });
}

function privateApiResponse(response) {
  const headers = new Headers(response.headers);
  headers.set("Cache-Control", "private, no-store");
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (pathname === "/api" || pathname.startsWith("/api/")) {
      let authorization;
      try {
        authorization = await authorizeApiRequest(request, env);
      } catch (error) {
        console.error("Could not authorize API request:", error);
        return privateApiResponse(Response.json(
          { detail: "Impossible de vérifier l’accès pour le moment." },
          { status: 503 },
        ));
      }
      if (!authorization.authorized) {
        return privateApiResponse(Response.json(
          { detail: authorization.detail },
          { status: authorization.status },
        ));
      }
      return privateApiResponse(await handleApiRequest(request, env));
    }
    return env.ASSETS.fetch(request);
  },
};
