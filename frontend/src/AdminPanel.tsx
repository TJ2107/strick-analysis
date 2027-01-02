import { useCallback, useEffect, useState } from 'react'
import type { User } from 'firebase/auth'
import { isPrincipalAdministrator } from './admin-access'
import {
  getAdminUserProfiles,
  setUserAccessDisabled,
  type AdminUserProfile,
} from './firebase'
import './AdminPanel.css'

interface AdminPanelProps {
  user: User
}

const lastSeenFormatter = new Intl.DateTimeFormat('fr-FR', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

function sortProfiles(profiles: AdminUserProfile[]) {
  return profiles.sort((first, second) =>
    (second.lastSeenAt?.getTime() ?? 0) - (first.lastSeenAt?.getTime() ?? 0),
  )
}

export function AdminPanel({ user }: AdminPanelProps) {
  const [profiles, setProfiles] = useState<AdminUserProfile[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [workingUid, setWorkingUid] = useState<string | null>(null)

  const loadProfiles = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      setProfiles(sortProfiles(await getAdminUserProfiles()))
    } catch (loadError) {
      setError(loadError instanceof Error
        ? loadError.message
        : 'Impossible de charger les comptes utilisateurs.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let isCurrent = true
    void getAdminUserProfiles()
      .then((nextProfiles) => {
        if (isCurrent) setProfiles(sortProfiles(nextProfiles))
      })
      .catch((loadError: unknown) => {
        if (!isCurrent) return
        setError(loadError instanceof Error
          ? loadError.message
          : 'Impossible de charger les comptes utilisateurs.')
      })
      .finally(() => {
        if (isCurrent) setLoading(false)
      })
    return () => {
      isCurrent = false
    }
  }, [])

  if (!isPrincipalAdministrator(user)) return null

  async function toggleAccess(profile: AdminUserProfile) {
    const disabled = !profile.accessDisabled
    if (
      profile.uid === user.uid
      || (disabled && !window.confirm(
        `Suspendre l’accès de ${profile.email ?? profile.displayName ?? 'cet utilisateur'} à ses données dans l’application ?`,
      ))
    ) {
      return
    }

    setWorkingUid(profile.uid)
    setError('')
    try {
      await setUserAccessDisabled(profile.uid, disabled)
      setProfiles((currentProfiles) => currentProfiles.map((currentProfile) =>
        currentProfile.uid === profile.uid
          ? { ...currentProfile, accessDisabled: disabled }
          : currentProfile,
      ))
    } catch (updateError) {
      setError(updateError instanceof Error
        ? updateError.message
        : 'Impossible de modifier l’accès de cet utilisateur.')
    } finally {
      setWorkingUid(null)
    }
  }

  return (
    <section className="matches-section admin-section" id="admin">
      <div className="section-heading">
        <div>
          <div className="eyebrow section-eyebrow"><span /> ADMINISTRATION</div>
          <h2>Accès utilisateurs</h2>
          <p className="section-subtitle">
            Consultez l’activité des comptes et suspendez ou rétablissez leur accès aux données de l’application.
          </p>
        </div>
        <button
          className="admin-refresh"
          type="button"
          onClick={() => void loadProfiles()}
          disabled={loading}
        >
          {loading ? 'Chargement…' : 'Actualiser'}
        </button>
      </div>

      <p className="admin-scope-note">
        La suspension bloque les données du compte dans l’application. Elle ne désactive pas le compte Google
        et ne déconnecte pas les autres appareils.
      </p>

      {error && <p className="admin-error" role="alert">{error}</p>}

      {loading && profiles.length === 0 ? (
        <p className="admin-empty" role="status">Chargement des comptes…</p>
      ) : profiles.length === 0 ? (
        <p className="admin-empty">Aucun profil utilisateur n’a encore été enregistré.</p>
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th scope="col">Utilisateur</th>
                <th scope="col">Dernière activité</th>
                <th scope="col">Accès</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
            <tbody>
              {profiles.map((profile) => {
                const isCurrentAdministrator = profile.uid === user.uid
                return (
                  <tr key={profile.uid}>
                    <td>
                      <strong>{profile.displayName ?? 'Utilisateur'}</strong>
                      <span className="admin-user-email">{profile.email ?? 'Adresse indisponible'}</span>
                    </td>
                    <td>
                      {profile.lastSeenAt
                        ? lastSeenFormatter.format(profile.lastSeenAt)
                        : 'Aucune activité enregistrée'}
                    </td>
                    <td>
                      <span className={`admin-access-status${profile.accessDisabled ? ' disabled' : ''}`}>
                        {profile.accessDisabled ? 'Suspendu' : 'Actif'}
                      </span>
                    </td>
                    <td>
                      {isCurrentAdministrator ? (
                        <span className="admin-self-label">Administrateur principal</span>
                      ) : (
                        <button
                          className="admin-access-button"
                          type="button"
                          onClick={() => void toggleAccess(profile)}
                          disabled={workingUid !== null}
                        >
                          {workingUid === profile.uid
                            ? 'Mise à jour…'
                            : profile.accessDisabled ? 'Rétablir' : 'Suspendre'}
                        </button>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
