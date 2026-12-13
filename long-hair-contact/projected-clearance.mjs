// Each row holds three (start xyz, outgoing delta xyz) edges and the XY determinant.
// Keep differences in double precision, including for nearly parallel edges.
const STRIDE = 19
const EPS = 1e-6
const LIMIT = 1 + EPS
const MIN_DET = 1e-14

function prepare(rows, i, p, a, b, c) {
  const ax = p[a], ay = p[a + 1], az = p[a + 2]
  const bx = p[b], by = p[b + 1], bz = p[b + 2]
  const cx = p[c], cy = p[c + 1], cz = p[c + 2]
  rows[i] = ax
  rows[i + 1] = ay
  rows[i + 2] = az
  rows[i + 3] = bx - ax
  rows[i + 4] = by - ay
  rows[i + 5] = bz - az
  rows[i + 6] = bx
  rows[i + 7] = by
  rows[i + 8] = bz
  rows[i + 9] = cx - bx
  rows[i + 10] = cy - by
  rows[i + 11] = cz - bz
  rows[i + 12] = cx
  rows[i + 13] = cy
  rows[i + 14] = cz
  rows[i + 15] = ax - cx
  rows[i + 16] = ay - cy
  rows[i + 17] = az - cz
  rows[i + 18] = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
}

// A linear depth difference attains its maximum at an overlap corner.
// Test vertices in both directions, then all projected edge crossings.
function vertices(face, f, points, p, sign, gap, best) {
  const det = face[f + 18]
  if (Math.abs(det) < MIN_DET) return best
  const x = face[f], y = face[f + 1], z = face[f + 2]
  const ux = face[f + 3], uy = face[f + 4], uz = face[f + 5]
  const vx = -face[f + 15], vy = -face[f + 16], vz = -face[f + 17]
  for (let j = p; j < p + 18; j += 6) {
    const dx = points[j] - x, dy = points[j + 1] - y
    const u = (dx * vy - dy * vx) / det
    if (u < -EPS) continue
    const v = (ux * dy - uy * dx) / det
    if (v >= -EPS && u + v <= LIMIT) {
      best = Math.max(best, gap + sign * (z + u * uz + v * vz - points[j + 2]))
    }
  }
  return best
}

function overlap(query, rows, f, gap, best) {
  best = vertices(query, 0, rows, f, -1, gap, best)
  best = vertices(rows, f, query, 0, 1, gap, best)
  for (let i = 0; i < 18; i += 6) {
    const x = query[i], y = query[i + 1], z = query[i + 2]
    const ux = query[i + 3], uy = query[i + 4], uz = query[i + 5]
    for (let j = f; j < f + 18; j += 6) {
      const vx = rows[j + 3], vy = rows[j + 4]
      const det = ux * vy - uy * vx
      if (Math.abs(det) < MIN_DET) continue
      const dx = rows[j] - x, dy = rows[j + 1] - y
      const u = (dx * vy - dy * vx) / det
      if (u < -EPS || u > LIMIT) continue
      const v = (uy * dx - ux * dy) / det
      if (v >= -EPS && v <= LIMIT) {
        best = Math.max(best, gap + rows[j + 2] + v * rows[j + 5] - z - u * uz)
      }
    }
  }
  return best
}

// Hash collisions only add candidates. The exact bounds test rejects unrelated faces.
function hash(x, y, mask) {
  return (Math.imul(x, 73856093) ^ Math.imul(y, 19349663)) & mask
}

// Bound both memory and iteration count. Unsafe cell numbers (including
// overflow from tiny cell sizes) cannot reliably advance by one.
function fits(x0, x1, y0, y1, budget) {
  return (x1 - x0 + 1) * (y1 - y0 + 1) <= budget &&
    x0 >= Number.MIN_SAFE_INTEGER && x1 <= Number.MAX_SAFE_INTEGER &&
    y0 >= Number.MIN_SAFE_INTEGER && y1 <= Number.MAX_SAFE_INTEGER
}

/**
 * Snapshot indexed garments in local XYZ. Call update() after each deformation.
 * clearance(q, a, b, c) returns the nonnegative +Z shift for a query triangle.
 * a, b and c are component offsets (3 * vertex index). Inputs are read-only.
 */
