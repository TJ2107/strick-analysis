import assert from 'node:assert/strict'
import test from 'node:test'
import {
  formatAnalysisShareText,
  formatFinalScoreShareText,
  hasSynchronizedFinalScore,
} from '../src/share-analysis.ts'

test('formats the selected period and the visible match probabilities for sharing', () => {
  const text = formatAnalysisShareText(
    [{
      home_team: 'Équipe locale',
      away_team: 'Équipe visiteuse',
      league: 'Ligue de test',
      kickoff_label: 'Aujourd’hui · 18:30',
      prob_home_win: 0.5,
      prob_draw: 0.25,
      prob_away_win: 0.25,
      prob_over_2_5: 0.6,
      prob_btts: 0.4,
      confidence: 7.2,
      bet: 'Plus de 2,5 buts',
    }],
    "Aujourd'hui",
  )

  assert.match(text, /Aujourd'hui · 1 match/)
  assert.match(text, /Équipe locale – Équipe visiteuse/)
  assert.match(text, /1N2 : 50% \/ 25% \/ 25%/)
  assert.match(text, /Plus de 2,5 : 60%/)
  assert.match(text, /© Empreintes Technologies 2026/)
})

test('formats and shares a synchronized final score', () => {
  const match = {
    home_team: 'Équipe locale',
    away_team: 'Équipe visiteuse',
    league: 'Ligue de test',
    kickoff_label: 'Aujourd’hui · 18:30',
    result_status: 'FINAL',
    home_score: 2,
    away_score: '0',
    bet: 'Victoire domicile',
  }

  assert.equal(hasSynchronizedFinalScore(match), true)
  const text = formatFinalScoreShareText(match)
  assert.match(text, /Équipe locale 2 – 0 Équipe visiteuse/)
  assert.match(text, /Pronostic initial : Victoire domicile/)
  assert.match(text, /Résultat final synchronisé/)
  assert.match(text, /© Empreintes Technologies 2026/)
})

test('does not treat pending or invalid scores as synchronized final results', () => {
  const match = {
    home_team: 'Équipe locale',
    away_team: 'Équipe visiteuse',
    league: 'Ligue de test',
    kickoff_label: 'Aujourd’hui · 18:30',
    result_status: 'FINAL',
    home_score: '',
    away_score: 1,
  }

  assert.equal(hasSynchronizedFinalScore(match), false)
  assert.throws(() => formatFinalScoreShareText(match), /score final synchronisé/)
  assert.equal(
    hasSynchronizedFinalScore({ ...match, result_status: 'IN_PROGRESS', home_score: 0 }),
    false,
  )
  assert.equal(hasSynchronizedFinalScore({ ...match, home_score: 1.5 }), false)
})
