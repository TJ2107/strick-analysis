import type { User } from 'firebase/auth'

export const PRINCIPAL_ADMIN_EMAIL = 'cyber.kan587@gmail.com'

export function isPrincipalAdministrator(user: User | null): user is User {
  return user?.email === PRINCIPAL_ADMIN_EMAIL && user.emailVerified
}
