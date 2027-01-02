import { getApp, getApps, initializeApp } from 'firebase/app'
import {
  GoogleAuthProvider,
  signInWithPopup,
  signOut,
  type User,
} from 'firebase/auth'
import {
  collection,
  doc,
  getDoc,
  getDocs,
  getFirestore,
  onSnapshot,
  serverTimestamp,
  setDoc,
  Timestamp,
  updateDoc,
  writeBatch,
  type Firestore,
} from 'firebase/firestore'
import { getAuth } from 'firebase/auth'
import { isStackEntry, type StackEntry } from './stacks'
import { getUserApprovalStatus, type UserApprovalStatus } from './admin-access'

const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
}
const firebaseDatabaseId = import.meta.env.VITE_FIREBASE_DATABASE_ID

export const isFirebaseConfigured = Object.values(firebaseConfig).every(
  (value) => typeof value === 'string' && value.trim().length > 0,
) && typeof firebaseDatabaseId === 'string' && firebaseDatabaseId.trim().length > 0

const firebaseApp = isFirebaseConfigured
  ? getApps().length > 0 ? getApp() : initializeApp(firebaseConfig)
  : null

export const firebaseAuth = firebaseApp ? getAuth(firebaseApp) : null
const firestore: Firestore | null = firebaseApp && firebaseDatabaseId
  ? getFirestore(firebaseApp, firebaseDatabaseId)
  : null

function requireFirestore() {
  if (!firestore) {
    throw new Error('Firebase n’est pas configuré. Renseignez les variables VITE_FIREBASE_*.')
  }
  return firestore
}

export async function signInWithGoogle() {
  if (!firebaseAuth) {
    throw new Error('Firebase n’est pas configuré. Renseignez les variables VITE_FIREBASE_*.')
  }
  await signInWithPopup(firebaseAuth, new GoogleAuthProvider())
}

export async function signOutFromFirebase() {
  if (!firebaseAuth) {
    throw new Error('Firebase n’est pas configuré. Renseignez les variables VITE_FIREBASE_*.')
  }
  await signOut(firebaseAuth)
}

export async function saveUserProfile(user: User) {
  const database = requireFirestore()
  const profileReference = doc(database, 'users', user.uid)
  const profile = await getDoc(profileReference)
  await setDoc(profileReference, {
    displayName: user.displayName,
    email: user.email,
    photoURL: user.photoURL,
    lastSeenAt: serverTimestamp(),
    ...(!profile.exists() ? {
      accessApproved: false,
      accessDisabled: false,
    } : {}),
  }, { merge: true })
}

export async function getUserAccessStatus(uid: string): Promise<UserApprovalStatus> {
  const database = requireFirestore()
  const profile = await getDoc(doc(database, 'users', uid))
  return getUserApprovalStatus(profile.exists() ? profile.data() : null)
}

export function watchUserAccess(
  uid: string,
  onAccessChanged: (status: UserApprovalStatus) => void,
  onError: (error: Error) => void,
) {
  const database = requireFirestore()
  return onSnapshot(
    doc(database, 'users', uid),
    (profile) => onAccessChanged(getUserApprovalStatus(
      profile.exists() ? profile.data() : null,
    )),
    onError,
  )
}

export interface AdminUserProfile {
  uid: string
  displayName: string | null
  email: string | null
  photoURL: string | null
  lastSeenAt: Date | null
  accessApproved: boolean
  accessDisabled: boolean
}

export async function getAdminUserProfiles(): Promise<AdminUserProfile[]> {
  const database = requireFirestore()
  const snapshot = await getDocs(collection(database, 'users'))
  return snapshot.docs.map((profile) => {
    const data = profile.data()
    return {
      uid: profile.id,
      displayName: typeof data.displayName === 'string' ? data.displayName : null,
      email: typeof data.email === 'string' ? data.email : null,
      photoURL: typeof data.photoURL === 'string' ? data.photoURL : null,
      lastSeenAt: data.lastSeenAt instanceof Timestamp ? data.lastSeenAt.toDate() : null,
      accessApproved: data.accessApproved === true,
      accessDisabled: data.accessDisabled === true,
    }
  })
}

export async function setUserAccessStatus(
  uid: string,
  status: UserApprovalStatus,
) {
  const database = requireFirestore()
  await updateDoc(doc(database, 'users', uid), {
    accessApproved: status === 'approved' || status === 'suspended',
    accessDisabled: status === 'suspended' || status === 'rejected',
    accessUpdatedAt: serverTimestamp(),
  })
}

export async function getCurrentUserIdToken(): Promise<string> {
  const user = firebaseAuth?.currentUser
  if (!user) {
    throw new Error('Connectez-vous avec Google pour accéder à l’application.')
  }
  return user.getIdToken()
}

export async function getUserStacks(uid: string): Promise<StackEntry[]> {
  const database = requireFirestore()
  const snapshot = await getDocs(collection(database, 'users', uid, 'stacks'))
  const entries = snapshot.docs.map((stackDocument) => stackDocument.data())
  if (!entries.every(isStackEntry)) {
    throw new Error('Les coupons Firestore contiennent des données invalides.')
  }
  return entries
}

export async function replaceUserStacks(uid: string, entries: readonly StackEntry[]) {
  if (!entries.every(isStackEntry)) {
    throw new Error('Un coupon contient des données invalides.')
  }

  const database = requireFirestore()
  const stacksCollection = collection(database, 'users', uid, 'stacks')
  const existing = await getDocs(stacksCollection)
  const entriesById = new Map(entries.map((entry) => [entry.id, entry]))
  const operations: Array<{ id: string; entry?: StackEntry }> = [
    ...entries.map((entry) => ({ id: entry.id, entry })),
    ...existing.docs
      .filter((stackDocument) => !entriesById.has(stackDocument.id))
      .map((stackDocument) => ({ id: stackDocument.id })),
  ]

  for (let offset = 0; offset < operations.length; offset += 450) {
    const batch = writeBatch(database)
    for (const operation of operations.slice(offset, offset + 450)) {
      const stackReference = doc(stacksCollection, operation.id)
      if (operation.entry) batch.set(stackReference, operation.entry)
      else batch.delete(stackReference)
    }
    await batch.commit()
  }
}
