import { getConfederation } from "./leagues.js";
import { TRAINED_MODEL } from "./trained-model.js";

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

function round(value, digits = 2) {
  const scale = 10 ** digits;
  return Math.round((value + Number.EPSILON) * scale) / scale;
}

function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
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
    home_form: String(home.form ?? home.team?.form ?? ""),
    away_form: String(away.form ?? away.team?.form ?? ""),
  };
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
  if (team?.stats?.length === 6) {
    return {
      features: team.stats,
      matches: Number(team.matches) || 0,
    };
  }

  const homeGoals = league.home ?? model.global_baseline.home;
  const awayGoals = league.away ?? model.global_baseline.away;
  return {
    features: side === "home"
      ? [homeGoals, awayGoals, 50, 4, 12, 12]
      : [awayGoals, homeGoals, 50, 3.8, 11, 13],
    matches: 0,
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

export function analyzeFixture(match, model = TRAINED_MODEL) {
  const league = model.leagues[match.league_id] ?? {};
  const home = teamFeatures(match.home_team_id, "home", league, model);
  const away = teamFeatures(match.away_team_id, "away", league, model);
  const features = [
    ...home.features,
    ...away.features,
    league.home ?? model.global_baseline.home,
    league.away ?? model.global_baseline.away,
  ];
  const poissonHomeGoals = clamp(
    features[0] * features[7] / Math.max(features[12], 0.2),
    0.2,
    4.5,
  );
  const poissonAwayGoals = clamp(
    features[6] * features[1] / Math.max(features[13], 0.2),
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
    Math.min(home.matches, 5) / 5 + Math.min(away.matches, 5) / 5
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
