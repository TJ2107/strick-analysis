import { getConfederation } from "./leagues.js";
import { TRAINED_MODEL } from "./trained-model.js";

export function getModelMetadata() {
  return {
    version: TRAINED_MODEL.version,
    training_seasons: TRAINED_MODEL.training_seasons,
    data_through: TRAINED_MODEL.data_through,
    training_matches: TRAINED_MODEL.training_matches,
  };
}

export const LEAGUE_NAMES = {
  "eng.1": "Premier League",
  "esp.1": "La Liga",
  "ger.1": "Bundesliga",
  "ita.1": "Serie A",
  "fra.1": "Ligue 1",
  "usa.1": "MLS",
  "uefa.champions": "Champions League",
  "uefa.europa": "Europa League",
  "uefa.europa.conf": "UEFA Conference League",
  "caf.champions": "CAF Champions League",
  "caf.confederation": "CAF Confederation Cup",
  "por.1": "Primeira Liga",
  "tur.1": "Süper Lig",
  "bel.1": "Jupiler Pro League",
  "gre.1": "Super League Greece",
  "ned.1": "Eredivisie",
  "sui.1": "Swiss Super League",
  "ksa.1": "Saudi Pro League",
  "rsa.1": "South African Premier Division",
  "fra.2": "Ligue 2",
  "eng.2": "Championship",
  "esp.w.1": "Liga F",
  "esp.2": "LaLiga 2",
  "isr.1": "Israeli Premier League",
  "sco.1": "Scottish Premiership",
  "rus.1": "Russian Premier League",
  "den.1": "Danish Superliga",
  "nor.1": "Norwegian Eliteserien",
  "swe.1": "Swedish Allsvenskan",
};

const NON_UPCOMING_STATUSES = new Set([
  "CANCELLED",
  "CANCELED",
  "ENDED",
  "FINAL",
  "FINISHED",
  "FULL_TIME",
  "IN_PLAY",
  "IN_PROGRESS",
  "LIVE",
  "POSTPONED",
  "SUSPENDED",
]);
const NON_ARCHIVABLE_STATUSES = new Set([
  "CANCELLED",
  "CANCELED",
  "POSTPONED",
]);
const MIN_LEAGUE_BASELINE_HISTORY = 20;
const MIN_COMPETITION_REVIEW_SAMPLES = 30;

function round(value, digits = 2) {
  const scale = 10 ** digits;
  return Math.round((value + Number.EPSILON) * scale) / scale;
}

function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
}

function teamRecentGoalStats(teamId, model) {
  return model.teams[String(teamId ?? "")]?.recent_goal_stats ?? null;
}

function parseKickoff(match) {
  if (match.kickoff_utc) {
    const timestamp = Date.parse(match.kickoff_utc);
    return Number.isNaN(timestamp) ? null : timestamp;
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(match.match_date ?? "")) {
    return null;
  }
  if (!/^\d{2}:\d{2}$/.test(match.match_time ?? "")) {
    return null;
  }
  const timestamp = Date.parse(`${match.match_date}T${match.match_time}:00Z`);
  return Number.isNaN(timestamp) ? null : timestamp;
}

