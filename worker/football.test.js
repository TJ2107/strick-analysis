import assert from "node:assert/strict";
import test from "node:test";
import {
  analyzeFixtures,
  analyzeFixture,
  filterUpcomingMatches,
  mergeMatchHistory,
  pastMatchProposals,
  parseUpcomingEvent,
  uniqueMatches,
  utcDateKey,
} from "./football.js";
import { TRAINED_MODEL } from "./trained-model.js";
import { fetchScheduleGroup } from "./schedule-service.js";
import {
  ESPN_LEAGUE_IDS,
  getConfederation,
  groupLeagueIds,
} from "./leagues.js";

const now = new Date("2026-12-21T12:00:00.000Z");

function event({
  id = "fixture-1",
  date = "2026-12-22T18:30:00Z",
  state = "pre",
  completed = false,
  homeTeamId = "home-1",
  awayTeamId = "away-1",
} = {}) {
  return {
    id,
    date,
    season: { year: 2026 },
    status: { type: { name: "STATUS_SCHEDULED", state, completed } },
    competitions: [{
      competitors: [
        {
          homeAway: "away",
          form: "WDLWW",
          team: { id: awayTeamId, displayName: "Away Club" },
        },
        {
          homeAway: "home",
          form: "WWDWL",
          team: { id: homeTeamId, displayName: "Home Club" },
        },
      ],
    }],
  };
}

test("parses ESPN fixtures with the actual home and away names", () => {
  const match = parseUpcomingEvent(event(), "eng.1", now.getTime(), "English Premier League");

  assert.equal(match.home_team, "Home Club");
  assert.equal(match.away_team, "Away Club");
  assert.equal(match.home_team_id, "home-1");
  assert.equal(match.away_team_id, "away-1");
  assert.equal(match.match_date, "2026-12-22");
  assert.equal(match.match_time, "18:30");
  assert.equal(match.league_id, "eng.1");
  assert.equal(match.league, "Premier League");
  assert.equal(match.confederation, "UEFA");
});

test("uses ESPN competition names and classifies competitions by confederation", () => {
  const match = parseUpcomingEvent(
    event(),
    "mex.1",
    now.getTime(),
    "Mexican Liga BBVA MX",
  );

  assert.equal(match.league, "Mexican Liga BBVA MX");
  assert.equal(match.confederation, "CONCACAF");
  assert.equal(getConfederation("fifa.worldq.ofc"), "OFC");
  assert.equal(getConfederation("global.finalissima"), "International");
});

test("groups every verified ESPN competition within the per-request budget", () => {
  const groups = groupLeagueIds();
  const groupedIds = groups.flat();

  assert.equal(groupedIds.length, ESPN_LEAGUE_IDS.length);
  assert.equal(new Set(groupedIds).size, ESPN_LEAGUE_IDS.length);
  assert.ok(groups.every((group) => group.length <= 6));
  assert.equal(groups.length, 38);
  assert.ok(groups.length + 3 <= 50);
});

test("excludes played, live, and malformed fixtures", () => {
  assert.equal(parseUpcomingEvent(event({ date: "2026-12-20T18:30:00Z" }), "eng.1", now), null);
  assert.equal(parseUpcomingEvent(event({ state: "in" }), "eng.1", now), null);
  assert.equal(parseUpcomingEvent(event({ completed: true }), "eng.1", now), null);
  assert.equal(parseUpcomingEvent({ ...event(), competitions: [] }, "eng.1", now), null);
});

test("filters cached fixtures after their kickoff time", () => {
  const fixtures = [
    { match_date: "2026-12-21", match_time: "11:00", status: "UPCOMING" },
    { match_date: "2026-12-22", match_time: "18:30", status: "UPCOMING" },
    { match_date: "2026-12-22", match_time: "18:30", status: "FINISHED" },
  ];

  assert.equal(filterUpcomingMatches(fixtures, now.getTime()).length, 1);
});

test("archives expired proposals without including upcoming or cancelled fixtures", () => {
  const fixtures = [
    {
      match_id: "past",
      kickoff_utc: "2026-12-20T18:00:00Z",
      status: "UPCOMING",
    },
    {
      match_id: "future",
      kickoff_utc: "2026-12-22T18:30:00Z",
      status: "UPCOMING",
    },
    {
      match_id: "cancelled",
      kickoff_utc: "2026-12-20T18:00:00Z",
      status: "CANCELLED",
    },
  ];

  assert.deepEqual(
    pastMatchProposals(fixtures, now.getTime()).map((match) => match.match_id),
    ["past"],
  );
  assert.deepEqual(
    mergeMatchHistory(
      [{ match_id: "past", kickoff_utc: "2026-12-21T00:00:00Z" }],
      [
        { match_id: "past", kickoff_utc: "2026-12-21T00:00:00Z" },
        { match_id: "older", kickoff_utc: "2026-12-19T00:00:00Z" },
      ],
      2,
    )
      .map((match) => match.match_id),
    ["older", "past"],
  );
});

