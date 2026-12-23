// Body12 v3.1-Pro (CC0-1.0 VRM 1.0) Self-Contained Verification Gate
// Verifies SHA-256 fingerprints, zero forbidden strings, VRM 1.0 / MToon 1.0 / node_constraint /
// springBone schemas, 66-bone 0° normalized rest pose, 4 embedded PNGs <= 15 MB VRAM,
// 48/48 glTF sparse morphs (POSITION + NORMAL), 12-point neck ring + custom normals,
// 17 anatomical dress-up masks, LOD0/LOD1/LOD2 binary integrity, AND v3.1-Pro bare-shoulder
// topology (2 diagonal deltoid-axilla loops) & centered glenohumeral skinning weights.

import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

if (typeof globalThis.self === 'undefined') globalThis.self = globalThis
if (typeof globalThis.window === 'undefined') globalThis.window = globalThis
if (typeof globalThis.document === 'undefined') {
  globalThis.document = {
    createElementNS: (_ns, tag) => ({
      tagName: tag,
      addEventListener: (ev, cb) => {
        if (ev === 'load') setTimeout(() => cb({ target: {} }), 0)
      },
      removeEventListener: () => {},
      style: {},
    }),
  }
}
if (typeof globalThis.createImageBitmap === 'undefined') {
  globalThis.createImageBitmap = async () => ({ width: 1, height: 1, close: () => {} })
}

const DIR = path.dirname(fileURLToPath(import.meta.url))
const REPO = [
  path.resolve(DIR, '../..'),
  process.cwd(),
].find((p) => existsSync(path.join(p, 'node_modules/three'))) || path.resolve(DIR, '../..')

const THREE = await import(pathToFileURL(path.join(REPO, 'node_modules/three/build/three.module.js')).href)
const { GLTFLoader } = await import(
  pathToFileURL(path.join(REPO, 'node_modules/three/examples/jsm/loaders/GLTFLoader.js')).href
)

function parseGlb(filePath) {
  const bytes = readFileSync(filePath)
  const sha256 = createHash('sha256').update(bytes).digest('hex')
  assert.equal(bytes.readUInt32LE(0), 0x46546c67, `Invalid glTF magic in ${path.basename(filePath)}`)
  assert.equal(bytes.readUInt32LE(4), 2, `Expected glTF 2.0 in ${path.basename(filePath)}`)
  assert.equal(bytes.readUInt32LE(8), bytes.length, `Length mismatch in ${path.basename(filePath)}`)
  const jsonLen = bytes.readUInt32LE(12)
  assert.equal(bytes.readUInt32LE(16), 0x4e4f534a, `Missing JSON chunk in ${path.basename(filePath)}`)
  const jsonText = bytes.subarray(20, 20 + jsonLen).toString('utf8')
  assert(!/claude/i.test(jsonText), `Found forbidden brand string in ${path.basename(filePath)}`)
  const json = JSON.parse(jsonText)
  const binOff = 20 + jsonLen + 8
  const bin = bytes.subarray(binOff)
  return { bytes, sha256, json, bin }
}

function readPngDims(buf) {
  const sig = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])
  assert.equal(Buffer.compare(buf.subarray(0, 8), sig), 0, 'Invalid PNG signature')
  assert.equal(buf.subarray(12, 16).toString('ascii'), 'IHDR', 'Missing PNG IHDR chunk')
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) }
}

function findSkinnedMesh(scene) {
  let found = null
  scene.traverse((o) => {
    if (o.isSkinnedMesh && !found) found = o
  })
  return found
}

const sbom = JSON.parse(readFileSync(path.join(DIR, 'SBOM.json'), 'utf8'))
assert.equal(sbom.source.license, 'CC0-1.0 Universal')

