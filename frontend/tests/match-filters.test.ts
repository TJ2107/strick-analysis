import assert from 'node:assert/strict'
import test from 'node:test'
import { getPeriodRange, matchesPeriod } from '../src/match-filters.ts'

test('today and tomorrow use the local calendar date', () => {
  const now = new Date(2026, 11, 21, 23, 30)

  assert.deepEqual(getPeriodRange('today', now), {
    start: '2026-12-21',
    end: '2026-12-21',
  })
  assert.deepEqual(getPeriodRange('tomorrow', now), {
    start: '2026-12-22',
    end: '2026-12-22',
  })
})

test('week includes the remaining days through Sunday', () => {
  assert.deepEqual(getPeriodRange('week', new Date(2026, 11, 21)), {
    start: '2026-12-21',
    end: '2026-12-27',
  })
  assert.deepEqual(getPeriodRange('week', new Date(2026, 11, 27)), {
    start: '2026-12-27',
    end: '2026-12-27',
  })
})

test('weekend includes the current weekend or the next full weekend', () => {
  assert.deepEqual(getPeriodRange('weekend', new Date(2026, 11, 25)), {
    start: '2026-12-26',
    end: '2026-12-27',
  })
  assert.deepEqual(getPeriodRange('weekend', new Date(2026, 11, 26)), {
    start: '2026-12-26',
    end: '2026-12-27',
  })
  assert.deepEqual(getPeriodRange('weekend', new Date(2026, 11, 27)), {
    start: '2026-12-27',
    end: '2026-12-27',
  })
})

test('period matching uses local kickoff dates when available', () => {
  const now = new Date(2026, 11, 21, 23, 50)
  const match = {
    match_date: '2026-12-21',
    kickoff_utc: new Date(2026, 11, 22, 0, 15).toISOString(),
  }

  assert.equal(matchesPeriod(match, 'tomorrow', now), true)
  assert.equal(matchesPeriod({ match_date: 'TBD' }, 'today', now), false)
  assert.equal(matchesPeriod({ match_date: '2026-12-30' }, 'all', now), true)
})
