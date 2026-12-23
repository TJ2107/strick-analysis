import { useMemo, useState, type FormEvent } from 'react'
import {
  createStackEntry,
  loadStackEntries,
  removeStackEntry,
  saveStackEntries,
  summarizeStacks,
  updateStackStatus,
  type StackEntry,
  type StackStatus,
} from './stacks'

function localDateKey(date: Date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function formatAmount(value: number) {
  return value.toLocaleString('fr-FR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

function displayDate(value: string) {
  const date = new Date(`${value}T00:00:00`)
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString('fr-FR', { dateStyle: 'medium' })
}

const STATUS_LABELS: Record<StackStatus, string> = {
  pending: 'En attente',
  validated: 'Validé',
  lost: 'Perdu',
}

export function StacksPanel() {
  const [initialStorage] = useState(() => {
    try {
      return { entries: loadStackEntries(window.localStorage), error: '', ready: true }
    } catch (error) {
      return {
        entries: [],
        error: error instanceof Error
          ? error.message
          : 'Impossible de lire les données Stacks enregistrées.',
        ready: false,
      }
    }
  })
  const [entries, setEntries] = useState<StackEntry[]>(initialStorage.entries)
  const storageReady = initialStorage.ready
  const [storageError, setStorageError] = useState(initialStorage.error)
  const [coupon, setCoupon] = useState('')
  const [playedOn, setPlayedOn] = useState(() => localDateKey(new Date()))
  const [odds, setOdds] = useState('')
  const [stake, setStake] = useState('')
  const [formError, setFormError] = useState('')

  const summary = useMemo(() => summarizeStacks(entries), [entries])

  function persist(nextEntries: StackEntry[]) {
    try {
      saveStackEntries(window.localStorage, nextEntries)
      setEntries(nextEntries)
      setStorageError('')
      return true
    } catch (error) {
      setStorageError(error instanceof Error
        ? error.message
        : 'Impossible d’enregistrer les données Stacks.')
      return false
    }
  }

  function addStack(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError('')

    try {
      const entry = createStackEntry({
        playedOn,
        coupon,
        odds: Number(odds),
        stake: Number(stake),
      }, crypto.randomUUID())
      if (persist([entry, ...entries])) {
        setCoupon('')
        setOdds('')
        setStake('')
      }
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Impossible de créer ce coupon.')
    }
  }

  function changeStatus(id: string, status: StackStatus) {
    try {
      persist(updateStackStatus(entries, id, status))
    } catch (error) {
      setStorageError(error instanceof Error ? error.message : 'Impossible de modifier ce coupon.')
    }
  }

  function deleteEntry(id: string) {
    if (!window.confirm('Supprimer ce coupon de vos Stacks ?')) return
    persist(removeStackEntry(entries, id))
  }

  return (
    <section className="matches-section stacks-section" id="stacks">
      <div className="section-heading">
        <div>
          <div className="eyebrow section-eyebrow"><span /> SUIVI PERSONNEL</div>
          <h2>Stacks</h2>
          <p className="section-subtitle">
            Enregistrez vos coupons et suivez leur mise, leur cote et leur résultat.
          </p>
        </div>
        <div className="result-count">
          <span>{entries.length.toString().padStart(2, '0')}</span>
          <span>COUPONS</span>
        </div>
      </div>

      <p className="stacks-storage-note">
        Vos coupons sont enregistrés dans le stockage local de ce navigateur et ne sont pas synchronisés.
      </p>

      {storageError && (
        <p className="stacks-error" role="alert">{storageError}</p>
      )}

      <div className="stacks-summary" aria-label="Résumé des paris">
        <article className="stacks-summary-card">
          <span>MISÉ AU TOTAL</span>
          <strong>{formatAmount(summary.totalStake)}</strong>
          <small>{summary.pendingCount} en attente</small>
        </article>
        <article className="stacks-summary-card">
          <span>RETOUR VALIDÉ</span>
          <strong>{formatAmount(summary.validatedReturn)}</strong>
          <small>{summary.validatedCount} coupon(s) validé(s)</small>
        </article>
        <article className={`stacks-summary-card${summary.settledNet < 0 ? ' negative' : ''}`}>
          <span>BILAN NET RÉGLÉ</span>
          <strong>{summary.settledNet > 0 ? '+' : ''}{formatAmount(summary.settledNet)}</strong>
          <small>
            {summary.winRate === null ? 'Aucun résultat réglé' : `Réussite · ${Math.round(summary.winRate * 100)}%`}
          </small>
        </article>
      </div>

      <form className="stacks-form" onSubmit={addStack}>
        <label className="stacks-coupon-field">
          <span>Coupon / sélections</span>
          <textarea
            required
            maxLength={500}
            placeholder="Ex. Olympiacos – AEK Athens : victoire domicile"
            value={coupon}
            onChange={(event) => setCoupon(event.target.value)}
          />
        </label>
        <label>
          <span>Date jouée</span>
          <input
            required
            type="date"
            value={playedOn}
            onChange={(event) => setPlayedOn(event.target.value)}
          />
        </label>
        <label>
          <span>Cote totale</span>
          <input
            required
            min="1.01"
            step="0.01"
            type="number"
            inputMode="decimal"
            placeholder="2.50"
            value={odds}
            onChange={(event) => setOdds(event.target.value)}
          />
        </label>
        <label>
          <span>Mise</span>
          <input
            required
            min="0.01"
            step="0.01"
            type="number"
            inputMode="decimal"
            placeholder="10.00"
            value={stake}
            onChange={(event) => setStake(event.target.value)}
          />
        </label>
        <button className="stacks-add-button" type="submit" disabled={!storageReady}>
          + Ajouter le coupon
        </button>
      </form>

      {formError && <p className="stacks-error" role="alert">{formError}</p>}

      {entries.length === 0 ? (
        <div className="stacks-empty">
          <strong>Aucun coupon enregistré</strong>
          <p>Ajoutez un coupon pour commencer votre suivi.</p>
        </div>
      ) : (
        <div className="stacks-list" aria-label="Coupons enregistrés">
          {entries.map((entry) => (
            <article className={`stack-entry ${entry.status}`} key={entry.id}>
              <div className="stack-entry-main">
                <div className="stack-entry-heading">
                  <strong>{displayDate(entry.playedOn)}</strong>
                  <span className={`stack-status ${entry.status}`}>{STATUS_LABELS[entry.status]}</span>
                </div>
                <p>{entry.coupon}</p>
              </div>
              <div className="stack-entry-metric">
                <span>COTE</span>
                <strong>{entry.odds.toLocaleString('fr-FR', { maximumFractionDigits: 2 })}</strong>
              </div>
              <div className="stack-entry-metric">
                <span>MISE</span>
                <strong>{formatAmount(entry.stake)}</strong>
              </div>
              <div className="stack-entry-metric">
                <span>RETOUR POTENTIEL</span>
                <strong>{formatAmount(entry.stake * entry.odds)}</strong>
              </div>
              <label className="stack-status-control">
                <span>Résultat</span>
                <select
                  aria-label={`Résultat du coupon du ${displayDate(entry.playedOn)}`}
                  value={entry.status}
                  onChange={(event) => {
                    const value = event.target.value
                    if (value === 'pending' || value === 'validated' || value === 'lost') {
                      changeStatus(entry.id, value)
                    }
                  }}
                  disabled={!storageReady}
                >
                  {Object.entries(STATUS_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <button
                className="stack-delete-button"
                type="button"
                onClick={() => deleteEntry(entry.id)}
                aria-label={`Supprimer le coupon du ${displayDate(entry.playedOn)}`}
                disabled={!storageReady}
              >
                Supprimer
              </button>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
