import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react'
import type { User } from 'firebase/auth'
import { getLocalDateKey, matchesDate, matchesPeriod, type MatchPeriod } from './match-filters'
import { getPredictionFilterOptions, matchesPrediction } from './prediction-filters'
import { buildCompetitionOptions } from './league-options'
import { ESPN_LEAGUE_CATALOG } from './espn-league-catalog'
import {
  aggregateRecommendationOutcomes,
  formatOutcomePeriod,
  isWinningRecommendation,
  type OutcomeGranularity,
} from './match-result'
import { createAnalysisWorkbook, type AnalysisExportMatch } from './analysis-export'
import {
  createAnalysisCardFiles,
  createFinalScoreCardFile,
  formatAnalysisShareText,
  formatFinalScoreShareText,
  hasSynchronizedFinalScore,
} from './share-analysis'
import { SocialShareActions } from './SocialShareActions'
import { StacksPanel } from './StacksPanel'
import { DailyCouponPanel } from './DailyCouponPanel'
import { AuthControl } from './AuthControl'
import { AdminPanel } from './AdminPanel'
import { isPrincipalAdministrator, type AppAccessStatus } from './admin-access'
import { FAQSection } from './FAQSection'
import { getCurrentUserIdToken } from './firebase'
import './App.css'

interface Match {
  match_id?: string
  home_team: string
  away_team: string
  home_team_id?: string
  away_team_id?: string
  match_date: string
  match_time: string
  kickoff_utc?: string
  league_id?: string
  league: string
  confederation?: string
  confidence?: number
  prob_under_2_5?: number
  prob_over_2_5?: number
  prob_btts?: number
  prob_home_win?: number
  prob_draw?: number
  prob_away_win?: number
  expected_home_goals?: number
  expected_away_goals?: number
  result_status?: string
  home_score?: number | string
  away_score?: number | string
  bet?: string
  analysis_status?: string
  home_form?: string
  away_form?: string
  venue?: string
  venue_name?: string
  venue_city?: string
  venue_country?: string
  recent_goal_stats?: MatchRecentGoalStats
  data_coverage?: MatchDataCoverage
}

interface GoalVenueStats {
  matches: number
  goals_for: number
  goals_against: number
  goals_for_per_match: number | null
  goals_against_per_match: number | null
}

interface TeamRecentGoalStats {
  home: GoalVenueStats
  away: GoalVenueStats
}

interface MatchRecentGoalStats {
  window: number
  scope: string
  home_team: TeamRecentGoalStats | null
  away_team: TeamRecentGoalStats | null
}

interface TeamDataCoverage {
  recent_matches: number
  window: number
  venue_matches: number
  venue_window: number
  detailed_stats_matches: number
  available_stats_matches: number
  used_fallback: boolean
  data_through?: string | null
}

interface MatchDataCoverage {
  data_through?: string | null
  home_team: TeamDataCoverage
  away_team: TeamDataCoverage
  used_fallback: boolean
}

interface CalibrationBin {
  lower: number
  upper: number
  count: number
  mean_predicted: number
  observed_rate: number
}

interface ModelMetrics {
  model_version: string
  completed_count: number
  brier_1x2_count: number
  log_loss_1x2_count: number
  brier_over_2_5_count: number
  brier_btts_count: number
  brier_1x2: number | null
  log_loss_1x2: number | null
  brier_over_2_5: number | null
  brier_btts: number | null
  calibration_over_2_5: CalibrationBin[]
}

interface CompetitionScoreMetrics {
  brier_1x2: number | null
  log_loss_1x2: number | null
  brier_over_2_5: number | null
  brier_btts: number | null
}

interface CompetitionMetrics {
  model_version: string
  league_id: string
  league: string
  completed_count: number
  comparison_count: number
  minimum_history_matches: number
  minimum_review_samples: number
  model: CompetitionScoreMetrics
  league_average: CompetitionScoreMetrics & {
    average_home_goals: number | null
    average_away_goals: number | null
  }
}

interface PredictionMetrics {
  completed_count: number
  models: ModelMetrics[]
  competition_metrics?: CompetitionMetrics[]
}

interface ResultSync {
  checked: number
  failed: number
  completed: number
  pending: number
}

interface FailedCompetitionCoverage {
  league_id: string
  attempted_requests: number
  failed_requests: number
  error_summaries: string[]
  status: 'partial' | 'unavailable' | 'not_attempted'
}

interface SourceCoverage {
  status: 'complete' | 'partial'
  competitions_requested: number
  competitions_with_data: number
  competitions_with_fixtures: number
  competitions_complete: number
  competitions_partial: number
  competitions_unavailable: number
  scoreboard_requests_attempted: number
  scoreboard_requests_failed: number
  failed_competitions: FailedCompetitionCoverage[]
}

interface MatchResponse {
  matches: Match[]
  count: number
  last_updated: string | null
  source_coverage?: SourceCoverage | null
}

type PlayerStatValues = Record<
  'appearances' | 'substitute_appearances' | 'goals' | 'assists' | 'shots' |
  'shots_on_target' | 'fouls_committed' | 'fouls_suffered' | 'saves' |
  'goals_conceded' | 'yellow_cards' | 'red_cards',
  number | null
>

interface MatchPlayer {
  player_id: string
  name: string
  position: string
  jersey: string
  age: number | null
  height: string
  weight: string
  nationality: string
  stats: PlayerStatValues
}

interface MatchPlayerTeam {
  team_id: string
  name: string
  stats: Record<
    'possession' | 'shots' | 'shots_on_target' | 'corners' | 'fouls' |
    'accurate_passes' | 'total_passes' | 'yellow_cards' | 'red_cards',
    number | null
  > | null
  players: MatchPlayer[]
}

interface MatchPlayerStatsResponse {
  mode: 'match' | 'season'
  source: 'ESPN'
  fetched_at: string
  home_team: MatchPlayerTeam
  away_team: MatchPlayerTeam
}

const PLAYER_STAT_KEYS = [
  'appearances',
  'substitute_appearances',
  'goals',
  'assists',
  'shots',
  'shots_on_target',
  'fouls_committed',
  'fouls_suffered',
  'saves',
  'goals_conceded',
  'yellow_cards',
  'red_cards',
] as const

const TEAM_STAT_KEYS = [
  'possession',
  'shots',
  'shots_on_target',
  'corners',
  'fouls',
  'accurate_passes',
  'total_passes',
  'yellow_cards',
  'red_cards',
] as const

interface ApiHealthResponse {
  status: 'ok'
  last_updated?: string | null
  data_age_seconds?: number | null
  matches_count?: number
  source_coverage?: SourceCoverage | null
  model?: {
    version: string
    training_seasons: number[]
    data_through: string | null
    training_matches: number
  }
}

interface MatchHistoryResponse {
  matches: Match[]
  count: number
  last_updated: string | null
  metrics?: PredictionMetrics
  result_sync?: ResultSync
}

interface FilterOption {
  value: string
  label: string
}

interface FilterSelectProps {
  label: string
  className: string
  value: string
  options: FilterOption[]
  onChange: (value: string) => void
}

interface InstallPromptEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>
}

interface ModelTrainingStatus {
  status: 'never' | 'success' | 'failure'
  completed_at: string | null
  model_version: string | null
  data_through: string | null
  training_matches: number | null
  model_validation?: ModelValidation | null
  snapshot_collection_status?: 'success' | 'failure' | 'skipped'
  player_validation?: PlayerValidation | null
  data_collection?: TrainingDataCollection | null
  message: string
}

interface GoalValidationMetrics {
  mae: number
  rmse: number
  poisson_baseline_mae: number
}

interface MarketValidationMetrics {
  brier_1x2: number
  brier_over_2_5: number
  brier_btts: number
}

interface ModelValidation {
  validation_matches: number
  validation_from: string
  hybrid: {
    home: GoalValidationMetrics
    away: GoalValidationMetrics
    markets: MarketValidationMetrics
  }
  poisson_baseline: {
    markets: MarketValidationMetrics
  }
}

interface SnapshotForecastMetrics {
  matches: number
  goal_mae: number
  goal_rmse: number
  brier_1x2: number
  brier_over_2_5: number
  brier_btts: number
}

interface PlayerValidation {
  generated_at: string
  upcoming_fixtures_scanned: number
  pre_match_snapshots_written: number
  completed_snapshots_updated: number
  collection_errors: number
  evaluation: {
    status: 'collecting' | 'evaluated'
    labeled_pre_match_snapshots: number
    training_matches: number
    holdout_matches: number
    minimum_training_matches: number
    minimum_holdout_matches: number
    baseline: SnapshotForecastMetrics | null
    player_candidate: SnapshotForecastMetrics | null
    improved_metrics?: string[]
    decision: string
  }
}