export function parseUpcomingEvent(event, leagueId, now = Date.now(), leagueName) {
  const kickoff = Date.parse(event?.date ?? "");
  const status = event?.status?.type ?? {};
  const statusName = String(status.name ?? "").toUpperCase();
  const statusState = String(status.state ?? "").toLowerCase();
  if (
    !Number.isFinite(kickoff) ||
    kickoff <= now ||
    status.completed === true ||
    statusState === "in" ||
    statusState === "post" ||
    NON_UPCOMING_STATUSES.has(statusName)
  ) {
    return null;
  }

  const competitors = event?.competitions?.[0]?.competitors ?? [];
  if (competitors.length < 2) {
    return null;
  }
  const home = competitors.find((competitor) => competitor.homeAway === "home") ?? competitors[0];
  const away = competitors.find((competitor) => competitor.homeAway === "away") ?? competitors[1];
  const homeTeam = String(home?.team?.displayName ?? "").trim();
  const awayTeam = String(away?.team?.displayName ?? "").trim();
  if (
    homeTeam.length < 2 ||
    awayTeam.length < 2 ||
    homeTeam.length > 80 ||
    awayTeam.length > 80 ||
    homeTeam.toLowerCase() === awayTeam.toLowerCase()
  ) {
    return null;
  }

  const date = new Date(kickoff);
  const seasonYear = Number(event?.season?.year);
  const seasonStartYear = Number.isInteger(seasonYear)
    ? seasonYear
    : date.getUTCMonth() >= 7
      ? date.getUTCFullYear()
      : date.getUTCFullYear() - 1;
  const competition = event.competitions?.[0] ?? {};
  const venue = competition.venue ?? event.venue ?? {};
  const venueAddress = venue.address ?? {};

  return {
    match_id: String(event.id ?? `${homeTeam}-${awayTeam}-${date.toISOString()}`),
    home_team: homeTeam,
    away_team: awayTeam,
    home_team_id: String(home?.team?.id ?? ""),
    away_team_id: String(away?.team?.id ?? ""),
    match_date: date.toISOString().slice(0, 10),
    match_time: date.toISOString().slice(11, 16),
    kickoff_utc: date.toISOString(),
    season: `${seasonStartYear}-${seasonStartYear + 1}`,
    league_id: leagueId,
    league: (LEAGUE_NAMES[leagueId] ?? String(leagueName ?? "").trim()) || leagueId,
    confederation: getConfederation(leagueId),
    status: "UPCOMING",
    source: "ESPN",
    home_form: parseTeamForm(home.form ?? home.team?.form),
    away_form: parseTeamForm(away.form ?? away.team?.form),
    venue_name: String(venue.fullName ?? venue.name ?? "").trim(),
    venue_city: String(venueAddress.city ?? "").trim(),
    venue_country: String(venueAddress.country ?? "").trim(),
  };
}

function parseTeamForm(value) {
  const form = String(value ?? "").trim().toUpperCase();
  return /^[WDL]{1,10}$/.test(form) ? form : "";
}

export function uniqueMatches(matches) {
  const seen = new Set();
  return matches.filter((match) => {
    const identifier = match.match_id ||
      `${match.home_team.toLowerCase()}|${match.away_team.toLowerCase()}|${match.match_date}`;
    if (seen.has(identifier)) {
      return false;
    }
    seen.add(identifier);
    return true;
  });
}

export function filterUpcomingMatches(matches, now = Date.now()) {
  return matches.filter((match) => {
    const kickoff = parseKickoff(match);
    const status = String(match.status ?? "UPCOMING").toUpperCase().replaceAll(" ", "_");
    return (
      Number.isFinite(kickoff) &&
      kickoff > now &&
      !NON_UPCOMING_STATUSES.has(status)
    );
  });
}

export function pastMatchProposals(matches, now = Date.now()) {
  return matches.filter((match) => {
    const status = String(match.status ?? "").toUpperCase().replaceAll(" ", "_");
    const kickoff = parseKickoff(match);
    return (
      kickoff !== null &&
      kickoff <= now &&
      !NON_ARCHIVABLE_STATUSES.has(status)
    );
  });
}

export function mergeMatchHistory(history, matches, limit = 500) {
  return uniqueMatches([...history, ...matches])
    .sort((first, second) =>
      (parseKickoff(first) ?? 0) - (parseKickoff(second) ?? 0),
    )
    .slice(-limit);
}

