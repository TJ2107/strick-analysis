import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { getLocalDateKey, matchesPeriod, type MatchPeriod } from './match-filters'
import './App.css'

interface Match {
  match_id?: string
  home_team: string
  away_team: string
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
  bet?: string
  analysis_status?: string
}

interface MatchResponse {
  matches: Match[]
  count: number
  last_updated: string | null
}

interface MatchHistoryResponse {
  matches: Match[]
  count: number
  last_updated: string | null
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

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')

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

const CONFEDERATION_OPTIONS = [
  { value: 'UEFA', label: 'UEFA · Europe' },
  { value: 'CAF', label: 'CAF · Afrique' },
  { value: 'AFC', label: 'AFC · Asie' },
  { value: 'CONCACAF', label: 'CONCACAF · Amérique du Nord/Centrale' },
  { value: 'CONMEBOL', label: 'CONMEBOL · Amérique du Sud' },
  { value: 'OFC', label: 'OFC · Océanie' },
  { value: 'International', label: 'FIFA / International' },
]

async function fetchMatches(refresh = false): Promise<MatchResponse> {
  const endpoint = refresh ? '/api/matches/refresh' : '/api/matches'
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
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
    response = await fetch(`${API_BASE_URL}/api/matches/history`)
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

function percentage(value: number | undefined) {
  if (value === undefined || !Number.isFinite(value)) return '—'
  return `${Math.round(value <= 1 ? value * 100 : value)}%`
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

function updatedLabel(value: string | null) {
  if (!value) return 'Pas encore actualisé'
  const date = new Date(value)
  return `Mis à jour à ${new Intl.DateTimeFormat('fr-FR', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)}`
}

function App() {
  const [matches, setMatches] = useState<Match[]>([])
  const [historyMatches, setHistoryMatches] = useState<Match[]>([])
  const [lastUpdated, setLastUpdated] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [historySearch, setHistorySearch] = useState('')
  const [visibleHistoryCount, setVisibleHistoryCount] = useState(20)
  const [selectedPeriod, setSelectedPeriod] = useState<MatchPeriod>('all')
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

  async function loadHistory() {
    setHistoryLoading(true)
    setHistoryError('')
    try {
      const result = await fetchMatchHistory()
      setHistoryMatches(result.matches)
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

  async function loadMatches(refresh = false) {
    if (refresh) setRefreshing(true)
    else setLoading(true)
    setError('')

    try {
      const result = await fetchMatches(refresh)
      setMatches(result.matches)
      setLastUpdated(result.last_updated)
      if (refresh) await loadHistory()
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
    let active = true
    void fetchMatchHistory()
      .then((result) => {
        if (active) {
          setHistoryMatches(result.matches)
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
  }, [])

  useEffect(() => {
    const updateTodayKey = () => {
      const currentKey = getLocalDateKey(new Date())
      setTodayKey((previousKey) => previousKey === currentKey ? previousKey : currentKey)
    }
    const interval = window.setInterval(updateTodayKey, 60_000)

    return () => window.clearInterval(interval)
  }, [])

  const competitions = useMemo(
    () => {
      const byId = new Map<string, string>()
      for (const match of matches) {
        const id = match.league_id || match.league
        if (id && match.league) byId.set(id, match.league)
      }
      return [...byId].map(([id, name]) => ({ id, name }))
        .sort((first, second) => first.name.localeCompare(second.name, 'fr'))
    },
    [matches],
  )

  const filteredMatches = useMemo(() => {
    const query = search.trim().toLocaleLowerCase('fr')
    const periodNow = new Date(`${todayKey}T12:00:00`)
    return matches.filter((match) => {
      const matchesLeague =
        selectedLeague === 'all' || (match.league_id || match.league) === selectedLeague
      const matchesConfederation =
        selectedConfederation === 'all' || match.confederation === selectedConfederation
      const matchesDate = matchesPeriod(match, selectedPeriod, periodNow)
      const matchesSearch =
        !query ||
        `${match.home_team} ${match.away_team} ${match.league} ${match.confederation ?? ''}`
          .toLocaleLowerCase('fr')
          .includes(query)
      return matchesLeague && matchesConfederation && matchesDate && matchesSearch
    })
  }, [matches, search, selectedLeague, selectedConfederation, selectedPeriod, todayKey])

  const filteredHistory = useMemo(() => {
    const query = historySearch.trim().toLocaleLowerCase('fr')
    return historyMatches.filter((match) =>
      !query ||
      `${match.home_team} ${match.away_team} ${match.league} ${match.bet ?? ''}`
        .toLocaleLowerCase('fr')
        .includes(query),
    )
  }, [historyMatches, historySearch])

  const averageConfidence = matches.length
    ? matches.reduce((total, match) => total + (Number(match.confidence) || 0), 0) /
      matches.length
    : 0

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" aria-label="Strick Analysis, accueil">
          <span className="brand-mark">S</span>
          <span className="brand-name">
            STRICK<span>ANALYSIS</span>
          </span>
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
          <a className="nav-item" href="#history">
            <span className="nav-icon">↺</span>
            <span>Historique</span>
          </a>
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

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumbs">
            <span>Strick Analysis</span>
            <span className="breadcrumb-divider">/</span>
            <strong>Vue d’ensemble</strong>
          </div>
          <div className="topbar-actions">
            <span className={`connection ${error || !isOnline ? 'offline' : ''}`}>
              <span className="connection-dot" />
              {error ? 'API indisponible' : isOnline ? 'API connectée' : 'Hors ligne'}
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
              onClick={() => void loadMatches(true)}
              disabled={refreshing}
            >
              <span className={refreshing ? 'refresh-icon spinning' : 'refresh-icon'}>↻</span>
              {refreshing ? 'Actualisation…' : 'Actualiser'}
            </button>
          </div>
        </header>

        <div className="page-content">
          <section className="hero">
            <div className="hero-copy">
              <div className="eyebrow"><span /> CENTRE D’ANALYSE FOOTBALL</div>
              <h1>Le jeu, éclairé<br /><em>par les données.</em></h1>
              <p>
                Retrouvez les calendriers ESPN et les probabilités Poisson + ML
                calculées à partir des statistiques des équipes.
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
              <div className="stat-value">{loading ? '—' : competitions.length.toString().padStart(2, '0')}</div>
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
              <div className="sync-value">{updatedLabel(lastUpdated)}</div>
              <div className="stat-caption">Données de calendrier ESPN</div>
            </article>
          </section>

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
                <h3>{matches.length ? 'Aucun résultat pour ces filtres' : 'Aucune rencontre à venir'}</h3>
                <p>
                  {matches.length
                    ? 'Essayez une autre date, confédération, équipe ou compétition.'
                    : 'Actualisez les calendriers pour rechercher de nouvelles rencontres.'}
                </p>
                {!matches.length && (
                  <button
                    className="refresh-button"
                    type="button"
                    onClick={() => void loadMatches(true)}
                    disabled={refreshing}
                  >
                    {refreshing ? 'Recherche en cours…' : 'Rechercher des matchs'}
                  </button>
                )}
              </div>
            )}
          </section>

          <section className="matches-section history-section" id="history">
            <div className="section-heading">
              <div>
                <div className="eyebrow section-eyebrow"><span /> ARCHIVES DES RENCONTRES</div>
                <h2>Historique des pronostics</h2>
                <p className="section-subtitle">
                  Les propositions sont conservées telles qu’elles ont été calculées avant le coup d’envoi.
                </p>
              </div>
              <div className="result-count">
                <span>{historyMatches.length.toString().padStart(2, '0')}</span>
                <span>ARCHIVÉS</span>
              </div>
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
                {historyLoading ? 'Chargement…' : 'Actualiser l’historique'}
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

          <footer className="page-footer">
            <span>STRICK ANALYSIS <span className="footer-separator">·</span> ANALYSE DE MATCHS</span>
            <span>Les indicateurs sont informatifs et ne constituent pas un conseil financier.</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

function FilterSelect({ label, className, value, options, onChange }: FilterSelectProps) {
  const [open, setOpen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const panelId = useId()
  const selectedOption = options.find((option) => option.value === value) ?? options[0]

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
          onClick={() => setOpen((isOpen) => !isOpen)}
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
            {options.map((option) => (
              <button
                aria-pressed={option.value === value}
                className="filter-select-option"
                key={option.value}
                type="button"
                onClick={() => {
                  onChange(option.value)
                  setOpen(false)
                  triggerRef.current?.focus()
                }}
              >
                {option.label}
              </button>
            ))}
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
  const confidence = Math.min(10, Math.max(0, Number(match.confidence) || 0))
  const confidenceTone = confidence >= 7 ? 'high' : confidence >= 5 ? 'medium' : 'low'
  const initials = (name: string) =>
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase())
      .join('')

  return (
    <article className="match-card" style={{ animationDelay: `${Math.min(index, 8) * 45}ms` }}>
      <div className="match-main">
        <div className="match-meta">
          <div className="match-league">
            <span className="league-tag"><span className="league-dot" />{match.league || 'Compétition'}</span>
            {match.analysis_status === 'ESPN_HYBRID_ML_POISSON' && (
              <span className="model-tag">POISSON + ML</span>
            )}
            {archived && <span className="archive-tag">PRONOSTIC ARCHIVÉ</span>}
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
            <span className="team-badge">{initials(match.home_team)}</span>
            <strong>{match.home_team}</strong>
            <span className="home-label">DOMICILE</span>
          </div>
          <span className="versus">VS</span>
          <div className="team team-away">
            <span className="team-badge">{initials(match.away_team)}</span>
            <strong>{match.away_team}</strong>
            <span className="home-label">EXTÉRIEUR</span>
          </div>
        </div>
        <div className="recommendation">
          <span className="recommendation-mark">↗</span>
          <span>{match.bet || 'Analyse disponible'}</span>
        </div>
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

function Probability({ label, value, tone }: { label: string; value: number | undefined; tone: string }) {
  return (
    <div className="probability">
      <span className="probability-label">{label}</span>
      <strong className={`probability-value ${tone}`}>{percentage(value)}</strong>
    </div>
  )
}

export default App
