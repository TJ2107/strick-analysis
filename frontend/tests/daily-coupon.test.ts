import assert from 'node:assert/strict'
import test from 'node:test'
import { DAILY_COUPON_LIMIT, selectDailyCouponMatches } from '../src/daily-coupon.ts'

function createMatch(
  match_id: string,
  confidence: number | undefined,
  bet = 'Over 2.5',
  match_date = '2027-01-02',
) {
  return {
    match_id,
    home_team: `Home ${match_id}`,
    away_team: `Away ${match_id}`,
    match_date,
    match_time: '15:00',
    league: 'Premier League',
    confidence,
    bet,
  }
}

test('selects only today’s recommended matches and sorts them by confidence', () => {
  const matches = [
    createMatch('low', 5.5),
    createMatch('no-bet', 10, 'NO BET'),
    createMatch('tomorrow', 9, 'Under 3 goals', '2027-01-03'),
    createMatch('unscored', undefined, 'Both teams to score'),
    createMatch('high', 8.2),
    createMatch('blank', 9, '  '),
  ]

  assert.deepEqual(
    selectDailyCouponMatches(matches, '2027-01-02').map((match) => match.match_id),
    ['high', 'low', 'unscored'],
  )
})

test('limits the daily coupon to ten highest-confidence recommendations', () => {
  const matches = Array.from({ length: DAILY_COUPON_LIMIT + 2 }, (_, index) =>
    createMatch(`match-${index}`, index),
  )

  const selections = selectDailyCouponMatches(matches, '2027-01-02')

  assert.equal(selections.length, DAILY_COUPON_LIMIT)
  assert.equal(selections[0].match_id, 'match-11')
  assert.equal(selections.at(-1)?.match_id, 'match-2')
})
