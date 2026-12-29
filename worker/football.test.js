import assert from "node:assert/strict";
import test from "node:test";
import {
  analyzeFixtures,
  analyzeFixture,
  applyMatchResultUpdates,
  calculatePredictionMetrics,
  filterUpcomingMatches,
  getModelMetadata,
  mergeMatchHistory,
  pastMatchProposals,
  parseUpcomingEvent,
  parseMatchResult,
  uniqueMatches,
  utcDateKey,
} from "./football.js";
import { TRAINED_MODEL } from "./trained-model.js";
import scheduleService, { fetchScheduleGroup } from "./schedule-service.js";
import { buildScheduleCoverage } from "./schedule-coverage.js";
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
      venue: {
        fullName: "Stade du Test",
        address: { city: "Paris", country: "France" },
      },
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
  assert.equal(match.home_form, "WWDWL");
  assert.equal(match.away_form, "WDLWW");
  assert.equal(match.venue_name, "Stade du Test");
  assert.equal(match.venue_city, "Paris");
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

test("does not display malformed ESPN form strings as match context", () => {
  const rawEvent = event();
  rawEvent.competitions[0].competitors[1].form = "WW?DL";

  const match = parseUpcomingEvent(rawEvent, "eng.1", now.getTime());

  assert.equal(match.home_form, "");
  assert.equal(match.away_form, "WDLWW");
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

test("parses completed ESPN scores and preserves the original archived prediction", () => {
  const parsed = parseMatchResult({
    id: "final-1",
    competitions: [{
      status: { type: { name: "STATUS_FULL_TIME", completed: true } },
      competitors: [
        { homeAway: "away", score: "1" },
        { homeAway: "home", score: "2" },
      ],
    }],
  });
  const history = [{
    match_id: "final-1",
    prob_home_win: 0.7,
    bet: "+ DE 2,5 BUTS",
  }];
  const updated = applyMatchResultUpdates(history, [{
    ...parsed,
    result_checked_at: "2026-12-22T12:00:00Z",
  }]);

  assert.deepEqual(parsed, {
    match_id: "final-1",
    result_status: "FINAL",
    home_score: 2,
    away_score: 1,
  });
  assert.equal(updated[0].prob_home_win, 0.7);
  assert.equal(updated[0].bet, "+ DE 2,5 BUTS");
  assert.equal(updated[0].home_score, 2);
});

test("does not score postponed or unfinished ESPN events as final", () => {
  assert.equal(parseMatchResult({
    id: "postponed-1",
    status: { type: { name: "STATUS_POSTPONED", state: "post", completed: false } },
  }).result_status, "POSTPONED");
  assert.equal(parseMatchResult({
    id: "live-1",
    status: { type: { name: "STATUS_IN_PROGRESS", state: "in", completed: false } },
  }).result_status, "IN_PROGRESS");
});

test("calculates proper scoring rules and over-2.5 calibration from final results", () => {
  const metrics = calculatePredictionMetrics([
    {
      model_version: "test-v1",
      result_status: "FINAL",
      home_score: 2,
      away_score: 1,
      prob_home_win: 0.7,
      prob_draw: 0.2,
      prob_away_win: 0.1,
      prob_over_2_5: 0.65,
      prob_btts: 0.7,
    },
    {
      model_version: "test-v1",
      result_status: "FINAL",
      home_score: 0,
      away_score: 1,
      prob_home_win: 0.2,
      prob_draw: 0.3,
      prob_away_win: 0.5,
      prob_over_2_5: 0.35,
      prob_btts: 0.55,
    },
    {
      model_version: "test-v1",
      result_status: "AWAITING_RESULT",
      home_score: null,
      away_score: null,
      prob_home_win: 1,
      prob_draw: 0,
      prob_away_win: 0,
    },
  ]);
  const [model] = metrics.models;

  assert.equal(metrics.completed_count, 2);
  assert.ok(Math.abs(model.brier_1x2 - 0.26) < 1e-12);
  assert.ok(Math.abs(model.brier_over_2_5 - 0.1225) < 1e-12);
  assert.ok(Math.abs(model.brier_btts - 0.19625) < 1e-12);
  assert.equal(model.calibration_over_2_5.length, 2);
  assert.ok(model.log_loss_1x2 > 0);
});

test("benchmarks each competition against strictly earlier archived league results", () => {
  const history = Array.from({ length: 20 }, (_, index) => ({
    match_id: `prior-${index}`,
    league_id: "eng.1",
    league: "Premier League",
    kickoff_utc: new Date(Date.UTC(2026, 0, index + 1, 18)).toISOString(),
    result_status: "FINAL",
    home_score: 1,
    away_score: 0,
    model_version: "old-v1",
    prob_home_win: 0.5,
    prob_draw: 0.3,
    prob_away_win: 0.2,
    prob_over_2_5: 0.5,
    prob_btts: 0.5,
  }));
  const sameKickoff = "2026-02-01T18:00:00.000Z";
  history.push(
    {
      match_id: "target-home",
      league_id: "eng.1",
      league: "Premier League",
      kickoff_utc: sameKickoff,
      result_status: "FINAL",
      home_score: 3,
      away_score: 0,
      model_version: "new-v2",
      prob_home_win: 0.45,
      prob_draw: 0.3,
      prob_away_win: 0.25,
      prob_over_2_5: 0.55,
      prob_btts: 0.5,
    },
    {
      match_id: "target-away",
      league_id: "eng.1",
      league: "Premier League",
      kickoff_utc: sameKickoff,
      result_status: "FINAL",
      home_score: 0,
      away_score: 5,
      model_version: "new-v2",
      prob_home_win: 0.45,
      prob_draw: 0.3,
      prob_away_win: 0.25,
      prob_over_2_5: 0.55,
      prob_btts: 0.5,
    },
  );

  const metrics = calculatePredictionMetrics(history);
  const comparison = metrics.competition_metrics.find(
    (item) => item.model_version === "new-v2",
  );

  assert.equal(metrics.models[0].model_version, "new-v2");
  assert.equal(comparison.completed_count, 2);
  assert.equal(comparison.comparison_count, 2);
  assert.equal(comparison.league_average.average_home_goals, 1);
  assert.equal(comparison.league_average.average_away_goals, 0);
  assert.equal(comparison.model.brier_1x2_count, 2);
  assert.ok(Number.isFinite(comparison.league_average.brier_1x2));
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
  assert.equal(result.data_coverage.used_fallback, true);
  assert.equal(result.data_coverage.home_team.recent_matches, 0);
  assert.equal(
    result.data_coverage.home_team.window,
    TRAINED_MODEL.team_history_window ??
      (TRAINED_MODEL.features.length > 14 ? 10 : 5),
  );
});

test("uses away defence and league goal rates in the inference Poisson baseline", () => {
  const leafTree = {
    left: [-1],
    right: [-1],
    feature: [-2],
    threshold: [-2],
    value: [2.5],
  };
  const model = {
    version: "espn-hybrid-test",
    features: Array(22).fill("feature"),
    blend_weights: { home: 0, away: 0 },
    global_baseline: { home: 1.45, away: 1.15 },
    leagues: { "eng.1": { home: 1.5, away: 1.0 } },
    teams: {
      home: {
        home_stats: [2.0, 1.0, 52.0, 5.0, 12.0, 3.0, 10.0, 1.8, 0.9, 1500.0],
        matches: 5,
        home_matches: 5,
      },
      away: {
        away_stats: [1.5, 0.5, 48.0, 4.0, 10.0, 2.0, 12.0, 1.2, 0.7, 1500.0],
        matches: 5,
        away_matches: 5,
      },
    },
    forests: { home: [leafTree], away: [leafTree] },
  };
  const result = analyzeFixture({
    home_team_id: "home",
    away_team_id: "away",
    league_id: "eng.1",
    match_date: "2026-12-22",
    match_time: "18:30",
  }, model);

  assert.equal(result.expected_home_goals, 0.67);
  assert.equal(result.expected_away_goals, 1.5);
});

test("exposes the active model metadata for runtime health checks", () => {
  const metadata = getModelMetadata();

  assert.equal(metadata.version, TRAINED_MODEL.version);
  assert.deepEqual(metadata.training_seasons, TRAINED_MODEL.training_seasons);
  assert.equal(metadata.data_through, TRAINED_MODEL.data_through);
  assert.equal(metadata.training_matches, TRAINED_MODEL.training_matches);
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
  assert.equal(result.data_coverage.used_fallback, false);
  assert.ok(result.data_coverage.home_team.recent_matches > 0);
  assert.ok(result.data_coverage.home_team.data_through);
  assert.equal(result.recent_goal_stats.window, TRAINED_MODEL.team_window);
  assert.deepEqual(
    result.recent_goal_stats.home_team,
    TRAINED_MODEL.teams[homeTeamId].recent_goal_stats,
  );
});

test("uses opponent-adjusted context features in Worker inference", () => {
  const contextFeatureIndex = TRAINED_MODEL.features.indexOf(
    "home_attack_minus_away_defense_10",
  );
  assert.ok(contextFeatureIndex >= 0);

  const homeStats = Array(TRAINED_MODEL.team_feature_count).fill(0);
  const awayStats = Array(TRAINED_MODEL.team_feature_count).fill(0);
  const homeIndex = (name) => TRAINED_MODEL.team_feature_names.indexOf(name);
  homeStats[homeIndex("goals_for_10")] = 3;
  homeStats[homeIndex("goals_against_10")] = 0.5;
  homeStats[homeIndex("elo_rating")] = 1600;
  homeStats[homeIndex("schedule_opponent_elo_5")] = 1520;
  awayStats[homeIndex("goals_for_10")] = 1;
  awayStats[homeIndex("goals_against_10")] = 1.5;
  awayStats[homeIndex("elo_rating")] = 1400;
  awayStats[homeIndex("schedule_opponent_elo_5")] = 1480;

  const model = {
    ...TRAINED_MODEL,
    teams: {
      home: {
        home_stats: homeStats,
        matches: 20,
        home_matches: 10,
      },
      away: {
        away_stats: awayStats,
        matches: 20,
        away_matches: 10,
      },
    },
    blend_weights: { home: 1, away: 1 },
    forests: {
      home: [{
        left: [1, -1, -1],
        right: [2, -1, -1],
        feature: [contextFeatureIndex, -2, -2],
        threshold: [0, -2, -2],
        value: [0, 0.5, 3],
      }],
      away: [{
        left: [-1],
        right: [-1],
        feature: [-2],
        threshold: [-2],
        value: [1],
      }],
    },
  };

  const result = analyzeFixture({
    home_team_id: "home",
    away_team_id: "away",
    league_id: "eng.1",
    match_date: "2026-12-29",
    match_time: "18:30",
  }, model);

  assert.equal(result.expected_home_goals, 3);
});

test("shows recent goal splits without changing goal probabilities", () => {
  const [homeTeamId, awayTeamId] = Object.keys(TRAINED_MODEL.teams);
  const fixture = parseUpcomingEvent(
    event({ homeTeamId, awayTeamId }),
    "eng.1",
    now.getTime(),
  );
  const homeStats = {
    home: {
      matches: 3,
      goals_for: 5,
      goals_against: 2,
      goals_for_per_match: 1.67,
      goals_against_per_match: 0.67,
    },
    away: {
      matches: 2,
      goals_for: 1,
      goals_against: 3,
      goals_for_per_match: 0.5,
      goals_against_per_match: 1.5,
    },
  };
  const model = {
    ...TRAINED_MODEL,
    teams: {
      ...TRAINED_MODEL.teams,
      [homeTeamId]: {
        ...TRAINED_MODEL.teams[homeTeamId],
        recent_goal_stats: homeStats,
      },
    },
  };
  const baseline = analyzeFixture(fixture, TRAINED_MODEL);
  const result = analyzeFixture(fixture, model);

  assert.deepEqual(result.recent_goal_stats.home_team, homeStats);
  assert.equal(result.recent_goal_stats.window, 10);
  assert.equal(result.recent_goal_stats.scope, "all_competitions");
  for (const key of [
    "expected_home_goals",
    "expected_away_goals",
    "prob_over_2_5",
    "prob_under_2_5",
    "prob_btts",
  ]) {
    assert.equal(result[key], baseline[key]);
  }
});

test("flags fallback when a team has history but no compatible stored feature vector", () => {
  const [homeTeamId] = Object.keys(TRAINED_MODEL.teams);
  const fixture = parseUpcomingEvent(
    event({ homeTeamId, awayTeamId: "unknown-away" }),
    "eng.1",
    now.getTime(),
  );
  const model = {
    ...TRAINED_MODEL,
    teams: {
      ...TRAINED_MODEL.teams,
      [homeTeamId]: { matches: 3 },
    },
  };

  const result = analyzeFixture(fixture, model);

  assert.equal(result.data_coverage.home_team.recent_matches, 3);
  assert.equal(result.data_coverage.home_team.used_fallback, true);
  assert.equal(result.data_coverage.used_fallback, true);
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
  assert.equal(result.competition_coverage.length, 6);
  assert.deepEqual(result.competition_coverage[0], {
    league_id: ESPN_LEAGUE_IDS[0],
    attempted_requests: 8,
    failed_requests: 0,
    fixtures: 0,
    error_summaries: [],
  });
});

test("routes schedule requests through the configured ESPN egress binding", async () => {
  const requests = [];
  const response = await scheduleService.fetch(
    new Request("https://schedule.internal/fixtures?leagues=gre.1"),
    {
      ESPN_EGRESS: {
        async fetch(input, init) {
          requests.push({ url: new URL(input).href, signal: init.signal });
          return Response.json({
            leagues: [{ name: "Greek Super League" }],
            events: [],
          });
        },
      },
    },
  );

  assert.equal(response.status, 200);
  assert.equal(requests.length, 8);
  assert.ok(requests.every(({ url }) =>
    url.startsWith("https://site.api.espn.com/apis/site/v2/sports/soccer/gre.1/scoreboard?"),
  ));
  const result = await response.json();
  assert.equal(result.failed_requests, 0);
  assert.equal(result.competition_coverage[0].league_id, "gre.1");
});

test("fetches only the selected ESPN scoreboard date", async () => {
  const requestedUrls = [];
  const result = await fetchScheduleGroup(
    "eng.1",
    async (input) => {
      requestedUrls.push(new URL(input));
      return Response.json({
        leagues: [{ name: "Premier League" }],
        events: [event({
          id: "selected-date",
          date: "2026-12-26T18:30:00Z",
        })],
      });
    },
    now,
    "2026-12-26",
  );

  assert.equal(requestedUrls.length, 3);
  assert.deepEqual(
    requestedUrls.map((url) => url.searchParams.get("dates")),
    ["20261225", "20261226", "20261227"],
  );
  assert.equal(result.attempted_requests, 3);
  assert.equal(result.matches[0].match_id, "selected-date");
  assert.equal(result.matches[0].match_date, "2026-12-26");
});

test("rejects invalid selected match dates", async () => {
  await assert.rejects(
    fetchScheduleGroup("eng.1", async () => Response.json({ events: [] }), now, "2026-02-30"),
    /valid YYYY-MM-DD date/,
  );
});

test("passes the selected date through the schedule worker endpoint", async () => {
  const requestedUrls = [];
  const response = await scheduleService.fetch(
    new Request(
      "https://schedule.internal/fixtures?leagues=eng.1&match_date=2026-12-26",
    ),
    {
      ESPN_EGRESS: {
        async fetch(input) {
          requestedUrls.push(new URL(input));
          return Response.json({ events: [] });
        },
      },
    },
  );

  assert.equal(response.status, 200);
  assert.equal(requestedUrls.length, 3);
  assert.deepEqual(
    requestedUrls.map((url) => url.searchParams.get("dates")),
    ["20261225", "20261226", "20261227"],
  );
});

test("reports partial ESPN schedule failures by competition", async () => {
  let calls = 0;
  const result = await fetchScheduleGroup(
    "eng.1",
    async () => {
      calls += 1;
      return calls === 1
        ? new Response(null, { status: 503 })
        : Response.json({ events: [] });
    },
    now,
  );

  assert.equal(result.attempted_requests, 8);
  assert.equal(result.failed_requests, 1);
  assert.deepEqual(result.competition_coverage, [{
    league_id: "eng.1",
    attempted_requests: 8,
    failed_requests: 1,
    fixtures: 0,
    error_summaries: ["ESPN returned HTTP 503."],
  }]);
});

test("returns complete failure coverage when every ESPN scoreboard request fails", async () => {
  const result = await fetchScheduleGroup(
    "eng.1",
    async () => new Response(null, { status: 503 }),
    now,
  );

  assert.equal(result.attempted_requests, 8);
  assert.equal(result.failed_requests, 8);
  assert.deepEqual(result.competition_coverage, [{
    league_id: "eng.1",
    attempted_requests: 8,
    failed_requests: 8,
    fixtures: 0,
    error_summaries: ["ESPN returned HTTP 503."],
  }]);
});

test("summarizes complete, partial, unavailable, and fixture coverage", () => {
  const coverage = buildScheduleCoverage(
    ["eng.1", "esp.1", "fifa.world"],
    [
      { league_id: "eng.1", attempted_requests: 8, failed_requests: 0 },
      {
        league_id: "esp.1",
        attempted_requests: 8,
        failed_requests: 2,
        error_summaries: ["ESPN returned HTTP 503."],
      },
      { league_id: "fifa.world", attempted_requests: 8, failed_requests: 8 },
    ],
    [{ league_id: "eng.1" }, { league_id: "eng.1" }],
  );

  assert.equal(coverage.status, "partial");
  assert.equal(coverage.competitions_requested, 3);
  assert.equal(coverage.competitions_with_data, 2);
  assert.equal(coverage.competitions_with_fixtures, 1);
  assert.equal(coverage.competitions_complete, 1);
  assert.equal(coverage.competitions_partial, 1);
  assert.equal(coverage.competitions_unavailable, 1);
  assert.equal(coverage.scoreboard_requests_attempted, 24);
  assert.equal(coverage.scoreboard_requests_failed, 10);
  assert.deepEqual(
    coverage.failed_competitions.map((competition) => competition.status),
    ["partial", "unavailable"],
  );
  assert.deepEqual(coverage.failed_competitions[0].error_summaries, [
    "ESPN returned HTTP 503.",
  ]);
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