export function createProjectedClearance(garments, {gap = 0.0025, cellSize = 0.02} = {}) {
  if (!Number.isFinite(gap) || gap < 0) throw new RangeError('Invalid gap')
  if (!Number.isFinite(cellSize) || cellSize <= 0) throw new RangeError('Invalid cellSize')
  const scale = 1 / cellSize
  const query = new Float64Array(STRIDE)
  let capacity = 0, count = 0, overflowCount = 0, mask = 0, stamp = 0
  let rows, bounds, seen, overflow, heads, links, faces

  // One-based linked lists. Only capacity growth allocates, never a query.
  function reserve(n) {
    capacity = Math.max(16, n, capacity * 2)
    rows = new Float64Array(capacity * STRIDE)
    bounds = new Float64Array(capacity * 5)
    seen = new Uint32Array(capacity)
    overflow = new Uint32Array(capacity)
    heads = new Uint32Array(2 ** Math.ceil(Math.log2(capacity * 2)))
    mask = heads.length - 1
    links = new Uint32Array(3 * capacity + 1)
    faces = new Uint32Array(links.length)
  }

  function growLinks(required) {
    const size = Math.max(required, links.length * 2)
    const next = new Uint32Array(size), ids = new Uint32Array(size)
    next.set(links)
    ids.set(faces)
    links = next
    faces = ids
  }

  function update() {
    count = 0
    overflowCount = 0
    for (let g = 0; g < garments.length; g++) count += Math.floor(garments[g].idx.length / 3)
    if (!count) return
    if (count > capacity) reserve(count)
    else heads.fill(0)

    let id = 0, node = 0
    for (let g = 0; g < garments.length; g++) {
      const {idx, xyz: p} = garments[g]
      for (let i = 0; i + 2 < idx.length; i += 3, id++) {
        const a = 3 * idx[i], b = 3 * idx[i + 1], c = 3 * idx[i + 2]
        const x0 = Math.min(p[a], p[b], p[c]), x1 = Math.max(p[a], p[b], p[c])
        const y0 = Math.min(p[a + 1], p[b + 1], p[c + 1]), y1 = Math.max(p[a + 1], p[b + 1], p[c + 1])
        const k = id * 5
        bounds[k] = x0
        bounds[k + 1] = x1
        bounds[k + 2] = y0
        bounds[k + 3] = y1
        bounds[k + 4] = Math.max(p[a + 2], p[b + 2], p[c + 2])
        prepare(rows, id * STRIDE, p, a, b, c)

        const left = Math.floor(x0 * scale), right = Math.floor(x1 * scale)
        const bottom = Math.floor(y0 * scale), top = Math.floor(y1 * scale)
        if (!fits(left, right, bottom, top, 64)) {
          overflow[overflowCount++] = id
          continue
        }
        const end = node + (right - left + 1) * (top - bottom + 1)
        if (end >= links.length) growLinks(end + 1)
        for (let y = bottom; y <= top; y++) {
          for (let x = left; x <= right; x++) {
            const bucket = hash(x, y, mask)
            faces[++node] = id
            links[node] = heads[bucket]
            heads[bucket] = node
          }
        }
      }
    }
  }

  function clearance(q, a, b, c) {
    if (!count) return 0
    const x0 = Math.min(q[a], q[b], q[c]), x1 = Math.max(q[a], q[b], q[c])
    const y0 = Math.min(q[a + 1], q[b + 1], q[c + 1]), y1 = Math.max(q[a + 1], q[b + 1], q[c + 1])
    const z0 = Math.min(q[a + 2], q[b + 2], q[c + 2])
    const left = Math.floor(x0 * scale), right = Math.floor(x1 * scale)
    const bottom = Math.floor(y0 * scale), top = Math.floor(y1 * scale)
    const scan = !fits(left, right, bottom, top, 1024)
    prepare(query, 0, q, a, b, c)
    let best = 0

    // An oversized query scans the complete snapshot exactly once. Otherwise
    // the overflow list supplements the grid, including very large garments.
    const n = scan ? count : overflowCount
    for (let i = 0; i < n; i++) {
      const id = scan ? i : overflow[i], k = id * 5
      if (x1 < bounds[k] || x0 > bounds[k + 1] || y1 < bounds[k + 2] ||
          y0 > bounds[k + 3] || z0 + best > bounds[k + 4] + gap) continue
      best = overlap(query, rows, id * STRIDE, gap, best)
    }
    if (scan) return best
    if (++stamp > 0xffffffff) {
      seen.fill(0)
      stamp = 1
    }
    for (let y = bottom; y <= top; y++) {
      for (let x = left; x <= right; x++) {
        for (let j = heads[hash(x, y, mask)]; j; j = links[j]) {
          const id = faces[j], k = id * 5
          if (seen[id] === stamp || x1 < bounds[k] || x0 > bounds[k + 1] ||
              y1 < bounds[k + 2] || y0 > bounds[k + 3] || z0 + best > bounds[k + 4] + gap) continue
          seen[id] = stamp
          best = overlap(query, rows, id * STRIDE, gap, best)
        }
      }
    }
    return best
  }

  update()
  return {update, clearance}
}
