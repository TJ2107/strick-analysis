export interface ShareAnalysisMatch {
  home_team: string
  away_team: string
  league: string
  kickoff_label: string
  result_status?: string
  home_score?: number | string
  away_score?: number | string
  bet?: string
  confidence?: number
  prob_over_2_5?: number
  prob_btts?: number
  prob_home_win?: number
  prob_draw?: number
  prob_away_win?: number
  expected_home_goals?: number
  expected_away_goals?: number
}

export type SocialPlatform = 'x' | 'facebook' | 'tiktok' | 'youtube'

const CARD_PAGE_SIZE = 6
const CARD_WIDTH = 1080
const CARD_HEADER_HEIGHT = 248
const CARD_ROW_HEIGHT = 174
const CARD_FOOTER_HEIGHT = 94

export function buildSocialShareUrl(
  platform: SocialPlatform,
  text: string,
  url: string,
) {
  if (platform === 'x') {
    const shortenedText = text.length > 240 ? `${text.slice(0, 237).trimEnd()}…` : text
    const params = new URLSearchParams({ text: shortenedText, url })
    return `https://twitter.com/intent/tweet?${params.toString()}`
  }

  if (platform === 'facebook') {
    const quote = text.length > 1800 ? `${text.slice(0, 1797).trimEnd()}…` : text
    const params = new URLSearchParams({ u: url, quote })
    return `https://www.facebook.com/sharer/sharer.php?${params.toString()}`
  }

  return platform === 'tiktok'
    ? 'https://www.tiktok.com/upload?lang=fr'
    : 'https://www.youtube.com/upload'
}

type FinalScoreFields = Pick<ShareAnalysisMatch, 'result_status' | 'home_score' | 'away_score'>

function finalScore(match: FinalScoreFields) {
  if (match.result_status !== 'FINAL') return null

  const parseScore = (value: number | string | undefined) => {
    if (value === undefined || value === null || String(value).trim() === '') return null
    const score = Number(value)
    return Number.isInteger(score) && score >= 0 ? score : null
  }
  const home = parseScore(match.home_score)
  const away = parseScore(match.away_score)
  return home === null || away === null ? null : { home, away }
}

export function hasSynchronizedFinalScore(match: FinalScoreFields) {
  return finalScore(match) !== null
}

function percentage(value: number | undefined) {
  if (value === undefined || !Number.isFinite(value)) return '—'
  return `${Math.round(value <= 1 ? value * 100 : value)}%`
}

export function formatFinalScoreShareText(match: ShareAnalysisMatch) {
  const score = finalScore(match)
  if (!score) throw new Error('Ce match ne possède pas de score final synchronisé.')

  const details = match.bet?.trim()
  return [
    'STRICK ANALYSIS · RÉSULTAT FINAL',
    `${match.league || 'Compétition'} · ${match.kickoff_label}`,
    `${match.home_team} ${score.home} – ${score.away} ${match.away_team}`,
    details ? `Pronostic initial : ${details}` : null,
    '',
    'Résultat final synchronisé · © Empreintes Technologies 2026',
  ].filter(Boolean).join('\n')
}

function matchSummary(match: ShareAnalysisMatch) {
  const expectedGoals = Number.isFinite(match.expected_home_goals)
    && Number.isFinite(match.expected_away_goals)
    ? `Buts attendus ${match.expected_home_goals?.toFixed(2)}–${match.expected_away_goals?.toFixed(2)}`
    : null
  const confidence = Number.isFinite(match.confidence)
    ? `Confiance ${match.confidence?.toFixed(1)}/10`
    : null
  const recommendation = match.bet?.trim() || null
  const context = [expectedGoals, confidence, recommendation].filter(Boolean).join(' · ')

  return [
    `${match.kickoff_label} · ${match.league || 'Compétition'}`,
    `${match.home_team} – ${match.away_team}`,
    `1N2 : ${percentage(match.prob_home_win)} / ${percentage(match.prob_draw)} / ${percentage(match.prob_away_win)} · Plus de 2,5 : ${percentage(match.prob_over_2_5)} · Les 2 marquent : ${percentage(match.prob_btts)}`,
    context,
  ].filter(Boolean).join('\n')
}

export function formatAnalysisShareText(
  matches: ShareAnalysisMatch[],
  periodLabel: string,
) {
  const header = [
    'STRICK ANALYSIS · ANALYSES FOOTBALL',
    `${periodLabel} · ${matches.length} match${matches.length === 1 ? '' : 's'}`,
    '',
  ].join('\n')
  const body = matches.map(matchSummary).join('\n\n')
  const copyright = '\n\n© Empreintes Technologies 2026'
  const maximumLength = 7000
  const fullText = `${header}${body}${copyright}`
  if (fullText.length <= maximumLength) return fullText

  const shortened = `${header}${body.slice(0, maximumLength - header.length - copyright.length - 64)}`
  return `${shortened}\n\n… Liste tronquée pour le partage (${matches.length} matchs au total).${copyright}`
}

function truncateText(
  context: CanvasRenderingContext2D,
  text: string,
  maxWidth: number,
) {
  if (context.measureText(text).width <= maxWidth) return text
  let shortened = text
  while (shortened.length > 1 && context.measureText(`${shortened}…`).width > maxWidth) {
    shortened = shortened.slice(0, -1)
  }
  return `${shortened}…`
}

