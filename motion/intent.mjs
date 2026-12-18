// Controlled intents, not natural-language interpretation. Unknown input stays idle.
const clean = s => typeof s === 'string' ? s.normalize('NFKC').trim().toLowerCase() : ''

export function selectMotion(catalog, intent, level = 3, recent = []) {
  const query = clean(intent)
  if (!catalog || !query || !Number.isFinite(level) || level < 1 || level > 5 ||
      !Array.isArray(recent)) return null
  let best = null, score = -Infinity
  for (const [key, item] of Object.entries(catalog)) {
    if (!item || item.enabled === false || !Array.isArray(item.intent)) continue
    const id = item.id ?? key
    if (!clean(id) || ![item.label,...item.intent].some(s => clean(s) === query)) continue
    if (item.avoid?.some?.(s => clean(s) && query.includes(clean(s)))) continue
    const intensity = item.intensity ?? 3
    if (!Number.isFinite(intensity) || intensity < 1 || intensity > 5) continue
    const rank = -Math.abs(intensity-level) - (recent.slice(-3).includes(id) ? 5 : 0)
    if (rank > score) { best = id; score = rank }
  }
  return best
}
