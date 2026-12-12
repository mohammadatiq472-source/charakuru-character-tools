// Unified contact stack: garment layers first, hair colliders second.
//
// Contract (see ./README.md):
//   createContactStack() ->
//     { configure({layers, hair}), update(dt), setEnabled(kind, value), dispose() }
//
// Two ordering facts drive the whole design.
// 1. bindGarmentLayers keeps a cloned geometry on the inner Mesh while enabled
//    and rewrites that buffer in place every frame.
// 2. createSurface captures the geometry it is handed on its first update.
// Building a hair binding before the layer solver has run, or reusing a
// surface that only refreshes when a world matrix changes, therefore freezes
// the uncorrected outfit. The stack creates hair bindings after the first
// layer update of the frame they belong to and refreshes garment colliders
// from the live buffer each step.

import {bindGarmentLayers} from '../garment-contact/three.mjs'
import {createHairContact, createSurface, profiles} from '../long-hair-contact/index.mjs'

export const contactKinds = Object.freeze(['layers', 'long', 'short'])

function meshList(value, label) {
  const list = Array.isArray(value) ? value : [value]
  if (!list.length || list.some(mesh => !mesh?.isMesh))
    throw new TypeError(`Expected non-empty ${label} meshes`)
  return list
}

function hairProfile(spec) {
  if (!spec || typeof spec !== 'object')
    throw new TypeError('Each hair entry needs a bindContact-shaped spec or a create function')
  const profile = spec.profile ?? 'long'
  if (!Object.hasOwn(profiles, profile))
    throw new RangeError("Expected hair profile 'long' or 'short'")
  if (spec.create !== undefined && typeof spec.create !== 'function')
    throw new TypeError('Advanced hair entry create must be a function')
  return profile
}

// Same selection rules and lifecycle as bindContact, with one change: the
// garment collider cache is refreshed on every step because a layer binding
// rewrites the inner buffer under an unchanged world matrix.
export function bindLayeredHairContact({hair, garments, profile = 'long', options = {}} = {}) {
  if (!Object.hasOwn(profiles, profile)) throw new RangeError('Unknown profile')
  const meshes = meshList(hair, 'hair'), colliders = meshList(garments, 'garment')
  if (new Set([...meshes, ...colliders]).size !== meshes.length + colliders.length)
    throw new Error('Each mesh must occur only once')
  const surface = createSurface(colliders, {detectStatic: false})
  let solver
  try {
    surface.update()
    solver = createHairContact(meshes, surface, {...profiles[profile], ...options, updateSurface: false})
  } catch (err) { surface.dispose(); throw err }
  return {
    step(dt) {
      if (!Number.isFinite(dt) || dt <= 0) throw new RangeError('Expected positive seconds')
      surface.update()
      solver.step(dt)
    },
    samples: solver.samples,
    setEnabled: solver.setEnabled,
    isEnabled: solver.isEnabled,
    dispose() { solver.dispose(); surface.dispose() }
  }
}

export function createContactStack() {
  const switches = { layers: true, long: true, short: true }
  let layerItems = []   // {spec, binding}
  let hairItems = []    // {profile, instance}
  let pending = []      // hair entries waiting for the first layer update
  let configured = false

  function release() {
    const errors = []
    for (const item of hairItems) {
      try { item.instance.dispose() } catch (err) { errors.push(err) }
    }
    for (const item of layerItems) {
      try { item.binding.dispose() } catch (err) { errors.push(err) }
    }
    hairItems = []
    layerItems = []
    pending = []
    configured = false
    if (errors.length) throw new AggregateError(errors, 'Contact stack released with errors')
  }

  // Any failure leaves no half-bound outfit behind so the caller can simply
  // configure again with the next selection.
  function stop(err, stage) {
    let cleanup = 0
    try { release() } catch { cleanup = 1 }
    throw new Error(`Contact stack stopped during ${stage}; re-configure to continue` +
      (cleanup ? ' (release also reported errors)' : ''), { cause: err })
  }

  function buildHair(entry) {
    const instance = entry.spec.create ? entry.spec.create() : bindLayeredHairContact(entry.spec)
    if (!instance || typeof instance.step !== 'function' ||
        typeof instance.setEnabled !== 'function' || typeof instance.dispose !== 'function')
      throw new TypeError('Custom hair instance needs step, setEnabled and dispose')
    instance.setEnabled(switches[entry.profile])
    return {profile: entry.profile, instance}
  }

  function configure({layers = [], hair = []} = {}) {
    if (!Array.isArray(layers) || !Array.isArray(hair))
      throw new TypeError('Expected layers and hair arrays')
    const entries = hair.map(spec => ({spec, profile: hairProfile(spec)}))
    for (const spec of layers)
      if (!spec?.outerMesh?.isMesh || !spec?.innerMesh?.isMesh)
        throw new TypeError('Each layer needs outerMesh and innerMesh meshes')
    release()
    const bound = []
    try {
      for (const spec of layers) bound.push({spec, binding: bindGarmentLayers(spec)})
      for (const item of bound) item.binding.setEnabled(switches.layers)
      layerItems = bound
      pending = entries
      configured = true
    } catch (err) {
      const errors = []
      for (const item of bound) {
        try { item.binding.dispose() } catch (cleanup) { errors.push(cleanup) }
      }
      layerItems = []
      pending = []
      throw new Error('Contact stack configure rolled back; re-configure to continue' +
        (errors.length ? ' (release also reported errors)' : ''), {cause: err})
    }
    return {layers: layerItems.length, pendingHair: pending.length}
  }

  function update(dt) {
    if (!configured) throw new Error('Call configure before update')
    if (!Number.isFinite(dt) || dt <= 0) throw new RangeError('Expected positive seconds')
    const results = []
    try {
      for (const item of layerItems) results.push(switches.layers ? item.binding.update() : null)
    } catch (err) { stop(err, 'layer update') }
    if (pending.length) {
      const ready = pending
      pending = []
      try {
        for (const entry of ready) hairItems.push(buildHair(entry))
      } catch (err) { stop(err, 'hair binding') }
    }
    try {
      for (const item of hairItems) item.instance.step(dt)
    } catch (err) { stop(err, 'hair step') }
    return {layers: results}
  }

  function setEnabled(kind, value) {
    if (!contactKinds.includes(kind))
      throw new RangeError("Expected kind 'layers', 'long' or 'short'")
    switches[kind] = !!value
    if (kind === 'layers') {
      for (const item of layerItems) item.binding.setEnabled(switches.layers)
    } else {
      for (const item of hairItems)
        if (item.profile === kind) item.instance.setEnabled(switches[kind])
    }
    return switches[kind]
  }

  return {
    configure,
    update,
    setEnabled,
    dispose: release,
    isEnabled: kind => {
      if (!contactKinds.includes(kind)) throw new RangeError('Unknown contact kind')
      return switches[kind]
    },
    samples: () => hairItems.flatMap(item => item.instance.samples?.() ?? []),
    stats: () => ({
      layers: layerItems.length,
      hair: hairItems.length,
      pendingHair: pending.length,
      long: hairItems.filter(item => item.profile === 'long').length,
      short: hairItems.filter(item => item.profile === 'short').length,
      switches: { ...switches }
    })
  }
}

export default createContactStack
