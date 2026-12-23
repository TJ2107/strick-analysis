export type StackStatus = 'pending' | 'validated' | 'lost'

export interface StackEntry {
  id: string
  playedOn: string
  coupon: string
  odds: number
  stake: number
  status: StackStatus
}

export interface StackSummary {
  totalStake: number
  pendingStake: number
  validatedReturn: number
  settledNet: number
  pendingCount: number
  validatedCount: number
  lostCount: number
  winRate: number | null
}

export const STACKS_STORAGE_KEY = 'strick-analysis-stacks-v1'

function isStackStatus(value: unknown): value is StackStatus {
  return value === 'pending' || value === 'validated' || value === 'lost'
}

function isValidDateKey(value: unknown): value is string {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const date = new Date(`${value}T00:00:00Z`)
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value
}

export function isStackEntry(value: unknown): value is StackEntry {
  if (typeof value !== 'object' || value === null) return false
  const entry = value as Record<string, unknown>
  return (
    typeof entry.id === 'string' &&
    entry.id.trim().length > 0 &&
    !entry.id.includes('/') &&
    isValidDateKey(entry.playedOn) &&
    typeof entry.coupon === 'string' &&
    entry.coupon.trim().length > 0 &&
    typeof entry.odds === 'number' &&
    Number.isFinite(entry.odds) &&
    entry.odds > 1 &&
    typeof entry.stake === 'number' &&
    Number.isFinite(entry.stake) &&
    entry.stake > 0 &&
    isStackStatus(entry.status)
  )
}

export function loadStackEntries(storage: Pick<Storage, 'getItem'>): StackEntry[] {
  const stored = storage.getItem(STACKS_STORAGE_KEY)
  if (stored === null) return []

  let parsed: unknown
  try {
    parsed = JSON.parse(stored)
  } catch {
    throw new Error('Les données Stacks enregistrées sont illisibles.')
  }
  if (!Array.isArray(parsed) || !parsed.every(isStackEntry)) {
    throw new Error('Les données Stacks enregistrées ont un format invalide.')
  }
  return parsed
}

export function saveStackEntries(
  storage: Pick<Storage, 'setItem'>,
  entries: readonly StackEntry[],
) {
  if (!entries.every(isStackEntry)) {
    throw new Error('Un coupon contient des données invalides.')
  }
  storage.setItem(STACKS_STORAGE_KEY, JSON.stringify(entries))
}

export function createStackEntry(
  input: Omit<StackEntry, 'id' | 'status'> & { status?: StackStatus },
  id: string,
): StackEntry {
  const coupon = input.coupon.trim()
  if (!coupon) throw new Error('Renseignez le contenu du coupon.')
  if (!Number.isFinite(input.odds) || input.odds <= 1) {
    throw new Error('La cote doit être un nombre supérieur à 1.')
  }
  if (!Number.isFinite(input.stake) || input.stake <= 0) {
    throw new Error('La mise doit être un nombre supérieur à 0.')
  }
  if (!isValidDateKey(input.playedOn)) {
    throw new Error('Choisissez une date de pari valide.')
  }
  if (!id.trim()) throw new Error('Identifiant de coupon invalide.')

  return {
    ...input,
    id,
    coupon,
    status: input.status ?? 'pending',
  }
}

export function updateStackStatus(
  entries: readonly StackEntry[],
  id: string,
  status: StackStatus,
): StackEntry[] {
  if (!isStackStatus(status)) throw new Error('Statut de coupon invalide.')
  if (!entries.some((entry) => entry.id === id)) {
    throw new Error('Coupon introuvable.')
  }
  return entries.map((entry) => entry.id === id ? { ...entry, status } : entry)
}

export function removeStackEntry(entries: readonly StackEntry[], id: string) {
  return entries.filter((entry) => entry.id !== id)
}

export function summarizeStacks(entries: readonly StackEntry[]): StackSummary {
  const pending = entries.filter((entry) => entry.status === 'pending')
  const validated = entries.filter((entry) => entry.status === 'validated')
  const lost = entries.filter((entry) => entry.status === 'lost')
  const settledCount = validated.length + lost.length
  const validatedReturn = validated.reduce((total, entry) => total + entry.stake * entry.odds, 0)
  const settledStake = [...validated, ...lost]
    .reduce((total, entry) => total + entry.stake, 0)

  return {
    totalStake: entries.reduce((total, entry) => total + entry.stake, 0),
    pendingStake: pending.reduce((total, entry) => total + entry.stake, 0),
    validatedReturn,
    settledNet: validatedReturn - settledStake,
    pendingCount: pending.length,
    validatedCount: validated.length,
    lostCount: lost.length,
    winRate: settledCount === 0 ? null : validated.length / settledCount,
  }
}