export function parseMatchResult(event) {
  const matchId = String(event?.id ?? "").trim();
  if (!matchId) return null;

  const status = event?.status?.type ?? event?.competitions?.[0]?.status?.type ?? {};
  const statusName = String(status.name ?? "").toUpperCase();
  const competitors = event?.competitions?.[0]?.competitors ?? [];
  const home = competitors.find((competitor) => competitor.homeAway === "home");
  const away = competitors.find((competitor) => competitor.homeAway === "away");
  if (statusName.includes("POSTPON")) {
    return { match_id: matchId, result_status: "POSTPONED" };
  }
  if (statusName.includes("CANCEL")) {
    return { match_id: matchId, result_status: "CANCELLED" };
  }
  if (status.state === "in") {
    return { match_id: matchId, result_status: "IN_PROGRESS" };
  }
  if (
    status.completed !== true ||
    !home ||
    !away ||
    !validScore(home.score) ||
    !validScore(away.score)
  ) {
    return { match_id: matchId, result_status: "AWAITING_RESULT" };
  }
  return {
    match_id: matchId,
    result_status: "FINAL",
    home_score: Number(home.score),
    away_score: Number(away.score),
  };
}

export function applyMatchResultUpdates(history, updates) {
  const updatesById = new Map(
    updates.map((update) => [String(update.match_id), update]),
  );
  return history.map((match) => {
    const update = updatesById.get(String(match.match_id ?? ""));
    return update ? { ...match, ...update } : match;
  });
}

function validProbability(value) {
  if (value === null || value === undefined || value === "") return false;
  const probability = Number(value);
  return Number.isFinite(probability) && probability >= 0 && probability <= 1;
}

function validScore(value) {
  if (value === null || value === undefined || value === "") return false;
  return Number.isFinite(Number(value));
}

function scoreModelMetrics(modelVersion, matches) {
  const oneXTwo = matches.filter((match) =>
    validProbability(match.prob_home_win) &&
    validProbability(match.prob_draw) &&
    validProbability(match.prob_away_win),
  );
  const totals = matches.map((match) => {
    const homeScore = Number(match.home_score);
    const awayScore = Number(match.away_score);
    return {
      match,
      homeScore,
      awayScore,
      total: homeScore + awayScore,
    };
  });
  const overMatches = totals.filter((item) =>
    validProbability(item.match.prob_over_2_5),
  );
  const bttsMatches = totals.filter((item) =>
    validProbability(item.match.prob_btts),
  );
  const calibrationBins = Array.from({ length: 10 }, (_, index) => ({
    lower: index / 10,
    upper: (index + 1) / 10,
    count: 0,
    predicted: 0,
    observed: 0,
  }));

  for (const item of overMatches) {
    const probability = Number(item.match.prob_over_2_5);
    const bin = calibrationBins[Math.min(Math.floor(probability * 10), 9)];
    bin.count += 1;
    bin.predicted += probability;
    bin.observed += item.total > 2.5 ? 1 : 0;
  }

  return {
    model_version: modelVersion,
    completed_count: matches.length,
    brier_1x2_count: oneXTwo.length,
    log_loss_1x2_count: oneXTwo.length,
    brier_over_2_5_count: overMatches.length,
    brier_btts_count: bttsMatches.length,
    brier_1x2: oneXTwo.length
      ? oneXTwo.reduce((sum, match) => {
        const actualHome = Number(match.home_score) > Number(match.away_score) ? 1 : 0;
        const actualDraw = Number(match.home_score) === Number(match.away_score) ? 1 : 0;
        const actualAway = Number(match.home_score) < Number(match.away_score) ? 1 : 0;
        return sum +
          (Number(match.prob_home_win) - actualHome) ** 2 +
          (Number(match.prob_draw) - actualDraw) ** 2 +
          (Number(match.prob_away_win) - actualAway) ** 2;
      }, 0) / oneXTwo.length
      : null,
    log_loss_1x2: oneXTwo.length
      ? oneXTwo.reduce((sum, match) => {
        const actualProbability = Number(match.home_score) > Number(match.away_score)
          ? Number(match.prob_home_win)
          : Number(match.home_score) === Number(match.away_score)
            ? Number(match.prob_draw)
            : Number(match.prob_away_win);
        return sum - Math.log(Math.max(actualProbability, 1e-15));
      }, 0) / oneXTwo.length
      : null,
    brier_over_2_5: overMatches.length
      ? overMatches.reduce((sum, item) =>
        sum + (Number(item.match.prob_over_2_5) - (item.total > 2.5 ? 1 : 0)) ** 2,
      0) / overMatches.length
      : null,
    brier_btts: bttsMatches.length
      ? bttsMatches.reduce((sum, item) => {
        const bothScored = item.homeScore > 0 && item.awayScore > 0 ? 1 : 0;
        return sum + (Number(item.match.prob_btts) - bothScored) ** 2;
      }, 0) / bttsMatches.length
      : null,
    calibration_over_2_5: calibrationBins
      .filter((bin) => bin.count > 0)
      .map((bin) => ({
        lower: bin.lower,
        upper: bin.upper,
        count: bin.count,
        mean_predicted: bin.predicted / bin.count,
        observed_rate: bin.observed / bin.count,
      })),
  };
}