function drawMatchRow(
  context: CanvasRenderingContext2D,
  match: ShareAnalysisMatch,
  index: number,
) {
  const y = CARD_HEADER_HEIGHT + index * CARD_ROW_HEIGHT
  context.fillStyle = '#111a1b'
  context.fillRect(56, y, CARD_WIDTH - 112, CARD_ROW_HEIGHT - 12)

  context.font = '500 16px Consolas, monospace'
  context.fillStyle = '#76e3ca'
  context.fillText(
    truncateText(context, `${match.league || 'Compétition'} · ${match.kickoff_label}`, 940),
    80,
    y + 34,
  )

  context.font = '700 29px Arial, sans-serif'
  context.fillStyle = '#eef4f3'
  context.fillText(
    truncateText(context, `${match.home_team}  VS  ${match.away_team}`, 940),
    80,
    y + 78,
  )

  context.font = '500 18px Arial, sans-serif'
  context.fillStyle = '#c2ceca'
  const score = finalScore(match)
  const probabilities =
    `${score ? `SCORE FINAL ${score.home} – ${score.away}   ·   ` : ''}`
    + `1N2 ${percentage(match.prob_home_win)} / ${percentage(match.prob_draw)} / ${percentage(match.prob_away_win)}`
    + `   ·   +2,5 ${percentage(match.prob_over_2_5)}`
    + `   ·   BTTS ${percentage(match.prob_btts)}`
  context.fillText(probabilities, 80, y + 116, 940)

  context.font = '400 15px Arial, sans-serif'
  context.fillStyle = '#84958f'
  const details = [
    Number.isFinite(match.expected_home_goals) && Number.isFinite(match.expected_away_goals)
      ? `Buts attendus ${match.expected_home_goals?.toFixed(2)}–${match.expected_away_goals?.toFixed(2)}`
      : '',
    Number.isFinite(match.confidence) ? `Confiance ${match.confidence?.toFixed(1)}/10` : '',
    match.bet?.trim() ?? '',
  ].filter(Boolean).join(' · ')
  if (details) context.fillText(truncateText(context, details, 940), 80, y + 148)
}

function renderCardPage(
  matches: ShareAnalysisMatch[],
  periodLabel: string,
  pageNumber: number,
  pageCount: number,
): Promise<Blob> {
  const height = CARD_HEADER_HEIGHT + matches.length * CARD_ROW_HEIGHT + CARD_FOOTER_HEIGHT
  const canvas = document.createElement('canvas')
  canvas.width = CARD_WIDTH
  canvas.height = height
  const context = canvas.getContext('2d')
  if (!context) return Promise.reject(new Error('Impossible de créer l’image de partage.'))

  const background = context.createLinearGradient(0, 0, CARD_WIDTH, height)
  background.addColorStop(0, '#0c1415')
  background.addColorStop(1, '#080d0e')
  context.fillStyle = background
  context.fillRect(0, 0, CARD_WIDTH, height)

  context.fillStyle = '#76e3ca'
  context.fillRect(56, 48, 5, 116)
  context.font = '500 17px Consolas, monospace'
  context.fillText('STRICK ANALYSIS', 80, 68)
  context.font = '700 34px Arial, sans-serif'
  context.fillStyle = '#eef4f3'
  const finalResultsPage = matches.length > 0 && matches.every(hasSynchronizedFinalScore)
  context.fillText(finalResultsPage ? 'RÉSULTATS SYNCHRONISÉS' : 'ANALYSES FOOTBALL', 80, 112)
  context.font = '400 20px Arial, sans-serif'
  context.fillStyle = '#b6f1e2'
  context.fillText(
    truncateText(context, `${periodLabel} · ${matches.length} match${matches.length === 1 ? '' : 's'}`, 900),
    80,
    153,
  )
  context.font = '400 14px Arial, sans-serif'
  context.fillStyle = '#84958f'
  context.fillText(
    `Probabilités indicatives · ${new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium' }).format(new Date())}`,
    80,
    188,
  )

  matches.forEach((match, index) => drawMatchRow(context, match, index))

  const footerY = CARD_HEADER_HEIGHT + matches.length * CARD_ROW_HEIGHT + 35
  context.fillStyle = '#84958f'
  context.font = '400 15px Arial, sans-serif'
  context.fillText('Les probabilités sont des estimations statistiques, sans garantie de résultat.', 56, footerY)
  context.font = '500 14px Consolas, monospace'
  context.fillStyle = '#b6f1e2'
  const pageLabel = pageCount > 1 ? ` · ${pageNumber}/${pageCount}` : ''
  context.fillText(`© Empreintes Technologies 2026${pageLabel}`, 56, footerY + 27)

  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob)
      else reject(new Error('Le navigateur n’a pas pu générer l’image PNG.'))
    }, 'image/png')
  })
}

export async function createAnalysisCardFiles(
  matches: ShareAnalysisMatch[],
  periodLabel: string,
  periodKey: string,
): Promise<File[]> {
  if (!matches.length) return []

  const pageCount = Math.ceil(matches.length / CARD_PAGE_SIZE)
  const pages = Array.from({ length: pageCount }, (_, index) =>
    matches.slice(index * CARD_PAGE_SIZE, (index + 1) * CARD_PAGE_SIZE),
  )
  const safePeriod = periodKey.replace(/[^a-z0-9-]/gi, '-')

  return Promise.all(pages.map(async (page, index) => {
    const blob = await renderCardPage(page, periodLabel, index + 1, pageCount)
    return new File(
      [blob],
      `strick-analysis-${safePeriod}-${index + 1}.png`,
      { type: 'image/png' },
    )
  }))
}

export async function createFinalScoreCardFile(match: ShareAnalysisMatch): Promise<File> {
  if (!hasSynchronizedFinalScore(match)) {
    throw new Error('Ce match ne possède pas de score final synchronisé.')
  }
  const blob = await renderCardPage([match], 'Résultat final synchronisé', 1, 1)
  return new File([blob], 'strick-analysis-score-final.png', { type: 'image/png' })
}
