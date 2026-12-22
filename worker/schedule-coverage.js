export function buildScheduleCoverage(leagueIds, competitionReports, matches) {
  const byLeague = new Map(
    [...new Set(leagueIds)].map((leagueId) => [
      leagueId,
      {
        league_id: leagueId,
        attempted_requests: 0,
        failed_requests: 0,
        error_summaries: [],
      },
    ]),
  );

  for (const report of competitionReports) {
    const coverage = byLeague.get(report.league_id);
    if (!coverage) continue;
    coverage.attempted_requests += report.attempted_requests;
    coverage.failed_requests += report.failed_requests;
    for (const summary of report.error_summaries ?? []) {
      if (coverage.error_summaries.length === 2) break;
      if (!coverage.error_summaries.includes(summary)) {
        coverage.error_summaries.push(summary);
      }
    }
  }

  const competitions = [...byLeague.values()].map((coverage) => {
    const successfulRequests = coverage.attempted_requests - coverage.failed_requests;
    return {
      ...coverage,
      status: coverage.attempted_requests === 0
        ? "not_attempted"
        : successfulRequests === 0
          ? "unavailable"
          : coverage.failed_requests > 0
            ? "partial"
            : "complete",
    };
  });
  const failedCompetitions = competitions.filter((competition) =>
    competition.status === "partial"
    || competition.status === "unavailable"
    || competition.status === "not_attempted",
  );
  const failedRequests = competitions.reduce(
    (total, competition) => total + competition.failed_requests,
    0,
  );
  const fixtureCompetitions = new Set(
    matches.map((match) => match.league_id).filter(Boolean),
  );

  return {
    status: failedRequests > 0 || failedCompetitions.length > 0 ? "partial" : "complete",
    competitions_requested: competitions.length,
    competitions_with_data: competitions.filter((competition) =>
      competition.status === "complete" || competition.status === "partial",
    ).length,
    competitions_with_fixtures: fixtureCompetitions.size,
    competitions_complete: competitions.filter((competition) =>
      competition.status === "complete",
    ).length,
    competitions_partial: competitions.filter((competition) =>
      competition.status === "partial",
    ).length,
    competitions_unavailable: competitions.filter((competition) =>
      competition.status === "unavailable",
    ).length,
    scoreboard_requests_attempted: competitions.reduce(
      (total, competition) => total + competition.attempted_requests,
      0,
    ),
    scoreboard_requests_failed: failedRequests,
    failed_competitions: failedCompetitions,
  };
}