// 1. Verify primary native self-contained VRM 1.0
const vrmPath = path.join(DIR, 'Body12_v3_1_pro.vrm')
const vrm = parseGlb(vrmPath)
assert.equal(vrm.sha256, sbom.deliverables_sha256['Body12_v3_1_pro.vrm'], 'Body12_v3_1_pro.vrm SHA-256 mismatch')

const extsUsed = new Set(vrm.json.extensionsUsed || [])
for (const ext of ['VRMC_vrm', 'VRMC_materials_mtoon', 'VRMC_node_constraint', 'VRMC_springBone']) {
  assert(extsUsed.has(ext), `Missing required VRM 1.0 extension: ${ext}`)
}
const vrmExt = vrm.json.extensions?.VRMC_vrm
assert.equal(vrmExt?.specVersion, '1.0', 'Expected VRMC_vrm specVersion 1.0')
assert.equal(vrmExt?.meta?.version, '3.1-pro', 'Expected VRM meta version 3.1-pro')
const humanBones = vrmExt?.humanoid?.humanBones || {}
assert.equal(Object.keys(humanBones).length, 51, 'Expected 51 VRM 1.0 humanoid bones')
assert(humanBones.head && humanBones.neck && humanBones.hips, 'Missing core humanoid bones')

// Neutral rig naming & 66 joints with 0.000° normalized rest rotations
assert.equal(vrm.json.skins.length, 1)
assert.equal(vrm.json.skins[0].name, 'Charakuru_Rig', 'Expected neutral skin name Charakuru_Rig')
assert.equal(vrm.json.skins[0].joints.length, 66, 'Expected 66 skeleton joints (62 + 4 UpperArm_Bend1/Bend2 helpers)')
assert.equal(vrm.json.nodes[0].name, 'Body12_v3_Pro_Root', 'Expected neutral root node Body12_v3_Pro_Root')
let maxRestRotDeg = 0
for (const nd of vrm.json.nodes) {
  if (nd.rotation) {
    const q = new THREE.Quaternion(...nd.rotation).normalize()
    const deg = (2 * Math.acos(Math.min(1, Math.abs(q.w))) * 180) / Math.PI
    if (deg > maxRestRotDeg) maxRestRotDeg = deg
  }
}
assert(maxRestRotDeg < 1e-4, `Non-identity rest rotation found: ${maxRestRotDeg}°`)

const rollNodes = vrm.json.nodes.filter((n) => n.extensions?.VRMC_node_constraint?.constraint?.roll)
assert.equal(rollNodes.length, 6, `Expected 6 Twist roll constraints, got ${rollNodes.length}`)
const rotNodes = vrm.json.nodes.filter((n) => n.extensions?.VRMC_node_constraint?.constraint?.rotation)
assert.equal(rotNodes.length, 4, `Expected 4 UpperArm_Bend1/2 rotation constraints, got ${rotNodes.length}`)

const sb = vrm.json.extensions?.VRMC_springBone
assert.equal(sb?.springs?.length, 2, 'Expected 2 Breast springBone chains')
assert.equal(sb?.colliders?.length, 4, 'Expected 4 springBone colliders')

const mtoonMat = vrm.json.materials?.[0]
assert(mtoonMat?.extensions?.VRMC_materials_mtoon, 'Missing VRMC_materials_mtoon on skin material')
assert.equal(mtoonMat.doubleSided, true, 'Expected doubleSided=true for 3D geometric nails')
assert(
  !vrm.json.meshes[0].primitives[0].attributes.TANGENT,
  'TANGENT attribute must be omitted for @pixiv/three-vrm-materials-mtoon 3.5.5 compatibility',
)

