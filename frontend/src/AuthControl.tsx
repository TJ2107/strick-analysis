import { useEffect, useRef, useState } from 'react'
import { onAuthStateChanged, type User } from 'firebase/auth'
import {
  firebaseAuth,
  isFirebaseConfigured,
  getUserAccessStatus,
  saveUserProfile,
  signInWithGoogle,
  signOutFromFirebase,
  watchUserAccess,
} from './firebase'
import { isPrincipalAdministrator, type AppAccessStatus } from './admin-access'

interface AuthControlProps {
  onAuthStateChange: (user: User | null, status: AppAccessStatus) => void
}

export function AuthControl({ onAuthStateChange }: AuthControlProps) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(Boolean(firebaseAuth))
  const [working, setWorking] = useState(false)
  const [error, setError] = useState('')
  const onAuthStateChangeRef = useRef(onAuthStateChange)

  useEffect(() => {
    onAuthStateChangeRef.current = onAuthStateChange
  }, [onAuthStateChange])

  useEffect(() => {
    if (!firebaseAuth) {
      onAuthStateChangeRef.current(null, 'signed-out')
      return
    }
    let authEvent = 0
    let unsubscribeAccess: (() => void) | null = null
    const unsubscribe = onAuthStateChanged(firebaseAuth, (nextUser) => {
      const currentEvent = ++authEvent
      unsubscribeAccess?.()
      unsubscribeAccess = null
      if (!nextUser) {
        setUser(null)
        setLoading(false)
        setError('')
        onAuthStateChangeRef.current(null, 'signed-out')
        return
      }

      setUser(nextUser)
      setLoading(true)
      setError('')
      void (async () => {
        try {
          const status = isPrincipalAdministrator(nextUser)
            ? 'approved'
            : await getUserAccessStatus(nextUser.uid)
          await saveUserProfile(nextUser)
          if (currentEvent !== authEvent) return
          onAuthStateChangeRef.current(status === 'approved' ? nextUser : null, status)
          setLoading(false)
          if (!isPrincipalAdministrator(nextUser)) {
            unsubscribeAccess = watchUserAccess(
              nextUser.uid,
              (nextStatus) => {
                if (currentEvent !== authEvent) return
                onAuthStateChangeRef.current(
                  nextStatus === 'approved' ? nextUser : null,
                  nextStatus,
                )
              },
              (watchError) => {
                if (currentEvent !== authEvent) return
                setError(`Impossible de surveiller l’accès au compte : ${watchError.message}`)
                onAuthStateChangeRef.current(null, 'unavailable')
              },
            )
          }
        } catch (accessError: unknown) {
          if (currentEvent !== authEvent) return
          setError(accessError instanceof Error
            ? `Impossible de vérifier ou d’enregistrer l’accès : ${accessError.message}`
            : 'Impossible de vérifier ou d’enregistrer l’accès.')
          onAuthStateChangeRef.current(null, 'unavailable')
          setLoading(false)
        }
      })()
    })
    return () => {
      authEvent += 1
      unsubscribeAccess?.()
      unsubscribe()
    }
  }, [])

  async function handleSignIn() {
    setWorking(true)
    setError('')
    try {
      await signInWithGoogle()
    } catch (signInError) {
      setError(signInError instanceof Error
        ? signInError.message
        : 'La connexion Google a échoué.')
    } finally {
      setWorking(false)
    }
  }

  async function handleSignOut() {
    setWorking(true)
    setError('')
    try {
      await signOutFromFirebase()
    } catch (signOutError) {
      setError(signOutError instanceof Error
        ? signOutError.message
        : 'La déconnexion a échoué.')
    } finally {
      setWorking(false)
    }
  }

  return (
    <div className="auth-control">
      {user ? (
        <>
          <div className="auth-user" title={user.email ?? user.displayName ?? 'Compte Google'}>
            {user.photoURL && <img src={user.photoURL} alt="" referrerPolicy="no-referrer" />}
            <span>{user.displayName ?? user.email ?? 'Compte connecté'}</span>
          </div>
          <button
            className="auth-button"
            type="button"
            onClick={() => void handleSignOut()}
            disabled={working}
          >
            {working ? 'Déconnexion…' : 'Déconnexion'}
          </button>
        </>
      ) : (
        <button
          className="auth-button"
          type="button"
          onClick={() => void handleSignIn()}
          disabled={loading || working || !isFirebaseConfigured}
          title={!isFirebaseConfigured ? 'Configurez Firebase dans frontend/.env.local' : undefined}
        >
          {loading || working
            ? 'Connexion…'
            : isFirebaseConfigured ? 'Continuer avec Google' : 'Google non configuré'}
        </button>
      )}
      {error && <span className="auth-error" role="alert">{error}</span>}
    </div>
  )
}
