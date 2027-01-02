import type { User } from 'firebase/auth'

export const PRINCIPAL_ADMIN_EMAIL = 'cyber.kan587@gmail.com'

export type UserApprovalStatus = 'pending' | 'approved' | 'suspended' | 'rejected'
export type AppAccessStatus =
  | 'checking'
  | 'signed-out'
  | 'pending'
  | 'approved'
  | 'suspended'
  | 'rejected'
  | 'unavailable'

export function isPrincipalAdministrator(
  user: User | null,
): user is User & { email: typeof PRINCIPAL_ADMIN_EMAIL; emailVerified: true } {
  return user?.email === PRINCIPAL_ADMIN_EMAIL && user.emailVerified
}

export function getUserApprovalStatus(profile: {
  accessApproved?: unknown
  accessDisabled?: unknown
} | null): UserApprovalStatus {
  if (profile?.accessDisabled === true) {
    return profile.accessApproved === true ? 'suspended' : 'rejected'
  }
  return profile?.accessApproved === true ? 'approved' : 'pending'
}
