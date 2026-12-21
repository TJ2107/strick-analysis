import assert from "node:assert/strict";
import test from "node:test";
import {
  analyzeFixture,
  filterUpcomingMatches,
  parseUpcomingEvent,
  uniqueMatches,
  utcDateKey,
} from "./football.js";
import { fetchScheduleGroup } from "./schedule-service.js";

const now = new Date("2026-12-21T12:00:00.000Z");

function event({
  id = "fixture-1",
  date = "2026-12-22T18:30:00Z",
  state = "pre",
  completed = false,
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
          team: { displayName: "Away Club" },
        },
        {
          homeAway: "home",
          form: "WWDWL",
          team: { displayName: "Home Club" },
        },
      ],
    }],
  };
}

test("parses ESPN fixtures with the actual home and away names", () => {
  const match = parseUpcomingEvent(event(), "eng.1", now.getTime());

  assert.equal(match.home_team, "Home Club");
  assert.equal(match.away_team, "Away Club");
  assert.equal(match.match_date, "2026-12-22");
  assert.equal(match.match_time, "18:30");
  assert.equal(match.league, "Premier League");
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

test("deduplicates matches by ESPN event ID", () => {
  const fixtures = [
    { match_id: "one", home_team: "A", away_team: "B", match_date: "2026-12-22" },
    { match_id: "one", home_team: "A", away_team: "B", match_date: "2026-12-22" },
  ];

  assert.equal(uniqueMatches(fixtures).length, 1);
});

test("produces bounded probabilities from recent form", () => {
  const fixture = parseUpcomingEvent(event(), "eng.1", now.getTime());
  const result = analyzeFixture(fixture);

  assert.ok(result.prob_under_2_5 >= 0 && result.prob_under_2_5 <= 1);
  assert.ok(result.prob_over_2_5 >= 0 && result.prob_over_2_5 <= 1);
  assert.ok(result.prob_btts >= 0 && result.prob_btts <= 1);
  assert.equal(result.prob_under_2_5 + result.prob_over_2_5, 1);
  assert.equal(result.analysis_status, "FORM_ESTIMATE");
});

test("requests at most 48 scoreboards per six-league service", async () => {
  let calls = 0;
  const result = await fetchScheduleGroup(
    { LEAGUE_IDS: "eng.1,esp.1,ger.1,ita.1,fra.1,usa.1" },
    async () => {
      calls += 1;
      return Response.json({ events: [] });
    },
    now,
  );

  assert.equal(calls, 48);
  assert.equal(result.attempted_requests, 48);
  assert.equal(result.failed_requests, 0);
});

test("rejects schedule groups that exceed the Free-plan subrequest budget", async () => {
  await assert.rejects(
    fetchScheduleGroup(
      { LEAGUE_IDS: "eng.1,esp.1,ger.1,ita.1,fra.1,usa.1,por.1" },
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