export function calculatePredictionMetrics(history) {
  const completed = history.filter((match) =>
    match.result_status === "FINAL" &&
    validScore(match.home_score) &&
    validScore(match.away_score),
  );
  const completedWithBaselines = addLeagueAverageBaselines(completed);
  const groups = new Map();
  for (const match of completedWithBaselines) {
    const modelVersion = String(match.model_version ?? "Modèle non renseigné");
    const group = groups.get(modelVersion) ?? [];
    group.push(match);
    groups.set(modelVersion, group);
  }
  const latestKickoff = (matches) => matches.reduce(
    (latest, match) => Math.max(latest, match._metrics_kickoff ?? Number.NEGATIVE_INFINITY),
    Number.NEGATIVE_INFINITY,
  );
  const models = [...groups]
    .sort((first, second) => latestKickoff(second[1]) - latestKickoff(first[1]))
    .map(([modelVersion, matches]) => scoreModelMetrics(modelVersion, matches));

  const competitionGroups = new Map();
  for (const match of completedWithBaselines) {
    const modelVersion = String(match.model_version ?? "Modèle non renseigné");
    const competition = competitionIdentity(match);
    if (!competition.key) continue;
    const key = `${modelVersion}\u0000${competition.key}`;
    const group = competitionGroups.get(key) ?? {
      model_version: modelVersion,
      league_id: competition.id,
      league: competition.name,
      matches: [],
    };
    group.matches.push(match);
    competitionGroups.set(key, group);
  }

  return {
    completed_count: completed.length,
    models,
    competition_metrics: [...competitionGroups.values()].map((group) => {
      const comparisonMatches = group.matches.filter((match) =>
        match._league_average_baseline &&
        validProbability(match.prob_home_win) &&
        validProbability(match.prob_draw) &&
        validProbability(match.prob_away_win) &&
        validProbability(match.prob_over_2_5) &&
        validProbability(match.prob_btts),
      );
      const baselineMatches = comparisonMatches.map((match) => ({
        ...match,
        ...match._league_average_baseline,
      }));
      const modelMetrics = scoreModelMetrics(group.model_version, comparisonMatches);
      const baselineMetrics = scoreModelMetrics("Moyenne de ligue", baselineMatches);
      return {
        model_version: group.model_version,
        league_id: group.league_id,
        league: group.league,
        completed_count: group.matches.length,
        comparison_count: comparisonMatches.length,
        minimum_history_matches: MIN_LEAGUE_BASELINE_HISTORY,
        minimum_review_samples: MIN_COMPETITION_REVIEW_SAMPLES,
        model: competitionMetricSummary(modelMetrics),
        league_average: {
          ...competitionMetricSummary(baselineMetrics),
          average_home_goals: comparisonMatches.length
            ? round(
              comparisonMatches.reduce(
                (sum, match) => sum + match._league_average_baseline.home_goals,
                0,
              ) / comparisonMatches.length,
              3,
            )
            : null,
          average_away_goals: comparisonMatches.length
            ? round(
              comparisonMatches.reduce(
                (sum, match) => sum + match._league_average_baseline.away_goals,
                0,
              ) / comparisonMatches.length,
              3,
            )
            : null,
        },
      };
    }),
  };
}

function competitionIdentity(match) {
  const id = String(match.league_id ?? "").trim();
  const name = String(match.league ?? id ?? "").trim() || "Compétition inconnue";
  return {
    id,
    name,
    key: id || (name !== "Compétition inconnue" ? `name:${name.toLowerCase()}` : ""),
  };
}

