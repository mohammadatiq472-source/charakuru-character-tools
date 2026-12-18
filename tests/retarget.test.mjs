import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import { createRetargeter } from '../motion/retarget.mjs'

const quat = (axis, angle) => new T.Quaternion().setFromAxisAngle(axis, angle)
const X = new T.Vector3(1, 0, 0)
const Y = new T.Vector3(0, 1, 0)
const Z = new T.Vector3(0, 0, 1)

function chain(restLocals) {
  const bones = restLocals.map((quaternion, index) => {
    const bone = new T.Bone()
    bone.name = `bone${index}`
    bone.quaternion.copy(quaternion)
    bone.position.set(0, index === 0 ? 0 : 1, 0)
    return bone
  })
  for (let index = 1; index < bones.length; index++) bones[0 === index ? 0 : index - 1].add(bones[index])
  bones[0].updateMatrixWorld(true)
  return bones
}

const worldAngle = (bone, axis) => {
  const world = bone.getWorldQuaternion(new T.Quaternion())
  return 2 * Math.atan2(world[axis], world.w)
}

test('rest calibration cancels different rest world orientations', () => {
  const [sourceRoot, sourceChild] = chain([new T.Quaternion(), new T.Quaternion()])
  const [targetRoot, targetChild] = chain([quat(Z, Math.PI / 2), quat(X, Math.PI / 4)])
  const retargeter = createRetargeter({ root: sourceRoot, child: sourceChild }, { root: targetRoot, child: targetChild })
  const targetRest = targetChild.getWorldQuaternion(new T.Quaternion())
  retargeter.update()
  assert.ok(targetChild.getWorldQuaternion(new T.Quaternion()).angleTo(targetRest) < 1e-9)
})

test('source world delta transfers across different bone axes', () => {
  const [sourceRoot, sourceChild] = chain([new T.Quaternion(), new T.Quaternion()])
  const [targetRoot, targetChild] = chain([quat(Z, Math.PI / 2), quat(X, Math.PI / 4)])
  const retargeter = createRetargeter({ root: sourceRoot, child: sourceChild }, { root: targetRoot, child: targetChild })
  const delta = quat(Y, 0.6)
  sourceChild.quaternion.copy(delta)
  sourceRoot.updateMatrixWorld(true)
  const expected = targetChild.getWorldQuaternion(new T.Quaternion()).premultiply(delta)
  retargeter.update()
  assert.ok(targetChild.getWorldQuaternion(new T.Quaternion()).angleTo(expected) < 1e-9)
})

test('parent rotation propagates to children in hierarchy order', () => {
  const [sourceRoot, sourceChild] = chain([new T.Quaternion(), new T.Quaternion()])
  const [targetRoot, targetChild] = chain([quat(Z, Math.PI / 2), new T.Quaternion()])
  const retargeter = createRetargeter({ child: sourceChild, root: sourceRoot }, { child: targetChild, root: targetRoot })
  const delta = quat(X, 0.4)
  sourceRoot.quaternion.copy(delta)
  sourceRoot.updateMatrixWorld(true)
  const expectedChild = targetChild.getWorldQuaternion(new T.Quaternion()).premultiply(delta)
  const expectedRoot = targetRoot.getWorldQuaternion(new T.Quaternion()).premultiply(delta)
  retargeter.update()
  assert.ok(targetRoot.getWorldQuaternion(new T.Quaternion()).angleTo(expectedRoot) < 1e-9)
  assert.ok(targetChild.getWorldQuaternion(new T.Quaternion()).angleTo(expectedChild) < 1e-9)
})

test('rotation only: target positions and scales stay untouched', () => {
  const [sourceRoot] = chain([new T.Quaternion()])
  const [targetRoot] = chain([new T.Quaternion()])
  targetRoot.position.set(3, -2, 7)
  targetRoot.scale.set(2, 2, 2)
  const retargeter = createRetargeter({ root: sourceRoot }, { root: targetRoot })
  sourceRoot.position.set(9, 9, 9)
  sourceRoot.quaternion.copy(quat(Y, 1.2))
  sourceRoot.updateMatrixWorld(true)
  retargeter.update()
  assert.deepEqual(targetRoot.position.toArray(), [3, -2, 7])
  assert.deepEqual(targetRoot.scale.toArray(), [2, 2, 2])
  assert.ok(Math.abs(worldAngle(targetRoot, 'y') - 1.2) < 1e-9)
})

test('partial mapping skips missing keys and preserves unmapped bones', () => {
  const [sourceRoot, sourceChild] = chain([new T.Quaternion(), new T.Quaternion()])
  const [targetRoot, targetChild] = chain([new T.Quaternion(), quat(Z, 0.3)])
  const restChild = targetChild.quaternion.clone()
  const retargeter = createRetargeter({ root: sourceRoot, child: sourceChild, extra: sourceChild.clone() }, { root: targetRoot })
  sourceChild.quaternion.copy(quat(X, 0.9))
  sourceRoot.updateMatrixWorld(true)
  retargeter.update()
  assert.ok(targetChild.quaternion.angleTo(restChild) < 1e-6)
  sourceChild.quaternion.identity()
  sourceRoot.updateMatrixWorld(true)
  const retargeter2 = createRetargeter({ root: sourceRoot }, { root: targetRoot, child: targetChild })
  sourceRoot.quaternion.copy(quat(Y, 0.5))
  sourceRoot.updateMatrixWorld(true)
  retargeter2.update()
  assert.ok(Math.abs(worldAngle(targetRoot, 'y') - 0.5) < 1e-9)
  assert.ok(targetChild.quaternion.angleTo(restChild) < 1e-6)
})

test('reset restores captured rest local rotations', () => {
  const [sourceRoot] = chain([new T.Quaternion()])
  const [targetRoot] = chain([quat(Z, 0.7)])
  const rest = targetRoot.quaternion.clone()
  const retargeter = createRetargeter({ root: sourceRoot }, { root: targetRoot })
  sourceRoot.quaternion.copy(quat(X, 1))
  sourceRoot.updateMatrixWorld(true)
  retargeter.update()
  assert.ok(targetRoot.quaternion.angleTo(rest) > 0.5)
  retargeter.reset()
  assert.ok(targetRoot.quaternion.angleTo(rest) < 1e-12)
})

test('invalid maps are rejected', () => {
  const [bone] = chain([new T.Quaternion()])
  assert.throws(() => createRetargeter({}, { root: bone }), TypeError)
  assert.throws(() => createRetargeter({ root: bone }, {}), TypeError)
  assert.throws(() => createRetargeter({ root: new T.Object3D() }, { root: bone }), TypeError)
  assert.throws(() => createRetargeter({ a: bone, b: bone }, { a: bone }), TypeError)
  assert.throws(() => createRetargeter({ only: bone }, { other: bone.clone() }), TypeError)
  assert.throws(() => createRetargeter(null, { root: bone }), TypeError)
  assert.throws(() => createRetargeter([bone], { root: bone }), TypeError)
})
