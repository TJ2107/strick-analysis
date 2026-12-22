import { ESPN_LEAGUE_CATALOG } from './espn-league-catalog.ts'

interface MatchLeague {
  league_id?: string
  league: string
}

export interface CompetitionOption {
  id: string
  name: string
}

export function buildCompetitionOptions(matches: MatchLeague[]): CompetitionOption[] {
  const competitions = new Map<string, string>(
    ESPN_LEAGUE_CATALOG.map(({ id, name }) => [id, name]),
  )

  for (const match of matches) {
    const id = match.league_id || match.league
    if (id && match.league) competitions.set(id, match.league)
  }

  return [...competitions]
    .map(([id, name]) => ({ id, name }))
    .sort((first, second) => first.name.localeCompare(second.name, 'fr'))
}