function leagueAverageProbabilities(homeGoals, awayGoals) {
  const homeExpected = clamp(homeGoals, 0.2, 4.5);
  const awayExpected = clamp(awayGoals, 0.2, 4.5);
  const outcomes = oneXTwoProbabilities(homeExpected, awayExpected);
  const total = homeExpected + awayExpected;
  const zero = Math.exp(-total);
  const one = zero * total;
  const two = one * total / 2;
  return {
    prob_home_win: outcomes.home,
    prob_draw: outcomes.draw,
    prob_away_win: outcomes.away,
    prob_over_2_5: clamp(1 - zero - one - two, 0, 1),
    prob_btts: (1 - Math.exp(-homeExpected)) * (1 - Math.exp(-awayExpected)),
    home_goals: homeGoals,
    away_goals: awayGoals,
  };
}

function addLeagueAverageBaselines(completed) {
  const ordered = completed
    .map((match) => ({
      ...match,
      _metrics_kickoff: parseKickoff(match),
      _league_average_baseline: null,
    }))
    .sort((first, second) =>
      (first._metrics_kickoff ?? Number.POSITIVE_INFINITY) -
      (second._metrics_kickoff ?? Number.POSITIVE_INFINITY),
    );
  const historyByLeague = new Map();

  for (let offset = 0; offset < ordered.length;) {
    const kickoff = ordered[offset]._metrics_kickoff;
    if (kickoff === null) break;
    let groupEnd = offset + 1;
    while (
      groupEnd < ordered.length &&
      ordered[groupEnd]._metrics_kickoff === kickoff
    ) {
      groupEnd += 1;
    }
    const sameKickoff = ordered.slice(offset, groupEnd);
    for (const match of sameKickoff) {
      const competition = competitionIdentity(match);
      const previous = historyByLeague.get(competition.key);
      if (competition.key && previous?.count >= MIN_LEAGUE_BASELINE_HISTORY) {
        match._league_average_baseline = leagueAverageProbabilities(
          previous.home_goals / previous.count,
          previous.away_goals / previous.count,
        );
      }
    }
    for (const match of sameKickoff) {
      const competition = competitionIdentity(match);
      if (!competition.key) continue;
      const previous = historyByLeague.get(competition.key) ?? {
        count: 0,
        home_goals: 0,
        away_goals: 0,
      };
      previous.count += 1;
      previous.home_goals += Number(match.home_score);
      previous.away_goals += Number(match.away_score);
      historyByLeague.set(competition.key, previous);
    }
    offset = groupEnd;
  }
  return ordered;
}

function competitionMetricSummary(metrics) {
  return {
    brier_1x2: metrics.brier_1x2,
    log_loss_1x2: metrics.log_loss_1x2,
    brier_over_2_5: metrics.brier_over_2_5,
    brier_btts: metrics.brier_btts,
    brier_1x2_count: metrics.brier_1x2_count,
    log_loss_1x2_count: metrics.log_loss_1x2_count,
    brier_over_2_5_count: metrics.brier_over_2_5_count,
    brier_btts_count: metrics.brier_btts_count,
  };
}

function poissonDistribution(expectedGoals) {
  const probabilities = [Math.exp(-expectedGoals)];
  let cumulative = probabilities[0];
  for (let goals = 1; goals <= 32 && cumulative < 1 - 1e-12; goals += 1) {
    const probability = probabilities[goals - 1] * expectedGoals / goals;
    probabilities.push(probability);
    cumulative += probability;
  }
  return probabilities;
}

