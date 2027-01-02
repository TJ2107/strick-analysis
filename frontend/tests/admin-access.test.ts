import assert from 'node:assert/strict'
import test from 'node:test'
import { isPrincipalAdministrator, PRINCIPAL_ADMIN_EMAIL } from '../src/admin-access.ts'

test('only the verified principal administrator is recognized', () => {
  assert.equal(isPrincipalAdministrator({
    email: PRINCIPAL_ADMIN_EMAIL,
    emailVerified: true,
  }), true)
  assert.equal(isPrincipalAdministrator({
    email: PRINCIPAL_ADMIN_EMAIL,
    emailVerified: false,
  }), false)
  assert.equal(isPrincipalAdministrator({
    email: PRINCIPAL_ADMIN_EMAIL.toUpperCase(),
    emailVerified: true,
  }), false)
  assert.equal(isPrincipalAdministrator({
    email: 'other@example.com',
    emailVerified: true,
  }), false)
  assert.equal(isPrincipalAdministrator(null), false)
})
