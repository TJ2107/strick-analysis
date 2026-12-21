import { getConfederation } from "./leagues.js";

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

function round(value, digits = 2) {
  const scale = 10 ** digits;
  return Math.round((value + Number.EPSILON) * scale) / scale;
}

function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
}

function scoreForm(form) {
  const results = [...String(form ?? "").toUpperCase()]
    .filter((result) => result === "W" || result === "D" || result === "L")
    .slice(0, 5);
  if (!results.length) {
    return { score: 0.5, games: 0 };
  }

  const points = results.reduce((total, result) => {
    if (result === "W") return total + 1;
    if (result === "D") return total + 0.5;
    return total;
  }, 0);
  return { score: points / results.length, games: results.length };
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

function probabilityOverTwoAndHalf(expectedGoals) {
  const probabilityZero = Math.exp(-expectedGoals);
  const probabilityOne = probabilityZero * expectedGoals;
  const probabilityTwo = probabilityOne * expectedGoals / 2;
  return clamp(1 - probabilityZero - probabilityOne - probabilityTwo, 0, 1);
}

export function analyzeFixture(match) {
  const home = scoreForm(match.home_form);
  const away = scoreForm(match.away_form);
  const homeExpectedGoals = clamp(
    1.45 + (home.score - 0.5) * 0.8 - (away.score - 0.5) * 0.18,
    0.4,
    2.5,
  );
  const awayExpectedGoals = clamp(
    1.05 + (away.score - 0.5) * 0.8 - (home.score - 0.5) * 0.18,
    0.3,
    2.2,
  );
  const expectedTotal = homeExpectedGoals + awayExpectedGoals;
  const over = round(probabilityOverTwoAndHalf(expectedTotal));
  const under = round(1 - over);
  const btts = round(
    (1 - Math.exp(-homeExpectedGoals)) *
    (1 - Math.exp(-awayExpectedGoals)),
  );
  const formCoverage = (Number(home.games > 0) + Number(away.games > 0)) / 2;
  const confidence = round(clamp(
    5 + formCoverage + Math.abs(home.score - away.score) * 1.5,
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
    confidence,
    bet,
    match_day: date.toLocaleDateString("fr-FR", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
      timeZone: "UTC",
    }),
    time_factor: timeFactor,
    analysis_status: "FORM_ESTIMATE",
  };
}

export function utcDateKey(date, offsetDays = 0) {
  const target = new Date(Date.UTC(
    date.getUTCFullYear(),
    date.getUTCMonth(),
    date.getUTCDate() + offsetDays,
  ));
  return target.toISOString().slice(0, 10).replaceAll("-", "");
}