function teamFeatures(teamId, side, league, model) {
  const team = model.teams[String(teamId ?? "")];
  const featureCount = Array.isArray(model.features) && model.features.length >= 8
    ? (model.features.length - 2) / 2
    : 6;
  const expectedStats = model.team_feature_count ?? featureCount;
  const teamStats = team?.[`${side}_stats`] ?? team?.stats;
  if (teamStats?.length === expectedStats) {
    return {
      features: teamStats,
      matches: Number(team.matches) || 0,
    };
  }

  const homeGoals = league.home ?? model.global_baseline.home;
  const awayGoals = league.away ?? model.global_baseline.away;
  if (
    Array.isArray(model.team_feature_names) &&
    model.team_feature_names.length === expectedStats
  ) {
    const fallbackStats = model.team_feature_names.map((name) => {
      const field = name.replace(/^venue_/, "");
      if (
        field.startsWith("matches_") ||
        field.startsWith("venue_matches_") ||
        field.startsWith("xg_matches_")
      ) return 0;
      if (field.startsWith("goals_for_")) return side === "home" ? homeGoals : awayGoals;
      if (field.startsWith("goals_against_")) return side === "home" ? awayGoals : homeGoals;
      if (field.startsWith("ewma_goals_for_")) return side === "home" ? homeGoals : awayGoals;
      if (field.startsWith("ewma_goals_against_")) return side === "home" ? awayGoals : homeGoals;
      if (field.startsWith("ewma_shots_on_target_")) return side === "home" ? 4 : 3.8;
      if (field.startsWith("xg_for_")) return 0;
      if (field.startsWith("xg_against_")) return 0;
      if (field.startsWith("shots_on_target_against_")) return side === "home" ? 3.8 : 4;
      if (field === "schedule_opponents_5" || field === "schedule_opponent_xg_matches_5") return 0;
      if (field === "schedule_opponent_elo_5") return 1500;
      if (field === "schedule_opponent_goals_for_5") return side === "home" ? homeGoals : awayGoals;
      if (field === "schedule_opponent_goals_against_5") return side === "home" ? awayGoals : homeGoals;
      if (field === "schedule_opponent_shots_on_target_against_5") return side === "home" ? 3.8 : 4;
      if (field === "schedule_opponent_xg_for_5") return 0;
      if (field === "schedule_opponent_xg_against_5") return 0;
      if (field.startsWith("opponent_elo_") || field === "elo_rating") return 1500;
      if (field.startsWith("possession_")) return 50;
      if (field.startsWith("shots_on_target_")) return side === "home" ? 4 : 3.8;
      if (field.startsWith("total_shots_")) return side === "home" ? 12 : 11;
      if (field.startsWith("shot_assists_")) return side === "home" ? 3 : 2.5;
      if (field.startsWith("fouls_")) return side === "home" ? 12 : 13;
      return 0;
    });
    return { features: fallbackStats, matches: 0 };
  }

  const hasVenueFeatures = expectedStats === 10;
  if (!hasVenueFeatures) {
    return {
      features: side === "home"
        ? [homeGoals, awayGoals, 50, 4, 12, 12]
        : [awayGoals, homeGoals, 50, 3.8, 11, 13],
      matches: 0,
    };
  }
  const baseFeatures = side === "home"
    ? [homeGoals, awayGoals, 50, 4, 12, 3, 12]
    : [awayGoals, homeGoals, 50, 3.8, 11, 2.5, 13];
  return {
    features: [...baseFeatures, baseFeatures[0], baseFeatures[1], 1500],
    matches: 0,
  };
}

function teamDataCoverage(teamId, venue, model) {
  const team = model.teams[String(teamId ?? "")] ?? {};
  const featureCount = Array.isArray(model.features) && model.features.length >= 8
    ? (model.features.length - 2) / 2
    : 6;
  const expectedStats = model.team_feature_count ?? featureCount;
  const isCurrentModel = expectedStats > 6;
  const window = model.team_history_window ?? (isCurrentModel ? 10 : 5);
  const venueWindow = model.team_history_window ?? (isCurrentModel ? 5 : window);
  const recentMatches = Math.min(Math.max(Number(team.matches) || 0, 0), window);
  const teamStats = team[`${venue}_stats`] ?? team.stats;
  return {
    recent_matches: recentMatches,
    window,
    venue_matches: Math.min(
      Math.max(Number(team[`${venue}_matches`]) || 0, 0),
      venueWindow,
    ),
    venue_window: venueWindow,
    detailed_stats_matches: Math.min(
      Math.max(Number(team.complete_stats_matches ?? team.stats_matches) || 0, 0),
      window,
    ),
    available_stats_matches: Math.min(
      Math.max(Number(team.stats_matches) || 0, 0),
      window,
    ),
    used_fallback: recentMatches === 0 ||
      !Array.isArray(teamStats) ||
      teamStats.length !== expectedStats,
    data_through: team.data_through ?? model.data_through ?? null,
  };
}

