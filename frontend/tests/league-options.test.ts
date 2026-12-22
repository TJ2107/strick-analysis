import assert from 'node:assert/strict'
import test from 'node:test'
import { ESPN_LEAGUE_IDS } from '../../worker/espn-league-ids.js'
import { buildCompetitionOptions } from '../src/league-options.ts'

test('includes ESPN competitions even when they have no upcoming matches', () => {
  const options = buildCompetitionOptions([])
  const ids = new Set(options.map((option) => option.id))

  assert.equal(options.length, ESPN_LEAGUE_IDS.length)
  assert.equal(ids.size, options.length)
  for (const id of ESPN_LEAGUE_IDS) {
    assert.ok(ids.has(id), `Missing ESPN league ${id}`)
  }
  assert.ok(options.some((option) => option.id === 'eng.1' && option.name === 'Premier League'))
  assert.ok(options.some((option) => option.id === 'ind.1'))
  assert.ok(options.some((option) => option.id === 'caf.confederation'))
})

test('uses live ESPN labels and keeps additional recognized competitions', () => {
  const options = buildCompetitionOptions([
    { league_id: 'eng.1', league: 'Premier League' },
    { league_id: 'custom.league', league: 'Custom Competition' },
  ])

  assert.ok(options.some((option) => option.id === 'eng.1' && option.name === 'Premier League'))
  assert.ok(options.some((option) => option.id === 'custom.league' && option.name === 'Custom Competition'))
})
