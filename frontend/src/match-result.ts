export interface RecommendedBetResult {
  result_status?: string | null
  home_score?: number | string | null
  away_score?: number | string | null
  bet?: string | null
}

function parseScore(value: number | string | null | undefined) {
  if (value === undefined || value === null || String(value).trim() === '') return null
  const score = Number(value)
  return Number.isInteger(score) && score >= 0 ? score : null
}

export function isWinningRecommendation(match: RecommendedBetResult) {
  if (match.result_status !== 'FINAL') return false
  const home = parseScore(match.home_score)
  const away = parseScore(match.away_score)
  const bet = match.bet?.trim().toLocaleUpperCase('fr-FR').replace(/\s+/g, ' ')

  if (home === null || away === null || !bet) return false
  if (bet === '+ DE 2,5 BUTS') return home + away > 2.5
  if (bet === '- DE 3 BUTS') return home + away < 3
  if (bet === 'BTTS') return home > 0 && away > 0
  return false
}
