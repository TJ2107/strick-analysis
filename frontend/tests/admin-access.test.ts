import assert from 'node:assert/strict'
import test from 'node:test'
import {
  getUserApprovalStatus,
  isPrincipalAdministrator,
  PRINCIPAL_ADMIN_EMAIL,
} from '../src/admin-access.ts'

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

test('users without approval remain pending until the administrator changes their status', () => {
  assert.equal(getUserApprovalStatus(null), 'pending')
  assert.equal(getUserApprovalStatus({ accessApproved: false, accessDisabled: false }), 'pending')
  assert.equal(getUserApprovalStatus({ accessApproved: true, accessDisabled: false }), 'approved')
  assert.equal(getUserApprovalStatus({ accessApproved: true, accessDisabled: true }), 'suspended')
  assert.equal(getUserApprovalStatus({ accessApproved: false, accessDisabled: true }), 'rejected')
})
