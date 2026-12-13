import test from 'node:test'
import assert from 'node:assert/strict'
import { measureSkirtClearance, compareSkirtMotion } from '../skirt-diagnostics/index.mjs'

test('capsule shaft, round ends and a degenerate sphere use the same frame', () => {
  const points = new Float32Array([0.25, 1, 0, 0, 2.5, 0, 0, -1, 0])
  const start = [0, 0, 0], end = [0, 2, 0]
  const shapes = [{start, end, radius: 0.5}, {start, radius: 0.5}, {start, end:start, radius: 0.5}]
  const [shaft, sphere, flat] = measureSkirtClearance(points, shapes)
  assert.deepEqual(shaft, { collider:0, insideCount:1, closestPoint:0, minGapMm:-250 })
  assert.equal(sphere.minGapMm, 500)
  assert.equal(flat.minGapMm, sphere.minGapMm)
  assert.equal(measureSkirtClearance(points, shapes, 0.125)[0].insideCount, 2)
})

test('a moving support loses rear contact while a stable support preserves the front', () => {
  const rest = [0,0,0.25, 0,0,-0.25]
  const moving = [0,0,0.5, 0,0,-0.125]
  const stable = [0,0,0.5, 0,0,-0.25]
  const regions = { front:[0], rear:[1] }
  const r = compareSkirtMotion(rest, moving, rest, stable, regions)
  assert.equal(r.poseDrift.front.maxMm, 0)
  assert.equal(r.restDrift.rear.maxMm, 0)
  assert.equal(r.baseline.rear.maxMm, 125)
  assert.equal(r.candidate.rear.maxMm, 0)
  const rear = rest.slice(3)
  assert.deepEqual(measureSkirtClearance(rear, [
    {start:[0,0,0.125], radius:0.25}, {start:[0,0,0], radius:0.25}
  ]).map(r => r.minGapMm), [125,0])
})

test('rejects invalid probes and malformed collider data', () => {
  const sphere = { start:[0,0,0], radius:1 }
  for (const args of [
    [[1,0], [sphere]], [[1,0,NaN], [sphere]], [[1,0,0], []],
    [[1,0,0], [sphere], -1], [[1,0,0], [{ ...sphere, end:[1,NaN,2] }]],
    [[1,0,0], [{ ...sphere, radius: -1 }]]
  ]) assert.throws(() => measureSkirtClearance(...args))
})