// 4 embedded PNGs match textures/*.png and GPU VRAM <= 15 MB
const expectedTex = [
  { file: 'Skin_BaseColor_1k.png', w: 1024, h: 1024 },
  { file: 'Skin_ORM_Mask_1k.png', w: 1024, h: 1024 },
  { file: 'Skin_Normal_512.png', w: 512, h: 512 },
  { file: 'Skin_ShadeColor_512.png', w: 512, h: 512 },
]
assert.equal(vrm.json.images?.length, 4, 'Expected 4 embedded PNGs in Body12_v3_1_pro.vrm')
let totalVramBytes = 0
for (let i = 0; i < expectedTex.length; i++) {
  const im = vrm.json.images[i]
  const bv = vrm.json.bufferViews[im.bufferView]
  const embPng = vrm.bin.subarray(bv.byteOffset, bv.byteOffset + bv.byteLength)
  const diskPng = readFileSync(path.join(DIR, 'textures', expectedTex[i].file))
  assert.equal(Buffer.compare(embPng, diskPng), 0, `Embedded PNG mismatch: ${expectedTex[i].file}`)
  const dims = readPngDims(embPng)
  assert.equal(dims.width, expectedTex[i].w)
  assert.equal(dims.height, expectedTex[i].h)
  totalVramBytes += dims.width * dims.height * 4 * (4 / 3)
}
const totalVramMb = totalVramBytes / (1024 * 1024)
assert(totalVramMb <= 15.0, `VRAM ${totalVramMb.toFixed(3)} MB exceeds 15 MB budget`)

// glTF sparse morph accessors (48/48 with POSITION + NORMAL)
const prim0 = vrm.json.meshes[0].primitives[0]
assert.equal(prim0.targets?.length, 48, 'Expected 48 morph targets in VRM')
let sparseCount = 0
for (let t = 0; t < prim0.targets.length; t++) {
  const tgt = prim0.targets[t]
  assert(tgt.POSITION !== undefined && tgt.NORMAL !== undefined, `Morph ${t} missing POSITION or NORMAL`)
  if (vrm.json.accessors[tgt.POSITION].sparse) sparseCount++
  if (vrm.json.accessors[tgt.NORMAL].sparse) sparseCount++
}
assert(sparseCount >= 90, `Expected glTF sparse morph compression, got ${sparseCount}/96 sparse accessors`)

// 2. Parse with Three.js GLTFLoader & validate decoded geometry + morphs + neck ring + v3.1-Pro shoulder upgrade
const loader = new GLTFLoader()
const gltf = await loader.parseAsync(
  vrm.bytes.buffer.slice(vrm.bytes.byteOffset, vrm.bytes.byteOffset + vrm.bytes.byteLength),
  '',
)
const body = findSkinnedMesh(gltf.scene)
assert(body && body.isSkinnedMesh, 'Missing SkinnedMesh in Body12_v3_1_pro.vrm')
assert.equal(body.skeleton.bones.length, 66)

const g = body.geometry
const lod0Tris = g.index.count / 3
assert.equal(lod0Tris, 17076, `Expected LOD0 17,076 tris, got ${lod0Tris}`)
assert.equal(g.morphAttributes.position.length, 48)
assert.equal(g.morphAttributes.normal.length, 48)

const posAttr = g.attributes.position
const nrmAttr = g.attributes.normal
const uvAttr = g.attributes.uv
const jAttr = g.attributes.skinIndex
const wAttr = g.attributes.skinWeight

let minY = Infinity
let maxY = -Infinity
for (let i = 0; i < posAttr.count; i++) {
  const y = posAttr.getY(i)
  if (y < minY) minY = y
  if (y > maxY) maxY = y
}
assert(Math.abs(minY) < 1e-4, `Expected grounded rest minY=0, got ${minY}`)
assert(Math.abs(maxY - 1.459) < 1e-4, `Expected rest neck maxY=1.459, got ${maxY}`)

// v3.1-Pro Topology & Centered Shoulder-Axilla Skinning Gates
const jointNames = vrm.json.skins[0].joints.map((ni) => vrm.json.nodes[ni].name)
const isUpperArmJoint = (ji) => jointNames[ji]?.includes('UpperArm')
const isBreastJoint = (ji) => jointNames[ji]?.startsWith('Breast_')

