// Apply after animation mixing.
// Dual-compatible:
//   - F02 v2.1 (40 targets, userData.foldV21 / foldV2)
//   - Legacy 11F (24 targets) and 12A (34 targets, userData.fold10M)

export function createFoldDriverV21(T, m) {
  const d = m.userData.foldV21 || m.userData.foldV3 || m.userData.foldV2
  if (!d) throw Error('Body12 v2.1 metadata required')
  const bones = m.skeleton.bones
  const v = m.morphTargetInfluences
  const names = m.morphTargetDictionary || {}
  const rad = Math.PI / 180

  const restLocal = bones.map(b => b.quaternion.clone())
  const Q = a => new T.Quaternion().fromArray(a)
  const deltaFromRest = idx => restLocal[idx].clone().invert().multiply(bones[idx].quaternion)
  const clamp01 = x => Math.max(0, Math.min(1, x))
  const arm = d.shoulders ? d.shoulders.map(([idx]) => bones[idx]) : []

  function setTarget(name, val) {
    const idx = names[name]
    if (idx !== undefined && idx < v.length) v[idx] = val
  }

  // Legacy-compatible pose helper: [lLift, lReach, rLift, rReach] in degrees
  function pose(a) {
    if (!d.shoulders) return
    d.shoulders.forEach(([idx, , rArr, sign], i) => {
      const lift = a[i * 2] ?? 0
      const reach = a[i * 2 + 1] ?? 0
      const R = Q(rArr)
      const qLift = new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 0, 1), sign * lift * rad)
      const qReach = new T.Quaternion().setFromAxisAngle(new T.Vector3(0, 1, 0), -sign * reach * rad)
      const qWorld = qReach.multiply(qLift)
      bones[idx].quaternion.copy(
        restLocal[idx].clone().multiply(R.clone().invert()).multiply(qWorld).multiply(R)
      )
    })
  }

  function update(mode = 5) {
    for (let i = 0; i < v.length; i++) v[i] = 0
    if (mode === 0) return

    if (d.knees) {
      d.knees.forEach(([idx, sfx, rArr]) => {
        const R = Q(rArr)
        const q = R.clone().multiply(deltaFromRest(idx)).multiply(R.clone().invert())
        const vec = new T.Vector3(0, -1, 0).applyQuaternion(q)
        const a = Math.max(0, Math.min(112, Math.atan2(-vec.z, -vec.y) / rad))
        setTarget(`Knee_${sfx}_35`, clamp01(Math.min(a / 35, (72 - a) / 37)))
        setTarget(`Knee_${sfx}_72`, clamp01(Math.min((a - 35) / 37, (95 - a) / 23)))
        setTarget(`Knee_${sfx}_95`, clamp01(Math.min((a - 72) / 23, (112 - a) / 17)))
        setTarget(`Knee_${sfx}_112`, clamp01((a - 95) / 17))
      })
    }

    if (d.hips) {
      d.hips.forEach(([idx, sfx, rArr]) => {
        const R = Q(rArr)
        const q = R.clone().multiply(deltaFromRest(idx)).multiply(R.clone().invert())
        const vec = new T.Vector3(0, -1, 0).applyQuaternion(q)
        const signed = Math.atan2(vec.z, -vec.y) / rad
        const flex = Math.max(0, Math.min(95, signed))
        const ext = Math.max(0, Math.min(32, -signed))
        setTarget(`Hip_${sfx}_48`, clamp01(Math.min(flex / 48, (75 - flex) / 27)))
        setTarget(`Hip_${sfx}_75`, clamp01(Math.min((flex - 48) / 27, (95 - flex) / 20)))
        setTarget(`Hip_${sfx}_95`, clamp01((flex - 75) / 20))
        setTarget(`HipExt_${sfx}_20`, clamp01(Math.min(ext / 20, (32 - ext) / 12)))
        setTarget(`HipExt_${sfx}_32`, clamp01((ext - 20) / 12))
      })
    }

    if (d.elbows) {
      d.elbows.forEach(([idx, sfx, rArr, sign]) => {
        const R = Q(rArr)
        const q = R.clone().multiply(deltaFromRest(idx)).multiply(R.clone().invert())
        const vec = new T.Vector3(sign, 0, 0).applyQuaternion(q)
        const e = Math.max(0, Math.min(119, Math.atan2(vec.z, sign * vec.x) / rad))
        setTarget(`Elbow_${sfx}_66`, clamp01(Math.min((e - 22) / 44, (95 - e) / 29)))
        setTarget(`Elbow_${sfx}_95`, clamp01(Math.min((e - 66) / 29, (119 - e) / 24)))
        setTarget(`Elbow_${sfx}_119`, clamp01((e - 95) / 24))
      })
    }

    if (mode >= 3 && d.shoulders) {
      d.shoulders.forEach(([idx, sfx, rArr, sign]) => {
        const R = Q(rArr)
        const q = R.clone().multiply(deltaFromRest(idx)).multiply(R.clone().invert())
        const vec = new T.Vector3(sign, 0, 0).applyQuaternion(q)
        const lift = Math.atan2(vec.y, Math.max(1e-4, Math.hypot(vec.x, vec.z))) / rad
        const reach = Math.atan2(vec.z, Math.max(1e-4, sign * vec.x)) / rad
        const down = Math.max(0, -lift), up = Math.max(0, lift)
        setTarget(`Shoulder_${sfx}_0`, clamp01(Math.min(down / 35, (65 - down) / 30)))
        setTarget(`Shoulder_${sfx}_1`, clamp01((down - 35) / 30))
        setTarget(`Shoulder_${sfx}_2`, clamp01(Math.min(up / 35, (60 - up) / 25)))
        setTarget(`Shoulder_${sfx}_3`, clamp01((up - 35) / 25))
        setTarget(`Shoulder_${sfx}_4`, clamp01(Math.max(0, reach) / 65))
        setTarget(`Shoulder_${sfx}_5`, clamp01(Math.max(0, -reach) / 35))
      })
    }

    if (d.ankles) {
      d.ankles.forEach(([idx, sfx, rArr]) => {
        const R = Q(rArr)
        const q = R.clone().multiply(deltaFromRest(idx)).multiply(R.clone().invert())
        const vec = new T.Vector3(0, 0, 1).applyQuaternion(q)
        const dorsi = Math.max(0, Math.min(25, Math.atan2(vec.y, vec.z) / rad))
        const plantar = Math.max(0, Math.min(35, Math.atan2(-vec.y, vec.z) / rad))
        setTarget(`Ankle_${sfx}_Dorsi25`, clamp01(dorsi / 25))
        setTarget(`Ankle_${sfx}_Plantar35`, clamp01(plantar / 35))
      })
    }
  }

  return { pose, update, arm }
}