function predictForest(forest, features) {
  let total = 0;
  for (const tree of forest) {
    let node = 0;
    while (tree.left[node] !== -1) {
      const featureIndex = tree.feature[node];
      node = features[featureIndex] <= tree.threshold[node]
        ? tree.left[node]
        : tree.right[node];
    }
    total += tree.value[node];
  }
  return total / forest.length;
}

function oneXTwoProbabilities(homeExpectedGoals, awayExpectedGoals) {
  const home = poissonDistribution(homeExpectedGoals);
  const away = poissonDistribution(awayExpectedGoals);
  let homeWin = 0;
  let draw = 0;
  let awayWin = 0;
  for (let homeGoals = 0; homeGoals < home.length; homeGoals += 1) {
    for (let awayGoals = 0; awayGoals < away.length; awayGoals += 1) {
      const probability = home[homeGoals] * away[awayGoals];
      if (homeGoals > awayGoals) homeWin += probability;
      else if (homeGoals < awayGoals) awayWin += probability;
      else draw += probability;
    }
  }
  const total = homeWin + draw + awayWin;
  return {
    home: homeWin / total,
    draw: draw / total,
    away: awayWin / total,
  };
}

function matchContextFeatures(homeFeatures, awayFeatures, model) {
  const names = model.team_feature_names;
  const value = (features, name) => features[names.indexOf(name)];
  return [
    value(homeFeatures, "goals_for_10") - value(awayFeatures, "goals_against_10"),
    value(awayFeatures, "goals_for_10") - value(homeFeatures, "goals_against_10"),
    value(homeFeatures, "elo_rating") - value(awayFeatures, "elo_rating"),
    value(homeFeatures, "schedule_opponent_elo_5") -
      value(awayFeatures, "schedule_opponent_elo_5"),
  ];
}

