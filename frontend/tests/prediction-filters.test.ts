import assert from 'node:assert/strict'
import test from 'node:test'
import {
  getPredictionFilterOptions,
  matchesPrediction,
} from '../src/prediction-filters.ts'

test('groups available predictions and counts matches within the active filters', () => {
  const matches = [
    { bet: 'BTTS' },
    { bet: 'No Bet' },
    { bet: '+ DE 2,5 BUTS' },
    { bet: 'No Bet' },
  ]

  assert.deepEqual(
    getPredictionFilterOptions(matches, matches.slice(0, 3)),
    [
      { value: 'no bet', label: 'No Bet', count: 1 },
      { value: '+ de 2,5 buts', label: '+ DE 2,5 BUTS', count: 1 },
      { value: 'btts', label: 'BTTS', count: 1 },
    ],
  )
})

test('filters predictions case-insensitively and keeps No Bet distinct from missing predictions', () => {
  assert.equal(matchesPrediction({ bet: ' no BET ' }, 'no bet'), true)
  assert.equal(matchesPrediction({ bet: 'No Bet' }, 'btts'), false)
  assert.equal(matchesPrediction({}, 'sans pronostic'), true)
  assert.equal(matchesPrediction({ bet: 'BTTS' }, 'all'), true)
})
