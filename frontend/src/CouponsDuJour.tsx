import { useMemo, useState } from 'react'
import { getRecommendationOutcome } from './match-result'
import {
  createDailyCoupons,
  DAILY_COUPON_SIZE,
  getDailyCouponDates,
  type DailyCouponMatch,
  type DailyCouponStatus,
} from './coupons-du-jour'
import './CouponsDuJour.css'

interface CouponsDuJourProps {
  matches: DailyCouponMatch[]
  historyMatches: DailyCouponMatch[]
  todayKey: string
  loading: boolean
}

const STATUS_LABELS: Record<DailyCouponStatus, string> = {
  won: 'GAGNÉ',
  lost: 'PERDU',
  pending: 'EN COURS',
  incomplete: 'INCOMPLET',
}

function dateLabel(date: string) {
  return new Intl.DateTimeFormat('fr-FR', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  }).format(new Date(`${date}T12:00:00`))
}

function kickoffLabel(match: DailyCouponMatch) {
  if (match.kickoff_utc) {
    const kickoff = new Date(match.kickoff_utc)
    if (!Number.isNaN(kickoff.getTime())) {
      return new Intl.DateTimeFormat('fr-FR', {
        hour: '2-digit',
        minute: '2-digit',
      }).format(kickoff)
    }
  }
  return match.match_time || 'Horaire à confirmer'
}

function outcomeLabel(match: DailyCouponMatch) {
  const outcome = getRecommendationOutcome(match)
  if (outcome === 'won') return 'Gagné'
  if (outcome === 'lost') return 'Perdu'
  return match.result_status === 'POSTPONED' || match.result_status === 'CANCELLED'
    ? 'Résultat indisponible'
    : 'En attente'
}

export function CouponsDuJour({
  matches,
  historyMatches,
  todayKey,
  loading,
}: CouponsDuJourProps) {
  const [dateSelection, setDateSelection] = useState({ todayKey, selectedDate: todayKey })

  const dates = useMemo(() => {
    const historyDates = getDailyCouponDates(matches, historyMatches)
    return [...new Set([todayKey, ...historyDates])].sort(
      (first, second) => second.localeCompare(first),
    ).slice(0, 14)
  }, [historyMatches, matches, todayKey])

  const selectedDate = dateSelection.todayKey === todayKey
    ? dateSelection.selectedDate
    : todayKey
  const activeDate = dates.includes(selectedDate) ? selectedDate : todayKey
  const coupons = useMemo(
    () => createDailyCoupons(matches, historyMatches, activeDate),
    [activeDate, historyMatches, matches],
  )

  return (
    <section className="daily-coupons-section" id="coupons">
      <div className="section-heading">
        <div>
          <div className="eyebrow section-eyebrow"><span /> SÉLECTIONS QUOTIDIENNES</div>
          <h2>Coupons du Jour</h2>
          <p className="section-subtitle">
            Les pronostics du modèle, répartis par confiance en 3 coupons de 10 matchs maximum.
          </p>
        </div>
        <div className="result-count">
          <span>{coupons.reduce((total, coupon) => total + coupon.matches.length, 0).toString().padStart(2, '0')}</span>
          <span>SÉLECTIONS</span>
        </div>
      </div>

      <div className="daily-coupon-dates" aria-label="Choisir le jour des coupons">
        {dates.map((date) => (
          <button
            aria-pressed={activeDate === date}
            className="daily-coupon-date"
            key={date}
            type="button"
            onClick={() => setDateSelection({ todayKey, selectedDate: date })}
          >
            {date === todayKey ? 'Aujourd’hui' : dateLabel(date)}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="loading-state" aria-label="Chargement des coupons">
          <span className="loader" />
          <span>Préparation des coupons…</span>
        </div>
      ) : (
        <>
          <div className="daily-coupon-grid">
            {coupons.map((coupon) => (
              <article className="daily-coupon-card" key={coupon.number}>
                <header className="daily-coupon-card-header">
                  <div>
                    <span className="daily-coupon-number">COUPON {coupon.number}</span>
                    <h3>
                      {coupon.number === 1
                        ? 'Confiance la plus élevée'
                        : `Sélections ${((coupon.number - 1) * DAILY_COUPON_SIZE) + 1}–${coupon.number * DAILY_COUPON_SIZE}`}
                    </h3>
                  </div>
                  <span className={`daily-coupon-status ${coupon.status}`}>
                    {STATUS_LABELS[coupon.status]}
                  </span>
                </header>

                <div className="daily-coupon-summary">
                  <strong>{coupon.matches.length}/{DAILY_COUPON_SIZE} matchs</strong>
                  <span>
                    {coupon.won} gagné(s) · {coupon.lost} perdu(s)
                  </span>
                </div>

                {coupon.status === 'incomplete' && (
                  <p className="daily-coupon-note">
                    {coupon.matches.length === 0
                      ? 'Pas assez de pronostics disponibles pour ce coupon.'
                      : `Il manque ${DAILY_COUPON_SIZE - coupon.matches.length} match(s) pour compléter ce coupon.`}
                  </p>
                )}

                {coupon.matches.length > 0 ? (
                  <ol className="daily-coupon-list">
                    {coupon.matches.map((match) => {
                      const outcome = getRecommendationOutcome(match)
                      const status = outcome ?? 'pending'
                      return (
                        <li
                          className={`daily-coupon-match ${status}`}
                          key={match.match_id ?? `${match.match_date}-${match.home_team}-${match.away_team}`}
                        >
                          <div className="daily-coupon-match-main">
                            <span className="daily-coupon-match-meta">
                              {kickoffLabel(match)} · {match.league || 'Compétition'}
                            </span>
                            <strong>{match.home_team} – {match.away_team}</strong>
                            <span className="daily-coupon-pick">{match.bet}</span>
                          </div>
                          <span className="daily-coupon-match-outcome">
                            {match.result_status === 'FINAL'
                              ? `${match.home_score}–${match.away_score} · ${outcomeLabel(match)}`
                              : outcomeLabel(match)}
                          </span>
                        </li>
                      )
                    })}
                  </ol>
                ) : (
                  <p className="daily-coupon-empty">Aucune sélection disponible.</p>
                )}
              </article>
            ))}
          </div>
          <p className="daily-coupon-disclaimer">
            Classement indicatif selon la confiance du modèle. Les coupons sont une tendance statistique,
            pas une garantie de résultat. Un coupon est gagné si ses 10 pronostics sont gagnants.
          </p>
        </>
      )}
    </section>
  )
}