export function analyzeFixture(match, model = TRAINED_MODEL) {
  const league = model.leagues[match.league_id] ?? {};
  const home = teamFeatures(match.home_team_id, "home", league, model);
  const away = teamFeatures(match.away_team_id, "away", league, model);
  const homeCoverage = teamDataCoverage(match.home_team_id, "home", model);
  const awayCoverage = teamDataCoverage(match.away_team_id, "away", model);
  const matchContext = model.match_context_feature_names?.length
    ? matchContextFeatures(home.features, away.features, model)
    : [];
  const features = [
    ...home.features,
    ...away.features,
    ...matchContext,
    league.home ?? model.global_baseline.home,
    league.away ?? model.global_baseline.away,
  ];
  const awayOffset = home.features.length;
  const leagueHomeGoals = Math.max(features[features.length - 2], 0.2);
  const leagueAwayGoals = Math.max(features[features.length - 1], 0.2);
  const featureNames = Array.isArray(model.features) ? model.features : [];
  const homeGoalsForIndex = Math.max(featureNames.indexOf("home_goals_for_10"), 0);
  const homeGoalsAgainstIndex = Math.max(
    featureNames.indexOf("home_goals_against_10"),
    1,
  );
  const awayGoalsForIndex = featureNames.indexOf("away_goals_for_10") >= 0
    ? featureNames.indexOf("away_goals_for_10")
    : awayOffset;
  const awayGoalsAgainstIndex = featureNames.indexOf("away_goals_against_10") >= 0
    ? featureNames.indexOf("away_goals_against_10")
    : awayOffset + 1;
  const poissonHomeGoals = clamp(
    features[homeGoalsForIndex] * features[awayGoalsAgainstIndex] / leagueHomeGoals,
    0.2,
    4.5,
  );
  const poissonAwayGoals = clamp(
    features[awayGoalsForIndex] * features[homeGoalsAgainstIndex] / leagueAwayGoals,
    0.2,
    4.5,
  );
  const homeExpectedGoals = clamp(
    model.blend_weights.home * predictForest(model.forests.home, features) +
      (1 - model.blend_weights.home) * poissonHomeGoals,
    0.2,
    4.5,
  );
  const awayExpectedGoals = clamp(
    model.blend_weights.away * predictForest(model.forests.away, features) +
      (1 - model.blend_weights.away) * poissonAwayGoals,
    0.2,
    4.5,
  );
  const expectedTotal = homeExpectedGoals + awayExpectedGoals;
  const probabilityZero = Math.exp(-expectedTotal);
  const probabilityOne = probabilityZero * expectedTotal;
  const probabilityTwo = probabilityOne * expectedTotal / 2;
  const over = round(clamp(1 - probabilityZero - probabilityOne - probabilityTwo, 0, 1));
  const under = round(1 - over);
  const btts = round(
    (1 - Math.exp(-homeExpectedGoals)) *
    (1 - Math.exp(-awayExpectedGoals)),
  );
  const outcomes = oneXTwoProbabilities(homeExpectedGoals, awayExpectedGoals);
  const entropy = Object.values(outcomes).reduce(
    (total, probability) => total - probability * Math.log(probability),
    0,
  );
  const historyCoverage = (
    Math.min(home.matches, homeCoverage.window) / homeCoverage.window +
    Math.min(away.matches, awayCoverage.window) / awayCoverage.window
  ) / 2;
  const confidence = round(clamp(
    10 * (1 - entropy / Math.log(3)) * (0.5 + 0.5 * historyCoverage),
    0,
    10,
  ), 1);

  const bets = [
    ["+ DE 2,5 BUTS", over],
    ["- DE 3 BUTS", under],
    ["BTTS", btts],
  ];
  bets.sort((first, second) => second[1] - first[1]);
  const bet = bets[0][1] >= 0.6 ? bets[0][0] : "No Bet";
  const date = new Date(match.kickoff_utc ?? `${match.match_date}T${match.match_time}:00Z`);
  const hour = Number(match.match_time?.slice(0, 2));
  const timeFactor = !Number.isInteger(hour)
    ? "Horaire non défini"
    : hour >= 20
      ? "Soirée - Ambiance électrique"
      : hour >= 17
        ? "Fin d'après-midi - Bon timing"
        : hour >= 15
          ? "Après-midi - Match classique"
          : "Matinée - Match calme";

  return {
    ...match,
    prob_under_2_5: under,
    prob_over_2_5: over,
    prob_btts: btts,
    prob_home_win: round(outcomes.home),
    prob_draw: round(outcomes.draw),
    prob_away_win: round(outcomes.away),
    expected_home_goals: round(homeExpectedGoals),
    expected_away_goals: round(awayExpectedGoals),
    confidence,
    bet,
    model_version: model.version,
    match_day: date.toLocaleDateString("fr-FR", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
      timeZone: "UTC",
    }),
    time_factor: timeFactor,
    analysis_status: "ESPN_HYBRID_ML_POISSON",
    recent_goal_stats: {
      window: model.team_window ?? 10,
      scope: "all_competitions",
      home_team: teamRecentGoalStats(match.home_team_id, model),
      away_team: teamRecentGoalStats(match.away_team_id, model),
    },
    data_coverage: {
      data_through: model.data_through ?? null,
      home_team: homeCoverage,
      away_team: awayCoverage,
      used_fallback: homeCoverage.used_fallback || awayCoverage.used_fallback,
    },
  };
}

export function analyzeFixtures(matches) {
  return matches.map((match) => analyzeFixture(match));
}

export function utcDateKey(date, offsetDays = 0) {
  const target = new Date(Date.UTC(
    date.getUTCFullYear(),
    date.getUTCMonth(),
    date.getUTCDate() + offsetDays,
  ));
  return target.toISOString().slice(0, 10).replaceAll("-", "");
}