let gapVerts = 0 // verts inside former 4.0cm zero-loop gap |X| in [0.186, 0.215]
let loopAVerts = 0 // verts inside Loop A band |X| in [0.158, 0.175]
let r1ArmSum = 0, r1Count = 0
let r2ArmSum = 0, r2Count = 0
let maxBreastArmBleed = 0

for (let i = 0; i < posAttr.count; i++) {
  const u = uvAttr.getX(i), v = uvAttr.getY(i)
  assert(Number.isFinite(u) && Number.isFinite(v) && u >= -1e-5 && u <= 1 + 1e-5 && v >= -1e-5 && v <= 1 + 1e-5)
  const wsum = wAttr.getX(i) + wAttr.getY(i) + wAttr.getZ(i) + wAttr.getW(i)
  assert(Math.abs(wsum - 1) < 1e-3, `Skin weight sum != 1 at vert ${i}: ${wsum}`)

  const ax = Math.abs(posAttr.getX(i))
  const y = posAttr.getY(i)
  const js = [jAttr.getX(i), jAttr.getY(i), jAttr.getZ(i), jAttr.getW(i)]
  const ws = [wAttr.getX(i), wAttr.getY(i), wAttr.getZ(i), wAttr.getW(i)]
  let armW = 0, breastW = 0
  for (let k = 0; k < 4; k++) {
    if (isUpperArmJoint(js[k])) armW += ws[k]
    if (isBreastJoint(js[k])) breastW += ws[k]
  }
  if (breastW > 0.01 && armW > maxBreastArmBleed) maxBreastArmBleed = armW
  if (y > 1.24 && y < 1.36) {
    if (ax >= 0.186 && ax <= 0.215) gapVerts++
    if (ax >= 0.158 && ax <= 0.175) loopAVerts++
    if (breastW <= 0.01) {
      if (ax >= 0.175 && ax <= 0.190) { r1ArmSum += armW; r1Count++ }
      if (ax >= 0.215 && ax <= 0.230) { r2ArmSum += armW; r2Count++ }
    }
  }
}
const r1Avg = r1ArmSum / Math.max(r1Count, 1)
const r2Avg = r2ArmSum / Math.max(r2Count, 1)
assert(gapVerts >= 26, `Expected >=26 Loop B verts inside former 4.0cm gap [0.186,0.215], got ${gapVerts}`)
assert(loopAVerts >= 30, `Expected >=30 Loop A verts inside [0.158,0.175], got ${loopAVerts}`)
assert(r1Avg >= 0.75, `Expected Ring1 avg UpperArm weight >= 0.75, got ${r1Avg.toFixed(4)}`)
assert(r2Avg >= 0.98, `Expected Ring2 avg UpperArm weight >= 0.98, got ${r2Avg.toFixed(4)}`)
assert(maxBreastArmBleed < 1e-5, `Breast->UpperArm weight bleed detected: ${maxBreastArmBleed}`)

for (let t = 0; t < 48; t++) {
  const pa = g.morphAttributes.position[t].array
  const na = g.morphAttributes.normal[t].array
  for (let i = 0; i < pa.length; i++) {
    assert(Number.isFinite(pa[i]) && Number.isFinite(na[i]), `Non-finite morph delta in target ${t}`)
  }
}

// 12-point neck ring coordinates & smooth custom normals
const neck = JSON.parse(readFileSync(path.join(DIR, 'neck_v3_1_pro.json'), 'utf8'))
assert.equal(neck.vertex_count, 12)
assert.equal(neck.ring.length, 12)
assert(Math.abs(neck.center[1] - 1.459) < 1e-5)
for (const entry of neck.ring) {
  const tp = new THREE.Vector3(...entry.point)
  const tn = new THREE.Vector3(...entry.normal).normalize()
  let bestDist = Infinity
  let bestDot = -1
  for (let i = 0; i < posAttr.count; i++) {
    const p = new THREE.Vector3(posAttr.getX(i), posAttr.getY(i), posAttr.getZ(i))
    const d = p.distanceTo(tp)
    if (d < bestDist) {
      bestDist = d
      const n = new THREE.Vector3(nrmAttr.getX(i), nrmAttr.getY(i), nrmAttr.getZ(i)).normalize()
      bestDot = n.dot(tn)
    }
  }
  assert(bestDist < 1e-4, `Neck ring point ${entry.index} missing in VRM mesh (bestDist=${bestDist})`)
  assert(bestDot > 0.999, `Neck custom normal mismatch at ${entry.index} (dot=${bestDot})`)
}

