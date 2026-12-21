import { useEffect, useMemo, useState } from 'react'
import './App.css'

interface Match {
  home_team: string
  away_team: string
  match_date: string
  match_time: string
  league: string
  confidence?: number
  prob_under_2_5?: number
  prob_over_2_5?: number
  prob_btts?: number
  bet?: string
  analysis_status?: string
}

interface MatchResponse {
  matches: Match[]
  count: number
  last_updated: string | null
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')

async function fetchMatches(refresh = false): Promise<MatchResponse> {
  const endpoint = refresh ? '/api/matches/refresh' : '/api/matches'
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method: refresh ? 'POST' : 'GET',
  })
  const payload = (await response.json()) as MatchResponse | { detail?: string }
  if (!response.ok) {
    throw new Error('detail' in payload ? payload.detail : 'Une erreur est survenue.')
  }
  return payload as MatchResponse
}

function percentage(value: number | undefined) {
  if (value === undefined || !Number.isFinite(value)) return '—'
  return `${Math.round(value <= 1 ? value * 100 : value)}%`
}

function kickoff(match: Match) {
  if (!match.match_date || match.match_date === 'TBD') return 'Date à confirmer'

  const date = new Date(`${match.match_date}T12:00:00`)
  const day = new Intl.DateTimeFormat('fr-FR', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  }).format(date)

  return match.match_time && match.match_time !== 'TBD'
    ? `${day} · ${match.match_time}`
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
  const [lastUpdated, setLastUpdated] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [selectedLeague, setSelectedLeague] = useState('Toutes les ligues')
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')

  async function loadMatches(refresh = false) {
    if (refresh) setRefreshing(true)
    else setLoading(true)
    setError('')

    try {
      const result = await fetchMatches(refresh)
      setMatches(result.matches)
      setLastUpdated(result.last_updated)
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'Impossible de contacter le serveur Python.',
      )
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => {
    let active = true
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
              : 'Impossible de contacter le serveur Python.',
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

  const leagues = useMemo(
    () => [...new Set(matches.map((match) => match.league).filter(Boolean))].sort(),
    [matches],
  )

  const filteredMatches = useMemo(() => {
    const query = search.trim().toLocaleLowerCase('fr')
    return matches.filter((match) => {
      const matchesLeague =
        selectedLeague === 'Toutes les ligues' || match.league === selectedLeague
      const matchesSearch =
        !query ||
        `${match.home_team} ${match.away_team} ${match.league}`
          .toLocaleLowerCase('fr')
          .includes(query)
      return matchesLeague && matchesSearch
    })
  }, [matches, search, selectedLeague])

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
        </nav>

        <div className="sidebar-spacer" />
        <div className="sidebar-note">
          <span className="note-icon">i</span>
          <p>Les probabilités sont des estimations statistiques, pas des garanties de résultat.</p>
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
            <span className={`connection ${error ? 'offline' : ''}`}>
              <span className="connection-dot" />
              {error ? 'API indisponible' : 'API connectée'}
            </span>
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
                Retrouvez les prochaines rencontres et consultez les indicateurs
                statistiques générés pour chaque affiche.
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
                <span>CHAMPIONNATS</span>
                <span className="stat-symbol">◈</span>
              </div>
              <div className="stat-value">{loading ? '—' : leagues.length.toString().padStart(2, '0')}</div>
              <div className="stat-caption">Compétitions disponibles</div>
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

            <div className="filters">
              <label className="search-field">
                <span className="search-icon">⌕</span>
                <input
                  type="search"
                  placeholder="Rechercher une équipe ou une ligue"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
              </label>
              <label className="league-select-label">
                <span className="sr-only">Filtrer par championnat</span>
                <select
                  value={selectedLeague}
                  onChange={(event) => setSelectedLeague(event.target.value)}
                >
                  <option>Toutes les ligues</option>
                  {leagues.map((league) => <option key={league}>{league}</option>)}
                </select>
              </label>
            </div>

            {error && (
              <div className="alert" role="alert">
                <span className="alert-icon">!</span>
                <div>
                  <strong>Connexion au serveur impossible</strong>
                  <p>{error} Démarrez l’API Python puis réessayez.</p>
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
                  <MatchCard key={`${match.match_date}-${match.home_team}-${match.away_team}`} match={match} index={index} />
                ))}
              </div>
            ) : (
              <div className="empty-state">
                <div className="empty-ball">⚽</div>
                <h3>{matches.length ? 'Aucun résultat pour ces filtres' : 'Aucune rencontre à venir'}</h3>
                <p>
                  {matches.length
                    ? 'Essayez un autre nom d’équipe ou choisissez un autre championnat.'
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

          <footer className="page-footer">
            <span>STRICK ANALYSIS <span className="footer-separator">·</span> ANALYSE DE MATCHS</span>
            <span>Les indicateurs sont informatifs et ne constituent pas un conseil financier.</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

function MatchCard({ match, index }: { match: Match; index: number }) {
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
          <span className="league-tag"><span className="league-dot" />{match.league || 'Compétition'}</span>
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
