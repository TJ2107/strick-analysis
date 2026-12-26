import assert from 'node:assert/strict'
import test from 'node:test'
import { isWinningRecommendation } from '../src/match-result.ts'

test('marks over-2.5 recommendations won only when at least three goals are scored', () => {
  assert.equal(isWinningRecommendation({
    result_status: 'FINAL',
    home_score: 3,
    away_score: 1,
    bet: '+ DE 2,5 BUTS',
  }), true)
  assert.equal(isWinningRecommendation({
    result_status: 'FINAL',
    home_score: 1,
    away_score: 1,
    bet: '+ DE 2,5 BUTS',
  }), false)
})

test('marks under-3 recommendations won only below three total goals', () => {
  assert.equal(isWinningRecommendation({
    result_status: 'FINAL',
    home_score: '2',
    away_score: '0',
    bet: '- DE 3 BUTS',
  }), true)
  assert.equal(isWinningRecommendation({
    result_status: 'FINAL',
    home_score: 1,
    away_score: 2,
    bet: '- DE 3 BUTS',
  }), false)
})

test('marks BTTS recommendations won only when both teams score', () => {
  assert.equal(isWinningRecommendation({
    result_status: 'FINAL',
    home_score: 2,
    away_score: 1,
    bet: 'BTTS',
  }), true)
  assert.equal(isWinningRecommendation({
    result_status: 'FINAL',
    home_score: 0,
    away_score: 2,
    bet: 'BTTS',
  }), false)
})

test('does not mark no-bet, unfinished, or invalid results as wins', () => {
  const result = { home_score: 2, away_score: 1, bet: '+ DE 2,5 BUTS' }
  assert.equal(isWinningRecommendation({ ...result, result_status: 'IN_PROGRESS' }), false)
  assert.equal(isWinningRecommendation({ ...result, result_status: 'FINAL', home_score: '' }), false)
  assert.equal(isWinningRecommendation({
    ...result,
    result_status: 'FINAL',
    bet: 'No Bet',
  }), false)
})