// 3. 17 anatomical masks & dressup morphs
const masks = JSON.parse(readFileSync(path.join(DIR, 'anatomical_masks_v3_1_pro.json'), 'utf8'))
assert.equal(masks.mask_count, 17)
assert.equal(masks.total_vertices, 8607)
assert.equal(masks.total_triangles, 17076)
assert.equal(masks.uncovered_verts, 0)
assert.equal(masks.overlap_verts, 0)

const dressup = JSON.parse(readFileSync(path.join(DIR, 'dressup_morphs_v3_1_pro.json'), 'utf8'))
assert.equal(dressup.curated_vrm_morph_count, 48)
assert.equal(dressup.all_zero_nan, true)
assert.equal(dressup.all_dressup_zero_neck_shift, true)
assert(Math.abs(dressup.footwear_hip_lift.Heels.hip_lift_offset_mm - 26.76) < 0.05)
assert(Math.abs(dressup.footwear_hip_lift.Highheels.hip_lift_offset_mm - 42.87) < 0.05)

// 4. Companion glTF 2.0 LOD0 / LOD1 / LOD2 binaries & SHA-256
const lodSpecs = [
  { file: 'Body12_v3_1_pro.glb', expectedTris: 17076 },
  { file: 'Body12_v3_1_pro_LOD1.glb', expectedTris: 8876 },
  { file: 'Body12_v3_1_pro_LOD2.glb', expectedTris: 3500 },
]
for (const spec of lodSpecs) {
  const glb = parseGlb(path.join(DIR, spec.file))
  assert.equal(glb.sha256, sbom.deliverables_sha256[spec.file], `${spec.file} SHA-256 mismatch`)
  const parsed = await loader.parseAsync(
    glb.bytes.buffer.slice(glb.bytes.byteOffset, glb.bytes.byteOffset + glb.bytes.byteLength),
    '',
  )
  const sm = findSkinnedMesh(parsed.scene)
  assert(sm && sm.isSkinnedMesh, `Missing SkinnedMesh in ${spec.file}`)
  assert.equal(sm.geometry.index.count / 3, spec.expectedTris, `Tri count mismatch in ${spec.file}`)
  assert.equal(sm.skeleton.bones.length, 66, `Bone count mismatch in ${spec.file}`)
  assert.equal(sm.geometry.morphAttributes.position.length, 48, `Morph count mismatch in ${spec.file}`)
}

console.log(
  [
    'PASS verify_v3_1_pro.mjs',
    `vrm=${(vrm.bytes.length / 1048576).toFixed(3)}MB`,
    `sha256=${vrm.sha256.slice(0, 12)}...`,
    `tris=17076/8876/3500`,
    `loops=(A:${loopAVerts},B:${gapVerts})`,
    `armW=(R1:${r1Avg.toFixed(3)},R2:${r2Avg.toFixed(3)},breastBleed:${maxBreastArmBleed})`,
    `bones=66(51 humanoid,6 twist roll,4 bend rot,2 breast spring,restRot=${maxRestRotDeg.toFixed(6)}deg)`,
    `morphs=48/48(sparse=${sparseCount}/96)`,
    `vram=${totalVramMb.toFixed(3)}MB`,
    `masks=17(8607/8607,100%)`,
    `neck=12(Y=1.459m)`,
  ].join(' | '),
)
