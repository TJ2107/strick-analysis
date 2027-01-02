import { useMemo } from 'react'
import {
  selectDailyCouponMatches,
  type DailyCouponMatch,
} from './daily-coupon'

interface DailyCouponPanelProps {
  matches: readonly DailyCouponMatch[]
  today: string
  loading: boolean
  error: string
}

export function DailyCouponPanel({
  matches,
  today,
  loading,
  error,
}: DailyCouponPanelProps) {
  const selections = useMemo(
    () => selectDailyCouponMatches(matches, today),
    [matches, today],
  )
  const dateLabel = new Date(`${today}T12:00:00`).toLocaleDateString('fr-FR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  })

  return (
    <section
      className="matches-section daily-coupon-section"
      id="daily-coupon"
      aria-labelledby="daily-coupon-title"
    >
      <div className="section-heading">
        <div>
          <div className="eyebrow section-eyebrow"><span /> SÉLECTION DU JOUR</div>
          <h2 id="daily-coupon-title">Coupon du jour</h2>
          <p className="section-subtitle">
            Jusqu’à 10 pronostics du {dateLabel}, triés par confiance décroissante.
          </p>
        </div>
        <div className="result-count">
          <span>{selections.length.toString().padStart(2, '0')}</span>
          <span>SÉLECTIONS</span>
        </div>
      </div>

      {loading ? (
        <p className="daily-coupon-empty" role="status">
          Chargement des pronostics du jour…
        </p>
      ) : selections.length > 0 ? (
        <ol className="daily-coupon-list" aria-label="Sélections du coupon du jour">
          {selections.map((match, index) => (
            <li
              className="daily-coupon-entry"
              key={match.match_id ?? `${match.match_date}-${match.home_team}-${match.away_team}`}
            >
              <span className="daily-coupon-rank" aria-label={`Sélection ${index + 1}`}>
                {String(index + 1).padStart(2, '0')}
              </span>
              <div className="daily-coupon-match">
                <span className="daily-coupon-meta">
                  {match.league || 'Compétition'} · {match.match_time || 'Horaire à confirmer'}
                </span>
                <strong className="daily-coupon-teams">
                  {match.home_team} – {match.away_team}
                </strong>
                <span className="daily-coupon-prediction">{match.bet?.trim()}</span>
              </div>
              <div className="daily-coupon-confidence">
                <span>CONFIANCE</span>
                <strong>
                  {typeof match.confidence === 'number' && Number.isFinite(match.confidence)
                    ? `${match.confidence.toFixed(1)}/10`
                    : '—/10'}
                </strong>
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <div className="daily-coupon-empty" role={error ? 'alert' : 'status'}>
          <strong>
            {error ? 'Coupon du jour indisponible' : 'Aucun pronostic recommandé aujourd’hui'}
          </strong>
          <p>
            {error || 'Les matchs sans pronostic ou marqués NO BET ne sont pas inclus.'}
          </p>
        </div>
      )}

      <p className="daily-coupon-note">
        Les sélections sont indicatives : aucune cote combinée ni garantie de gain n’est fournie.
      </p>
    </section>
  )
}
