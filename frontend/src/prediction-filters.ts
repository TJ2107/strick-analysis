export interface PredictionMatch {
  bet?: string
}

export interface PredictionFilterOption {
  value: string
  label: string
  count: number
}

function predictionKey(bet?: string): string {
  return bet?.trim().toLocaleLowerCase('fr') || 'sans pronostic'
}

function predictionLabel(bet?: string): string {
  const label = bet?.trim()
  if (!label) return 'Sans pronostic'
  return predictionKey(label) === 'no bet' ? 'No Bet' : label
}

export function matchesPrediction(match: PredictionMatch, selected: string): boolean {
  return selected === 'all' || predictionKey(match.bet) === selected
}

export function getPredictionFilterOptions(
  availableMatches: readonly PredictionMatch[],
  matchingMatches: readonly PredictionMatch[] = availableMatches,
): PredictionFilterOption[] {
  const labels = new Map<string, string>()
  const counts = new Map<string, number>()

  for (const match of availableMatches) {
    const key = predictionKey(match.bet)
    if (!labels.has(key)) labels.set(key, predictionLabel(match.bet))
  }

  for (const match of matchingMatches) {
    const key = predictionKey(match.bet)
    counts.set(key, (counts.get(key) ?? 0) + 1)
  }

  return [...labels.entries()]
    .map(([value, label]) => ({ value, label, count: counts.get(value) ?? 0 }))
    .sort((first, second) => {
      if (first.value === 'no bet') return -1
      if (second.value === 'no bet') return 1
      return first.label.localeCompare(second.label, 'fr')
    })
}