function createFoldDriverLegacy(T, m) {
  const d = m.userData.fold10M
  if (!d || ![24, 34].includes(m.morphTargetInfluences.length)) throw Error('Body12 required')
  const Q = a => new T.Quaternion().fromArray(a)
  const arm = d.arms.map(i => m.skeleton.bones[i])
  const rest = d.rest.map(Q)
  const local = d.local.map(Q)
  const shoulder = arm.map(x => x.parent.quaternion.clone())
  const angle = new T.Matrix4()
  const rad = Math.PI / 180

  function span(a, x) {
    x = Math.min(a.at(-1), Math.max(a[0], x))
    let i = 0
    while (i < a.length - 2 && a[i + 1] < x) i++
    return [i, (x - a[i]) / (a[i + 1] - a[i])]
  }

  function pose(a) {
    for (let i = 0; i < 2; i++) {
      const q = new T.Quaternion().setFromEuler(
        new T.Euler(-a[i * 2 + 1] * rad, 0, (i ? -1 : 1) * a[2 * i] * rad, 'XYZ')
      )
      arm[i].quaternion.copy(local[i]).multiply(rest[i].clone().invert()).multiply(q).multiply(rest[i])
    }
  }

  function angleOf([idx, l, r]) {
    return Q(r).multiply(Q(l).invert()).multiply(m.skeleton.bones[idx].quaternion).multiply(Q(r).invert())
  }

  function update(mode = 2) {
    const out = []
    const v = m.morphTargetInfluences

    for (let i = 0; i < 2; i++) {
      const q = rest[i].clone().multiply(local[i].clone().invert()).multiply(arm[i].quaternion).multiply(rest[i].clone().invert())
      if (mode === 4 || mode === 5) {
        const a = rest[i].clone().multiply(local[i].clone().invert())
        q.premultiply(a.clone().multiply(shoulder[i].clone().invert()).multiply(arm[i].parent.quaternion).multiply(a.invert()))
      }
      const e = angle.makeRotationFromQuaternion(q).elements
      let lift = Math.atan2(-e[4], e[0]) / rad * (i ? -1 : 1)
      let reach = Math.atan2(e[9], e[10]) / rad
      if (mode === 3 || mode === 5) {
        const t = Math.sign(e[1]) || 1
        const blend = T.MathUtils.smoothstep(Math.abs(e[1]), 0.06, 0.25)
        lift += (Math.atan2(t * Math.hypot(e[1], e[2]), e[0]) / rad * (i ? -1 : 1) - lift) * blend
        reach += (Math.atan2(-t * e[2], t * e[1]) / rad - reach) * blend
      }
      out.push(lift, reach)
      const [u, t] = span(d.grid, lift)
      const [vv, h] = span(d.reach, mode === 1 ? 0 : reach)
      const c = d.coeff[i]
      for (let k = 0; k < 6; k++) {
        const a = c[u][vv][k] * (1 - h) + c[u][vv + 1][k] * h
        const b = c[u + 1][vv][k] * (1 - h) + c[u + 1][vv + 1][k] * h
        v[6 * i + k] = mode === 0 ? 0 : a * (1 - t) + b * t
      }
    }

    d.legs.forEach((entry, i) => {
      const q = angleOf(entry)
      const s = 2 * Math.asin(Math.max(-1, Math.min(1, q.x * Math.sign(q.w)))) / rad
      const a = mode >= 2 ? Math.max(0, Math.min(95, -s)) : 0
      const k = 12 + 3 * i
      v[k] = Math.max(0, Math.min(a / 48, (75 - a) / 27))
      v[k + 1] = Math.max(0, Math.min((a - 48) / 27, (95 - a) / 20))
      v[k + 2] = Math.max(0, (a - 75) / 20)
      if (v.length >= 34) {
        const ext = mode >= 2 ? Math.max(0, Math.min(32, s)) : 0
        const ke = 30 + 2 * i
        v[ke] = Math.max(0, Math.min(1, ext / 20, (32 - ext) / 12))
        v[ke + 1] = Math.max(0, Math.min(1, (ext - 20) / 12))
      }
    })

    if (d.knees) {
      const jointAngle = (entry, sign) => {
        const vec = new T.Vector3(0, -1, 0).applyQuaternion(angleOf(entry))
        return Math.max(0, Math.atan2(-sign * vec.z, -vec.y) / rad)
      }
      for (const [i, entry] of d.knees.entries()) {
        const a = mode ? Math.min(112, jointAngle(entry, 1)) : 0
        const k = 18 + 3 * i
        const gain = { A: 0.58, B: 1, C: 0.89, D: 0.95 }[d.variant]
        v[k] = gain * Math.max(0, Math.min(a / 35, (72 - a) / 37))
        v[k + 1] = gain * Math.max(0, Math.min((a - 35) / 37, (112 - a) / 40))
        v[k + 2] = gain * Math.max(0, (a - 72) / 40)
      }
      const flex = Math.max(...d.legs.map(e => jointAngle(e, -1)))
      const extMax = v.length >= 34
        ? Math.max(...d.legs.map(e => {
            const q = angleOf(e)
            return Math.max(0, 2 * Math.asin(Math.max(-1, Math.min(1, q.x * Math.sign(q.w)))) / rad)
          }))
        : 0
      const limb = d.legs.map(e => new T.Vector3(0, -1, 0).applyQuaternion(angleOf(e)))
      const spread = Math.max(0, limb[0].x - limb[1].x)
      const relax = T.MathUtils.smoothstep(flex, 16, 56) * (1 - 0.55 * T.MathUtils.smoothstep(spread, 0.18, 0.64))
      const flexAmount =
        d.variant === 'A'
          ? 0.0
          : d.variant === 'B'
            ? relax
            : d.variant === 'D'
              ? T.MathUtils.smoothstep(flex, 22, 50) * (1 - 0.26 * T.MathUtils.smoothstep(spread, 0.25, 0.7))
              : relax * 0.87
      const amount = Math.max(flexAmount, T.MathUtils.smoothstep(extMax, 0, 12))
      const { skinIndex, skinWeight } = m.geometry.attributes
      for (const [id, index, e, g] of d.adaptiveHip) {
        for (let k = 0; k < 4; k++) {
          skinIndex.array[4 * id + k] = index[k] ?? 0
          skinWeight.array[4 * id + k] = (g[k] ?? 0) * (1 - amount) + (e[k] ?? 0) * amount
        }
      }
      skinIndex.needsUpdate = true
      skinWeight.needsUpdate = true
      m.userData.flex10R = [amount, flex]
    }

    if (d.elbows && v.length >= 30) {
      for (const [i, entry] of d.elbows.entries()) {
        const sign = i === 0 ? 1 : -1
        const vec = new T.Vector3(sign, 0, 0).applyQuaternion(angleOf(entry))
        const e = mode >= 2 ? Math.max(0, Math.min(119, Math.atan2(vec.z, sign * vec.x) / rad)) : 0
        const k = 24 + 3 * i
        v[k] = Math.max(0, Math.min(1, (e - 22) / 44, (95 - e) / 29))
        v[k + 1] = Math.max(0, Math.min(1, (e - 66) / 29, (119 - e) / 24))
        v[k + 2] = Math.max(0, Math.min(1, (e - 95) / 24))
      }
    }

    return out
  }

  return { pose, update, arm }
}

export function createFoldDriver(T, m) {
  if (m.userData.foldV21 || m.userData.foldV3 || m.userData.foldV2) {
    return createFoldDriverV21(T, m)
  }
  return createFoldDriverLegacy(T, m)
}
