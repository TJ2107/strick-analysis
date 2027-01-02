import assert from 'node:assert/strict'
import test from 'node:test'
import {
  createDailyCoupons,
  getDailyCouponDates,
  type DailyCouponMatch,
} from '../src/coupons-du-jour.ts'

function fixture(index: number, overrides: Partial<DailyCouponMatch> = {}): DailyCouponMatch {
  return {
    match_id: `match-${index}`,
    home_team: `Home ${index}`,
    away_team: `Away ${index}`,
    match_date: '2027-01-02',
    confidence: index,
    bet: '+ DE 2,5 BUTS',
    ...overrides,
  }
}

test('creates three distinct ten-match coupons ordered by model confidence', () => {
  const matches = Array.from({ length: 30 }, (_, index) => fixture(index + 1))
  const coupons = createDailyCoupons(matches, [], '2027-01-02')

  assert.deepEqual(coupons.map((coupon) => coupon.matches.length), [10, 10, 10])
  assert.equal(coupons[0].matches[0].match_id, 'match-30')
  assert.equal(coupons[1].matches[0].match_id, 'match-20')
  assert.equal(coupons[2].matches[0].match_id, 'match-10')
  assert.equal(new Set(coupons.flatMap((coupon) => coupon.matches.map((match) => match.match_id))).size, 30)
})

test('leaves coupons incomplete when fewer than 30 supported daily picks exist', () => {
  const coupons = createDailyCoupons(
    Array.from({ length: 12 }, (_, index) => fixture(index + 1)),
    [],
    '2027-01-02',
  )

  assert.deepEqual(coupons.map((coupon) => coupon.matches.length), [10, 2, 0])
  assert.deepEqual(coupons.map((coupon) => coupon.status), ['pending', 'incomplete', 'incomplete'])
})

test('settles coupons from final scores and prefers archived final results', () => {
  const archived = fixture(1, {
    result_status: 'FINAL',
    home_score: 2,
    away_score: 1,
  })
  const coupons = createDailyCoupons(
    [fixture(1), ...Array.from({ length: 9 }, (_, index) => fixture(index + 2))],
    [archived],
    '2027-01-02',
  )

  assert.equal(
    coupons[0].matches.find((match) => match.match_id === 'match-1')?.result_status,
    'FINAL',
  )
  assert.equal(coupons[0].won, 1)
  assert.equal(coupons[0].status, 'pending')

  const lostCoupons = createDailyCoupons(
    Array.from({ length: 10 }, (_, index) => fixture(index + 1, {
      result_status: 'FINAL',
      home_score: 0,
      away_score: 0,
    })),
    [],
    '2027-01-02',
  )
  assert.equal(lostCoupons[0].lost, 10)
  assert.equal(lostCoupons[0].status, 'lost')

  const wonCoupons = createDailyCoupons(
    Array.from({ length: 10 }, (_, index) => fixture(index + 1, {
      result_status: 'FINAL',
      home_score: 2,
      away_score: 1,
    })),
    [],
    '2027-01-02',
  )
  assert.equal(wonCoupons[0].won, 10)
  assert.equal(wonCoupons[0].status, 'won')
})

test('only lists dates with supported predictions', () => {
  assert.deepEqual(
    getDailyCouponDates([
      fixture(1, { match_date: '2027-01-01' }),
      fixture(2, { match_date: '2027-01-02', bet: 'No Bet' }),
    ], []),
    ['2027-01-01'],
  )
})
