import {createSurface} from './surface.mjs'
import {createHairContact} from './hair.mjs'
export {createSurface, createHairContact}
export {createContactAudit} from './audit.mjs'
export {createFrontContact} from './front-contact.mjs'
export {contactRegions} from './regions.mjs'

// Both profiles operate on explicit meshes, with Y up and units in metres.
// A short bob should move at the tips without lifting the scalp or the fringe.
export const profiles = Object.freeze({
  long: Object.freeze({}),
  short: Object.freeze({rootFraction: .38, fullFraction: .68,
    clearance: .002, maxLift: .009, searchMargin: .006, releaseTau: .045})
})

export function bindContact({hair, garments, profile='long', options={}}) {
  if (!Object.hasOwn(profiles, profile)) throw new RangeError('Unknown profile')
  for (const list of [hair, garments]) {
    if (!Array.isArray(list) || !list.length || list.some(x=>!x?.isMesh))
      throw new TypeError('Select non-empty hair and garment mesh arrays')
  }
  if (new Set([...hair,...garments]).size !== hair.length + garments.length)
    throw new Error('Each mesh must occur only once')
  const surface = createSurface(garments)
  let solver
  try {
    surface.update()
    solver = createHairContact(hair, surface, {...profiles[profile], ...options, updateSurface:false})
  } catch (err) { surface.dispose(); throw err }
  return {
    step(dt) {
      if (!Number.isFinite(dt) || dt <= 0) throw new RangeError('Expected positive seconds')
      surface.update()
      solver.step(dt)
    },
    samples: solver.samples,
    setEnabled: solver.setEnabled,
    dispose(){ solver.dispose(); surface.dispose() }
  }
}
