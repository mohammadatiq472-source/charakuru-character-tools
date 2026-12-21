// F02 v2.2 Runtime Verification & Blender Ground-Truth Parity Gate (< 0.5 mm!)
// Verifies canonical UV, 52 bones, 40 morph targets, 22-vert neck ring, twist invariance, and 12-pose parity.
import assert from 'node:assert/strict'
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const OUT = path.dirname(fileURLToPath(import.meta.url))
const REPO = process.env.REPO11KP_DIR
  || [path.resolve(OUT, '../..'), path.resolve(OUT, '../Repo11KP')].find(p => existsSync(path.join(p, 'node_modules/three')))
  || path.resolve(OUT, '../..')

const THREE = await import(pathToFileURL(path.join(REPO, 'node_modules/three/build/three.module.js')).href)
const { GLTFLoader } = await import(pathToFileURL(path.join(REPO, 'node_modules/three/examples/jsm/loaders/GLTFLoader.js')).href)
const { createFoldDriverV21 } = await import(pathToFileURL(path.join(OUT, 'driver_v2_2.mjs')).href)

const bytes = readFileSync(path.join(OUT, 'Body12_v2_2.glb'))
const hash = createHash('sha256').update(bytes).digest('hex')
const json = JSON.parse(bytes.subarray(20, 20 + bytes.readUInt32LE(12)))
assert.equal(json.meshes.length, 1)
assert.equal(json.skins[0].joints.length, 52)
assert(!json.images && !json.animations)

const { scene } = await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), '')
const body = scene.getObjectByName('Body12')
assert(body && body.isSkinnedMesh)
const bones = body.skeleton.bones
assert.equal(bones.length, 52)
assert.equal(body.skeleton.getBoneByName('neck').parent.name, 'upperChest')
const g = body.geometry
assert(g.attributes.uv && g.attributes._fold)
assert.equal(body.morphTargetInfluences.length, 40)

for (let i = 0; i < g.attributes.uv.count; i++) {
  const u = g.attributes.uv.getX(i), v = g.attributes.uv.getY(i)
  assert(Number.isFinite(u) && Number.isFinite(v) && u >= 0 && u <= 1 && v >= 0 && v <= 1)
}
const neck = JSON.parse(readFileSync(path.join(OUT, 'neck_v2_2.json'), 'utf8'))
assert.equal(neck.glbSha256, hash)
assert.equal(neck.center[0], 0)
assert.equal(neck.ring.length, 22)
for (const { indices, point } of neck.ring) {
  for (const i of indices) {
    assert(new THREE.Vector3().fromBufferAttribute(g.attributes.position, i).distanceTo(new THREE.Vector3(...point)) < 1e-5)
  }
}
for (let i = 0; i < g.attributes.position.count; i++) {
  let sum = 0
  for (let j = 0; j < 4; j++) sum += g.attributes.skinWeight.getComponent(i, j)
  assert(Math.abs(sum - 1) < 1e-4)
}

const restLocal = bones.map(b => b.quaternion.clone())
const driver = createFoldDriverV21(THREE, body)
const gt = JSON.parse(readFileSync(path.join(OUT, 'parity_gt_v2_2.json'), 'utf8'))
const gtBin = readFileSync(path.join(OUT, 'parity_gt_v2_2.bin'))
assert.equal(gt.glbSha256, hash)

const results = []
console.log('=== THREE.JS vs BLENDER GROUND TRUTH (Body12_v2_2.glb, 40 targets, canonical UV) ===')
for (const pose of gt.poses) {
  for (let i = 0; i < 52; i++) bones[i].quaternion.fromArray(pose.quats[i])
  driver.update(5)
  scene.updateMatrixWorld(true)
  const ref = new Float32Array(gtBin.buffer, gtBin.byteOffset + pose.byteOffset, pose.verts * 3)
  let maxErrMm = 0
  const p95List = []
  const p = new THREE.Vector3()
  for (let i = 0; i < pose.verts; i++) {
    body.getVertexPosition(i, p)
    p.applyMatrix4(body.matrixWorld)
    const dMm = Math.hypot(p.x - ref[i * 3], p.y - ref[i * 3 + 1], p.z - ref[i * 3 + 2]) * 1000
    assert(Number.isFinite(dMm))
    if (dMm > maxErrMm) maxErrMm = dMm
    if (i % 8 === 0) p95List.push(dMm)
  }
  p95List.sort((a, b) => a - b)
  const p95Mm = p95List[Math.floor(p95List.length * 0.95)]
  console.log(`${pose.name.padEnd(14)} max=${maxErrMm.toFixed(4)}mm  p95=${p95Mm.toFixed(4)}mm`)
  results.push({ name: pose.name, max_mm: Number(maxErrMm.toFixed(4)), p95_mm: Number(p95Mm.toFixed(4)) })
}
for (const r of results) assert(r.max_mm < 0.5, `Parity >= 0.5mm in ${r.name}: ${r.max_mm}`)

const ep = gt.poses.find(p => p.name === 'elbow_L_95')
const [idx, , rArr] = body.userData.foldV21.elbows[0]
const R = new THREE.Quaternion().fromArray(rArr)
for (const twistDeg of [0, -60, 60]) {
  for (let i = 0; i < 52; i++) bones[i].quaternion.fromArray(ep.quats[i])
  const bend = R.clone().multiply(restLocal[idx].clone().invert()).multiply(new THREE.Quaternion().fromArray(ep.quats[idx])).multiply(R.clone().invert())
  const twist = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), twistDeg * Math.PI / 180)
  bones[idx].quaternion.copy(restLocal[idx].clone().multiply(R.clone().invert()).multiply(bend).multiply(twist).multiply(R))
  driver.update(5)
  assert(body.morphTargetInfluences[body.morphTargetDictionary['Elbow_L_95']] > 0.98)
}
console.log('PASS forearm twist invariance (±60° on Elbow_L_95)')

writeFileSync(path.join(OUT, 'audit_v2_2_runtime.json'), JSON.stringify({
  glb: 'Body12_v2_2.glb',
  sha256: hash,
  bytes: bytes.length,
  bones: 52,
  neck_ring_verts: neck.ring.length,
  verts_uv_split: g.attributes.position.count,
  indices: g.index.count,
  targets: 40,
  twist_invariance_60deg: 'PASS',
  parity_poses: results,
}, null, 2))
console.log('PASS verify_v2_2.mjs | ALL 12 POSES < 0.5mm! sha256=' + hash)
