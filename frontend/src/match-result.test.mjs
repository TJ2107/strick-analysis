import assert from 'node:assert/strict'
import test from 'node:test'
import { aggregateRecommendationOutcomes } from './match-result.ts'

test('aggregates settled supported recommendations by local day', () => {
  const counts = aggregateRecommendationOutcomes([
    {
      result_status: 'FINAL',
      home_score: 2,
      away_score: 1,
      bet: '+ de 2,5 buts',
      match_date: '2026-12-28',
    },
    {
      result_status: 'FINAL',
      home_score: 1,
      away_score: 0,
      bet: 'BTTS',
      match_date: '2026-12-28',
    },
    {
      result_status: 'UPCOMING',
      home_score: 0,
      away_score: 0,
      bet: 'BTTS',
      match_date: '2026-12-28',
    },
    {
      result_status: 'FINAL',
      home_score: 4,
      away_score: 1,
      bet: 'unknown',
      match_date: '2026-12-28',
    },
  ], 'day')

  assert.deepEqual(counts, [{ period: '2026-12-28', won: 1, lost: 1 }])
})

test('groups dates into Monday-based weeks and calendar months', () => {
  const matches = [
    {
      result_status: 'FINAL',
      home_score: 1,
      away_score: 0,
      bet: 'BTTS',
      match_date: '2027-01-03',
    },
    {
      result_status: 'FINAL',
      home_score: 2,
      away_score: 2,
      bet: 'BTTS',
      match_date: '2026-12-28',
    },
    {
      result_status: 'FINAL',
      home_score: 0,
      away_score: 0,
      bet: '- de 3 buts',
      match_date: '2027-01-04',
    },
  ]

  assert.deepEqual(aggregateRecommendationOutcomes(matches, 'week'), [
    { period: '2027-01-04', won: 1, lost: 0 },
    { period: '2026-12-28', won: 1, lost: 1 },
  ])
  assert.deepEqual(aggregateRecommendationOutcomes(matches, 'month'), [
    { period: '2027-01', won: 1, lost: 1 },
    { period: '2026-12', won: 1, lost: 0 },
  ])
})
