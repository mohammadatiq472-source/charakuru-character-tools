import test from 'node:test'
import assert from 'node:assert/strict'
import {createProjectedClearance} from '../long-hair-contact/projected-clearance.mjs'

const gap = 0.0025
const tolerance = 1e-6

// Independent all-pairs oracle with no grid, cached coefficients or depth pruning.
const point = (p, i) => [p[i], p[i + 1], p[i + 2]]
const minus = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const cross = (a, b) => a[0] * b[1] - a[1] * b[0]

function referenceClearance(garments, q, a, b, c) {
  const hair = [a, b, c].map(i => point(q, i))
  const x0 = Math.min(q[a], q[b], q[c]), x1 = Math.max(q[a], q[b], q[c])
  const y0 = Math.min(q[a + 1], q[b + 1], q[c + 1]), y1 = Math.max(q[a + 1], q[b + 1], q[c + 1])
  let result = 0

  function inside([origin, end, tip], samples, sign) {
    const u = minus(end, origin), v = minus(tip, origin)
    const area = cross(u, v)
    if (Math.abs(area) < 1e-14) return
    for (const sample of samples) {
      const d = minus(sample, origin)
      const s = cross(d, v) / area, t = cross(u, d) / area
      if (s >= -tolerance && t >= -tolerance && s + t <= 1 + tolerance) {
        result = Math.max(result, gap + sign * (s * u[2] + t * v[2] - d[2]))
      }
    }
  }

  for (const {idx, xyz: p} of garments) {
    for (let i = 0; i < idx.length; i += 3) {
      const ia = idx[i] * 3, ib = idx[i + 1] * 3, ic = idx[i + 2] * 3
      if (x1 < Math.min(p[ia], p[ib], p[ic]) || x0 > Math.max(p[ia], p[ib], p[ic]) ||
          y1 < Math.min(p[ia + 1], p[ib + 1], p[ic + 1]) ||
          y0 > Math.max(p[ia + 1], p[ib + 1], p[ic + 1])) continue
      const cloth = [point(p, ia), point(p, ib), point(p, ic)]
      inside(hair, cloth, -1)
      inside(cloth, hair, 1)
      for (let h = 0; h < 3; h++) {
        const u = minus(hair[(h + 1) % 3], hair[h])
        for (let g = 0; g < 3; g++) {
          const v = minus(cloth[(g + 1) % 3], cloth[g])
          const area = cross(u, v)
          if (Math.abs(area) < 1e-14) continue
          const d = minus(cloth[g], hair[h])
          const s = cross(d, v) / area, t = cross(d, u) / area
          if (s >= -tolerance && t >= -tolerance && s <= 1 + tolerance && t <= 1 + tolerance) {
            result = Math.max(result, gap + d[2] + t * v[2] - s * u[2])
          }
        }
      }
    }
  }
  return result
}

function randomNumber(state) {
  state.value = (Math.imul(state.value, 1664525) + 1013904223) >>> 0
  return state.value / 0x100000000
}

function makeGarments(state) {
  const garments = []
  for (let g = 0; g < 4; g++) {
    const xyz = new Float32Array(36 * 3)
    for (let i = 0; i < xyz.length; i += 3) {
      xyz[i] = (randomNumber(state) - 0.5) * 1.8
      xyz[i + 1] = 0.75 + randomNumber(state) * 1.2
      xyz[i + 2] = -0.05 + randomNumber(state) * 0.22
    }
    const idx = new Uint32Array(34 * 3)
    for (let i = 0; i < idx.length; i += 3) {
      idx[i] = Math.floor(randomNumber(state) * 36)
      idx[i + 1] = Math.floor(randomNumber(state) * 36)
      idx[i + 2] = Math.floor(randomNumber(state) * 36)
    }
    garments.push({idx, xyz})
  }
  return garments
}

