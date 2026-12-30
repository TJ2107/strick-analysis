export interface RecommendedBetResult {
  result_status?: string | null
  home_score?: number | string | null
  away_score?: number | string | null
  bet?: string | null
}

export interface ArchivedRecommendation extends RecommendedBetResult {
  match_date: string
  kickoff_utc?: string
}

export type OutcomeGranularity = 'day' | 'week' | 'month'

export interface RecommendationOutcomeCount {
  period: string
  won: number
  lost: number
}

function parseScore(value: number | string | null | undefined) {
  if (value === undefined || value === null || String(value).trim() === '') return null
  const score = Number(value)
  return Number.isInteger(score) && score >= 0 ? score : null
}

export function getRecommendationOutcome(match: RecommendedBetResult): 'won' | 'lost' | null {
  if (match.result_status !== 'FINAL') return null
  const home = parseScore(match.home_score)
  const away = parseScore(match.away_score)
  const bet = match.bet?.trim().toLocaleUpperCase('fr-FR').replace(/\s+/g, ' ')

  if (home === null || away === null || !bet) return null
  if (bet === '+ DE 2,5 BUTS') return home + away > 2.5 ? 'won' : 'lost'
  if (bet === '- DE 3 BUTS') return home + away < 3 ? 'won' : 'lost'
  if (bet === 'BTTS') return home > 0 && away > 0 ? 'won' : 'lost'
  return null
}

export function isWinningRecommendation(match: RecommendedBetResult) {
  return getRecommendationOutcome(match) === 'won'
}

function localMatchDate(match: ArchivedRecommendation) {
  if (match.kickoff_utc) {
    const kickoff = new Date(match.kickoff_utc)
    if (!Number.isNaN(kickoff.getTime())) {
      const year = kickoff.getFullYear()
      const month = String(kickoff.getMonth() + 1).padStart(2, '0')
      const day = String(kickoff.getDate()).padStart(2, '0')
      return `${year}-${month}-${day}`
    }
  }

  if (!/^\d{4}-\d{2}-\d{2}$/.test(match.match_date)) return null
  const [year, month, day] = match.match_date.split('-').map(Number)
  const parsed = new Date(year, month - 1, day, 12)
  if (
    parsed.getFullYear() !== year
    || parsed.getMonth() !== month - 1
    || parsed.getDate() !== day
  ) {
    return null
  }
  return match.match_date
}

function weekStart(dateKey: string) {
  const [year, month, day] = dateKey.split('-').map(Number)
  const date = new Date(year, month - 1, day, 12)
  const daysSinceMonday = (date.getDay() + 6) % 7
  date.setDate(date.getDate() - daysSinceMonday)
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}

export function aggregateRecommendationOutcomes(
  matches: readonly ArchivedRecommendation[],
  granularity: OutcomeGranularity,
): RecommendationOutcomeCount[] {
  const periods = new Map<string, RecommendationOutcomeCount>()

  for (const match of matches) {
    const outcome = getRecommendationOutcome(match)
    const date = localMatchDate(match)
    if (!outcome || !date) continue

    const period = granularity === 'month'
      ? date.slice(0, 7)
      : granularity === 'week'
        ? weekStart(date)
        : date
    const counts = periods.get(period) ?? { period, won: 0, lost: 0 }
    counts[outcome] += 1
    periods.set(period, counts)
  }

  return [...periods.values()].sort((first, second) =>
    second.period.localeCompare(first.period),
  )
}

export function formatOutcomePeriod(period: string, granularity: OutcomeGranularity) {
  const dateKey = granularity === 'month' ? `${period}-01` : period
  const date = new Date(`${dateKey}T12:00:00`)
  if (Number.isNaN(date.getTime())) return period

  if (granularity === 'month') {
    return new Intl.DateTimeFormat('fr-FR', {
      month: 'long',
      year: 'numeric',
    }).format(date)
  }

  const formattedDate = new Intl.DateTimeFormat('fr-FR', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date)
  return granularity === 'week' ? `Semaine du ${formattedDate}` : formattedDate
}
