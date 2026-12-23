import { useEffect, useRef, useState } from 'react'
import { onAuthStateChanged, type User } from 'firebase/auth'
import {
  firebaseAuth,
  isFirebaseConfigured,
  saveUserProfile,
  signInWithGoogle,
  signOutFromFirebase,
} from './firebase'

interface AuthControlProps {
  onUserChange: (user: User | null) => void
}

export function AuthControl({ onUserChange }: AuthControlProps) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(Boolean(firebaseAuth))
  const [working, setWorking] = useState(false)
  const [error, setError] = useState('')
  const onUserChangeRef = useRef(onUserChange)

  useEffect(() => {
    onUserChangeRef.current = onUserChange
  }, [onUserChange])

  useEffect(() => {
    if (!firebaseAuth) {
      onUserChangeRef.current(null)
      return
    }
    return onAuthStateChanged(firebaseAuth, (nextUser) => {
      setUser(nextUser)
      setLoading(false)
      setError('')
      onUserChangeRef.current(nextUser)
      if (nextUser) {
        void saveUserProfile(nextUser).catch((profileError: unknown) => {
          setError(profileError instanceof Error
            ? profileError.message
            : 'Impossible d’enregistrer le profil dans Firestore.')
        })
      }
    })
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
