import test from 'node:test'
import assert from 'node:assert/strict'
import {
  compareSkirtMotion,
  measureSkirtMotion,
} from '../skirt-diagnostics/motion.mjs'

const regions = {
  hem: [0, 1, 2],
  side: [3],
}

function positions(...vertices) {
  return new Float32Array(vertices.flat())
}

function assertStats(actual, expected) {
  assert.equal(actual.count, expected.count)
  assert.equal(actual.peakVertex, expected.peakVertex)
  for (const key of ['medianMm', 'p95Mm', 'maxMm']) {
    assert.ok(
      Math.abs(actual[key] - expected[key]) < 1e-5,
      `${key}: expected ${expected[key]}, received ${actual[key]}`,
    )
  }
}

test('reports per-region displacement statistics and the peak vertex', () => {
  const rest = positions([0, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0])
  const pose = positions([0, 0.001, 0], [1, 0.003, 0], [2, 0, 0], [3, 0, 0.004])

  const result = measureSkirtMotion(rest, pose, regions)

  assertStats(result.hem, {
    count: 3,
    medianMm: 1,
    p95Mm: 2.8,
    maxMm: 3,
    peakVertex: 1,
  })
  assertStats(result.side, {
    count: 1,
    medianMm: 4,
    p95Mm: 4,
    maxMm: 4,
    peakVertex: 3,
  })
  assert.equal(Object.is(result.pose, pose), false)
})

test('measures the displacement vector in three dimensions', () => {
  const rest = positions([0, 0, 0], [0, 0, 0])
  const pose = positions([0.003, 0.004, 0], [0, 0, -0.012])

  const result = measureSkirtMotion(rest, pose, {
    left: [0],
    right: [1],
  })

  assert.ok(Math.abs(result.left.medianMm - 5) < 1e-5)
  assert.ok(Math.abs(result.left.p95Mm - 5) < 1e-5)
  assert.ok(Math.abs(result.left.maxMm - 5) < 1e-5)
  assert.ok(Math.abs(result.right.medianMm - 12) < 1e-5)
  assert.equal(result.right.peakVertex, 1)
})

test('compare returns motion, rest drift and same-pose drift', () => {
  const baselineRest = positions([0, 0, 0], [0, 0, 0])
  const baselinePose = positions([0, 0.002, 0], [0, 0, 0])
  const candidateRest = positions([0, 0, 0.001], [0, 0, 0])
  const candidatePose = positions([0, 0.003, 0.001], [0, 0, 0])

  const result = compareSkirtMotion(
    baselineRest,
    baselinePose,
    candidateRest,
    candidatePose,
    { top: [0], bottom: [1] },
  )

  assertStats(result.baseline.top, {
    count: 1,
    medianMm: 2,
    p95Mm: 2,
    maxMm: 2,
    peakVertex: 0,
  })
  assertStats(result.candidate.top, {
    count: 1,
    medianMm: 3,
    p95Mm: 3,
    maxMm: 3,
    peakVertex: 0,
  })
  assert.ok(Math.abs(result.restDrift.top.maxMm - 1) < 1e-5)
  assert.ok(Math.abs(result.poseDrift.top.maxMm - Math.SQRT2) < 1e-5)
  assert.equal(result.restDrift.bottom.maxMm, 0)
  assert.equal(result.poseDrift.bottom.maxMm, 0)
})

test('same-pose drift exposes an apparent motion change caused by a static offset', () => {
  const rest = positions([0, 0, 0], [0, 0, 0])
  const pose = positions([0, 0.004, 0], [0, 0.01, 0])
  const shiftedPose = positions([0.004, 0.004, 0], [0.004, 0.01, 0])

  const result = compareSkirtMotion(rest, pose, rest, shiftedPose, { all: [0, 1] })

  assert.ok(Math.abs(result.baseline.all.p95Mm - 9.7) < 1e-5)
  const low = Math.hypot(4, 4)
  const high = Math.hypot(4, 10)
  const candidateP95 = low + (high - low) * 0.95
  assert.ok(Math.abs(result.candidate.all.p95Mm - candidateP95) < 1e-5)
  assert.ok(
    result.candidate.all.p95Mm > result.baseline.all.p95Mm,
    'absolute displacement alone makes the shifted version look larger',
  )
  assert.equal(result.restDrift.all.maxMm, 0)
  assert.ok(result.poseDrift.all.p95Mm > 4)
  assert.ok(result.poseDrift.all.maxMm > 4)
})

test('accepts arbitrary array-like coordinate buffers without mutating them', () => {
  const rest = {0: 0, 1: 0, 2: 0, length: 3}
  const pose = {0: 0, 1: 0.001, 2: 0, length: 3}

  const result = measureSkirtMotion(rest, pose, {hem: [0]})

  assert.equal(result.hem.maxMm, 1)
  assert.deepEqual(rest, {0: 0, 1: 0, 2: 0, length: 3})
  assert.deepEqual(pose, {0: 0, 1: 0.001, 2: 0, length: 3})
})

test('rejects malformed buffers and regions', () => {
  const rest = positions([0, 0, 0], [1, 0, 0])
  const pose = positions([0, 0, 0], [1, 0, 0])

  assert.throws(() => measureSkirtMotion(null, pose, {a: [0]}), TypeError)
  assert.throws(() => measureSkirtMotion(rest, [0, 0, 0], {a: [0]}), RangeError)
  assert.throws(
    () => measureSkirtMotion([0, 0], [0, 0], {a: [0]}),
    RangeError,
  )
  assert.throws(
    () => measureSkirtMotion([0, 0, 0], [0, 0, Number.NaN], {a: [0]}),
    /non-finite/,
  )
  assert.throws(() => measureSkirtMotion(rest, pose, null), TypeError)
  assert.throws(() => measureSkirtMotion(rest, pose, []), TypeError)
  assert.throws(() => measureSkirtMotion(rest, pose, {}), RangeError)
  assert.throws(() => measureSkirtMotion(rest, pose, {a: []}), RangeError)
  assert.throws(() => measureSkirtMotion(rest, pose, {a: [0, 0]}), /duplicate/)
  assert.throws(() => measureSkirtMotion(rest, pose, {a: [-1]}), RangeError)
  assert.throws(() => measureSkirtMotion(rest, pose, {a: [2]}), RangeError)
  assert.throws(() => measureSkirtMotion(rest, pose, {a: [0.5]}), RangeError)
  assert.throws(
    () => compareSkirtMotion(rest, pose, rest, [0, 0, 0], {a: [0]}),
    RangeError,
  )
})