function makeQuery(state) {
  const q = new Float32Array(9)
  const cx = (randomNumber(state) - 0.5) * 2.4
  const cy = 0.65 + randomNumber(state) * 1.5
  q[0] = cx - randomNumber(state) * 0.12
  q[1] = cy - randomNumber(state) * 0.12
  q[2] = -0.12 + randomNumber(state) * 0.4
  q[3] = cx + randomNumber(state) * 0.18
  q[4] = cy - randomNumber(state) * 0.04
  q[5] = -0.12 + randomNumber(state) * 0.4
  q[6] = cx + randomNumber(state) * 0.05
  q[7] = cy + randomNumber(state) * 0.18
  q[8] = -0.12 + randomNumber(state) * 0.4
  return q
}

test('matches the reference on synthetic random garments and moving queries', () => {
  const state = {value: 0x17a2c901}
  const garments = makeGarments(state)
  // Use the same pairs on two paths: mostly oversized faces and mostly hashed faces.
  const fine = createProjectedClearance(garments)
  const coarse = createProjectedClearance(garments, {cellSize: 0.25})
  for (let frame = 0; frame < 5; frame++) {
    for (let i = 0; i < 900; i++) {
      const q = makeQuery(state)
      const expected = referenceClearance(garments, q, 0, 3, 6)
      const actual = fine.clearance(q, 0, 3, 6)
      assert.ok(Math.abs(coarse.clearance(q, 0, 3, 6) - expected) <= tolerance)
      assert.ok(Math.abs(actual - expected) <= tolerance, `random frame ${frame} query ${i}: expected ${expected}, got ${actual}`)
    }
    for (const garment of garments) {
      for (let i = 0; i < garment.xyz.length; i += 3) {
        garment.xyz[i] += (randomNumber(state) - 0.5) * 0.015
        garment.xyz[i + 1] += (randomNumber(state) - 0.5) * 0.015
        garment.xyz[i + 2] += (randomNumber(state) - 0.5) * 0.01
      }
    }
    fine.update()
    coarse.update()
  }
})

test('handles unbounded coordinates and triangles too large for the cell budget', () => {
  const garments = [{
    idx: new Uint32Array([0, 1, 2, 3, 4, 5]),
    xyz: new Float32Array([
      1000, 1000, 0.40,
      1001, 1000, 0.40,
      1000, 1001, 0.40,
      -500, -500, 0.35,
      -499, -500, 0.35,
      -500, -499, 0.35
    ])
  }]
  const projected = createProjectedClearance(garments, {cellSize: 0.02})
  const queries = [
    new Float32Array([1000.1, 1000.1, 0, 1000.3, 1000.1, 0, 1000.1, 1000.3, 0]),
    new Float32Array([-499.9, -499.9, 0, -499.7, -499.9, 0, -499.9, -499.7, 0]),
    new Float32Array([0, 0, 0, 0.1, 0, 0, 0, 0.1, 0])
  ]
  for (const q of queries) {
    const expected = referenceClearance(garments, q, 0, 3, 6)
    assert.ok(Math.abs(projected.clearance(q, 0, 3, 6) - expected) <= tolerance)
  }
})

test('update observes changed garment positions and custom parameters', () => {
  const garments = [{
    idx: new Uint16Array([0, 1, 2]),
    xyz: new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0])
  }]
  const projected = createProjectedClearance(garments, {gap: 0.01, cellSize: 0.25})
  const q = new Float32Array([0.2, 0.2, -0.02, 0.8, 0.2, -0.02, 0.2, 0.8, -0.02])
  assert.ok(Math.abs(projected.clearance(q, 0, 3, 6) - 0.03) <= tolerance)
  garments[0].xyz[2] = 0.2
  garments[0].xyz[5] = 0.2
  garments[0].xyz[8] = 0.2
  projected.update()
  assert.ok(Math.abs(projected.clearance(q, 0, 3, 6) - 0.23) <= tolerance)
})

test('returns zero for an empty garment set', () => {
  const projected = createProjectedClearance([])
  const q = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0])
  assert.equal(projected.clearance(q, 0, 3, 6), 0)
})

function face(x, y, z, side) {
  return {
    idx: new Uint16Array([0, 1, 2]),
    xyz: new Float32Array([x, y, z, x + side, y, z, x, y + side, z])
  }
}