interface TrainingDataCollection {
  calendar_years: number[]
  refreshed_calendar_years: number[]
  training_seasons: number[]
  failed_scoreboards: number
  completed_matches_by_season: Record<string, number>
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')
const DISMISSED_TRAINING_STATUS_KEY = 'strick-analysis-dismissed-training-status'

async function authenticatedApiFetch(input: RequestInfo | URL, init: RequestInit = {}) {
  const token = await getCurrentUserIdToken()
  const headers = new Headers(init.headers)
  headers.set('Authorization', `Bearer ${token}`)
  return fetch(input, { ...init, headers, cache: 'no-store' })
}

function isGoalValidationMetrics(value: unknown): value is GoalValidationMetrics {
  if (typeof value !== 'object' || value === null) return false
  const metrics = value as Partial<GoalValidationMetrics>
  return (
    typeof metrics.mae === 'number'
    && typeof metrics.rmse === 'number'
    && typeof metrics.poisson_baseline_mae === 'number'
  )
}

function isMarketValidationMetrics(value: unknown): value is MarketValidationMetrics {
  if (typeof value !== 'object' || value === null) return false
  const metrics = value as Partial<MarketValidationMetrics>
  return (
    typeof metrics.brier_1x2 === 'number'
    && typeof metrics.brier_over_2_5 === 'number'
    && typeof metrics.brier_btts === 'number'
  )
}

function isModelValidation(value: unknown): value is ModelValidation {
  if (typeof value !== 'object' || value === null) return false
  const validation = value as Partial<ModelValidation>
  return (
    typeof validation.validation_matches === 'number'
    && typeof validation.validation_from === 'string'
    && typeof validation.hybrid === 'object'
    && validation.hybrid !== null
    && isGoalValidationMetrics(validation.hybrid.home)
    && isGoalValidationMetrics(validation.hybrid.away)
    && isMarketValidationMetrics(validation.hybrid.markets)
    && typeof validation.poisson_baseline === 'object'
    && validation.poisson_baseline !== null
    && isMarketValidationMetrics(validation.poisson_baseline.markets)
  )
}

function isSnapshotForecastMetrics(value: unknown): value is SnapshotForecastMetrics {
  if (typeof value !== 'object' || value === null) return false
  const metrics = value as Partial<SnapshotForecastMetrics>
  return (
    typeof metrics.matches === 'number'
    && typeof metrics.goal_mae === 'number'
    && typeof metrics.goal_rmse === 'number'
    && typeof metrics.brier_1x2 === 'number'
    && typeof metrics.brier_over_2_5 === 'number'
    && typeof metrics.brier_btts === 'number'
  )
}

function isPlayerValidation(value: unknown): value is PlayerValidation {
  if (typeof value !== 'object' || value === null) return false
  const report = value as Partial<PlayerValidation>
  const evaluation = report.evaluation
  if (typeof evaluation !== 'object' || evaluation === null) return false
  const improvedMetrics = evaluation.improved_metrics
  return (
    typeof report.generated_at === 'string'
    && typeof report.upcoming_fixtures_scanned === 'number'
    && typeof report.pre_match_snapshots_written === 'number'
    && typeof report.completed_snapshots_updated === 'number'
    && typeof report.collection_errors === 'number'
    && (evaluation.status === 'collecting' || evaluation.status === 'evaluated')
    && typeof evaluation.labeled_pre_match_snapshots === 'number'
    && typeof evaluation.training_matches === 'number'
    && typeof evaluation.holdout_matches === 'number'
    && typeof evaluation.minimum_training_matches === 'number'
    && typeof evaluation.minimum_holdout_matches === 'number'
    && (evaluation.baseline === null || isSnapshotForecastMetrics(evaluation.baseline))
    && (
      evaluation.player_candidate === null
      || isSnapshotForecastMetrics(evaluation.player_candidate)
    )
    && (
      improvedMetrics === undefined
      || (
        Array.isArray(improvedMetrics)
        && improvedMetrics.every((metric) => typeof metric === 'string')
      )
    )
    && typeof evaluation.decision === 'string'
  )
}

function isModelTrainingStatus(value: unknown): value is ModelTrainingStatus {
  if (typeof value !== 'object' || value === null) return false
  const status = value as Partial<ModelTrainingStatus>
  const collection = status.data_collection
  const snapshotCollectionStatus = status.snapshot_collection_status
  const validCollection = collection === undefined
    || collection === null
    || (
      typeof collection === 'object'
      && Array.isArray(collection.calendar_years)
      && collection.calendar_years.every(Number.isInteger)
      && Array.isArray(collection.refreshed_calendar_years)
      && collection.refreshed_calendar_years.every(Number.isInteger)
      && Array.isArray(collection.training_seasons)
      && collection.training_seasons.every(Number.isInteger)
      && typeof collection.failed_scoreboards === 'number'
      && typeof collection.completed_matches_by_season === 'object'
      && collection.completed_matches_by_season !== null
      && Object.values(collection.completed_matches_by_season).every(Number.isInteger)
    )
  const validSnapshotCollectionStatus = snapshotCollectionStatus === undefined
    || snapshotCollectionStatus === 'success'
    || snapshotCollectionStatus === 'failure'
    || snapshotCollectionStatus === 'skipped'
  return (
    (status.status === 'never' || status.status === 'success' || status.status === 'failure')
    && (status.completed_at === null || typeof status.completed_at === 'string')
    && (status.model_version === null || typeof status.model_version === 'string')
    && (status.data_through === null || typeof status.data_through === 'string')
    && (status.training_matches === null || typeof status.training_matches === 'number')
    && (
      status.model_validation === undefined
      || status.model_validation === null
      || isModelValidation(status.model_validation)
    )
    && validSnapshotCollectionStatus
    && (
      status.player_validation === undefined
      || status.player_validation === null
      || isPlayerValidation(status.player_validation)
    )
    && validCollection
    && typeof status.message === 'string'
  )
}

function isSourceCoverage(value: unknown): value is SourceCoverage {
  if (typeof value !== 'object' || value === null) return false
  const coverage = value as Partial<SourceCoverage>
  return (
    (coverage.status === 'complete' || coverage.status === 'partial')
    && typeof coverage.competitions_requested === 'number'
    && typeof coverage.competitions_with_data === 'number'
    && typeof coverage.competitions_with_fixtures === 'number'
    && typeof coverage.competitions_complete === 'number'
    && typeof coverage.competitions_partial === 'number'
    && typeof coverage.competitions_unavailable === 'number'
    && typeof coverage.scoreboard_requests_attempted === 'number'
    && typeof coverage.scoreboard_requests_failed === 'number'
    && Array.isArray(coverage.failed_competitions)
    && coverage.failed_competitions.every((competition) =>
      typeof competition.league_id === 'string'
      && typeof competition.attempted_requests === 'number'
      && typeof competition.failed_requests === 'number'
      && Array.isArray(competition.error_summaries)
      && competition.error_summaries.every((summary) => typeof summary === 'string')
      && (
        competition.status === 'partial'
        || competition.status === 'unavailable'
        || competition.status === 'not_attempted'
      ),
    )
  )
}

function isApiHealthResponse(value: unknown): value is ApiHealthResponse {
  if (typeof value !== 'object' || value === null) return false
  const health = value as Partial<ApiHealthResponse>
  const model = health.model
  const validModel = model === undefined
    || (
      typeof model === 'object'
      && model !== null
      && typeof model.version === 'string'
      && Array.isArray(model.training_seasons)
      && model.training_seasons.every(Number.isInteger)
      && (model.data_through === null || typeof model.data_through === 'string')
      && typeof model.training_matches === 'number'
    )
  return (
    health.status === 'ok'
    && (health.last_updated === undefined || health.last_updated === null || typeof health.last_updated === 'string')
    && (health.data_age_seconds === undefined || health.data_age_seconds === null || typeof health.data_age_seconds === 'number')
    && (health.matches_count === undefined || typeof health.matches_count === 'number')
    && (
      health.source_coverage === undefined
      || health.source_coverage === null
      || isSourceCoverage(health.source_coverage)
    )
    && validModel
  )
}

async function fetchModelTrainingStatus(): Promise<ModelTrainingStatus> {
  const response = await fetch(`/model-training-status.json?t=${Date.now()}`, {
    cache: 'no-store',
  })
  if (!response.ok) {
    throw new Error('Impossible de récupérer le statut du dernier entraînement.')
  }
  const payload: unknown = await response.json()
  if (!isModelTrainingStatus(payload)) {
    throw new Error('Le statut du dernier entraînement est invalide.')
  }
  return payload
}

async function fetchApiHealth(): Promise<ApiHealthResponse> {
  const response = await authenticatedApiFetch(`${API_BASE_URL}/api/health`)
  if (!response.ok) {
    throw new Error('Impossible de vérifier l’état de l’API.')
  }
  const payload: unknown = await response.json()
  if (!isApiHealthResponse(payload)) {
    throw new Error('Le statut de l’API est invalide.')
  }
  return payload
}

function apiConnectionError() {
  const isLocal = ['localhost', '127.0.0.1'].includes(window.location.hostname)
  return new Error(
    isLocal
      ? 'API locale injoignable. Démarrez l’API Python sur le port 8000, puis réessayez.'
      : 'Serveur d’analyse injoignable. Vérifiez votre connexion puis réessayez.',
  )
}

const PERIOD_OPTIONS: { value: MatchPeriod; label: string }[] = [
  { value: 'all', label: 'Toutes les dates' },
  { value: 'today', label: "Aujourd'hui" },
  { value: 'tomorrow', label: 'Demain' },
  { value: 'weekend', label: 'Week-end' },
  { value: 'week', label: 'Cette semaine' },
]

function analysisPeriodLabel(period: MatchPeriod, matchDate?: string | null) {
  if (matchDate) {
    const selectedDate = new Date(`${matchDate}T12:00:00`)
    if (!Number.isNaN(selectedDate.getTime())) {
      return `Matchs du ${selectedDate.toLocaleDateString('fr-FR', { dateStyle: 'long' })}`
    }
  }
  return PERIOD_OPTIONS.find((option) => option.value === period)?.label
    ?? 'Période sélectionnée'
}

const CONFEDERATION_OPTIONS = [
  { value: 'UEFA', label: 'UEFA · Europe' },
  { value: 'CAF', label: 'CAF · Afrique' },
  { value: 'AFC', label: 'AFC · Asie' },
  { value: 'CONCACAF', label: 'CONCACAF · Amérique du Nord/Centrale' },
  { value: 'CONMEBOL', label: 'CONMEBOL · Amérique du Sud' },
  { value: 'OFC', label: 'OFC · Océanie' },
  { value: 'International', label: 'FIFA / International' },
]

async function fetchMatches(refresh = false, matchDate?: string): Promise<MatchResponse> {
  const endpoint = refresh ? '/api/matches/refresh' : '/api/matches'
  const query = refresh && matchDate
    ? `?match_date=${encodeURIComponent(matchDate)}`
    : ''
  let response: Response
  try {
    response = await authenticatedApiFetch(`${API_BASE_URL}${endpoint}${query}`, {
      method: refresh ? 'POST' : 'GET',
    })
  } catch (requestError) {
    if (requestError instanceof TypeError) throw apiConnectionError()
    throw requestError
  }
  let payload: MatchResponse | { detail?: string }
  try {
    payload = (await response.json()) as MatchResponse | { detail?: string }
  } catch {
    if (!response.ok) throw apiConnectionError()
    throw new Error('Le serveur a renvoyé une réponse invalide.')
  }
  if (!response.ok) {
    throw new Error('detail' in payload ? payload.detail : 'Une erreur est survenue.')
  }
  return payload as MatchResponse
}

async function fetchMatchHistory(): Promise<MatchHistoryResponse> {
  let response: Response
  try {
    response = await authenticatedApiFetch(`${API_BASE_URL}/api/matches/history`)
  } catch (requestError) {
    if (requestError instanceof TypeError) throw apiConnectionError()
    throw requestError
  }
  let payload: MatchHistoryResponse | { detail?: string }
  try {
    payload = (await response.json()) as MatchHistoryResponse | { detail?: string }
  } catch {
    if (!response.ok) throw apiConnectionError()
    throw new Error('Le serveur a renvoyé une réponse invalide.')
  }
  if (!response.ok) {
    throw new Error('detail' in payload ? payload.detail : 'Impossible de charger l’historique.')
  }
  return payload as MatchHistoryResponse
}

function isNumericStatsRecord(
  value: unknown,
  keys: readonly string[],
): value is Record<string, number | null> {
  if (!value || typeof value !== 'object') return false
  const record = value as Record<string, unknown>
  return keys.every((key) =>
    key in record &&
    (record[key] === null ||
      (typeof record[key] === 'number' && Number.isFinite(record[key]))),
  )
}

function isMatchPlayer(value: unknown): value is MatchPlayer {
  return Boolean(
    value
      && typeof value === 'object'
      && 'player_id' in value
      && typeof value.player_id === 'string'
      && 'name' in value
      && typeof value.name === 'string'
      && 'position' in value
      && typeof value.position === 'string'
      && 'jersey' in value
      && typeof value.jersey === 'string'
      && 'age' in value
      && (value.age === null || typeof value.age === 'number')
      && 'height' in value
      && typeof value.height === 'string'
      && 'weight' in value
      && typeof value.weight === 'string'
      && 'nationality' in value
      && typeof value.nationality === 'string'
      && 'stats' in value
      && isNumericStatsRecord(value.stats, PLAYER_STAT_KEYS),
  )
}

function isMatchPlayerStatsTeam(value: unknown): value is MatchPlayerTeam {
  return Boolean(
    value
      && typeof value === 'object'
      && 'team_id' in value
      && typeof value.team_id === 'string'
      && 'name' in value
      && typeof value.name === 'string'
      && 'players' in value
      && Array.isArray(value.players)
      && value.players.every(isMatchPlayer)
      && 'stats' in value
      && (value.stats === null || isNumericStatsRecord(value.stats, TEAM_STAT_KEYS)),
  )
}

function isMatchPlayerStatsResponse(value: unknown): value is MatchPlayerStatsResponse {
  return Boolean(
    value
      && typeof value === 'object'
      && 'mode' in value
      && (value.mode === 'match' || value.mode === 'season')
      && 'source' in value
      && value.source === 'ESPN'
      && 'fetched_at' in value
      && typeof value.fetched_at === 'string'
      && 'home_team' in value
      && isMatchPlayerStatsTeam(value.home_team)
      && 'away_team' in value
      && isMatchPlayerStatsTeam(value.away_team),
  )
}

async function fetchMatchPlayerStats(matchId: string): Promise<MatchPlayerStatsResponse> {
  let response: Response
  try {
    response = await authenticatedApiFetch(
      `${API_BASE_URL}/api/matches/${encodeURIComponent(matchId)}/stats`,
    )
  } catch (requestError) {
    if (requestError instanceof TypeError) throw apiConnectionError()
    throw requestError
  }

  let payload: unknown
  try {
    payload = await response.json()
  } catch {
    if (!response.ok) throw apiConnectionError()
    throw new Error('Le serveur a renvoyé des statistiques invalides.')
  }
  if (!response.ok) {
    throw new Error(
      payload && typeof payload === 'object' && 'detail' in payload &&
        typeof payload.detail === 'string'
        ? payload.detail
        : 'Impossible de récupérer les statistiques des joueurs.',
    )
  }
  if (!isMatchPlayerStatsResponse(payload)) {
    throw new Error('Le format des statistiques des joueurs est invalide.')
  }
  return payload
}

function percentage(value: number | undefined) {
  if (value === undefined || !Number.isFinite(value)) return '—'
  return `${Math.round(value <= 1 ? value * 100 : value)}%`
}

function metricValue(value: number | null) {
  return value === null ? '—' : value.toFixed(3)
}

function coverageDate(value?: string | null) {
  if (!value) return 'date inconnue'
  const date = new Date(`${value.slice(0, 10)}T00:00:00Z`)
  return Number.isNaN(date.getTime())
    ? 'date inconnue'
    : date.toLocaleDateString('fr-FR', { timeZone: 'UTC' })
}

function compactCoverageDate(value?: string | null) {
  if (!value) return '—'
  const date = new Date(`${value.slice(0, 10)}T00:00:00Z`)
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleDateString('fr-FR', {
        day: '2-digit',
        month: '2-digit',
        year: '2-digit',
        timeZone: 'UTC',
      })
}

function goalAverage(value: number | null | undefined) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  return value.toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
}

function goalVenueSummary(label: string, stats: GoalVenueStats | undefined) {
  if (!stats || stats.matches === 0) return `${label} —`
  return `${label} ${stats.matches}m ${goalAverage(stats.goals_for_per_match)}/${goalAverage(stats.goals_against_per_match)}`
}

function trainingDate(value: string | null) {
  if (!value) return 'date inconnue'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'date inconnue'
  return `${new Intl.DateTimeFormat('fr-FR', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'UTC',
  }).format(date)} UTC`
}

function trainingNotificationTitle(status: ModelTrainingStatus) {
  if (status.status === 'failure') return 'Échec de l’entraînement du modèle'
  if (status.snapshot_collection_status === 'failure') {
    return 'Collecte qualité des joueurs en échec'
  }
  return 'Entraînement du modèle terminé'
}

function trainingNotificationSummary(status: ModelTrainingStatus) {
  if (status.status === 'failure') return status.message

  const validation = status.model_validation
  const quality = validation
    ? `MAE holdout ${validation.hybrid.home.mae.toFixed(2)} domicile / ${validation.hybrid.away.mae.toFixed(2)} extérieur sur ${validation.validation_matches.toLocaleString('fr-FR')} matchs.`
    : 'Rapport qualité indisponible.'
  const snapshotMessage = status.snapshot_collection_status === 'failure'
    ? ' Collecte des snapshots joueurs en échec.'
    : status.player_validation
      ? ` Snapshots joueurs : ${status.player_validation.evaluation.labeled_pre_match_snapshots.toLocaleString('fr-FR')} étiquetés, ${status.player_validation.evaluation.status === 'evaluated' ? 'évaluation disponible' : 'collecte en cours'}.`
      : ''
  return `${status.model_version ?? 'Modèle actualisé'} · ${quality}${snapshotMessage}`
}

function formOutcomes(form?: string) {
  const outcomes: Record<string, { label: string; tone: string; title: string }> = {
    W: { label: 'V', tone: 'win', title: 'Victoire' },
    D: { label: 'N', tone: 'draw', title: 'Nul' },
    L: { label: 'D', tone: 'loss', title: 'Défaite' },
  }
  if (!form || !/^[WDL]{1,10}$/i.test(form)) return []
  return [...form.toUpperCase()].map((result, index) => ({
    ...outcomes[result],
    key: `${result}-${index}`,
  }))
}

function TeamBadge({ name, teamId }: { name: string; teamId?: string }) {
  const [logoFailed, setLogoFailed] = useState(false)
  const logoUrl = teamId && /^\d+$/.test(teamId)
    ? `https://a.espncdn.com/i/teamlogos/soccer/500/${teamId}.png`
    : null
  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('')

  return (
    <span className="team-badge" aria-hidden="true">
      {logoUrl && !logoFailed
        ? <img src={logoUrl} alt="" loading="lazy" onError={() => setLogoFailed(true)} />
        : initials}
    </span>
  )
}

