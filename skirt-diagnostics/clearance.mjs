// Signed clearance to sphere and capsule proxies in a single world-space frame.
// Each sample represents a spring joint tip with an optional hit radius.
export function measureSkirtClearance(points, colliders, hitRadius = 0) {
  if (!Array.isArray(colliders) || !colliders.length) throw new TypeError('Provide at least one collider')
  if (!points?.length || points.length % 3) throw new RangeError('Expected flat XYZ points')
  const radius = r => {
    if (!Number.isFinite(r) || r < 0) throw new RangeError('Invalid radius')
    return r
  }
  const point = a => {
    if (a?.length !== 3 || !Array.from(a).every(Number.isFinite)) throw new TypeError('Invalid XYZ')
    return a
  }
  radius(hitRadius)
  return colliders.map(({ start, end = start, radius: r }, collider) => {
    const [x, y, z] = point(start)
    const [u, v, w] = point(end)
    const dx = u - x, dy = v - y, dz = w - z
    const length2 = dx * dx + dy * dy + dz * dz
    const margin = radius(r) + hitRadius
    let insideCount = 0, closestPoint = 0, minGap = Infinity
    for (let i = 0; i < points.length; i += 3) {
      const a = points[i] - x, b = points[i + 1] - y, c = points[i + 2] - z
      if (!Number.isFinite(points[i]) || !Number.isFinite(points[i + 1]) ||
          !Number.isFinite(points[i + 2])) throw new TypeError('Non-finite point')
      const projection = length2 ? (a*dx + b*dy + c*dz) / length2 : 0
      const t = Math.min(1, Math.max(0, projection))
      const gap = Math.hypot(a - t*dx, b - t*dy, c - t*dz) - margin
      if (gap < 0) insideCount++
      if (gap < minGap) {
        minGap = gap
        closestPoint = i / 3
      }
    }
    return { collider, insideCount, closestPoint, minGapMm: minGap * 1000 }
  })
}