test('hash collisions, link growth and changing membership preserve all contacts', () => {
  const garments = []
  const solver = createProjectedClearance(garments, {cellSize: 1})
  // Identical low bits force these distant cells into the same bucket.
  for (let i = 0; i < 80; i++) {
    const x = (i - 40) * 1024
    garments.push(face(x, -2, i + 1, 5))
    if (i === 0 || i === 20 || i === 79) solver.update()
  }
  for (let i = 0; i < garments.length; i++) {
    const q = face((i - 40) * 1024 + 1, -1, 0, 0.5).xyz
    assert.equal(solver.clearance(q, 6, 3, 0), gap + (i + 1))
  }
  const q = face(0, -2, 0, 0.25).xyz
  garments.length = 0
  solver.update()
  assert.equal(solver.clearance(q, 0, 3, 6), 0)
  garments.push(face(0, -2, 4, 1))
  solver.update()
  assert.equal(solver.clearance(q, 0, 3, 6), 4 + gap)
  for (let j = 0; j < 9; j += 3) garments[0].xyz[j] += 10
  solver.update()
  assert.equal(solver.clearance(q, 0, 3, 6), 0)
  assert.equal(solver.clearance(face(10, -2, 0, 0.25).xyz, 0, 3, 6), 4 + gap)
})

test('unsafe cell indices and overflowing reciprocals still check projected geometry', () => {
  for (const x of [Math.fround(1e30), Math.fround(-1e30)]) {
    // A vertical projection can still cross the other triangle. At this
    // magnitude x + 1 === x, so a cell loop over a single column would hang.
    const line = face(x, 0, 2, 0.01)
    const wide = face(x - Math.abs(x) / 2, -0.01, 0, Math.abs(x) * 2)
    const solver = createProjectedClearance([line])
    assert.equal(solver.clearance(line.xyz, 0, 3, 6), 0)
    assert.equal(solver.clearance(wide.xyz, 0, 3, 6), 2 + gap)
    const high = face(x - Math.abs(x) / 2, -0.01, 3, Math.abs(x) * 2)
    assert.equal(createProjectedClearance([high]).clearance(line.xyz, 0, 3, 6), 1 + gap)
  }
  const tiny = createProjectedClearance([face(0, 0, 1, 1)], {cellSize: Number.MIN_VALUE})
  assert.equal(tiny.clearance(face(0, 0, 0, 1).xyz, 0, 3, 6), 1 + gap)
})

test('a query spanning the grid checks both ordinary and oversized faces', () => {
  const garments = [face(-8, -8, 2, 50), face(0, 0, 4, 0.01)]
  const projected = createProjectedClearance(garments)
  const q = face(-10, -10, 0, 100).xyz
  assert.equal(projected.clearance(q, 0, 3, 6), 4 + gap)
  assert.equal(projected.clearance(face(1, 1, 0, 0.01).xyz, 0, 3, 6), 2 + gap)
})

test('edge-only overlap, touching corners, degenerate faces and nonconsecutive offsets', () => {
  const garments = [face(0, 0, 1, 2)]
  const solver = createProjectedClearance(garments, {cellSize: 1})
  const q = new Float32Array([
    3, 0.25, 0,  -1, 0.25, 0,  2, 0, 0,  0.25, 0.5, 0,
    4, 0, 0,  3, 1, 0,  0.25, 0.25, 0
  ])
  for (const [a, b, c] of [[0, 3, 9], [6, 12, 15], [18, 18, 18]]) {
    assert.equal(solver.clearance(q, a, b, c), 1 + gap)
  }
  assert.equal(solver.clearance(q, 12, 15, 0), 0)
})

test('barycentric tolerance includes a nearby corner but rejects a separated triangle', () => {
  const solver = createProjectedClearance([face(0, 0, 1, 1)], {gap: 0, cellSize: 0.5})
  assert.equal(solver.clearance(face(0.5, 0.5000005, 0, 0.25).xyz, 0, 3, 6), 1)
  assert.equal(solver.clearance(face(0.5, 0.500005, 0, 0.25).xyz, 0, 3, 6), 0)
})
