import { matchesDate } from './match-filters.ts'
import { matchesPrediction } from './prediction-filters.ts'

export interface DailyCouponMatch {
  match_id?: string
  home_team: string
  away_team: string
  match_date: string
  match_time: string
  kickoff_utc?: string
  league: string
  confidence?: number
  bet?: string
}

export const DAILY_COUPON_LIMIT = 10

function confidenceScore(match: DailyCouponMatch) {
  return typeof match.confidence === 'number' && Number.isFinite(match.confidence)
    ? match.confidence
    : Number.NEGATIVE_INFINITY
}

export function selectDailyCouponMatches(
  matches: readonly DailyCouponMatch[],
  today: string,
): DailyCouponMatch[] {
  return matches
    .filter((match) =>
      matchesDate(match, today)
      && Boolean(match.bet?.trim())
      && !matchesPrediction(match, 'no bet'),
    )
    .sort((first, second) => confidenceScore(second) - confidenceScore(first))
    .slice(0, DAILY_COUPON_LIMIT)
}