test("deduplicates matches by ESPN event ID", () => {
  const fixtures = [
    { match_id: "one", home_team: "A", away_team: "B", match_date: "2026-12-22" },
    { match_id: "one", home_team: "A", away_team: "B", match_date: "2026-12-22" },
  ];

  assert.equal(uniqueMatches(fixtures).length, 1);
});

test("produces bounded probabilities from the trained Poisson and ML model", () => {
  const fixture = parseUpcomingEvent(event(), "eng.1", now.getTime());
  const result = analyzeFixture(fixture);

  assert.ok(result.expected_home_goals > 0);
  assert.ok(result.expected_away_goals > 0);
  assert.ok(result.prob_under_2_5 >= 0 && result.prob_under_2_5 <= 1);
  assert.ok(result.prob_over_2_5 >= 0 && result.prob_over_2_5 <= 1);
  assert.ok(result.prob_btts >= 0 && result.prob_btts <= 1);
  assert.ok(result.prob_home_win >= 0 && result.prob_home_win <= 1);
  assert.ok(result.prob_draw >= 0 && result.prob_draw <= 1);
  assert.ok(result.prob_away_win >= 0 && result.prob_away_win <= 1);
  assert.equal(result.prob_under_2_5 + result.prob_over_2_5, 1);
  assert.ok(Math.abs(
    result.prob_home_win + result.prob_draw + result.prob_away_win - 1,
  ) < 0.02);
  assert.match(result.model_version, /^espn-hybrid-/);
  assert.equal(result.analysis_status, "ESPN_HYBRID_ML_POISSON");
});

test("analyzes every fixture without treating its array index as the model", () => {
  const fixtures = [
    parseUpcomingEvent(event(), "eng.1", now.getTime()),
    parseUpcomingEvent(
      event({ id: "fixture-2", homeTeamId: "home-2", awayTeamId: "away-2" }),
      "eng.1",
      now.getTime(),
    ),
  ];

  const results = analyzeFixtures(fixtures);

  assert.equal(results.length, 2);
  assert.ok(results.every((match) => match.model_version === TRAINED_MODEL.version));
  assert.ok(results.every((match) => Number.isFinite(match.expected_home_goals)));
});

test("uses the exported ESPN team histories for known teams", () => {
  const [homeTeamId, awayTeamId] = Object.keys(TRAINED_MODEL.teams);
  const fixture = parseUpcomingEvent(
    event({ homeTeamId, awayTeamId }),
    "eng.1",
    now.getTime(),
  );
  const result = analyzeFixture(fixture);

  assert.equal(result.home_team_id, homeTeamId);
  assert.equal(result.away_team_id, awayTeamId);
  assert.ok(Number.isFinite(result.expected_home_goals));
  assert.ok(Number.isFinite(result.expected_away_goals));
});

test("requests at most 48 scoreboards per six-league service invocation", async () => {
  let calls = 0;
  const result = await fetchScheduleGroup(
    ESPN_LEAGUE_IDS.slice(0, 6).join(","),
    async () => {
      calls += 1;
      return Response.json({ leagues: [{ name: "Test League" }], events: [] });
    },
    now,
  );

  assert.equal(calls, 48);
  assert.equal(result.attempted_requests, 48);
  assert.equal(result.failed_requests, 0);
});

test("rejects league identifiers outside the verified ESPN catalog", async () => {
  await assert.rejects(
    fetchScheduleGroup("unknown.league", async () => Response.json({ events: [] }), now),
    /valid ESPN league identifiers/,
  );
});

test("rejects schedule groups that exceed the Free-plan subrequest budget", async () => {
  await assert.rejects(
    fetchScheduleGroup(
      ESPN_LEAGUE_IDS.slice(0, 7).join(","),
      async () => Response.json({ events: [] }),
      now,
    ),
    /exceeds the 48-request Free-plan budget/,
  );
});

test("formats date offsets using UTC", () => {
  assert.equal(utcDateKey(now, 0), "20261221");
  assert.equal(utcDateKey(now, 7), "20261228");
});
