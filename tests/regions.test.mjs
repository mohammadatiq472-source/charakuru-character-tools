import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import {contactRegions, createHairContact} from '../long-hair-contact/index.mjs'

function mesh(regions, union = [[0, 3]]) {
  const geometry = new T.BufferGeometry()
  geometry.setAttribute('position', new T.Float32BufferAttribute([
    0,0,0, 1,0,0, 0,1,0, 1,1,0, 2,0,0,
  ], 3))
  geometry.setIndex([0, 1, 2, 1, 3, 2, 1, 4, 3])
  const object = new T.Mesh(geometry)
  object.userData.charakuruOverGarmentTriangleRuns = union
  object.userData.charakuruContactRegions = regions
  return object
}

test('reads disjoint named regions and reports shared boundary vertices', () => {
  const result = contactRegions(mesh({
    braid: [[0, 1]],
    shoulder: [[1, 1]],
    rear: [[2, 1]],
  }))
  assert.equal(result.groups.get('braid').triangles.length, 3)
  assert.equal(result.groups.get('shoulder').triangles.length, 3)
  assert.equal(result.groups.get('rear').triangles.length, 3)
  assert.deepEqual([...result.shared], [1, 2, 3])
  assert.equal(result.triangles.length, 9)
})

test('rejects region overlap and a union mismatch', () => {
  assert.throws(() => contactRegions(mesh({
    braid: [[0, 1]],
    shoulder: [[0, 1]],
    rear: [[2, 1]],
  })), /Overlapping regions/)
  assert.throws(() => contactRegions(mesh({
    braid: [[0, 1]],
    shoulder: [[1, 1]],
  }, [[0, 3]])), /Region union differs/)
})

test('rejects malformed metadata, bad indices and nonindexed primitives', () => {
  for (const runs of [[], [[false, 1]], [[0, 0]], [[0, 4]], [[0, 1.2]], [[1, 1], [0, 1]]]) {
    assert.throws(() => contactRegions(mesh({lock: runs})))
  }
  assert.throws(() => contactRegions(mesh({' ': [[0, 3]]})))
  const m = mesh({lock: [[0, 3]]})
  m.geometry.index.array[0] = 9
  assert.throws(() => contactRegions(m), /vertex index/)
  m.geometry.setIndex(null)
  assert.throws(() => contactRegions(m), /indexed/)
})

test('a custom front constraint can pin seams and leave other regions intact', () => {
  const m = mesh({tip: [[0, 1]], roots: [[1, 2]]})
  m.name = 'test'
  m.geometry.computeVertexNormals()
  const root = new T.Scene()
  root.add(m)
  root.updateMatrixWorld(true)
  const {groups, shared} = contactRegions(m)
  const pinned = new Set(shared)
  const front = {
    closest: () => false,
    constrain(state, correction) {
      correction.fill(0)
      for (const id of groups.get('tip').vertices) {
        if (!pinned.has(id)) correction[3 * id + 2] = 0.003
      }
    },
  }
  const solver = createHairContact([m], {closest: () => false},
    {front, triangleContacts: false, layerWeight: () => 0})
  try {
    solver.step(1 / 60)
    const [{before, after}] = solver.samples()
    assert.ok(Math.abs(after[2] - before[2] - 0.003) < 1e-7)
    assert.deepEqual(after.slice(3), before.slice(3))
    assert.equal(m.visible, false)
    solver.setEnabled(false)
    assert.equal(m.visible, true)
    solver.setEnabled(true)
    assert.equal(m.visible, false)
  } finally {
    solver.dispose()
  }
  assert.equal(m.visible, true)
  assert.equal(root.children.length, 1)
})