function kickoff(match: Match) {
  if (!match.match_date || match.match_date === 'TBD') return 'Date à confirmer'

  const kickoffDate = match.kickoff_utc ? new Date(match.kickoff_utc) : null
  const date = kickoffDate && !Number.isNaN(kickoffDate.getTime())
    ? kickoffDate
    : new Date(`${match.match_date}T12:00:00`)
  if (Number.isNaN(date.getTime())) return 'Date à confirmer'

  const day = new Intl.DateTimeFormat('fr-FR', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  }).format(date)
  const time = kickoffDate && !Number.isNaN(kickoffDate.getTime())
    ? new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit' }).format(date)
    : match.match_time

  return time && time !== 'TBD'
    ? `${day} · ${time}`
    : `${day} · Heure à confirmer`
}

function updatedLabel(value: string | null, includePrefix = true) {
  if (!value) return 'Pas encore actualisé'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Date de synchronisation inconnue'
  const formattedDate = `${new Intl.DateTimeFormat('fr-FR', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date)} à ${new Intl.DateTimeFormat('fr-FR', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)}`
  return includePrefix ? `Mis à jour le ${formattedDate}` : formattedDate
}

function competitionName(leagueId: string) {
  return ESPN_LEAGUE_CATALOG.find((league) => league.id === leagueId)?.name ?? leagueId
}

function downloadShareFiles(files: File[]) {
  files.forEach((file, index) => {
    const url = URL.createObjectURL(file)
    const link = document.createElement('a')
    link.href = url
    link.download = file.name
    document.body.append(link)
    window.setTimeout(() => {
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 10_000)
    }, index * 250)
  })
}

