import { useEffect, useRef, useState } from 'react'
import { onAuthStateChanged, type User } from 'firebase/auth'
import {
  firebaseAuth,
  isFirebaseConfigured,
  canUserAccessApp,
  saveUserProfile,
  signInWithGoogle,
  signOutFromFirebase,
  watchUserAccess,
} from './firebase'

interface AuthControlProps {
  onUserChange: (user: User | null) => void
}

export function AuthControl({ onUserChange }: AuthControlProps) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(Boolean(firebaseAuth))
  const [working, setWorking] = useState(false)
  const [error, setError] = useState('')
  const [accessBlocked, setAccessBlocked] = useState(false)
  const onUserChangeRef = useRef(onUserChange)

  useEffect(() => {
    onUserChangeRef.current = onUserChange
  }, [onUserChange])

  useEffect(() => {
    if (!firebaseAuth) {
      onUserChangeRef.current(null)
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
        onUserChangeRef.current(null)
        return
      }

      setLoading(true)
      setError('')
      void (async () => {
        let canAccess: boolean
        try {
          canAccess = await canUserAccessApp(nextUser.uid)
        } catch (accessError: unknown) {
          if (currentEvent !== authEvent) return
          setUser(null)
          onUserChangeRef.current(null)
          setError(accessError instanceof Error
            ? `Impossible de vérifier l’accès au compte : ${accessError.message}`
            : 'Impossible de vérifier l’accès au compte.')
          setLoading(false)
          await signOutFromFirebase().catch((signOutError: unknown) => {
            setError(signOutError instanceof Error
              ? `Vérification impossible et déconnexion échouée : ${signOutError.message}`
              : 'Vérification impossible et déconnexion échouée.')
          })
          return
        }

        if (currentEvent !== authEvent) return
        if (!canAccess) {
          setAccessBlocked(true)
          setUser(null)
          onUserChangeRef.current(null)
          setLoading(false)
          try {
            await signOutFromFirebase()
          } catch (signOutError: unknown) {
            setError(signOutError instanceof Error
              ? `Accès suspendu, mais déconnexion échouée : ${signOutError.message}`
              : 'Accès suspendu, mais déconnexion échouée.')
          }
          return
        }

        setAccessBlocked(false)
        let accessRevoked = false
        try {
          unsubscribeAccess = watchUserAccess(
            nextUser.uid,
            (stillAllowed) => {
              if (currentEvent !== authEvent || stillAllowed) return
              accessRevoked = true
              setAccessBlocked(true)
              setUser(null)
              onUserChangeRef.current(null)
              setLoading(false)
              void signOutFromFirebase().catch((signOutError: unknown) => {
                setError(signOutError instanceof Error
                  ? `Accès suspendu, mais déconnexion échouée : ${signOutError.message}`
                  : 'Accès suspendu, mais déconnexion échouée.')
              })
            },
            (watchError) => {
              if (currentEvent === authEvent) {
                setError(`Impossible de surveiller l’accès au compte : ${watchError.message}`)
              }
            },
          )
        } catch (watchError: unknown) {
          setError(watchError instanceof Error
            ? `Impossible de surveiller l’accès au compte : ${watchError.message}`
            : 'Impossible de surveiller l’accès au compte.')
        }
        try {
          await saveUserProfile(nextUser)
        } catch (profileError: unknown) {
          if (currentEvent !== authEvent) return
          setError(profileError instanceof Error
            ? profileError.message
            : 'Impossible d’enregistrer le profil dans Firestore.')
        }
        if (currentEvent !== authEvent || accessRevoked) return
        setUser(nextUser)
        onUserChangeRef.current(nextUser)
        setLoading(false)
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
    setAccessBlocked(false)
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
    setAccessBlocked(false)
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
      {accessBlocked && (
        <span className="auth-error" role="alert">
          Accès suspendu par l’administrateur. Contactez le support de l’application.
        </span>
      )}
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
