// Run from any directory with the repository dependencies installed.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { createFoldDriver } from './driver.mjs'

const EXPECTED_HASH = 'b295cb89de03e89360728d1e3d34c52c3b2f695fd3dc043298bd108f1aa4a92a'
const EXPECTED_TARGETS = [
  ...['L', 'R'].flatMap(s => Array.from({ length: 6 }, (_, i) => `Shoulder_${s}_${i}`)),
  ...['L', 'R'].flatMap(s => [48, 75, 95].map(a => `Hip_${s}_${a}`)),
  ...['L', 'R'].flatMap(s => [35, 72, 112].map(a => `Knee_${s}_${a}`)),
  ...['L', 'R'].flatMap(s => [66, 95, 119].map(a => `Elbow_${s}_${a}`)),
  ...['L', 'R'].flatMap(s => [20, 32].map(a => `HipExt_${s}_${a}`)),
]

const bytes = readFileSync(new URL('./Body12.glb', import.meta.url))
const hash = createHash('sha256').update(bytes).digest('hex')
assert.equal(hash, EXPECTED_HASH)
const json = JSON.parse(bytes.subarray(20, 20 + bytes.readUInt32LE(12)))
assert.equal(json.meshes.length, 1)
assert(!json.images && !json.animations && !json.buffers.some(b => b.uri))
const { scene } = await new GLTFLoader().parseAsync(
  bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
  ''
)
const body = scene.getObjectByName('Body12')
assert(body.isSkinnedMesh)
const bones = body.skeleton.bones
assert.equal(bones.length, 52)
assert(!bones.some(b => /head|eye|hair|skirt/i.test(b.name)))
assert.equal(body.skeleton.getBoneByName('neck').parent.name, 'upperChest')
const g = body.geometry
assert.equal(g.attributes.uv.count, 17018)
assert.equal(g.attributes._fold.count, 17018)
assert.equal(g.index.count, 82968)
assert.equal(body.morphTargetInfluences.length, 34)
assert.deepEqual(json.meshes[0].extras.targetNames, EXPECTED_TARGETS)
const neck = JSON.parse(readFileSync(new URL('./neck.json', import.meta.url), 'utf8'))
assert.equal(neck.glbSha256, hash)
assert.equal(neck.ring.length, 74)
for (const { indices, point } of neck.ring) {
  for (const i of indices) {
    const v = new THREE.Vector3().fromBufferAttribute(g.attributes.position, i)
    assert(v.distanceTo(new THREE.Vector3(...point)) < 1e-6)
  }
}

const driver = createFoldDriver(THREE, body)
const hand = body.skeleton.getBoneByName('handL')
scene.updateMatrixWorld(true)
const rest = hand.getWorldPosition(new THREE.Vector3())
const restQuats = bones.map(b => b.quaternion.clone())
const reset = () => bones.forEach((b, i) => b.quaternion.copy(restQuats[i]))
const targetIndex = Object.fromEntries(EXPECTED_TARGETS.map((n, i) => [n, i]))

for (const angle of [-65, 30, 55]) {
  reset()
  driver.pose([angle, 10, -42, 15])
  driver.update(5)
  scene.updateMatrixWorld(true)
  assert(rest.distanceTo(hand.getWorldPosition(new THREE.Vector3())) > 0.1)
  assert(body.morphTargetInfluences.every(Number.isFinite))
  const p = new THREE.Vector3()
  for (let i = 0; i < g.attributes.position.count; i++) {
    body.getVertexPosition(i, p)
    assert(Number.isFinite(p.lengthSq()))
    let sum = 0
    for (let j = 0; j < 4; j++) {
      const index = g.attributes.skinIndex.getComponent(i, j)
      assert(index >= 0 && index < bones.length)
      sum += g.attributes.skinWeight.getComponent(i, j)
    }
    assert(Math.abs(sum - 1) < 1e-5)
  }
}

// Elbow flexion & forearm twist invariance check
const Q = a => new THREE.Quaternion().fromArray(a)
const rad = Math.PI / 180
{
  const [idx, l, r] = body.userData.fold10M.elbows[0]
  const elbowBone = bones[idx]
  for (const twistDeg of [0, -60, 60]) {
    reset()
    const bend = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -95 * rad)
    const twist = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), twistDeg * rad)
    elbowBone.quaternion.copy(Q(l)).multiply(Q(r).invert()).multiply(bend).multiply(Q(r)).multiply(twist)
    driver.update(5)
    assert(body.morphTargetInfluences[targetIndex['Elbow_L_95']] > 0.98, `Elbow_L_95 failed at twist=${twistDeg}`)
  }
}

// Hip extension check
{
  const [idx, l, r] = body.userData.fold10M.legs[0]
  const legBone = bones[idx]
  reset()
  const ext = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), 32 * rad)
  legBone.quaternion.copy(Q(l)).multiply(Q(r).invert()).multiply(ext).multiply(Q(r))
  driver.update(5)
  assert(body.morphTargetInfluences[targetIndex['HipExt_L_32']] > 0.98, 'HipExt_L_32 failed')
}

console.log('PASS Body12 GLB • 52 bones, UV, 34 corrective targets, shoulder/elbow/hipExt poses', hash)
