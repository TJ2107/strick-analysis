export type MatchPeriod = 'all' | 'today' | 'tomorrow' | 'weekend' | 'week'

export interface MatchDateFields {
  match_date: string
  kickoff_utc?: string
}

export interface MatchDateRange {
  start: string
  end: string
}

export function getLocalDateKey(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function addDays(date: Date, count: number): Date {
  const result = new Date(date)
  result.setDate(result.getDate() + count)
  return result
}

export function getPeriodRange(
  period: MatchPeriod,
  now: Date = new Date(),
): MatchDateRange | null {
  if (period === 'all') return null

  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  if (period === 'today') {
    const date = getLocalDateKey(today)
    return { start: date, end: date }
  }
  if (period === 'tomorrow') {
    const date = getLocalDateKey(addDays(today, 1))
    return { start: date, end: date }
  }
  if (period === 'week') {
    const daysUntilSunday = (7 - today.getDay()) % 7
    return {
      start: getLocalDateKey(today),
      end: getLocalDateKey(addDays(today, daysUntilSunday)),
    }
  }

  const daysUntilSaturday = (6 - today.getDay() + 7) % 7
  const isSunday = today.getDay() === 0
  const weekendStart = addDays(today, isSunday ? 0 : daysUntilSaturday)
  return {
    start: getLocalDateKey(weekendStart),
    end: getLocalDateKey(isSunday ? weekendStart : addDays(weekendStart, 1)),
  }
}

function matchLocalDateKey(match: MatchDateFields): string | null {
  if (match.kickoff_utc) {
    const kickoff = new Date(match.kickoff_utc)
    if (!Number.isNaN(kickoff.getTime())) return getLocalDateKey(kickoff)
  }
  return /^\d{4}-\d{2}-\d{2}$/.test(match.match_date) ? match.match_date : null
}

export function matchesDate(
  match: MatchDateFields,
  selectedDate: string | null,
): boolean {
  return selectedDate === null || matchLocalDateKey(match) === selectedDate
}

export function matchesPeriod(
  match: MatchDateFields,
  period: MatchPeriod,
  now: Date = new Date(),
): boolean {
  const range = getPeriodRange(period, now)
  if (!range) return true

  const matchDate = matchLocalDateKey(match)
  return matchDate !== null && matchDate >= range.start && matchDate <= range.end
}