function App() {
  const [user, setUser] = useState<User | null>(null)
  const [accessStatus, setAccessStatus] = useState<AppAccessStatus>('checking')
  const [matches, setMatches] = useState<Match[]>([])
  const [sourceCoverage, setSourceCoverage] = useState<SourceCoverage | null>(null)
  const [apiHealth, setApiHealth] = useState<ApiHealthResponse | null>(null)
  const [apiHealthError, setApiHealthError] = useState('')
  const [historyMatches, setHistoryMatches] = useState<Match[]>([])
  const [historyMetrics, setHistoryMetrics] = useState<PredictionMetrics | null>(null)
  const [resultSync, setResultSync] = useState<ResultSync | null>(null)
  const [outcomeGranularity, setOutcomeGranularity] = useState<OutcomeGranularity>('day')
  const [lastUpdated, setLastUpdated] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [historySearch, setHistorySearch] = useState('')
  const [visibleHistoryCount, setVisibleHistoryCount] = useState(20)
  const [selectedPeriod, setSelectedPeriod] = useState<MatchPeriod>('all')
  const [selectedPrediction, setSelectedPrediction] = useState('all')
  const [selectedMatchDate, setSelectedMatchDate] = useState('')
  const [activeMatchDate, setActiveMatchDate] = useState<string | null>(null)
  const [selectedLeague, setSelectedLeague] = useState('all')
  const [selectedConfederation, setSelectedConfederation] = useState('all')
  const [todayKey, setTodayKey] = useState(() => getLocalDateKey(new Date()))
  const [loading, setLoading] = useState(true)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [historyError, setHistoryError] = useState('')
  const [isOnline, setIsOnline] = useState(() => navigator.onLine)
  const [installPrompt, setInstallPrompt] = useState<InstallPromptEvent | null>(null)
  const [trainingStatus, setTrainingStatus] = useState<ModelTrainingStatus | null>(null)
  const [trainingStatusError, setTrainingStatusError] = useState('')
  const [trainingDetailsOpen, setTrainingDetailsOpen] = useState(false)
  const [trainingNotice, setTrainingNotice] = useState<ModelTrainingStatus | null>(null)
  const dismissedTrainingAt = useRef<string | null>(null)
  const [sharingAnalyses, setSharingAnalyses] = useState(false)
  const [analysisSocialOptionsOpen, setAnalysisSocialOptionsOpen] = useState(false)
  const [shareFeedback, setShareFeedback] = useState('')
  const [shareError, setShareError] = useState('')
  const [exportError, setExportError] = useState('')
  const [exportingAnalysis, setExportingAnalysis] = useState(false)
  const [pdfPrintRequest, setPdfPrintRequest] = useState<{ generatedAt: string } | null>(null)
  const [showSplash, setShowSplash] = useState(true)
  const [notificationPermission, setNotificationPermission] = useState<
    NotificationPermission | 'unsupported'
  >(() => typeof Notification === 'undefined' ? 'unsupported' : Notification.permission)
  const handleAuthStateChange = useCallback((
    nextUser: User | null,
    nextAccessStatus: AppAccessStatus,
  ) => {
    setUser(nextUser)
    setAccessStatus(nextAccessStatus)
    if (nextAccessStatus === 'approved') {
      setLoading(true)
      setHistoryLoading(true)
      return
    }
    setMatches([])
    setSourceCoverage(null)
    setApiHealth(null)
    setHistoryMatches([])
    setHistoryMetrics(null)
    setResultSync(null)
    setLastUpdated(null)
  }, [])

  useEffect(() => {
    const timeout = window.setTimeout(() => setShowSplash(false), 5_000)
    return () => window.clearTimeout(timeout)
  }, [])

  useEffect(() => {
    if (!pdfPrintRequest) return
    const handleAfterPrint = () => setPdfPrintRequest(null)
    window.addEventListener('afterprint', handleAfterPrint)
    const timeout = window.setTimeout(() => window.print(), 0)
    return () => {
      window.clearTimeout(timeout)
      window.removeEventListener('afterprint', handleAfterPrint)
    }
  }, [pdfPrintRequest])

  async function loadApiHealth() {
    try {
      setApiHealth(await fetchApiHealth())
      setApiHealthError('')
    } catch (healthError) {
      setApiHealth(null)
      setApiHealthError(
        healthError instanceof Error
          ? healthError.message
          : 'Impossible de vérifier l’état de l’API.',
      )
    }
  }

  async function loadHistory() {
    setHistoryLoading(true)
    setHistoryError('')
    try {
      const result = await fetchMatchHistory()
      setHistoryMatches(result.matches)
      setHistoryMetrics(result.metrics ?? null)
      setResultSync(result.result_sync ?? null)
      setVisibleHistoryCount(20)
    } catch (historyRequestError) {
      setHistoryError(
        historyRequestError instanceof Error
          ? historyRequestError.message
          : 'Impossible de charger l’historique.',
      )
    } finally {
      setHistoryLoading(false)
    }
  }

  async function loadMatches(refresh = false, matchDate?: string) {
    if (refresh) setRefreshing(true)
    else setLoading(true)
    setError('')

    try {
      const result = await fetchMatches(refresh, matchDate)
      setMatches(
        matchDate
          ? result.matches.filter((match) => matchesDate(match, matchDate))
          : result.matches,
      )
      setLastUpdated(result.last_updated)
      setSourceCoverage(result.source_coverage ?? null)
      setActiveMatchDate(matchDate ?? null)
      if (matchDate) setSelectedPeriod('all')
      void loadApiHealth()
      if (refresh && !matchDate) await loadHistory()
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'Impossible de contacter l’API.',
      )
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  function installApp() {
    if (!installPrompt) return

    void installPrompt.prompt()
      .then(() => installPrompt.userChoice)
      .then(() => setInstallPrompt(null))
      .catch((installError: unknown) => {
        console.error('Impossible d’installer Strick Analysis.', installError)
      })
  }

  async function enableTrainingNotifications() {
    if (typeof Notification === 'undefined') {
      setNotificationPermission('unsupported')
      return
    }
    try {
      const permission = await Notification.requestPermission()
      setNotificationPermission(permission)
    } catch (notificationError) {
      console.error('Impossible d’activer les notifications navigateur.', notificationError)
      setTrainingStatusError('Impossible d’activer les notifications navigateur.')
    }
  }

  function dismissTrainingNotice() {
    if (trainingNotice?.completed_at) {
      dismissedTrainingAt.current = trainingNotice.completed_at
      try {
        window.localStorage.setItem(
          DISMISSED_TRAINING_STATUS_KEY,
          trainingNotice.completed_at,
        )
      } catch (storageError) {
        console.error('Impossible d’enregistrer la fermeture de la notification.', storageError)
      }
    }
    setTrainingNotice(null)
  }

  function getShareMatches() {
    return filteredMatches.map((match) => ({
      ...match,
      kickoff_label: kickoff(match),
    }))
  }

  async function exportAnalysisExcel() {
    if (filteredMatches.length === 0) return
    setExportError('')
    setExportingAnalysis(true)
    try {
      const logoResponse = await fetch('/icons/logo-lockup.png')
      if (!logoResponse.ok) throw new Error('Logo indisponible pour l’export Excel.')
      const logo = new Uint8Array(await logoResponse.arrayBuffer())
      const exportMatches: AnalysisExportMatch[] = filteredMatches.map((match) => ({
        kickoff: kickoff(match),
        league: match.league || 'Compétition',
        homeTeam: match.home_team,
        awayTeam: match.away_team,
        prediction: match.bet || 'Analyse disponible',
        homeWin: match.prob_home_win,
        draw: match.prob_draw,
        awayWin: match.prob_away_win,
        over25: match.prob_over_2_5,
        btts: match.prob_btts,
        confidence: match.confidence,
        expectedGoals:
          Number.isFinite(match.expected_home_goals) && Number.isFinite(match.expected_away_goals)
            ? `${match.expected_home_goals?.toFixed(2)} – ${match.expected_away_goals?.toFixed(2)}`
            : undefined,
      }))
      const periodLabel = analysisPeriodLabel(selectedPeriod, activeMatchDate)
      const workbook = createAnalysisWorkbook(exportMatches, periodLabel, new Date(), logo)
      const buffer = new ArrayBuffer(workbook.byteLength)
      new Uint8Array(buffer).set(workbook)
      const file = new File(
        [buffer],
        `strick-analysis-${activeMatchDate ?? selectedPeriod}-${todayKey}.xlsx`,
        {
          type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        },
      )
      downloadShareFiles([file])
    } catch (exportFailure) {
      setExportError(
        exportFailure instanceof Error
          ? exportFailure.message
          : 'Impossible de créer le fichier Excel.',
      )
    } finally {
      setExportingAnalysis(false)
    }
  }

  function printAnalysisPdf() {
    setPdfPrintRequest({
      generatedAt: new Intl.DateTimeFormat('fr-FR', {
        dateStyle: 'medium',
        timeStyle: 'short',
      }).format(new Date()),
    })
  }

  async function shareAnalysisCards() {
    setSharingAnalyses(true)
    setShareFeedback('')
    setShareError('')
    try {
      const periodLabel = analysisPeriodLabel(selectedPeriod, activeMatchDate)
      const shareMatches = getShareMatches()
      const text = formatAnalysisShareText(shareMatches, periodLabel)
      const files = await createAnalysisCardFiles(
        shareMatches,
        periodLabel,
        activeMatchDate ?? selectedPeriod,
      )
      const title = `Strick Analysis · ${periodLabel}`

      if (typeof navigator.share === 'function') {
        if (navigator.canShare?.({ files })) {
          await navigator.share({ title, text, files })
          setShareFeedback('Carte(s) d’analyse partagée(s).')
        } else {
          await navigator.share({ title, text, url: window.location.origin })
          setShareFeedback('Résumé partagé. Téléchargez les PNG pour joindre les cartes en image.')
        }
      } else if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text)
        setShareFeedback('Résumé copié. Téléchargez les PNG pour joindre les cartes en image.')
      } else {
        throw new Error('Partage indisponible dans ce navigateur. Téléchargez les cartes PNG.')
      }
    } catch (shareRequestError) {
      if (shareRequestError instanceof DOMException && shareRequestError.name === 'AbortError') {
        return
      }
      setShareError(
        shareRequestError instanceof Error
          ? shareRequestError.message
          : 'Impossible de partager ces analyses.',
      )
    } finally {
      setSharingAnalyses(false)
    }
  }

  async function prepareAnalysisForUpload(platform: 'tiktok' | 'youtube') {
    setSharingAnalyses(true)
    setShareFeedback('')
    setShareError('')
    try {
      const periodLabel = analysisPeriodLabel(selectedPeriod, activeMatchDate)
      const text = formatAnalysisShareText(getShareMatches(), periodLabel)
      if (typeof navigator.clipboard?.writeText !== 'function') {
        throw new Error('Copie indisponible. Téléchargez la carte PNG et copiez le texte manuellement.')
      }
      await navigator.clipboard.writeText(text)
      const files = await createAnalysisCardFiles(
        getShareMatches(),
        periodLabel,
        activeMatchDate ?? selectedPeriod,
      )
      downloadShareFiles(files)
      setShareFeedback(
        `Légende copiée et ${files.length > 1 ? 'cartes' : 'carte'} téléchargée(s) pour ${platform}.`,
      )
    } catch (uploadError) {
      setShareError(
        uploadError instanceof Error
          ? uploadError.message
          : `Impossible de préparer le partage sur ${platform}.`,
      )
    } finally {
      setSharingAnalyses(false)
    }
  }

  async function downloadAnalysisCards() {
    setSharingAnalyses(true)
    setShareFeedback('')
    setShareError('')
    try {
      const periodLabel = analysisPeriodLabel(selectedPeriod, activeMatchDate)
      const files = await createAnalysisCardFiles(
        getShareMatches(),
        periodLabel,
        activeMatchDate ?? selectedPeriod,
      )
      downloadShareFiles(files)
      setShareFeedback(
        files.length > 1
          ? `${files.length} cartes PNG préparées pour le téléchargement.`
          : 'Carte PNG préparée pour le téléchargement.',
      )
    } catch (downloadError) {
      setShareError(
        downloadError instanceof Error
          ? downloadError.message
          : 'Impossible de télécharger la carte.',
      )
    } finally {
      setSharingAnalyses(false)
    }
  }

  useEffect(() => {
    const handleOnline = () => setIsOnline(true)
    const handleOffline = () => setIsOnline(false)
    const handleInstallPrompt = (event: Event) => {
      event.preventDefault()
      setInstallPrompt(event as InstallPromptEvent)
    }
    const handleInstalled = () => setInstallPrompt(null)

    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    window.addEventListener('beforeinstallprompt', handleInstallPrompt)
    window.addEventListener('appinstalled', handleInstalled)

    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
      window.removeEventListener('beforeinstallprompt', handleInstallPrompt)
      window.removeEventListener('appinstalled', handleInstalled)
    }
  }, [])

  useEffect(() => {
    if (accessStatus !== 'approved') return
    let active = true
    let requestPending = false
    let previousCompletedAt: string | null = null
    try {
      dismissedTrainingAt.current = window.localStorage.getItem(
        DISMISSED_TRAINING_STATUS_KEY,
      )
    } catch (storageError) {
      console.error('Impossible de lire l’état de la notification d’entraînement.', storageError)
    }

    const updateTrainingStatus = async () => {
      if (requestPending) return
      requestPending = true
      try {
        const status = await fetchModelTrainingStatus()
        if (!active) return
        setTrainingStatus(status)
        setTrainingStatusError('')

        if (status.completed_at && status.completed_at !== dismissedTrainingAt.current) {
          setTrainingNotice(status)
        }
        if (previousCompletedAt && status.completed_at
          && previousCompletedAt !== status.completed_at) {
          if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
            new Notification(
              trainingNotificationTitle(status),
              {
                body: trainingNotificationSummary(status),
                icon: '/icons/icon-192.png',
              },
            )
          }
        }
        if (status.completed_at) previousCompletedAt = status.completed_at
      } catch (statusError) {
        if (active) {
          setTrainingStatusError(
            statusError instanceof Error
              ? statusError.message
              : 'Impossible de récupérer le statut du dernier entraînement.',
          )
        }
      } finally {
        requestPending = false
      }
    }

    void updateTrainingStatus()
    const interval = window.setInterval(() => void updateTrainingStatus(), 60_000)
    return () => {
      active = false
      window.clearInterval(interval)
    }
  }, [accessStatus, user?.uid])

  useEffect(() => {
    if (typeof Notification !== 'undefined') {
      const updatePermission = () => setNotificationPermission(Notification.permission)
      window.addEventListener('focus', updatePermission)
      return () => window.removeEventListener('focus', updatePermission)
    }
  }, [])

  useEffect(() => {
    if (accessStatus !== 'approved') return
    let active = true
    void fetchMatchHistory()
      .then((result) => {
        if (active) {
          setHistoryMatches(result.matches)
          setHistoryMetrics(result.metrics ?? null)
          setResultSync(result.result_sync ?? null)
          setVisibleHistoryCount(20)
        }
      })
      .catch((historyRequestError: unknown) => {
        if (active) {
          setHistoryError(
            historyRequestError instanceof Error
              ? historyRequestError.message
              : 'Impossible de charger l’historique.',
          )
        }
      })
      .finally(() => {
        if (active) setHistoryLoading(false)
      })
    void fetchMatches()
      .then((result) => {
        if (active) {
          setMatches(result.matches)
          setLastUpdated(result.last_updated)
          setSourceCoverage(result.source_coverage ?? null)
        }
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : 'Impossible de contacter l’API.',
          )
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [accessStatus, user?.uid])

  useEffect(() => {
    if (accessStatus !== 'approved') return
    let active = true
    let requestPending = false

    const updateHealth = async () => {
      if (requestPending) return
      requestPending = true
      try {
        const health = await fetchApiHealth()
        if (active) {
          setApiHealth(health)
          setApiHealthError('')
        }
      } catch (healthError) {
        if (active) {
          setApiHealth(null)
          setApiHealthError(
            healthError instanceof Error
              ? healthError.message
              : 'Impossible de vérifier l’état de l’API.',
          )
        }
      } finally {
        requestPending = false
      }
    }

    void updateHealth()
    const interval = window.setInterval(() => void updateHealth(), 60_000)
    return () => {
      active = false
      window.clearInterval(interval)
    }
  }, [accessStatus, user?.uid])

  useEffect(() => {
    const updateTodayKey = () => {
      const currentKey = getLocalDateKey(new Date())
      setTodayKey((previousKey) => previousKey === currentKey ? previousKey : currentKey)
    }
    const interval = window.setInterval(updateTodayKey, 60_000)

    return () => window.clearInterval(interval)
  }, [])

  const competitions = useMemo(() => buildCompetitionOptions(matches), [matches])
  const competitionsWithMatches = new Set(
    matches.map((match) => match.league_id || match.league),
  ).size

  const matchesMatchingFilters = useMemo(() => {
    const query = search.trim().toLocaleLowerCase('fr')
    const periodNow = new Date(`${todayKey}T12:00:00`)
    return matches.filter((match) => {
      const matchesLeague =
        selectedLeague === 'all' || (match.league_id || match.league) === selectedLeague
      const matchesConfederation =
        selectedConfederation === 'all' || match.confederation === selectedConfederation
      const matchesSelectedDate = matchesDate(match, activeMatchDate)
      const matchesPeriodFilter = matchesPeriod(match, selectedPeriod, periodNow)
      const matchesSearch =
        !query ||
        `${match.home_team} ${match.away_team} ${match.league} ${match.confederation ?? ''}`
          .toLocaleLowerCase('fr')
          .includes(query)
      return (
        matchesLeague
        && matchesConfederation
        && matchesSelectedDate
        && matchesPeriodFilter
        && matchesSearch
      )
    })
  }, [
    matches,
    search,
    selectedLeague,
    selectedConfederation,
    selectedPeriod,
    activeMatchDate,
    todayKey,
  ])

  const predictionFilterOptions = getPredictionFilterOptions(matches, matchesMatchingFilters)
  const filteredMatches = matchesMatchingFilters.filter((match) =>
    matchesPrediction(match, selectedPrediction),
  )

  const filteredHistory = useMemo(() => {
    const query = historySearch.trim().toLocaleLowerCase('fr')
    return historyMatches.filter((match) =>
      !query ||
      `${match.home_team} ${match.away_team} ${match.league} ${match.bet ?? ''}`
        .toLocaleLowerCase('fr')
        .includes(query),
    )
  }, [historyMatches, historySearch])

  const historyOutcomeCounts = useMemo(
    () => aggregateRecommendationOutcomes(historyMatches, outcomeGranularity),
    [historyMatches, outcomeGranularity],
  )
  const historyOutcomeTotals = useMemo(
    () => historyOutcomeCounts.reduce(
      (totals, period) => ({
        won: totals.won + period.won,
        lost: totals.lost + period.lost,
      }),
      { won: 0, lost: 0 },
    ),
    [historyOutcomeCounts],
  )

  const averageConfidence = matches.length
    ? matches.reduce((total, match) => total + (Number(match.confidence) || 0), 0) /
      matches.length
    : 0
  const primaryHistoryMetrics = historyMetrics?.models[0] ?? null
  const currentSourceCoverage = apiHealth?.source_coverage ?? sourceCoverage ?? null
  const connectionLabel = !isOnline
    ? 'Hors ligne'
    : apiHealthError
      ? 'API indisponible'
      : error
        ? 'Calendrier indisponible'
        : historyError
          ? 'Archive indisponible'
          : !apiHealth
            ? 'Vérification API…'
            : currentSourceCoverage?.status === 'partial'
              ? 'API connectée · ESPN partiel'
              : 'API connectée'
  const connectionClass = !isOnline || apiHealthError
    ? 'offline'
    : error || historyError || currentSourceCoverage?.status === 'partial'
      ? 'degraded'
      : ''

  if (accessStatus !== 'approved') {
    const gateMessage = accessStatus === 'checking'
      ? 'Vérification de votre accès…'
      : accessStatus === 'signed-out'
        ? 'Connectez-vous avec votre compte Google pour continuer.'
        : accessStatus === 'pending'
          ? 'Votre demande est en attente de validation par l’administrateur. Aucun match ni contenu de l’application n’est accessible avant approbation.'
          : accessStatus === 'rejected'
            ? 'Votre demande d’accès a été refusée. Contactez l’administrateur si vous pensez qu’il s’agit d’une erreur.'
            : accessStatus === 'suspended'
              ? 'Votre accès a été suspendu par l’administrateur.'
              : 'L’accès ne peut pas être vérifié pour le moment. Aucun contenu ne sera chargé tant que la vérification n’aura pas abouti.'
    return (
      <main className="access-gate">
        <section className="access-gate-card" aria-live="polite">
          <img src="/icons/logo-lockup.png" alt="Strick Analysis" />
          <div className="eyebrow">ACCÈS SÉCURISÉ</div>
          <h1>
            {accessStatus === 'pending'
              ? 'Validation en attente'
              : accessStatus === 'rejected'
                ? 'Demande refusée'
                : accessStatus === 'suspended'
                  ? 'Accès suspendu'
                  : accessStatus === 'checking'
                    ? 'Vérification en cours'
                    : 'Connexion requise'}
          </h1>
          <p>{gateMessage}</p>
          <AuthControl onAuthStateChange={handleAuthStateChange} />
        </section>
      </main>
    )
  }

  return (
    <div className="app-shell">
      {showSplash && (
        <div className="splash-screen" role="status" aria-live="polite">
          <div className="splash-content">
            <img className="splash-logo" src="/icons/logo-lockup.png" alt="Strick Analysis" />
            <h1 className="splash-title">Le jeu, éclairé par les données.</h1>
          </div>
        </div>
      )}
      <aside className="sidebar" aria-hidden={showSplash} inert={showSplash}>
        <a className="brand" href="#" aria-label="Strick Analysis, accueil">
          <picture className="brand-picture">
            <source media="(max-width: 880px)" srcSet="/icons/icon-192.png" />
            <img className="brand-logo" src="/icons/logo-lockup.png" alt="" width="184" height="95" />
          </picture>
        </a>

        <div className="sidebar-label">ESPACE DE TRAVAIL</div>
        <nav className="navigation" aria-label="Navigation principale">
          <a className="nav-item active" href="#matches">
            <span className="nav-icon">◫</span>
            <span>Tableau de bord</span>
          </a>
          <a className="nav-item" href="#matches">
            <span className="nav-icon">◷</span>
            <span>Matchs à venir</span>
          </a>
          <a
            className="nav-item"
            href="#daily-coupon"
            aria-label="Coupon du jour"
            title="Coupon du jour"
          >
            <span className="nav-icon">✓</span>
            <span>Coupon du jour</span>
          </a>
          <a className="nav-item" href="#history">
            <span className="nav-icon">↺</span>
            <span>Historique</span>
          </a>
          <a className="nav-item" href="#stacks">
            <span className="nav-icon">▤</span>
            <span>Stacks</span>
          </a>
          <a className="nav-item" href="#faq" aria-label="FAQ et aide">
            <span className="nav-icon">?</span>
            <span>FAQ</span>
          </a>
          {isPrincipalAdministrator(user) && (
            <a className="nav-item" href="#admin">
              <span className="nav-icon">⚙</span>
              <span>Administration</span>
            </a>
          )}
        </nav>

        <div className="sidebar-spacer" />
        <div className="sidebar-note">
          <span className="note-icon">i</span>
          <p>Estimations statistiques indicatives, sans garantie de résultat.</p>
        </div>
        <div className="sidebar-footer">
          <span className="footer-dot" />
          <span>STRICK ANALYSIS</span>
          <span className="version">WEB · V1.2</span>
        </div>
      </aside>

      <main className="main-content" aria-hidden={showSplash} inert={showSplash}>
        <header className="topbar">
          <div className="breadcrumbs">
            <span>Strick Analysis</span>
            <span className="breadcrumb-divider">/</span>
            <strong>Vue d’ensemble</strong>
          </div>
          <div className="topbar-actions">
            <AuthControl onAuthStateChange={handleAuthStateChange} />
            <span
              className={`connection ${connectionClass}`}
              title={apiHealthError || connectionLabel}
              aria-label={apiHealthError || connectionLabel}
            >
              <span className="connection-dot" />
              {connectionLabel}
            </span>
            {installPrompt && (
              <button className="install-button" type="button" onClick={installApp}>
                <span className="install-icon" aria-hidden="true">↓</span>
                <span>Installer</span>
              </button>
            )}
            <button
              className="refresh-button"
              type="button"
              onClick={() => void loadMatches(true, activeMatchDate ?? undefined)}
              disabled={refreshing}
            >
              <span className={refreshing ? 'refresh-icon spinning' : 'refresh-icon'}>↻</span>
              {refreshing
                ? 'Actualisation…'
                : activeMatchDate
                  ? 'Actualiser la date'
                  : 'Actualiser'}
            </button>
          </div>
        </header>

        <div className="page-content">
          {trainingStatusError ? (
            <aside className="training-status unavailable" role="status">
              <span>{trainingStatusError}</span>
            </aside>
          ) : trainingStatus && (
            <aside className={`training-status ${trainingStatus.status}`} role="status">
              <div className="training-status-header">
                <div className="training-status-copy">
                  <span className="training-status-label">ENTRAÎNEMENT QUOTIDIEN · UTC</span>
                  <p>
                    {trainingStatus.status === 'never'
                      ? trainingStatus.message
                      : `${trainingStatus.status === 'success' ? 'Dernier entraînement réussi' : 'Dernier entraînement en échec'} · ${trainingDate(trainingStatus.completed_at)}`}
                  </p>
                </div>
                <button
                  className="training-status-toggle"
                  type="button"
                  aria-expanded={trainingDetailsOpen}
                  aria-controls="training-status-details"
                  onClick={() => setTrainingDetailsOpen((open) => !open)}
                >
                  {trainingDetailsOpen ? 'Réduire' : 'Détails'}
                  <span aria-hidden="true">{trainingDetailsOpen ? '−' : '+'}</span>
                </button>
              </div>
              {trainingDetailsOpen && (
                <div className="training-status-details" id="training-status-details">
                {trainingStatus.status === 'success' && (
                  <small>
                    {trainingStatus.model_version} · données jusqu’au {coverageDate(trainingStatus.data_through)}
                    {trainingStatus.training_matches !== null
                      ? ` · ${trainingStatus.training_matches.toLocaleString('fr-FR')} matchs`
                      : ''}
                  </small>
                )}
                {trainingStatus.status === 'success' && trainingStatus.model_validation && (
                  <div className="training-quality">
                    <strong>
                      Qualité hors échantillon ·{' '}
                      {trainingStatus.model_validation.validation_matches.toLocaleString('fr-FR')} matchs
                    </strong>
                    <small>
                      MAE buts domicile {trainingStatus.model_validation.hybrid.home.mae.toFixed(2)}
                      {' (Poisson '}
                      {trainingStatus.model_validation.hybrid.home.poisson_baseline_mae.toFixed(2)}
                      {') · extérieur '}
                      {trainingStatus.model_validation.hybrid.away.mae.toFixed(2)}
                      {' (Poisson '}
                      {trainingStatus.model_validation.hybrid.away.poisson_baseline_mae.toFixed(2)}
                      {') · Brier 1N2 '}
                      {trainingStatus.model_validation.hybrid.markets.brier_1x2.toFixed(3)}
                    </small>
                  </div>
                )}
                {trainingStatus.player_validation && (
                  <div className="training-quality">
                    <strong>
                      Validation joueurs ·{' '}
                      {trainingStatus.player_validation.evaluation.status === 'evaluated'
                        ? 'comparaison temporelle disponible'
                        : 'collecte en cours'}
                    </strong>
                    <small>
                      {trainingStatus.player_validation.evaluation.labeled_pre_match_snapshots.toLocaleString('fr-FR')}
                      {' snapshots terminés · entraînement '}
                      {trainingStatus.player_validation.evaluation.training_matches.toLocaleString('fr-FR')}
                      {' / holdout '}
                      {trainingStatus.player_validation.evaluation.holdout_matches.toLocaleString('fr-FR')}
                      {' · '}
                      {trainingStatus.player_validation.collection_errors} erreur(s) de collecte
                    </small>
                    {trainingStatus.player_validation.evaluation.player_candidate && (
                      <small>
                        Candidat · MAE buts{' '}
                        {trainingStatus.player_validation.evaluation.player_candidate.goal_mae.toFixed(2)}
                        {' · Brier 1N2 '}
                        {trainingStatus.player_validation.evaluation.player_candidate.brier_1x2.toFixed(3)}
                        {trainingStatus.player_validation.evaluation.improved_metrics
                          ? ` · métriques améliorées : ${trainingStatus.player_validation.evaluation.improved_metrics.length}`
                          : ''}
                      </small>
                    )}
                    <small>{trainingStatus.player_validation.evaluation.decision}</small>
                  </div>
                )}
                {trainingStatus.snapshot_collection_status === 'failure' && (
                  <small className="training-data-warning">
                    L’entraînement du modèle a réussi, mais la collecte/validation joueurs a échoué.
                  </small>
                )}
                {trainingStatus.status !== 'never' && trainingStatus.data_collection && (
                  <small>
                    Saisons {trainingStatus.status === 'success' ? 'apprises' : 'demandées'} :{' '}
                    {trainingStatus.data_collection.training_seasons.join(', ') || 'inconnues'}
                    {' · Calendriers rafraîchis : '}
                    {trainingStatus.data_collection.refreshed_calendar_years.join(', ') || 'aucun'}
                    {' · '}
                    {trainingStatus.data_collection.failed_scoreboards} échec(s) ESPN
                  </small>
                )}
                {trainingStatus.status !== 'never' && trainingStatus.data_collection && (
                  <small>
                    Matchs ESPN collectés par saison :{' '}
                    {Object.entries(trainingStatus.data_collection.completed_matches_by_season)
                      .sort(([first], [second]) => Number(first) - Number(second))
                      .map(([season, count]) => `${season} : ${count.toLocaleString('fr-FR')}`)
                      .join(' · ') || 'aucune donnée'}
                  </small>
                )}
                {trainingStatus.status === 'success'
                  && (trainingStatus.data_collection?.failed_scoreboards ?? 0) > 0 && (
                    <small className="training-data-warning">
                      Entraînement terminé avec une couverture ESPN partielle.
                    </small>
                  )}
              {notificationPermission === 'default' && (
                <button
                  className="training-notification-button"
                  type="button"
                  onClick={() => void enableTrainingNotifications()}
                >
                  Activer la notification navigateur
                </button>
              )}
              {notificationPermission === 'denied' && (
                <small className="training-notification-hint">
                  Notifications bloquées dans les paramètres du navigateur
                </small>
              )}
                </div>
              )}
            </aside>
          )}
          {trainingNotice && (
            <div className={`training-notification ${trainingNotice.status}`} role="alert">
              <div>
                <strong>{trainingNotificationTitle(trainingNotice)}</strong>
                <p>{trainingNotificationSummary(trainingNotice)}</p>
              </div>
              <button
                type="button"
                aria-label="Fermer la notification"
                onClick={dismissTrainingNotice}
              >
                ×
              </button>
            </div>
          )}
          <section className="hero">
            <div className="hero-copy">
              <div className="eyebrow"><span /> CENTRE D’ANALYSE FOOTBALL</div>
              <h1>Le jeu, éclairé<br /><em>par les données.</em></h1>
              <p>
                Retrouvez les calendriers des Matchs et les probabilités calculées à partir des statistiques des équipes avec des modèles bien entraînés.
              </p>
              <a className="hero-link" href="#matches">
                Explorer les rencontres <span>↓</span>
              </a>
            </div>
            <div className="hero-art" aria-hidden="true">
              <div className="art-glow" />
              <div className="art-ring ring-one" />
              <div className="art-ring ring-two" />
              <div className="art-ring ring-three" />
              <div className="art-ball">S</div>
              <div className="art-line line-one" />
              <div className="art-line line-two" />
              <div className="art-spark spark-one">✦</div>
              <div className="art-spark spark-two">✦</div>
              <div className="art-caption">DATA<br />IN PLAY</div>
            </div>
            <div className="hero-index">01 <span>/</span> 03</div>
          </section>

          <section className="stats-grid" aria-label="Résumé des matchs">
            <article className="stat-card stat-card-primary">
              <div className="stat-topline">
                <span>RENCONTRES À VENIR</span>
                <span className="stat-symbol">↗</span>
              </div>
              <div className="stat-value">{loading ? '—' : matches.length.toString().padStart(2, '0')}</div>
              <div className="stat-caption">Matchs non commencés</div>
            </article>
            <article className="stat-card">
              <div className="stat-topline">
                <span>COMPÉTITIONS</span>
                <span className="stat-symbol">◈</span>
              </div>
              <div className="stat-value">
                {loading ? '—' : competitionsWithMatches.toString().padStart(2, '0')}
              </div>
              <div className="stat-caption">Avec matchs à venir</div>
            </article>
            <article className="stat-card">
              <div className="stat-topline">
                <span>INDICE MOYEN</span>
                <span className="stat-symbol">⌁</span>
              </div>
              <div className="stat-value">
                {loading || !matches.length ? '—' : averageConfidence.toFixed(1)}
                {!loading && matches.length > 0 && <small>/10</small>}
              </div>
              <div className="stat-caption">Confiance estimée</div>
            </article>
            <article className="stat-card stat-card-updated">
              <div className="stat-topline">
                <span>DERNIÈRE SYNCHRONISATION</span>
                <span className="sync-symbol">↻</span>
              </div>
              <div className="sync-value">{updatedLabel(lastUpdated, false)}</div>
              <div className="stat-caption">Données de calendrier ESPN</div>
            </article>
          </section>

          <DailyCouponPanel
            matches={matches}
            today={todayKey}
            loading={loading}
            error={error}
          />

          <section className="matches-section" id="matches">
            <div className="section-heading">
              <div>
                <div className="eyebrow section-eyebrow"><span /> CALENDRIER &amp; PRÉVISIONS</div>
                <h2>À l’affiche</h2>
                <p className="section-subtitle">Les rencontres à venir, classées par horaire.</p>
              </div>
              <div className="result-count">
                <span>{filteredMatches.length.toString().padStart(2, '0')}</span>
                <span>RENCONTRES</span>
              </div>
            </div>

            <div
              className={`source-coverage ${currentSourceCoverage?.status ?? 'unknown'}`}
              role="status"
            >
              <div className="source-coverage-copy">
                <span className="source-coverage-title">COUVERTURE DES CALENDRIERS ESPN</span>
                {currentSourceCoverage ? (
                  <>
                    <p>
                      {currentSourceCoverage.competitions_with_data} /{' '}
                      {currentSourceCoverage.competitions_requested} compétitions joignables
                      {' · '}
                      {currentSourceCoverage.competitions_with_fixtures} avec matchs à venir
                      {' · '}
                      {currentSourceCoverage.scoreboard_requests_attempted
                        - currentSourceCoverage.scoreboard_requests_failed}
                      /{currentSourceCoverage.scoreboard_requests_attempted} calendriers chargés
                    </p>
                    {currentSourceCoverage.status === 'partial' && (
                      <details className="source-coverage-details">
                        <summary>
                          {currentSourceCoverage.scoreboard_requests_failed} requête(s) échouée(s)
                          {' · '}
                          {currentSourceCoverage.failed_competitions.length} compétition(s) concernée(s)
                        </summary>
                        <ul>
                          {currentSourceCoverage.failed_competitions.map((competition) => (
                            <li key={competition.league_id}>
                              {competitionName(competition.league_id)}
                              {' · '}
                              {competition.status === 'partial'
                                ? `${competition.failed_requests}/${competition.attempted_requests} calendriers en échec`
                                : competition.status === 'unavailable'
                                  ? 'calendriers indisponibles'
                                  : 'non interrogée'}
                              {competition.error_summaries.length > 0
                                ? ` · ${competition.error_summaries.join('; ')}`
                                : ''}
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}
                  </>
                ) : (
                  <p>
                    Couverture détaillée indisponible pour ces données.
                    {' '}{updatedLabel(apiHealth?.last_updated ?? lastUpdated)}.
                  </p>
                )}
                {apiHealth?.model && (
                  <p>
                    Modèle actif : {apiHealth.model.version}
                    {' · saisons '}
                    {apiHealth.model.training_seasons.join(', ') || 'inconnues'}
                    {' · données jusqu’au '}
                    {coverageDate(apiHealth.model.data_through)}
                    {' · '}
                    {apiHealth.model.training_matches.toLocaleString('fr-FR')}
                    {' matchs d’entraînement'}
                  </p>
                )}
              </div>
              {currentSourceCoverage && (
                <span className="source-coverage-state">
                  {currentSourceCoverage.status === 'partial'
                    ? 'Données partielles'
                    : 'Toutes les requêtes ont répondu'}
                </span>
              )}
            </div>

            <div className="period-toolbar">
              <div className="period-filters" role="group" aria-label="Filtrer par période">
                {PERIOD_OPTIONS.map((option) => (
                  <button
                    className="period-filter"
                    type="button"
                    key={option.value}
                    aria-pressed={selectedPeriod === option.value}
                    onClick={() => setSelectedPeriod(option.value)}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
              <div className="analysis-share-actions">
                <button
                  className="share-analysis-button"
                  type="button"
                  onClick={() => void shareAnalysisCards()}
                  disabled={sharingAnalyses || loading || filteredMatches.length === 0}
                >
                  {sharingAnalyses ? 'Préparation…' : '↗ Partager'}
                </button>
                <button
                  className="share-social-toggle"
                  type="button"
                  onClick={() => setAnalysisSocialOptionsOpen((open) => !open)}
                  aria-expanded={analysisSocialOptionsOpen}
                  disabled={loading || filteredMatches.length === 0}
                >
                  Réseaux
                </button>
                <button
                  className="download-analysis-button"
                  type="button"
                  onClick={() => void downloadAnalysisCards()}
                  disabled={sharingAnalyses || loading || filteredMatches.length === 0}
                >
                  ↓ Carte PNG
                </button>
                <button
                  className="download-analysis-button"
                  type="button"
                  onClick={() => void exportAnalysisExcel()}
                  disabled={exportingAnalysis || loading || filteredMatches.length === 0}
                >
                  {exportingAnalysis ? 'Préparation Excel…' : '↓ Excel'}
                </button>
                <button
                  className="download-analysis-button"
                  type="button"
                  onClick={printAnalysisPdf}
                  disabled={loading || filteredMatches.length === 0}
                >
                  ↓ PDF paysage
                </button>
              </div>
            </div>
            <form
              className="match-date-picker"
              aria-label="Analyser les matchs d’une date"
              onSubmit={(event) => {
                event.preventDefault()
                if (selectedMatchDate) void loadMatches(true, selectedMatchDate)
              }}
            >
              <label className="match-date-field">
                <span>Choisir la date des matchs</span>
                <input
                  type="date"
                  value={selectedMatchDate}
                  min={todayKey}
                  required
                  onChange={(event) => setSelectedMatchDate(event.target.value)}
                />
              </label>
              <button
                className="match-date-submit"
                type="submit"
                disabled={!selectedMatchDate || loading || refreshing}
              >
                {refreshing ? 'Analyse en cours…' : 'Analyser cette date'}
              </button>
              {(selectedMatchDate || activeMatchDate) && (
                <button
                  className="match-date-reset"
                  type="button"
                  onClick={() => {
                    setSelectedMatchDate('')
                    setSelectedPeriod('all')
                    void loadMatches(false)
                  }}
                  disabled={loading || refreshing}
                >
                  Toutes les dates
                </button>
              )}
              {activeMatchDate && (
                <span className="match-date-active" role="status">
                  {analysisPeriodLabel('all', activeMatchDate)}
                </span>
              )}
            </form>
            {analysisSocialOptionsOpen && (
              <SocialShareActions
                text={formatAnalysisShareText(
                  getShareMatches(),
                  analysisPeriodLabel(selectedPeriod, activeMatchDate),
                )}
                url={window.location.href}
                onPrepareUpload={(platform) => void prepareAnalysisForUpload(platform)}
              />
            )}
            {(shareFeedback || shareError) && (
              <p
                className={`share-feedback${shareError ? ' error' : ''}`}
                role={shareError ? 'alert' : 'status'}
              >
                {shareError || shareFeedback}
              </p>
            )}
            {exportError && (
              <p className="share-feedback error" role="alert">{exportError}</p>
            )}

            <div className="filters">
              <label className="search-field">
                <span className="search-icon">⌕</span>
                <input
                  type="search"
                  placeholder="Rechercher une équipe ou une compétition"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
              </label>
              <FilterSelect
                label="Filtrer par compétition"
                className="league-select-label"
                value={selectedLeague}
                options={[
                  { value: 'all', label: 'Toutes les compétitions' },
                  ...competitions.map((competition) => ({
                    value: competition.id,
                    label: competition.name,
                  })),
                ]}
                onChange={setSelectedLeague}
              />
              <FilterSelect
                label="Filtrer par confédération"
                className="confederation-select-label"
                value={selectedConfederation}
                options={[
                  { value: 'all', label: 'Toutes les confédérations' },
                  ...CONFEDERATION_OPTIONS,
                ]}
                onChange={setSelectedConfederation}
              />
            </div>

            {matches.length > 0 && (
              <div className="prediction-filter-panel">
                <div className="prediction-filter-heading">
                  <div>
                    <div className="eyebrow">PRONOSTICS</div>
                    <p>Choisissez un pronostic pour afficher les matchs correspondants.</p>
                  </div>
                  <span>{matchesMatchingFilters.length} match(s)</span>
                </div>
                <div className="prediction-filter-grid" role="group" aria-label="Filtrer par pronostic">
                  <button
                    className="prediction-filter-card"
                    type="button"
                    aria-pressed={selectedPrediction === 'all'}
                    onClick={() => setSelectedPrediction('all')}
                  >
                    <span className="prediction-filter-label">Tous les pronostics</span>
                    <strong>{matchesMatchingFilters.length}</strong>
                  </button>
                  {predictionFilterOptions.map((option) => (
                    <button
                      className="prediction-filter-card"
                      type="button"
                      key={option.value}
                      aria-pressed={selectedPrediction === option.value}
                      onClick={() => setSelectedPrediction(option.value)}
                    >
                      <span className="prediction-filter-label">{option.label}</span>
                      <strong>{option.count}</strong>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {error && (
              <div className="alert" role="alert">
                <span className="alert-icon">!</span>
                <div>
                  <strong>Connexion au serveur impossible</strong>
                  <p>{error}</p>
                </div>
                <button type="button" onClick={() => void loadMatches()}>Réessayer</button>
              </div>
            )}

            {loading ? (
              <div className="loading-state" aria-label="Chargement des matchs">
                <span className="loader" />
                <span>Chargement des rencontres…</span>
              </div>
            ) : filteredMatches.length ? (
              <div className="match-list">
                {filteredMatches.map((match, index) => (
                  <MatchCard
                    key={match.match_id ?? `${match.match_date}-${match.league_id ?? match.league}-${match.home_team}-${match.away_team}`}
                    match={match}
                    index={index}
                  />
                ))}
              </div>
            ) : (
              <div className="empty-state">
                <div className="empty-ball">⚽</div>
                <h3>
                  {selectedPrediction !== 'all'
                    ? 'Aucun match pour ce pronostic'
                    : activeMatchDate
                    ? 'Aucun match à cette date'
                    : matches.length
                      ? 'Aucun résultat pour ces filtres'
                      : 'Aucune rencontre à venir'}
                </h3>
                <p>
                  {selectedPrediction !== 'all'
                    ? 'Aucun match ne correspond au pronostic et aux autres filtres sélectionnés.'
                    : activeMatchDate
                    ? `Aucune rencontre à analyser le ${new Date(`${activeMatchDate}T12:00:00`).toLocaleDateString('fr-FR')}.`
                    : matches.length
                      ? 'Essayez une autre date, un autre pronostic, une équipe ou une compétition.'
                      : 'Actualisez les calendriers pour rechercher de nouvelles rencontres.'}
                </p>
                {(!matches.length || activeMatchDate) && (
                  <button
                    className="refresh-button"
                    type="button"
                    onClick={() => void loadMatches(true, activeMatchDate ?? undefined)}
                    disabled={refreshing}
                  >
                    {refreshing
                      ? 'Recherche en cours…'
                      : activeMatchDate
                        ? 'Rechercher cette date'
                        : 'Rechercher des matchs'}
                  </button>
                )}
              </div>
            )}
          </section>

          <section className="analysis-print-report" aria-label="Export PDF des analyses">
            <header className="analysis-print-header">
              <img src="/icons/logo-lockup.png" alt="Strick Analysis" />
              <div>
                <p>ANALYSES DE MATCHS</p>
                <h1>Calendrier &amp; prévisions</h1>
                <span>
                  {analysisPeriodLabel(selectedPeriod, activeMatchDate)}
                  {' · '}{filteredMatches.length} rencontre(s)
                </span>
              </div>
              <small>
                Exporté le {pdfPrintRequest?.generatedAt ?? ''}
              </small>
            </header>
            <table className="analysis-print-table">
              <thead>
                <tr>
                  <th>Date / heure</th>
                  <th>Compétition</th>
                  <th>Rencontre</th>
                  <th>Pronostic</th>
                  <th>1 / N / 2</th>
                  <th>+2,5 / 2 marquent</th>
                  <th>Buts attendus</th>
                  <th>Confiance</th>
                </tr>
              </thead>
              <tbody>
                {filteredMatches.map((match) => (
                  <tr
                    key={match.match_id ?? `${match.match_date}-${match.home_team}-${match.away_team}`}
                  >
                    <td>{kickoff(match)}</td>
                    <td>{match.league || 'Compétition'}</td>
                    <td><strong>{match.home_team}</strong><br />– {match.away_team}</td>
                    <td>{match.bet || 'Analyse disponible'}</td>
                    <td>
                      {percentage(match.prob_home_win)} / {percentage(match.prob_draw)} /{' '}
                      {percentage(match.prob_away_win)}
                    </td>
                    <td>
                      {percentage(match.prob_over_2_5)} / {percentage(match.prob_btts)}
                    </td>
                    <td>
                      {Number.isFinite(match.expected_home_goals) &&
                      Number.isFinite(match.expected_away_goals)
                        ? `${match.expected_home_goals?.toFixed(2)} – ${match.expected_away_goals?.toFixed(2)}`
                        : '—'}
                    </td>
                    <td>{Number.isFinite(match.confidence) ? `${match.confidence?.toFixed(1)}/10` : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <footer className="analysis-print-footer">
              <span>Probabilités indicatives, sans garantie de résultat.</span>
              <span>© Empreintes Technologies 2026</span>
            </footer>
          </section>

          <StacksPanel key={user?.uid ?? 'guest'} user={user} />

          <section className="matches-section history-section" id="history">
            <div className="section-heading">
              <div>
                <div className="eyebrow section-eyebrow"><span /> ARCHIVES DES RENCONTRES</div>
                <h2>Historique des pronostics</h2>
                <p className="section-subtitle">
                  Les pronostics restent inchangés et sont comparés aux scores finaux ESPN.
                </p>
              </div>
              <div className="result-count">
                <span>{historyMatches.length.toString().padStart(2, '0')}</span>
                <span>ARCHIVÉS</span>
              </div>
            </div>

            <div className="history-outcome-summary">
              <div className="history-outcome-heading">
                <div>
                  <div className="eyebrow">PRONOSTICS RÉUSSIS / ÉCHOUÉS</div>
                  <p>
                    {historyOutcomeTotals.won.toLocaleString('fr-FR')} réussis
                    {' · '}
                    {historyOutcomeTotals.lost.toLocaleString('fr-FR')} échoués
                    {' · '}
                    {(
                      historyOutcomeTotals.won + historyOutcomeTotals.lost
                    ).toLocaleString('fr-FR')} pronostics évalués
                  </p>
                </div>
                <label className="history-outcome-granularity">
                  <span>Regrouper par</span>
                  <select
                    aria-label="Regrouper les résultats par période"
                    value={outcomeGranularity}
                    onChange={(event) =>
                      setOutcomeGranularity(event.target.value as OutcomeGranularity)}
                  >
                    <option value="day">Jour</option>
                    <option value="week">Semaine</option>
                    <option value="month">Mois</option>
                  </select>
                </label>
              </div>

              {historyOutcomeCounts.length ? (
                <div className="history-outcome-table-wrap">
                  <table className="history-outcome-table">
                    <thead>
                      <tr>
                        <th scope="col">Période</th>
                        <th scope="col">Réussis</th>
                        <th scope="col">Échoués</th>
                        <th scope="col">Total</th>
                        <th scope="col">Taux de réussite</th>
                      </tr>
                    </thead>
                    <tbody>
                      {historyOutcomeCounts.map((period) => {
                        const total = period.won + period.lost
                        return (
                          <tr key={period.period}>
                            <th scope="row">
                              {formatOutcomePeriod(period.period, outcomeGranularity)}
                            </th>
                            <td className="history-outcome-won">{period.won}</td>
                            <td className="history-outcome-lost">{period.lost}</td>
                            <td>{total}</td>
                            <td>{Math.round((period.won / total) * 100)} %</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="history-outcome-empty">
                  Aucun pronostic terminé avec un résultat exploitable.
                </p>
              )}
              <p className="history-outcome-note">
                Seuls les matchs terminés avec un score final et un type de pronostic reconnu sont comptés.
                Les matchs à venir, reportés et annulés sont exclus.
              </p>
            </div>

            <div className="history-evaluation" aria-label="Évaluation des pronostics">
              <div className="history-evaluation-heading">
                <div>
                  <div className="eyebrow">QUALITÉ DES PRÉDICTIONS</div>
                  <p>
                    {historyMetrics?.completed_count ?? 0} matchs terminés évalués
                    {primaryHistoryMetrics && ` · ${primaryHistoryMetrics.model_version}`}
                  </p>
                </div>
                {resultSync && (
                  <span className="result-sync-status">
                    {resultSync.failed
                      ? `${resultSync.failed} échec(s) · ${resultSync.pending} en attente`
                      : `${resultSync.checked} match(s) vérifié(s) · ${resultSync.pending} en attente`}
                  </span>
                )}
              </div>

              {primaryHistoryMetrics ? (
                <>
                  <div className="evaluation-metrics">
                    <EvaluationMetric
                      label="Brier 1N2 · somme"
                      value={primaryHistoryMetrics.brier_1x2}
                      samples={primaryHistoryMetrics.brier_1x2_count}
                    />
                    <EvaluationMetric
                      label="Perte log. 1N2"
                      value={primaryHistoryMetrics.log_loss_1x2}
                      samples={primaryHistoryMetrics.log_loss_1x2_count}
                    />
                    <EvaluationMetric
                      label="Brier +2,5 buts"
                      value={primaryHistoryMetrics.brier_over_2_5}
                      samples={primaryHistoryMetrics.brier_over_2_5_count}
                    />
                    <EvaluationMetric
                      label="Brier BTTS"
                      value={primaryHistoryMetrics.brier_btts}
                      samples={primaryHistoryMetrics.brier_btts_count}
                    />
                  </div>
                  <div className="calibration-chart">
                    <div className="calibration-heading">
                      <strong>Calibration · plus de 2,5 buts</strong>
                      <span>Barre : observé · trait : prédit</span>
                    </div>
                    {primaryHistoryMetrics.calibration_over_2_5.length ? (
                      primaryHistoryMetrics.calibration_over_2_5.map((bin) => (
                        <div className="calibration-row" key={`${bin.lower}-${bin.upper}`}>
                          <span className="calibration-range">
                            {Math.round(bin.lower * 100)}–{Math.round(bin.upper * 100)}%
                          </span>
                          <div
                            className="calibration-track"
                            aria-label={`Prédit ${Math.round(bin.mean_predicted * 100)} %, observé ${Math.round(bin.observed_rate * 100)} %`}
                          >
                            <span
                              className="calibration-observed"
                              style={{ width: `${bin.observed_rate * 100}%` }}
                            />
                            <span
                              className="calibration-predicted"
                              style={{ left: `${bin.mean_predicted * 100}%` }}
                            />
                          </div>
                          <span className="calibration-observation">
                            {Math.round(bin.observed_rate * 100)}% · n={bin.count}
                          </span>
                        </div>
                      ))
                    ) : (
                      <p className="calibration-empty">Pas encore assez de résultats pour établir la courbe.</p>
                    )}
                  </div>
                  <p className="evaluation-note">
                    Les scores Brier et la perte logarithmique sont meilleurs lorsqu’ils sont plus faibles.
                    Le Brier 1N2 est la somme des erreurs sur les trois issues. Les résultats sont séparés par version.
                  </p>
                  {historyMetrics?.models.slice(1).map((model) => (
                    <div className="evaluation-version-row" key={model.model_version}>
                      <strong>{model.model_version}</strong>
                      <span>n={model.completed_count}</span>
                      <span>Brier 1N2 : {model.brier_1x2?.toFixed(3) ?? '—'}</span>
                      <span>Perte log. : {model.log_loss_1x2?.toFixed(3) ?? '—'}</span>
                    </div>
                  ))}
                  {historyMetrics?.competition_metrics?.length ? (
                    <details className="competition-evaluation">
                      <summary>
                        Évaluation par compétition · {historyMetrics.competition_metrics.length}
                      </summary>
                      <p className="competition-evaluation-note">
                        Référence Poisson calculée avant chaque match à partir des buts moyens des rencontres
                        ESPN antérieures de la compétition (minimum {historyMetrics.competition_metrics[0].minimum_history_matches}).
                        Valeurs affichées dans l’ordre modèle / moyenne de ligue et comparées sur les mêmes matchs.
                        Aucun réajustement automatique n’est appliqué ;
                        les petits échantillons ne suffisent pas à modifier un modèle.
                      </p>
                      <div className="competition-evaluation-list">
                        {[...historyMetrics.competition_metrics]
                          .sort((first, second) =>
                            second.completed_count - first.completed_count ||
                            first.league.localeCompare(second.league),
                          )
                          .map((competition) => (
                            <article
                              className="competition-evaluation-row"
                              key={`${competition.model_version}-${competition.league_id || competition.league}`}
                            >
                              <div className="competition-evaluation-meta">
                                <strong>{competition.league}</strong>
                                <span>
                                  {competition.model_version} · {competition.completed_count} terminés
                                  {' · comparables '}
                                  {competition.comparison_count}
                                </span>
                              </div>
                              {competition.comparison_count > 0 ? (
                                <div className="competition-score-grid">
                                  <div>
                                    <span>Brier 1N2</span>
                                    <strong>
                                      {metricValue(competition.model.brier_1x2)}
                                      {' / '}
                                      {metricValue(competition.league_average.brier_1x2)}
                                    </strong>
                                  </div>
                                  <div>
                                    <span>Perte log. 1N2</span>
                                    <strong>
                                      {metricValue(competition.model.log_loss_1x2)}
                                      {' / '}
                                      {metricValue(competition.league_average.log_loss_1x2)}
                                    </strong>
                                  </div>
                                  <div>
                                    <span>Brier +2,5</span>
                                    <strong>
                                      {metricValue(competition.model.brier_over_2_5)}
                                      {' / '}
                                      {metricValue(competition.league_average.brier_over_2_5)}
                                    </strong>
                                  </div>
                                  <div>
                                    <span>Brier BTTS</span>
                                    <strong>
                                      {metricValue(competition.model.brier_btts)}
                                      {' / '}
                                      {metricValue(competition.league_average.brier_btts)}
                                    </strong>
                                  </div>
                                </div>
                              ) : (
                                <p className="competition-evaluation-status">
                                  Référence indisponible : {competition.minimum_history_matches} résultats antérieurs
                                  archivés sont requis.
                                </p>
                              )}
                              {competition.comparison_count > 0 &&
                                competition.comparison_count < competition.minimum_review_samples && (
                                  <p className="competition-evaluation-status">
                                    Échantillon encore limité (n={competition.comparison_count} /{' '}
                                    {competition.minimum_review_samples}) ; ne pas en déduire un réajustement.
                                  </p>
                                )}
                              {competition.comparison_count >= competition.minimum_review_samples && (
                                <p className="competition-evaluation-status">
                                  Valeurs modèle / moyenne de ligue · buts moyens de référence:{' '}
                                  {competition.league_average.average_home_goals?.toFixed(2) ?? '—'}
                                  {' – '}
                                  {competition.league_average.average_away_goals?.toFixed(2) ?? '—'}.
                                </p>
                              )}
                            </article>
                          ))}
                      </div>
                    </details>
                  ) : null}
                </>
              ) : (
                <p className="evaluation-empty">
                  Les scores finaux ESPN sont synchronisés par lots. Les métriques apparaîtront dès qu’un
                  match archivé aura un résultat final et des probabilités enregistrées.
                </p>
              )}
            </div>

            <div className="history-toolbar">
              <label className="search-field">
                <span className="search-icon">⌕</span>
                <input
                  type="search"
                  aria-label="Rechercher dans l’historique des pronostics"
                  placeholder="Rechercher une équipe, une compétition ou un pronostic"
                  value={historySearch}
                  onChange={(event) => setHistorySearch(event.target.value)}
                />
              </label>
              <button
                className="refresh-button"
                type="button"
                onClick={() => void loadHistory()}
                disabled={historyLoading}
              >
                <span className={historyLoading ? 'refresh-icon spinning' : 'refresh-icon'}>↻</span>
                {historyLoading ? 'Synchronisation…' : 'Synchroniser les scores'}
              </button>
            </div>

            {historyError && (
              <div className="alert" role="alert">
                <span className="alert-icon">!</span>
                <div>
                  <strong>Historique indisponible</strong>
                  <p>{historyError}</p>
                </div>
                <button type="button" onClick={() => void loadHistory()}>Réessayer</button>
              </div>
            )}

            {historyLoading ? (
              <div className="loading-state" aria-label="Chargement de l’historique">
                <span className="loader" />
                <span>Chargement des anciens pronostics…</span>
              </div>
            ) : filteredHistory.length ? (
              <>
                <div className="match-list">
                  {filteredHistory.slice(0, visibleHistoryCount).map((match, index) => (
                    <MatchCard
                      key={match.match_id ?? `${match.match_date}-${match.league_id ?? match.league}-${match.home_team}-${match.away_team}`}
                      match={match}
                      index={index}
                      archived
                    />
                  ))}
                </div>
                {visibleHistoryCount < filteredHistory.length && (
                  <button
                    className="history-more-button"
                    type="button"
                    onClick={() => setVisibleHistoryCount((count) => count + 20)}
                  >
                    Afficher {Math.min(20, filteredHistory.length - visibleHistoryCount)} matchs de plus
                  </button>
                )}
              </>
            ) : (
              <div className="empty-state">
                <div className="empty-ball">◷</div>
                <h3>{historyMatches.length ? 'Aucun match correspondant' : 'Aucun pronostic archivé'}</h3>
                <p>
                  {historyMatches.length
                    ? 'Essayez un autre nom d’équipe, de compétition ou de pronostic.'
                    : 'Les rencontres seront archivées ici après leur coup d’envoi. Les archives commencent à partir de l’activation de cette fonction.'}
                </p>
              </div>
            )}
          </section>

          {isPrincipalAdministrator(user) && <AdminPanel user={user} />}

          <FAQSection />

          <footer className="page-footer">
            <span>STRICK ANALYSIS <span className="footer-separator">·</span> ANALYSE DE MATCHS</span>
            <span>Les indicateurs sont informatifs et ne constituent pas un conseil financier.</span>
            <span>© Empreintes Technologies 2026</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

function FilterSelect({ label, className, value, options, onChange }: FilterSelectProps) {
  const [open, setOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const containerRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const panelId = useId()
  const selectedOption = options.find((option) => option.value === value) ?? options[0]
  const searchable = options.length > 20
  const normalizedQuery = searchQuery.trim().toLocaleLowerCase('fr')
  const visibleOptions = normalizedQuery
    ? options.filter((option) =>
      `${option.label} ${option.value}`.toLocaleLowerCase('fr').includes(normalizedQuery),
    )
    : options

  useEffect(() => {
    if (!open) return

    const closeOnOutsidePointer = (event: PointerEvent) => {
      if (
        event.target instanceof Node &&
        !containerRef.current?.contains(event.target)
      ) {
        setOpen(false)
      }
    }
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false)
        triggerRef.current?.focus()
      }
    }

    document.addEventListener('pointerdown', closeOnOutsidePointer)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOnOutsidePointer)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [open])

  return (
    <>
      <label className={`${className} native-filter-select`}>
        <span className="sr-only">{label}</span>
        <select
          aria-label={label}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>{option.label}</option>
          ))}
        </select>
      </label>
      <div className="mobile-filter-select" ref={containerRef}>
        <button
          aria-label={`${label} : ${selectedOption.label}`}
          aria-expanded={open}
          aria-controls={panelId}
          className="filter-select-trigger"
          ref={triggerRef}
          type="button"
          onClick={() => {
            setSearchQuery('')
            setOpen((isOpen) => !isOpen)
          }}
        >
          <span className="filter-select-value">{selectedOption.label}</span>
          <span className="filter-select-chevron" aria-hidden="true">⌄</span>
        </button>
        {open && (
          <div
            aria-label={label}
            className="filter-select-options"
            id={panelId}
            role="group"
          >
            {searchable && (
              <label className="filter-select-search">
                <span className="sr-only">Rechercher une compétition</span>
                <input
                  type="search"
                  placeholder="Rechercher une compétition"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                />
              </label>
            )}
            {visibleOptions.length ? visibleOptions.map((option) => (
              <button
                aria-pressed={option.value === value}
                className="filter-select-option"
                key={option.value}
                type="button"
                onClick={() => {
                  onChange(option.value)
                  setSearchQuery('')
                  setOpen(false)
                  triggerRef.current?.focus()
                }}
              >
                {option.label}
              </button>
            )) : (
              <p className="filter-select-empty" role="status">Aucune compétition trouvée.</p>
            )}
          </div>
        )}
      </div>
    </>
  )
}

function MatchCard({ match, index, archived = false }: {
  match: Match
  index: number
  archived?: boolean
}) {
  const [sharingFinalScore, setSharingFinalScore] = useState(false)
  const [socialShareOptionsOpen, setSocialShareOptionsOpen] = useState(false)
  const [finalScoreShareMessage, setFinalScoreShareMessage] = useState<{
    error: boolean
    text: string
  } | null>(null)
  const [playerStatsOpen, setPlayerStatsOpen] = useState(false)
  const [playerStats, setPlayerStats] = useState<MatchPlayerStatsResponse | null>(null)
  const [playerStatsLoading, setPlayerStatsLoading] = useState(false)
  const [playerStatsError, setPlayerStatsError] = useState('')
  const confidence = Math.min(10, Math.max(0, Number(match.confidence) || 0))
  const confidenceTone = confidence >= 7 ? 'high' : confidence >= 5 ? 'medium' : 'low'
  const shareableFinalScore = archived && hasSynchronizedFinalScore(match)
  const predictionWon = archived && isWinningRecommendation(match)
  const dataCoverage = match.data_coverage
  const recentGoalStats = match.recent_goal_stats
  const homeForm = formOutcomes(match.home_form)
  const awayForm = formOutcomes(match.away_form)
  const venueName = String(match.venue_name ?? match.venue ?? '').trim()
  const venueLocation = [
    /^unknown venue$/i.test(venueName) ? '' : venueName,
    [match.venue_city, match.venue_country].filter(Boolean).join(', '),
  ].filter(Boolean).join(' · ')

  async function shareFinalScore() {
    if (!shareableFinalScore) return

    setSharingFinalScore(true)
    setFinalScoreShareMessage(null)
    try {
      const shareMatch = { ...match, kickoff_label: kickoff(match) }
      const text = formatFinalScoreShareText(shareMatch)
      const file = await createFinalScoreCardFile(shareMatch)
      const title = `Strick Analysis · ${match.home_team} – ${match.away_team}`

      if (typeof navigator.share === 'function') {
        if (navigator.canShare?.({ files: [file] })) {
          await navigator.share({ title, text, files: [file] })
        } else {
          await navigator.share({ title, text, url: window.location.href })
        }
        setFinalScoreShareMessage({ error: false, text: 'Résultat partagé.' })
      } else if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text)
        setFinalScoreShareMessage({
          error: false,
          text: 'Résultat copié. Vous pouvez le coller sur vos réseaux sociaux.',
        })
      } else {
        throw new Error('Partage indisponible dans ce navigateur.')
      }
    } catch (shareError) {
      if (shareError instanceof DOMException && shareError.name === 'AbortError') return
      setFinalScoreShareMessage({
        error: true,
        text: shareError instanceof Error ? shareError.message : 'Impossible de partager ce résultat.',
      })
    } finally {
      setSharingFinalScore(false)
    }
  }

  async function prepareFinalScoreForUpload(platform: 'tiktok' | 'youtube') {
    if (!shareableFinalScore) return

    setSharingFinalScore(true)
    setFinalScoreShareMessage(null)
    try {
      const shareMatch = { ...match, kickoff_label: kickoff(match) }
      const text = formatFinalScoreShareText(shareMatch)
      if (typeof navigator.clipboard?.writeText !== 'function') {
        throw new Error('Copie indisponible. Téléchargez la carte PNG et copiez le texte manuellement.')
      }
      await navigator.clipboard.writeText(text)
      const file = await createFinalScoreCardFile(shareMatch)
      downloadShareFiles([file])
      setFinalScoreShareMessage({
        error: false,
        text: `Légende copiée et carte téléchargée pour ${platform}.`,
      })
    } catch (shareError) {
      setFinalScoreShareMessage({
        error: true,
        text: shareError instanceof Error
          ? shareError.message
          : `Impossible de préparer le partage sur ${platform}.`,
      })
    } finally {
      setSharingFinalScore(false)
    }
  }

  async function loadPlayerStats() {
    if (!match.match_id || playerStatsLoading) return
    setPlayerStatsLoading(true)
    setPlayerStatsError('')
    try {
      setPlayerStats(await fetchMatchPlayerStats(match.match_id))
    } catch (statsError) {
      setPlayerStatsError(
        statsError instanceof Error
          ? statsError.message
          : 'Impossible de récupérer les statistiques des joueurs.',
      )
    } finally {
      setPlayerStatsLoading(false)
    }
  }

  function togglePlayerStats() {
    const shouldOpen = !playerStatsOpen
    setPlayerStatsOpen(shouldOpen)
    if (shouldOpen && !playerStats && !playerStatsLoading) {
      void loadPlayerStats()
    }
  }

  return (
    <article
      className={`match-card${predictionWon ? ' match-card--prediction-won' : ''}`}
      style={{ animationDelay: `${Math.min(index, 8) * 45}ms` }}
    >
      <div className="match-main">
        <div className="match-meta">
          <div className="match-league">
            <span className="league-tag"><span className="league-dot" />{match.league || 'Compétition'}</span>
            {match.analysis_status === 'ESPN_HYBRID_ML_POISSON' && (
              <span className="model-tag">POISSON + ML</span>
            )}
            {archived && <span className="archive-tag">PRONOSTIC ARCHIVÉ</span>}
            {predictionWon && <span className="archive-tag prediction-hit-tag">PARI RÉUSSI</span>}
            {archived && match.result_status === 'POSTPONED' && (
              <span className="archive-tag result-status-tag">REPORTÉ</span>
            )}
            {archived && match.result_status === 'CANCELLED' && (
              <span className="archive-tag result-status-tag">ANNULÉ</span>
            )}
            {match.confederation && (
              <span
                className="federation-tag"
                title={CONFEDERATION_OPTIONS.find((option) => option.value === match.confederation)?.label}
              >
                {match.confederation}
              </span>
            )}
          </div>
          <span className="match-date">{kickoff(match)}</span>
        </div>
        <div className="teams">
          <div className="team">
            <TeamBadge name={match.home_team} teamId={match.home_team_id} />
            <strong>{match.home_team}</strong>
            <span className="home-label">DOMICILE</span>
          </div>
          <span
            className={`versus${shareableFinalScore ? ' final-score' : ''}`}
            aria-label={shareableFinalScore
              ? `Score final : ${Number(match.home_score)} à ${Number(match.away_score)}`
              : undefined}
          >
            {shareableFinalScore
              ? (
                <>
                  <small>SCORE FINAL</small>
                  <strong>{Number(match.home_score)} – {Number(match.away_score)}</strong>
                </>
              )
              : 'VS'}
          </span>
          <div className="team team-away">
            <TeamBadge name={match.away_team} teamId={match.away_team_id} />
            <strong>{match.away_team}</strong>
            <span className="home-label">EXTÉRIEUR</span>
          </div>
        </div>
        <details className="match-context">
          <summary>
            <span>CONTEXTE ESPN</span>
            <small>
              {homeForm.length || awayForm.length
                ? recentGoalStats
                  ? 'Forme + buts récents'
                  : 'Forme disponible'
                : recentGoalStats
                  ? 'Buts récents'
                  : venueLocation
                    ? 'Lieu disponible'
                    : 'Données limitées'}
            </small>
          </summary>
          <div className="match-context-content">
            {homeForm.length > 0 && (
              <div className="match-context-form">
                <span>{match.home_team}</span>
                <div className="form-outcomes">
                  {homeForm.map((outcome) => (
                    <span
                      className={`form-outcome ${outcome.tone}`}
                      key={outcome.key}
                      title={outcome.title}
                    >
                      {outcome.label}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {awayForm.length > 0 && (
              <div className="match-context-form">
                <span>{match.away_team}</span>
                <div className="form-outcomes">
                  {awayForm.map((outcome) => (
                    <span
                      className={`form-outcome ${outcome.tone}`}
                      key={outcome.key}
                      title={outcome.title}
                    >
                      {outcome.label}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {recentGoalStats && (
              <div className="recent-goal-stats">
                <span className="recent-goal-stats-title">
                  {recentGoalStats.window} DERNIERS MATCHS · TOUTES COMPÉTITIONS
                </span>
                <span className="recent-goal-stats-legend">Moy./match : marqués / encaissés · m = matchs</span>
                <div className="recent-goal-team">
                  <strong>{match.home_team}</strong>
                  <span>
                    {goalVenueSummary('Dom.', recentGoalStats.home_team?.home)}
                    {' · '}
                    {goalVenueSummary('Ext.', recentGoalStats.home_team?.away)}
                  </span>
                </div>
                <div className="recent-goal-team">
                  <strong>{match.away_team}</strong>
                  <span>
                    {goalVenueSummary('Dom.', recentGoalStats.away_team?.home)}
                    {' · '}
                    {goalVenueSummary('Ext.', recentGoalStats.away_team?.away)}
                  </span>
                </div>
                <span className="recent-goal-stats-note">
                  Indicateur de contexte, sans impact sur les probabilités.
                </span>
              </div>
            )}
            {dataCoverage && (
              <div className="analysis-coverage">
                <span className="analysis-coverage-title">COUVERTURE ESPN</span>
                <span>
                  Dom. {dataCoverage.home_team.recent_matches}/{dataCoverage.home_team.window}
                  {' · dom. '}
                  {dataCoverage.home_team.venue_matches}/{dataCoverage.home_team.venue_window}
                  {' · stats compl. '}
                  {dataCoverage.home_team.detailed_stats_matches}/{dataCoverage.home_team.window}
                  {' · dispo '}
                  {dataCoverage.home_team.available_stats_matches}/{dataCoverage.home_team.window}
                  {' · '}
                  {compactCoverageDate(dataCoverage.home_team.data_through ?? dataCoverage.data_through)}
                </span>
                <span>
                  Ext. {dataCoverage.away_team.recent_matches}/{dataCoverage.away_team.window}
                  {' · ext. '}
                  {dataCoverage.away_team.venue_matches}/{dataCoverage.away_team.venue_window}
                  {' · stats compl. '}
                  {dataCoverage.away_team.detailed_stats_matches}/{dataCoverage.away_team.window}
                  {' · dispo '}
                  {dataCoverage.away_team.available_stats_matches}/{dataCoverage.away_team.window}
                  {' · '}
                  {compactCoverageDate(dataCoverage.away_team.data_through ?? dataCoverage.data_through)}
                </span>
                {dataCoverage.used_fallback && (
                  <span className="coverage-warning">
                    Moyennes de ligue/globales utilisées faute d’historique ESPN exploitable.
                  </span>
                )}
                {(dataCoverage.home_team.detailed_stats_matches < dataCoverage.home_team.recent_matches ||
                  dataCoverage.away_team.detailed_stats_matches < dataCoverage.away_team.recent_matches) && (
                  <span className="coverage-warning">
                    Couverture statistique partielle : certains indicateurs utilisent des valeurs disponibles ou des moyennes de référence.
                  </span>
                )}
              </div>
            )}
            {venueLocation && <span className="match-context-venue">Stade · {venueLocation}</span>}
            {!homeForm.length && !awayForm.length && !venueLocation && (
              <span className="context-limitation">Aucune forme ou information de stade disponible pour ce match.</span>
            )}
          </div>
        </details>
        {match.match_id && /^\d+$/.test(match.match_id) && (
          <section className="player-stats">
            <button
              className="player-stats-toggle"
              type="button"
              aria-expanded={playerStatsOpen}
              onClick={togglePlayerStats}
            >
              {playerStatsOpen
                ? 'Masquer les statistiques'
                : archived
                  ? 'Stats individuelles du match'
                  : 'Stats de saison des joueurs'}
            </button>
            {playerStatsOpen && (
              <div className="player-stats-panel" aria-live="polite">
                {playerStatsLoading && <span>Chargement des statistiques ESPN…</span>}
                {playerStatsError && (
                  <div className="player-stats-error" role="alert">
                    <span>{playerStatsError}</span>
                    <button type="button" onClick={() => void loadPlayerStats()}>
                      Réessayer
                    </button>
                  </div>
                )}
                {playerStats && (
                  <>
                    <span className="player-stats-note">
                      {playerStats.mode === 'season'
                        ? 'Cumuls de la saison en cours · '
                        : 'Statistiques individuelles et collectives de la rencontre · '}
                      Données ESPN consultées le{' '}
                      {new Date(playerStats.fetched_at).toLocaleString('fr-FR')}
                    </span>
                    <div className="player-stats-teams">
                      {[playerStats.home_team, playerStats.away_team].map((team, teamIndex) => (
                        <section className="player-stats-team" key={`${team.team_id}-${teamIndex}`}>
                          <h4>{team.name || (teamIndex === 0 ? match.home_team : match.away_team)}</h4>
                          {playerStats.mode === 'match' && team.stats && (
                            <div className="team-match-stat-list">
                              {([
                                ['possession', 'Possession', '%'],
                                ['shots', 'Tirs', ''],
                                ['shots_on_target', 'Cadrés', ''],
                                ['corners', 'Corners', ''],
                                ['fouls', 'Fautes', ''],
                                ['accurate_passes', 'Passes réussies', ''],
                                ['total_passes', 'Passes', ''],
                                ['yellow_cards', 'Jaunes', ''],
                                ['red_cards', 'Rouges', ''],
                              ] as const).map(([key, label, suffix]) => {
                                const stat = team.stats?.[key]
                                return stat === null || stat === undefined
                                  ? null
                                  : <span key={key}>{label} <strong>{stat}{suffix}</strong></span>
                              })}
                            </div>
                          )}
                          {team.players.length > 0 ? (
                            <div className="player-stats-table-scroll">
                              <table className="player-stats-table">
                                <thead>
                                  <tr>
                                    <th scope="col">Joueur</th>
                                    <th scope="col">App.</th>
                                    <th scope="col">Rempl.</th>
                                    <th scope="col">Buts</th>
                                    <th scope="col">Passes D.</th>
                                    <th scope="col">Tirs</th>
                                    <th scope="col">Cadrés</th>
                                    <th scope="col">FC</th>
                                    <th scope="col">FA</th>
                                    <th scope="col">Jaunes</th>
                                    <th scope="col">Rouges</th>
                                    <th scope="col">Arrêts</th>
                                    <th scope="col">Buts encaissés</th>
                                  </tr>
                                </thead>
                                <tbody>
                                  {team.players.map((player) => (
                                    <tr key={player.player_id || `${player.name}-${player.jersey}`}>
                                      <th scope="row">
                                        {player.name}
                                        {(player.position || player.jersey || player.age !== null ||
                                          player.height || player.weight || player.nationality) && (
                                          <small>
                                            {[
                                              player.position,
                                              player.jersey && `#${player.jersey}`,
                                              player.age !== null && `${player.age} ans`,
                                              player.height,
                                              player.weight,
                                              player.nationality,
                                            ]
                                              .filter(Boolean)
                                              .join(' · ')}
                                          </small>
                                        )}
                                      </th>
                                      <td>{player.stats.appearances ?? '—'}</td>
                                      <td>{player.stats.substitute_appearances ?? '—'}</td>
                                      <td>{player.stats.goals ?? '—'}</td>
                                      <td>{player.stats.assists ?? '—'}</td>
                                      <td>{player.stats.shots ?? '—'}</td>
                                      <td>{player.stats.shots_on_target ?? '—'}</td>
                                      <td>{player.stats.fouls_committed ?? '—'}</td>
                                      <td>{player.stats.fouls_suffered ?? '—'}</td>
                                      <td>{player.stats.yellow_cards ?? '—'}</td>
                                      <td>{player.stats.red_cards ?? '—'}</td>
                                      <td>{player.stats.saves ?? '—'}</td>
                                      <td>{player.stats.goals_conceded ?? '—'}</td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          ) : (
                            <span className="player-stats-empty">
                              Aucune statistique individuelle disponible pour cette équipe.
                            </span>
                          )}
                        </section>
                      ))}
                    </div>
                  </>
                )}
              </div>
            )}
          </section>
        )}
        <div className="recommendation">
          <span className="recommendation-mark">↗</span>
          <span>{match.bet || 'Analyse disponible'}</span>
        </div>
        {shareableFinalScore && (
          <div className="match-share-actions">
            <button
              className="match-share-button"
              type="button"
              onClick={() => void shareFinalScore()}
              disabled={sharingFinalScore}
              aria-label={`Partager le score final de ${match.home_team} contre ${match.away_team}`}
            >
              {sharingFinalScore ? 'Préparation…' : '↗ Partager le résultat'}
            </button>
            <button
              className="share-social-toggle"
              type="button"
              onClick={() => setSocialShareOptionsOpen((open) => !open)}
              aria-expanded={socialShareOptionsOpen}
              disabled={sharingFinalScore}
            >
              Réseaux
            </button>
            {socialShareOptionsOpen && (
              <SocialShareActions
                text={formatFinalScoreShareText({ ...match, kickoff_label: kickoff(match) })}
                url={window.location.href}
                onPrepareUpload={(platform) => void prepareFinalScoreForUpload(platform)}
              />
            )}
            {finalScoreShareMessage && (
              <span
                className={`match-share-feedback${finalScoreShareMessage.error ? ' error' : ''}`}
                role={finalScoreShareMessage.error ? 'alert' : 'status'}
              >
                {finalScoreShareMessage.text}
              </span>
            )}
          </div>
        )}
      </div>

      <div className="match-insights">
        <div className="probability-row">
          <Probability label="PLUS DE 2,5" value={match.prob_over_2_5} tone="cyan" />
          <Probability label="MOINS DE 2,5" value={match.prob_under_2_5} tone="blue" />
          <Probability label="LES 2 MARQUENT" value={match.prob_btts} tone="violet" />
        </div>
        <div className="probability-row outcome-row" aria-label="Probabilités de résultat">
          <Probability label="DOMICILE (1)" value={match.prob_home_win} tone="cyan" />
          <Probability label="NUL (N)" value={match.prob_draw} tone="blue" />
          <Probability label="EXTÉRIEUR (2)" value={match.prob_away_win} tone="violet" />
        </div>
        {Number.isFinite(match.expected_home_goals) && Number.isFinite(match.expected_away_goals) && (
          <div className="model-summary">
            <span>BUTS ATTENDUS</span>
            <strong>{match.expected_home_goals?.toFixed(2)} – {match.expected_away_goals?.toFixed(2)}</strong>
          </div>
        )}
        <div className="confidence">
          <div className="confidence-heading">
            <span>INDICE DE CONFIANCE</span>
            <strong className={`confidence-value ${confidenceTone}`}>{confidence.toFixed(1)}<small>/10</small></strong>
          </div>
          <div className="confidence-track">
            <span className={confidenceTone} style={{ width: `${confidence * 10}%` }} />
          </div>
        </div>
      </div>
    </article>
  )
}

function EvaluationMetric({ label, value, samples }: {
  label: string
  value: number | null
  samples: number
}) {
  return (
    <div className="evaluation-metric">
      <span>{label}</span>
      <strong>{value === null ? '—' : value.toFixed(3)}</strong>
      <small>n={samples}</small>
    </div>
  )
}

function Probability({ label, value, tone }: { label: string; value: number | undefined; tone: string }) {
  return (
    <div className="probability">
      <span className="probability-label">{label}</span>
      <strong className={`probability-value ${tone}`}>{percentage(value)}</strong>
    </div>
  )
}

export default App
