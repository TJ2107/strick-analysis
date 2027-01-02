import { useCallback, useEffect, useState } from 'react'
import type { User } from 'firebase/auth'
import {
  getUserApprovalStatus,
  isPrincipalAdministrator,
  type UserApprovalStatus,
} from './admin-access'
import {
  getAdminUserProfiles,
  setUserAccessStatus,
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

  async function updateAccess(profile: AdminUserProfile, status: UserApprovalStatus) {
    const action = status === 'approved'
      ? 'approuver'
      : status === 'rejected'
        ? 'refuser'
        : status === 'suspended'
          ? 'suspendre'
          : 'rétablir'
    if (
      profile.uid === user.uid
      || ((status === 'rejected' || status === 'suspended') && !window.confirm(
        `Confirmer : ${action} l’accès de ${profile.email ?? profile.displayName ?? 'cet utilisateur'} ?`,
      ))
    ) {
      return
    }

    setWorkingUid(profile.uid)
    setError('')
    try {
      await setUserAccessStatus(profile.uid, status)
      setProfiles((currentProfiles) => currentProfiles.map((currentProfile) =>
        currentProfile.uid === profile.uid
          ? {
              ...currentProfile,
              accessApproved: status === 'approved' || status === 'suspended',
              accessDisabled: status === 'suspended' || status === 'rejected',
            }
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
          <h2>Validation des utilisateurs</h2>
          <p className="section-subtitle">
            Approuvez ou refusez les demandes, consultez l’activité et gérez les accès.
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
        Seuls les comptes approuvés peuvent consulter les matchs et utiliser l’application. La suspension ou le
        refus ne supprime pas le compte Google.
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
                const status = getUserApprovalStatus(profile)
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
                      <span className={`admin-access-status ${status}`}>
                        {isCurrentAdministrator
                          ? 'Administrateur'
                          : status === 'approved'
                            ? 'Approuvé'
                            : status === 'pending'
                              ? 'En attente'
                              : status === 'suspended' ? 'Suspendu' : 'Refusé'}
                      </span>
                    </td>
                    <td>
                      {isCurrentAdministrator ? (
                        <span className="admin-self-label">Administrateur principal</span>
                      ) : (
                        <div className="admin-access-actions">
                          {status === 'pending' ? (
                            <>
                              <button
                                className="admin-access-button"
                                type="button"
                                onClick={() => void updateAccess(profile, 'approved')}
                                disabled={workingUid !== null}
                              >
                                {workingUid === profile.uid ? 'Mise à jour…' : 'Approuver'}
                              </button>
                              <button
                                className="admin-access-button secondary"
                                type="button"
                                onClick={() => void updateAccess(profile, 'rejected')}
                                disabled={workingUid !== null}
                              >
                                Refuser
                              </button>
                            </>
                          ) : (
                            <button
                              className="admin-access-button"
                              type="button"
                              onClick={() => void updateAccess(
                                profile,
                                status === 'approved' ? 'suspended' : 'approved',
                              )}
                              disabled={workingUid !== null}
                            >
                              {workingUid === profile.uid
                                ? 'Mise à jour…'
                                : status === 'approved' ? 'Suspendre' : 'Approuver'}
                            </button>
                          )}
                        </div>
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
