const PLAYER_STAT_FIELDS = {
  appearances: "appearances",
  substitute_appearances: "subIns",
  goals: "totalGoals",
  assists: "goalAssists",
  shots: "totalShots",
  shots_on_target: "shotsOnTarget",
  fouls_committed: "foulsCommitted",
  fouls_suffered: "foulsSuffered",
  saves: "saves",
  goals_conceded: "goalsConceded",
  yellow_cards: "yellowCards",
  red_cards: "redCards",
};

const TEAM_STAT_FIELDS = {
  possession: "possessionPct",
  shots: "totalShots",
  shots_on_target: "shotsOnTarget",
  corners: "wonCorners",
  fouls: "foulsCommitted",
  accurate_passes: "accuratePasses",
  total_passes: "totalPasses",
  yellow_cards: "yellowCards",
  red_cards: "redCards",
};

function numericValue(value) {
  if (typeof value === "number") {
    return Number.isFinite(value) ? value : null;
  }
  if (typeof value !== "string" || !value.trim()) return null;
  const parsed = Number(value.replace(",", "."));
  return Number.isFinite(parsed) ? parsed : null;
}

function valuesByName(statistics) {
  if (!Array.isArray(statistics)) return new Map();
  return new Map(statistics.map((stat) => [
    String(stat?.name ?? "").toLowerCase(),
    numericValue(stat?.value ?? stat?.displayValue),
  ]));
}

function selectStats(statistics, fields) {
  const values = valuesByName(statistics);
  return Object.fromEntries(Object.entries(fields).map(([key, sourceName]) => [
    key,
    values.get(sourceName.toLowerCase()) ?? null,
  ]));
}

function seasonStatistics(athlete) {
  const categories = athlete?.statistics?.splits?.categories;
  if (!Array.isArray(categories)) return [];
  return categories.flatMap((category) =>
    Array.isArray(category?.stats) ? category.stats : [],
  );
}

function makePlayer(entry, statistics) {
  const athlete = entry?.athlete ?? entry;
  const name = String(athlete?.displayName ?? athlete?.fullName ?? "").trim();
  if (!name) return null;
  const stats = selectStats(statistics, PLAYER_STAT_FIELDS);
  if (stats.appearances === 0) return null;
  if (Object.values(stats).every((value) => value === null)) return null;
  return {
    player_id: String(athlete.id ?? ""),
    name,
    position: String(entry?.position?.abbreviation ?? athlete.position?.abbreviation ?? ""),
    jersey: String(entry?.jersey ?? athlete.jersey ?? ""),
    age: numericValue(athlete.age),
    height: String(athlete.displayHeight ?? ""),
    weight: String(athlete.displayWeight ?? ""),
    nationality: String(
      athlete.citizenship ?? athlete.citizenshipCountry?.abbreviation ?? "",
    ),
    stats,
  };
}

function makeTeam(team, players, stats = null) {
  return {
    team_id: String(team?.id ?? ""),
    name: String(team?.displayName ?? team?.name ?? "").trim(),
    stats,
    players: players.filter(Boolean),
  };
}

export function parseSeasonRoster(payload, teamId, teamName) {
  if (!Array.isArray(payload?.athletes)) {
    throw new Error("ESPN returned an invalid team roster.");
  }
  const players = payload.athletes.map((athlete) =>
    makePlayer(athlete, seasonStatistics(athlete)),
  );
  return makeTeam(
    { id: teamId, displayName: teamName },
    players,
  );
}

export function parseCompletedMatchStats(summary) {
  const rosterGroups = Array.isArray(summary?.rosters) ? summary.rosters : [];
  const rawTeams = Array.isArray(summary?.boxscore?.teams)
    ? summary.boxscore.teams
    : [];
  if (rosterGroups.length === 0 && rawTeams.length === 0) {
    throw new Error("ESPN returned no match or player statistics.");
  }

  const teamForSide = (side) => {
    const rosterGroup = rosterGroups.find((group) => group.homeAway === side);
    const rawTeam = rawTeams.find((item) =>
      item.homeAway === side ||
      String(item.team?.id ?? "") === String(rosterGroup?.team?.id ?? ""),
    );
    const roster = Array.isArray(rosterGroup?.roster) ? rosterGroup.roster : [];
    return makeTeam(
      rosterGroup?.team ?? rawTeam?.team,
      roster.map((entry) => makePlayer(entry, entry.stats)),
      selectStats(rawTeam?.statistics, TEAM_STAT_FIELDS),
    );
  };

  return {
    home_team: teamForSide("home"),
    away_team: teamForSide("away"),
  };
}
