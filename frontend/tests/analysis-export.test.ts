import assert from 'node:assert/strict'
import test from 'node:test'
import { strFromU8, unzipSync } from 'fflate'
import { createAnalysisWorkbook } from '../src/analysis-export.ts'

test('creates a landscape XLSX workbook with readable analysis rows and the logo', () => {
  const workbook = createAnalysisWorkbook([{
    kickoff: 'Aujourd’hui · 18:30',
    league: 'Greek Super League',
    homeTeam: 'Olympiacos',
    awayTeam: 'AEK Athens',
    prediction: 'Victoire domicile',
    homeWin: 0.55,
    draw: 0.25,
    awayWin: 0.2,
    over25: 0.6,
    btts: 0.48,
    confidence: 7.2,
    expectedGoals: '1,8 – 1,0',
  }], "Aujourd'hui", new Date('2026-12-23T12:00:00Z'), new Uint8Array([1, 2, 3]))
  const files = unzipSync(workbook)
  const sheet = strFromU8(files['xl/worksheets/sheet1.xml'])
  const contentTypes = strFromU8(files['[Content_Types].xml'])

  assert.match(sheet, /orientation="landscape"/)
  assert.match(sheet, /state="frozen"/)
  assert.match(sheet, /Olympiacos – AEK Athens/)
  assert.match(sheet, /Greek Super League/)
  assert.match(sheet, /<v>0\.55<\/v>/)
  assert.match(sheet, /drawing r:id="rId1"/)
  assert.match(contentTypes, /image\/png/)
  assert.deepEqual([...files['xl/media/logo.png']], [1, 2, 3])
})

test('rejects empty analysis exports', () => {
  assert.throws(() => createAnalysisWorkbook([], 'Toutes les dates'), /Aucun match/)
})
