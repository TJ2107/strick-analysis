import { getLocalDateKey, matchesDate } from './match-filters.ts'
import { getRecommendationOutcome } from './match-result.ts'

export const DAILY_COUPON_SIZE = 10
export const DAILY_COUPON_COUNT = 3

export interface DailyCouponMatch {
  match_id?: string
  home_team: string
  away_team: string
  match_date: string
  match_time?: string
  kickoff_utc?: string
  league?: string
  confidence?: number
  result_status?: string
  home_score?: number | string
  away_score?: number | string
  bet?: string
}

export type DailyCouponStatus = 'won' | 'lost' | 'pending' | 'incomplete'

export interface DailyCoupon {
  number: number
  matches: DailyCouponMatch[]
  status: DailyCouponStatus
  won: number
  lost: number
  pending: number
}

const SUPPORTED_BETS = new Set(['+ DE 2,5 BUTS', '- DE 3 BUTS', 'BTTS'])

function normalizedBet(match: DailyCouponMatch) {
  return match.bet?.trim().toLocaleUpperCase('fr-FR').replace(/\s+/g, ' ') ?? ''
}

function isEligible(match: DailyCouponMatch) {
  return Boolean(
    match.home_team.trim()
      && match.away_team.trim()
      && SUPPORTED_BETS.has(normalizedBet(match)),
  )
}

function matchKey(match: DailyCouponMatch) {
  return match.match_id
    ? `id:${match.match_id}`
    : `fixture:${match.match_date}:${match.league ?? ''}:${match.home_team}:${match.away_team}`
}

function matchDateKey(match: DailyCouponMatch) {
  if (match.kickoff_utc) {
    const kickoff = new Date(match.kickoff_utc)
    if (!Number.isNaN(kickoff.getTime())) return getLocalDateKey(kickoff)
  }
  return /^\d{4}-\d{2}-\d{2}$/.test(match.match_date) ? match.match_date : null
}

function uniqueMatches(
  matches: readonly DailyCouponMatch[],
  historyMatches: readonly DailyCouponMatch[],
) {
  const byKey = new Map<string, DailyCouponMatch>()
  for (const match of [...historyMatches, ...matches]) {
    const key = matchKey(match)
    const existing = byKey.get(key)
    if (existing?.result_status === 'FINAL' && match.result_status !== 'FINAL') continue
    byKey.set(key, match)
  }
  return [...byKey.values()]
}

function couponStatus(matches: readonly DailyCouponMatch[]): DailyCouponStatus {
  const outcomes = matches.map(getRecommendationOutcome)
  const won = outcomes.filter((outcome) => outcome === 'won').length
  const lost = outcomes.filter((outcome) => outcome === 'lost').length

  if (lost > 0) return 'lost'
  if (matches.length < DAILY_COUPON_SIZE) return 'incomplete'
  if (won === DAILY_COUPON_SIZE) return 'won'
  return 'pending'
}

export function getDailyCouponDates(
  matches: readonly DailyCouponMatch[],
  historyMatches: readonly DailyCouponMatch[],
) {
  return [...new Set(
    uniqueMatches(matches, historyMatches)
      .filter(isEligible)
      .map(matchDateKey)
      .filter((date): date is string => date !== null),
  )].sort((first, second) => second.localeCompare(first))
}

export function createDailyCoupons(
  matches: readonly DailyCouponMatch[],
  historyMatches: readonly DailyCouponMatch[],
  date: string,
): DailyCoupon[] {
  const candidates = uniqueMatches(matches, historyMatches)
    .filter((match) => isEligible(match) && matchesDate(match, date))
    .sort((first, second) => {
      const confidenceDifference = (Number(second.confidence) || 0) -
        (Number(first.confidence) || 0)
      if (confidenceDifference !== 0) return confidenceDifference
      const kickoffDifference = (first.kickoff_utc ?? '').localeCompare(second.kickoff_utc ?? '')
      return kickoffDifference || matchKey(first).localeCompare(matchKey(second))
    })

  return Array.from({ length: DAILY_COUPON_COUNT }, (_, index) => {
    const selections = candidates.slice(
      index * DAILY_COUPON_SIZE,
      (index + 1) * DAILY_COUPON_SIZE,
    )
    const won = selections.filter((match) => getRecommendationOutcome(match) === 'won').length
    const lost = selections.filter((match) => getRecommendationOutcome(match) === 'lost').length
    return {
      number: index + 1,
      matches: selections,
      status: couponStatus(selections),
      won,
      lost,
      pending: selections.length - won - lost,
    }
  })
}
