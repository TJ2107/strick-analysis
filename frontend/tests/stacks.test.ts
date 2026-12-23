import assert from 'node:assert/strict'
import test from 'node:test'
import {
  createStackEntry,
  loadStackEntries,
  saveStackEntries,
  summarizeStacks,
  updateStackStatus,
  type StackEntry,
} from '../src/stacks.ts'

function createStorage(initial: Record<string, string> = {}) {
  const values = new Map(Object.entries(initial))
  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
  }
}

test('creates and persists a valid pending coupon', () => {
  const entry = createStackEntry({
    playedOn: '2026-12-23',
    coupon: ' Olympiacos – AEK Athens ',
    odds: 2.4,
    stake: 10,
  }, 'coupon-1')
  const storage = createStorage()

  saveStackEntries(storage, [entry])

  assert.equal(entry.coupon, 'Olympiacos – AEK Athens')
  assert.equal(entry.status, 'pending')
  assert.deepEqual(loadStackEntries(storage), [entry])
})

test('rejects invalid odds, stakes, dates, and corrupted saved data', () => {
  const base = {
    playedOn: '2026-12-23',
    coupon: 'Coupon',
    odds: 2,
    stake: 10,
  }

  assert.throws(() => createStackEntry({ ...base, odds: 1 }, 'id'), /cote/i)
  assert.throws(() => createStackEntry({ ...base, stake: 0 }, 'id'), /mise/i)
  assert.throws(() => createStackEntry({ ...base, playedOn: '23-12-2026' }, 'id'), /date/i)
  assert.throws(() => createStackEntry({ ...base, playedOn: '2026-02-31' }, 'id'), /date/i)
  assert.throws(() => loadStackEntries(createStorage({
    'strick-analysis-stacks-v1': '{invalid',
  })), /illisibles/i)
  assert.throws(() => loadStackEntries(createStorage({
    'strick-analysis-stacks-v1': '[{"id":"bad"}]',
  })), /format invalide/i)
  assert.throws(() => saveStackEntries(createStorage(), [{
    id: 'invalid/id',
    playedOn: '2026-12-23',
    coupon: 'Coupon',
    odds: 2,
    stake: 10,
    status: 'pending',
  }]), /données invalides/i)
})

test('calculates only settled returns and net results', () => {
  const entries: StackEntry[] = [
    { id: 'win', playedOn: '2026-12-23', coupon: 'Gagné', odds: 2.5, stake: 10, status: 'validated' },
    { id: 'loss', playedOn: '2026-12-23', coupon: 'Perdu', odds: 3, stake: 4, status: 'lost' },
    { id: 'pending', playedOn: '2026-12-23', coupon: 'En attente', odds: 2, stake: 6, status: 'pending' },
  ]

  assert.deepEqual(summarizeStacks(entries), {
    totalStake: 20,
    pendingStake: 6,
    validatedReturn: 25,
    settledNet: 11,
    pendingCount: 1,
    validatedCount: 1,
    lostCount: 1,
    winRate: 0.5,
  })
  assert.equal(updateStackStatus(entries, 'pending', 'lost')[2].status, 'lost')
})
