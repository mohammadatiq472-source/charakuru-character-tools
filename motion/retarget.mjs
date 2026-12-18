// Rest-pose calibrated retargeting between two THREE.Bone hierarchies.
// Maps semantic keys to bones with plain objects, e.g. { hips: hipBone, spine: spineBone }.
// Rotation only: target position and scale are never written.
import { Bone, Object3D, Matrix4, Quaternion, Vector3 } from 'three'

const worldRest = bone => {
  const chain = []
  for (let node = bone; node; node = node.parent) chain.unshift(node)
  const matrix = new Matrix4()
  for (const node of chain) {
    if (node.matrixAutoUpdate) node.updateMatrix()
    matrix.multiply(node.matrix)
  }
  const position = new Vector3()
  const rotation = new Quaternion()
  const scale = new Vector3()
  matrix.decompose(position, rotation, scale)
  return rotation
}

function validateMap(map, label, Kind) {
  if (!map || typeof map !== 'object' || Array.isArray(map)) throw new TypeError(`${label} map must be a plain object`)
  const entries = Object.entries(map)
  if (entries.length === 0) throw new TypeError(`${label} map is empty`)
  const seen = new Set()
  for (const [key, bone] of entries) {
    if (!(bone instanceof Kind)) throw new TypeError(`${label} map key "${key}" is not a compatible node`)
    if (seen.has(bone)) throw new TypeError(`${label} map assigns one bone to multiple keys`)
    seen.add(bone)
  }
  return entries
}

/**
 * Calibrate rest world quaternions once, then transfer the source world
 * rotation delta of each mapped bone onto the matching target bone.
 * Unmapped source keys are skipped; unmapped target bones keep their current
 * local rotation. Parents are written before children each update.
 * reset() restores every mapped target bone quaternion captured at creation.
 */
export function createRetargeter(source, target, {allowNodes = false} = {}) {
  const kind = allowNodes ? Object3D : Bone
  const sourceEntries = validateMap(source, 'source', kind)
  const targets = validateMap(target, 'target', kind)
  const from = new Set(sourceEntries.map(([, b]) => b))
  if (targets.some(([, b]) => from.has(b))) throw new TypeError('Overlapping rigs')
  const pairs = []
  for (const [key, sourceBone] of sourceEntries) {
    const targetBone = target[key]
    if (!Object.hasOwn(target, key)) continue
    const sourceRest = worldRest(sourceBone)
    const targetRest = worldRest(targetBone)
    pairs.push({
      key,
      sourceBone,
      targetBone,
      calibration: sourceRest.clone().invert().multiply(targetRest)
    })
  }
  if (pairs.length === 0) throw new TypeError('source and target maps share no semantic keys')

  const depth = node => {
    let n = 0
    for (; node.parent; node = node.parent) n++
    return n
  }
  pairs.sort((a,b) => depth(a.targetBone) - depth(b.targetBone))
  const restLocal = pairs.map(({targetBone: b}) => [b, b.quaternion.clone()])
  const parentWorld = new Quaternion()
  const sourceWorld = new Quaternion()
  const desiredWorld = new Quaternion()

  function update() {
    for (const { sourceBone, targetBone, calibration } of pairs) {
      sourceBone.getWorldQuaternion(sourceWorld)
      desiredWorld.copy(sourceWorld).multiply(calibration)
      const parent = targetBone.parent
      if (parent) parent.getWorldQuaternion(parentWorld)
      else parentWorld.identity()
      targetBone.quaternion.copy(parentWorld.invert()).multiply(desiredWorld).normalize()
      targetBone.updateMatrix()
    }
  }

  function reset() {
    for (const [bone, quaternion] of restLocal) bone.quaternion.copy(quaternion)
    for (const [b] of restLocal) b.updateWorldMatrix(true, false)
  }

  return { update, reset }
}
