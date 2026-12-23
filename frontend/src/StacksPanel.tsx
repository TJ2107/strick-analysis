import { useEffect, useMemo, useState, type FormEvent } from 'react'
import type { User } from 'firebase/auth'
import { getUserStacks, replaceUserStacks } from './firebase'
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

interface StacksPanelProps {
  user: User | null
}

export function StacksPanel({ user }: StacksPanelProps) {
  const [initialStorage] = useState(() => {
    try {
      const guestEntries = loadStackEntries(window.localStorage)
      return {
        entries: user ? [] : guestEntries,
        guestEntries,
        error: '',
        ready: !user,
      }
    } catch (error) {
      return {
        entries: [],
        guestEntries: null,
        error: error instanceof Error
          ? error.message
          : 'Impossible de lire les données Stacks enregistrées.',
        ready: false,
      }
    }
  })
  const [entries, setEntries] = useState<StackEntry[]>(initialStorage.entries)
  const [storageReady, setStorageReady] = useState(initialStorage.ready)
  const [syncing, setSyncing] = useState(Boolean(user))
  const [storageError, setStorageError] = useState(initialStorage.error)
  const [coupon, setCoupon] = useState('')
  const [playedOn, setPlayedOn] = useState(() => localDateKey(new Date()))
  const [odds, setOdds] = useState('')
  const [stake, setStake] = useState('')
  const [formError, setFormError] = useState('')

  const summary = useMemo(() => summarizeStacks(entries), [entries])

  useEffect(() => {
    let cancelled = false
    if (!user) return
    const guestEntries = initialStorage.guestEntries

    void (async () => {
      try {
        const cloudEntries = await getUserStacks(user.uid)
        const entriesToUse = cloudEntries.length === 0 && guestEntries && guestEntries.length > 0
          ? guestEntries
          : cloudEntries
        if (cloudEntries.length === 0 && guestEntries && guestEntries.length > 0) {
          await replaceUserStacks(user.uid, guestEntries)
        }
        if (!cancelled) {
          setEntries(entriesToUse)
          setStorageError(initialStorage.error)
          setStorageReady(true)
        }
      } catch (error) {
        if (!cancelled) {
          setStorageError(error instanceof Error
            ? error.message
            : 'Impossible de synchroniser les coupons avec Firestore.')
        }
      } finally {
        if (!cancelled) setSyncing(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [initialStorage.error, initialStorage.guestEntries, user])

  async function persist(nextEntries: StackEntry[]) {
    if (user) {
      setSyncing(true)
      try {
        await replaceUserStacks(user.uid, nextEntries)
        setEntries(nextEntries)
        setStorageError('')
        return true
      } catch (error) {
        setStorageError(error instanceof Error
          ? error.message
          : 'Impossible de synchroniser les coupons avec Firestore.')
        return false
      } finally {
        setSyncing(false)
      }
    }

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

  async function addStack(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError('')

    try {
      const entry = createStackEntry({
        playedOn,
        coupon,
        odds: Number(odds),
        stake: Number(stake),
      }, crypto.randomUUID())
      if (await persist([entry, ...entries])) {
        setCoupon('')
        setOdds('')
        setStake('')
      }
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Impossible de créer ce coupon.')
    }
  }

  async function changeStatus(id: string, status: StackStatus) {
    try {
      await persist(updateStackStatus(entries, id, status))
    } catch (error) {
      setStorageError(error instanceof Error ? error.message : 'Impossible de modifier ce coupon.')
    }
  }

  function deleteEntry(id: string) {
    if (!window.confirm('Supprimer ce coupon de vos Stacks ?')) return
    void persist(removeStackEntry(entries, id))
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
        {user
          ? syncing
            ? 'Synchronisation de vos coupons avec Firestore…'
            : 'Vos coupons sont enregistrés dans votre compte et synchronisés avec Firestore.'
          : 'Vos coupons sont enregistrés dans le stockage local de ce navigateur et ne sont pas synchronisés.'}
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
        <button className="stacks-add-button" type="submit" disabled={!storageReady || syncing}>
          {syncing ? 'Synchronisation…' : '+ Ajouter le coupon'}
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
                      void changeStatus(entry.id, value)
                    }
                  }}
                  disabled={!storageReady || syncing}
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
                disabled={!storageReady || syncing}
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
