// Run from any directory with the repository dependencies installed.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { createFoldDriver } from './driver.mjs'

const EXPECTED_HASH = '37cab059079c25a1c614057b836079a06c5b3a9feb5c41a366786982cd956dee'
const EXPECTED_TARGETS = [
  'Hip_L_48', 'Hip_L_75', 'Hip_L_95',
  'Hip_R_48', 'Hip_R_75', 'Hip_R_95',
  'HipExt_L_20', 'HipExt_L_32',
  'HipExt_R_20', 'HipExt_R_32',
  'Knee_L_35', 'Knee_L_72', 'Knee_L_95', 'Knee_L_112',
  'Knee_R_35', 'Knee_R_72', 'Knee_R_95', 'Knee_R_112',
  'Elbow_L_66', 'Elbow_L_95', 'Elbow_L_119',
  'Elbow_R_66', 'Elbow_R_95', 'Elbow_R_119',
  'Shoulder_L_0', 'Shoulder_L_1', 'Shoulder_L_2', 'Shoulder_L_3', 'Shoulder_L_4', 'Shoulder_L_5',
  'Shoulder_R_0', 'Shoulder_R_1', 'Shoulder_R_2', 'Shoulder_R_3', 'Shoulder_R_4', 'Shoulder_R_5',
  'Ankle_L_Dorsi25', 'Ankle_L_Plantar35',
  'Ankle_R_Dorsi25', 'Ankle_R_Plantar35',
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
assert.equal(g.attributes.uv.count, 23456)
assert.equal(g.attributes._fold.count, 23456)
assert.equal(g.index.count, 116136)
assert.equal(body.morphTargetInfluences.length, 40)
assert.deepEqual(json.meshes[0].extras.targetNames, EXPECTED_TARGETS)
const neck = JSON.parse(readFileSync(new URL('./neck.json', import.meta.url), 'utf8'))
assert.equal(neck.glbSha256, hash)
assert.equal(neck.ring.length, 22)
assert.equal(neck.center[0], 0)
for (const { indices, point } of neck.ring) {
  for (const i of indices) {
    const v = new THREE.Vector3().fromBufferAttribute(g.attributes.position, i)
    assert(v.distanceTo(new THREE.Vector3(...point)) < 1e-5)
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
    assert(Math.abs(sum - 1) < 1e-4)
  }
}

const Q = a => new THREE.Quaternion().fromArray(a)
const rad = Math.PI / 180

// Elbow flexion & forearm twist invariance check (±60° on Elbow_L_95)
{
  const [idx, , rArr] = body.userData.foldV21.elbows[0]
  const R = Q(rArr)
  for (const twistDeg of [0, -60, 60]) {
    reset()
    const bend = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -95 * rad)
    const twist = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), twistDeg * rad)
    bones[idx].quaternion.copy(restQuats[idx].clone().multiply(R.clone().invert()).multiply(bend).multiply(twist).multiply(R))
    driver.update(5)
    assert(body.morphTargetInfluences[targetIndex['Elbow_L_95']] > 0.98, `Elbow_L_95 failed at twist=${twistDeg}`)
  }
}

// Hip extension 32° check
{
  const [idx, , rArr] = body.userData.foldV21.hips[0]
  const R = Q(rArr)
  reset()
  const ext = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), 32 * rad)
  bones[idx].quaternion.copy(restQuats[idx].clone().multiply(R.clone().invert()).multiply(ext).multiply(R))
  driver.update(5)
  assert(body.morphTargetInfluences[targetIndex['HipExt_L_32']] > 0.98, 'HipExt_L_32 failed')
}

// Knee flexion 95° check
{
  const [idx, , rArr] = body.userData.foldV21.knees[0]
  const R = Q(rArr)
  reset()
  const bend = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), 95 * rad)
  bones[idx].quaternion.copy(restQuats[idx].clone().multiply(R.clone().invert()).multiply(bend).multiply(R))
  driver.update(5)
  assert(body.morphTargetInfluences[targetIndex['Knee_L_95']] > 0.98, 'Knee_L_95 failed')
}

// Ankle dorsiflexion 25° & plantarflexion 35° check
{
  const [idx, , rArr] = body.userData.foldV21.ankles[0]
  const R = Q(rArr)
  reset()
  const dorsi = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), -25 * rad)
  bones[idx].quaternion.copy(restQuats[idx].clone().multiply(R.clone().invert()).multiply(dorsi).multiply(R))
  driver.update(5)
  assert(body.morphTargetInfluences[targetIndex['Ankle_L_Dorsi25']] > 0.98, 'Ankle_L_Dorsi25 failed')

  reset()
  const plantar = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), 35 * rad)
  bones[idx].quaternion.copy(restQuats[idx].clone().multiply(R.clone().invert()).multiply(plantar).multiply(R))
  driver.update(5)
  assert(body.morphTargetInfluences[targetIndex['Ankle_L_Plantar35']] > 0.98, 'Ankle_L_Plantar35 failed')
}

console.log('PASS Body12 v2.1 GLB • 52 bones, UV, 40 Dual-Armature+CS targets, shoulder/elbow/hipExt/knee/ankle', hash)
