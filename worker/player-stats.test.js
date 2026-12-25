import assert from "node:assert/strict";
import test from "node:test";
import {
  parseCompletedMatchStats,
  parseSeasonRoster,
} from "./player-stats.js";

test("parses season player statistics from an ESPN team roster", () => {
  const team = parseSeasonRoster({
    athletes: [
      {
        id: "player-1",
        displayName: "A. Striker",
        jersey: "9",
        age: 25,
        displayHeight: "6' 1\"",
        displayWeight: "180 lbs",
        citizenship: "France",
        position: { abbreviation: "F" },
        statistics: {
          splits: {
            categories: [{
              stats: [
                { name: "appearances", displayValue: "12" },
                { name: "subIns", displayValue: "3" },
                { name: "totalGoals", displayValue: "7" },
                { name: "goalAssists", displayValue: "3" },
                { name: "foulsCommitted", displayValue: "5" },
                { name: "foulsSuffered", displayValue: "8" },
                { name: "goalsConceded", displayValue: "2" },
              ],
            }],
          },
        },
      },
      {
        id: "player-2",
        displayName: "Unused Player",
        statistics: {
          splits: {
            categories: [{
              stats: [{ name: "appearances", displayValue: "0" }],
            }],
          },
        },
      },
    ],
  }, "team-1", "Home Club");

  assert.equal(team.team_id, "team-1");
  assert.equal(team.name, "Home Club");
  assert.deepEqual(team.players, [{
    player_id: "player-1",
    name: "A. Striker",
    position: "F",
    jersey: "9",
    age: 25,
    height: "6' 1\"",
    weight: "180 lbs",
    nationality: "France",
    stats: {
      appearances: 12,
      substitute_appearances: 3,
      goals: 7,
      assists: 3,
      shots: null,
      shots_on_target: null,
      fouls_committed: 5,
      fouls_suffered: 8,
      saves: null,
      goals_conceded: 2,
      yellow_cards: null,
      red_cards: null,
    },
  }]);
});

test("parses match-level player and team statistics from ESPN summary", () => {
  const stats = parseCompletedMatchStats({
    rosters: [{
      homeAway: "home",
      team: { id: "team-1", displayName: "Home Club" },
      roster: [{
        athlete: {
          id: "player-1",
          displayName: "A. Striker",
          age: 25,
          displayHeight: "6' 1\"",
          displayWeight: "180 lbs",
          citizenship: "France",
        },
        position: { abbreviation: "F" },
        jersey: "9",
        stats: [
          { name: "subIns", displayValue: "1" },
          { name: "totalGoals", displayValue: "1" },
          { name: "shotsOnTarget", displayValue: "2" },
          { name: "foulsCommitted", displayValue: "2" },
          { name: "foulsSuffered", displayValue: "3" },
          { name: "goalsConceded", displayValue: "0" },
        ],
      }],
    }, {
      homeAway: "away",
      team: { id: "team-2", displayName: "Away Club" },
      roster: [],
    }],
    boxscore: {
      teams: [{
        team: { id: "team-1" },
        statistics: [
          { name: "possessionPct", displayValue: "62.5" },
          { name: "totalShots", displayValue: "14" },
        ],
      }],
    },
  });

  assert.equal(stats.home_team.name, "Home Club");
  assert.deepEqual(stats.home_team.stats, {
    possession: 62.5,
    shots: 14,
    shots_on_target: null,
    corners: null,
    fouls: null,
    accurate_passes: null,
    total_passes: null,
    yellow_cards: null,
    red_cards: null,
  });
  assert.equal(stats.home_team.players[0].stats.goals, 1);
  assert.equal(stats.home_team.players[0].stats.shots_on_target, 2);
  assert.equal(stats.home_team.players[0].stats.substitute_appearances, 1);
  assert.equal(stats.home_team.players[0].stats.fouls_committed, 2);
  assert.equal(stats.home_team.players[0].stats.fouls_suffered, 3);
  assert.equal(stats.home_team.players[0].stats.goals_conceded, 0);
  assert.equal(stats.home_team.players[0].nationality, "France");
  assert.equal(stats.away_team.players.length, 0);
});

test("surfaces unavailable ESPN roster or match statistics as errors", () => {
  assert.throws(() => parseSeasonRoster({}, "team-1", "Home Club"), /invalid team roster/);
  assert.throws(() => parseCompletedMatchStats({}), /no match or player statistics/);
});
