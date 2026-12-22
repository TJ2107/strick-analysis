import { DurableObject } from "cloudflare:workers";
import {
  analyzeFixtures,
  filterUpcomingMatches,
  mergeMatchHistory,
  pastMatchProposals,
  uniqueMatches,
} from "./football.js";
import {
  ESPN_LEAGUE_IDS,
  groupLeagueIds,
} from "./leagues.js";

const CACHE_KEY = "matches-response";
const HISTORY_KEY = "match-history";
const LOCK_KEY = "refresh-lock";
const REFRESH_LOCK_TTL_MS = 120_000;
const MATCH_HISTORY_LIMIT = 500;
const MAX_SUBREQUESTS_PER_REQUEST = 50;
const CACHE_SUBREQUESTS_PER_REFRESH = 3;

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

async function refreshMatches(env) {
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
  let successfulGroups = 0;
  let successfulRequests = 0;
  let failedRequests = 0;

  for (let offset = 0; offset < scheduleGroups.length; offset += services.length) {
    const groupResponses = await Promise.all(
      scheduleGroups.slice(offset, offset + services.length).map(async (leagueIds, index) => {
        const service = services[(offset + index) % services.length];
        const url = new URL("https://schedule.internal/fixtures");
        url.searchParams.set("leagues", leagueIds.join(","));
        try {
          const response = await service.fetch(url);
          if (!response.ok) {
            const detail = await response.text();
            console.error(`Schedule worker failed (${response.status}): ${detail}`);
            return null;
          }
          return await response.json();
        } catch (error) {
          console.error("Could not call a schedule worker:", error);
          return null;
        }
      }),
    );

    for (const result of groupResponses) {
      if (result) {
        successfulGroups += 1;
        successfulRequests += result.attempted_requests - result.failed_requests;
        failedRequests += result.failed_requests;
        matches.push(...result.matches);
      }
    }
  }

  if (successfulGroups === 0) {
    throw new Error("Tous les services de calendrier ESPN sont indisponibles.");
  }

  const upcomingMatches = filterUpcomingMatches(uniqueMatches(matches))
    .sort((first, second) =>
      Date.parse(first.kickoff_utc) - Date.parse(second.kickoff_utc),
    );
  if (!upcomingMatches.length) {
    if (failedRequests > 0 || successfulRequests === 0) {
      throw new Error("ESPN returned incomplete schedule data and no upcoming fixtures.");
    }
    return null;
  }

  const analyzedMatches = analyzeFixtures(upcomingMatches);

  return {
    matches: analyzedMatches,
    count: analyzedMatches.length,
    last_updated: new Date().toISOString(),
  };
}

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);

    if (pathname === "/api/health" && request.method === "GET") {
      return Response.json({ status: "ok" });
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
      return cacheRequest(env, "/history");
    }

    if (pathname === "/api/matches/refresh" && request.method === "POST") {
      const lockResponse = await cacheRequest(env, "/lock", {});
      const { acquired } = await lockResponse.json();
      if (!acquired) {
        return Response.json(
          { detail: "Une actualisation des matchs est déjà en cours." },
          { status: 409 },
        );
      }

      try {
        const result = await refreshMatches(env);
        if (!result) {
          return Response.json(
            { detail: "Aucun match à venir n’a été trouvé. Réessayez plus tard." },
            { status: 503 },
          );
        }

        const cacheResponse = await cacheRequest(env, "/cache", result);
        if (!cacheResponse.ok) {
          throw new Error("Impossible d’enregistrer les résultats actualisés.");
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

    if (pathname === "/api" || pathname.startsWith("/api/")) {
      return Response.json({ detail: "Route inconnue." }, { status: 404 });
    }

    return env.ASSETS.fetch(request);
  },
};
