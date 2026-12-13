// Foot-support sliding and cut-instruction skeleton jump detection.
//
// Pure JavaScript, no renderer dependency. All coordinates are world-space
// metres with Y up, matching the rest of this repository. The module only
// inspects numeric samples; it never touches meshes, bones or frames.
//
// Two independent checks share this file:
//   1. segmentSupport  groups frames into continuous same-foot contact runs
//                      and reports how far the planted foot slid horizontally.
//                      A foot that leaves the ground resets its run, so a step
//                      is never mistaken for sliding.
//   2. detectCutJumps / checkCutContinuity report joint discontinuities at an
//                      instruction change, where a pose snap shows up as a
//                      large per-bone displacement across the boundary.
//
// See ./support.md for the contract, examples and known limits.

export const SUPPORT_DEFAULTS = Object.freeze({
  groundY: 0,             // metres, world-space height of the ground plane
  contactTolerance: 0.002, // metres, a sole point this close to ground is planted
  slideTolerance: 0.003    // metres, horizontal excursion that counts as sliding
})

export const JUMP_DEFAULTS = Object.freeze({
  maxStep: 0.01, // metres, absolute per-bone displacement that may be a jump
  maxSpeed: 6,   // metres per second, displacement rate that may be a jump
  minDt: 1e-6    // seconds, intervals at or below this are treated as teleports
})

const EPS = 1e-9

function isPoint3(value) {
  return Array.isArray(value) && value.length === 3 && [0, 1, 2].every(i => Number.isFinite(value[i]))
}

function horizontal(a, b) {
  return Math.hypot(a[0] - b[0], a[2] - b[2])
}

function distance(a, b) {
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])
}

// Accept either {L: [x,y,z]} or [{id:'L', point:[x,y,z]}] so callers can build
// frames from a plain object or from an ordered list without conversion.
function normalizeFeet(feet, where) {
  if (Array.isArray(feet)) {
    if (!feet.length) throw new TypeError(`${where} must not be empty`)
    const seen = new Set()
    return feet.map((entry, k) => {
      if (!entry || typeof entry !== 'object')
        throw new TypeError(`${where}[${k}] must be an object with id and point`)
      if (typeof entry.id !== 'string' || !entry.id)
        throw new TypeError(`${where}[${k}] needs a non-empty string id`)
      if (seen.has(entry.id)) throw new RangeError(`${where} repeats foot id "${entry.id}"`)
      seen.add(entry.id)
      if (!isPoint3(entry.point))
        throw new RangeError(`${where}[${k}] foot "${entry.id}" needs point [x,y,z] in metres`)
      return {id: entry.id, point: entry.point.slice()}
    })
  }
  if (feet && typeof feet === 'object') {
    const entries = Object.entries(feet)
    if (!entries.length) throw new TypeError(`${where} must not be empty`)
    return entries.map(([id, point]) => {
      if (!id) throw new TypeError(`${where} needs non-empty foot ids`)
      if (!isPoint3(point))
        throw new RangeError(`${where} foot "${id}" needs point [x,y,z] in metres`)
      return {id, point: point.slice()}
    })
  }
  throw new TypeError(`${where} must be an object of id to point or an array of {id, point}`)
}

function requireIncreasingTimes(list, where) {
  if (!Array.isArray(list) || !list.length)
    throw new TypeError(`${where} must be a non-empty array`)
  let previous = -Infinity
  for (let i = 0; i < list.length; i++) {
    const time = list[i]?.time
    if (!Number.isFinite(time))
      throw new RangeError(`${where}[${i}].time must be a finite number of seconds`)
    if (time <= previous)
      throw new RangeError(`${where} times must be strictly increasing (index ${i})`)
    previous = time
  }
}

function resolveSupportOptions(options) {
  const groundY = options.groundY ?? SUPPORT_DEFAULTS.groundY
  const contactTolerance = options.contactTolerance ?? SUPPORT_DEFAULTS.contactTolerance
  const slideTolerance = options.slideTolerance ?? SUPPORT_DEFAULTS.slideTolerance
  if (!Number.isFinite(groundY))
    throw new RangeError('groundY must be a finite number of metres')
  if (!Number.isFinite(contactTolerance) || contactTolerance < 0)
    throw new RangeError('contactTolerance must be a non-negative number of metres')
  if (!Number.isFinite(slideTolerance) || slideTolerance < 0)
    throw new RangeError('slideTolerance must be a non-negative number of metres')
  return {groundY, contactTolerance, slideTolerance}
}

function resolveJumpOptions(options) {
  const maxStep = options.maxStep ?? JUMP_DEFAULTS.maxStep
  const maxSpeed = options.maxSpeed ?? JUMP_DEFAULTS.maxSpeed
  const minDt = options.minDt ?? JUMP_DEFAULTS.minDt
  if (!Number.isFinite(maxStep) || maxStep < 0)
    throw new RangeError('maxStep must be a non-negative number of metres')
  if (!Number.isFinite(maxSpeed) || maxSpeed < 0)
    throw new RangeError('maxSpeed must be a non-negative number of metres per second')
  if (!Number.isFinite(minDt) || minDt < 0)
    throw new RangeError('minDt must be a non-negative number of seconds')
  return {maxStep, maxSpeed, minDt}
}

function finalizeWindow(window, groundY, slideTolerance) {
  const entries = window.points
  const first = entries[0]
  const last = entries[entries.length - 1]
  let maxDrift = 0
  let pathLength = 0
  let minY = Infinity
  let maxY = -Infinity
  let previous = first.point
  for (let i = 0; i < entries.length; i++) {
    const point = entries[i].point
    maxDrift = Math.max(maxDrift, horizontal(point, first.point))
    if (i > 0) pathLength += horizontal(point, previous)
    previous = point
    minY = Math.min(minY, point[1])
    maxY = Math.max(maxY, point[1])
  }
  return {
    foot: window.foot,
    startIndex: window.startIndex,
    endIndex: last.index,
    startTime: window.startTime,
    endTime: last.time,
    frameCount: entries.length,
    maxDrift,
    netDrift: horizontal(last.point, first.point),
    pathLength,
    penetration: Math.max(0, groundY - minY),
    lift: maxY - groundY,
    sliding: maxDrift > slideTolerance,
    firstPoint: first.point.slice(),
    lastPoint: last.point.slice()
  }
}

// Group frames into maximal runs where one foot stays in contact. A foot that
// rises above the contact tolerance closes its run, so the next time it lands
// it starts a fresh window. Windows for different feet are tracked separately.
export function segmentSupport(frames, options = {}) {
  const {groundY, contactTolerance, slideTolerance} = resolveSupportOptions(options)
  requireIncreasingTimes(frames, 'frames')

  const perFrame = []
  let referenceIds = null
  for (let i = 0; i < frames.length; i++) {
    const feet = normalizeFeet(frames[i].feet, `frames[${i}].feet`)
    const ids = feet.map(foot => foot.id).sort()
    if (referenceIds === null) referenceIds = ids
    else if (ids.length !== referenceIds.length || ids.some((id, k) => id !== referenceIds[k]))
      throw new RangeError(`frames[${i}].feet must use the same foot ids as frames[0]`)
    perFrame.push(feet)
  }

  const open = new Map()
  const windows = []
  for (let i = 0; i < perFrame.length; i++) {
    const time = frames[i].time
    for (const foot of perFrame[i]) {
      const contact = foot.point[1] - groundY <= contactTolerance
      const current = open.get(foot.id)
      if (contact) {
        if (current) {
          current.points.push({index: i, time, point: foot.point.slice()})
        } else {
          open.set(foot.id, {
            foot: foot.id,
            startIndex: i,
            startTime: time,
            points: [{index: i, time, point: foot.point.slice()}]
          })
        }
      } else if (current) {
        windows.push(finalizeWindow(current, groundY, slideTolerance))
        open.delete(foot.id)
      }
    }
  }
  for (const current of open.values())
    windows.push(finalizeWindow(current, groundY, slideTolerance))

  windows.sort((a, b) => a.startTime - b.startTime || (a.foot < b.foot ? -1 : a.foot > b.foot ? 1 : 0))

  const feet = Object.create(null)
  let maxDrift = 0
  let maxPenetration = 0
  let slidingWindows = 0
  for (const window of windows) {
    maxDrift = Math.max(maxDrift, window.maxDrift)
    maxPenetration = Math.max(maxPenetration, window.penetration)
    if (window.sliding) slidingWindows++
    const stats = feet[window.foot] ?? (feet[window.foot] = {windowCount: 0, maxDrift: 0})
    stats.windowCount++
    stats.maxDrift = Math.max(stats.maxDrift, window.maxDrift)
  }

  return {
    windows,
    feet,
    summary: {
      frameCount: frames.length,
      windowCount: windows.length,
      slidingWindows,
      maxDrift,
      maxPenetration,
      groundY,
      contactTolerance,
      slideTolerance
    }
  }
}

function normalizePose(pose, where) {
  if (!pose || typeof pose !== 'object')
    throw new TypeError(`${where} must be an object with bones`)
  const bones = pose.bones
  if (!bones || typeof bones !== 'object' || Array.isArray(bones))
    throw new TypeError(`${where}.bones must be an object of name to [x,y,z]`)
  const names = Object.keys(bones)
  if (!names.length) throw new TypeError(`${where}.bones must not be empty`)
  for (const name of names) {
    if (!isPoint3(bones[name]))
      throw new RangeError(`${where}.bones["${name}"] needs point [x,y,z] in metres`)
  }
  return names.sort()
}

function flagBone(delta, dt, maxStep, maxSpeed, minDt) {
  if (delta <= maxStep) return false
  if (dt <= minDt) return true            // displacement with no elapsed time
  return delta / dt > maxSpeed            // too fast for continuous motion
}

// Compare two poses taken either side of an instruction change. Equal or
// close timestamps measure a pure pose snap. This is an absolute check: a cut
// should leave joint positions unchanged, so any bone beyond maxStep is a jump.
export function checkCutContinuity(before, after, options = {}) {
  const {maxStep, maxSpeed, minDt} = resolveJumpOptions(options)
  const beforeNames = normalizePose(before, 'before')
  const afterNames = normalizePose(after, 'after')
  if (beforeNames.length !== afterNames.length ||
      beforeNames.some((name, k) => name !== afterNames[k]))
    throw new RangeError('before and after must expose the same bone names')

  let dt = 0
  if (before.time !== undefined || after.time !== undefined) {
    if (!Number.isFinite(before.time) || !Number.isFinite(after.time))
      throw new RangeError('before.time and after.time must both be finite when given')
    dt = after.time - before.time
    if (dt < 0) throw new RangeError('after.time must not be earlier than before.time')
  }

  const bones = []
  let maxBone = null
  let maxDistance = 0
  let flagged = false
  for (const name of beforeNames) {
    const delta = distance(after.bones[name], before.bones[name])
    const speed = dt > minDt ? delta / dt : delta > 0 ? Infinity : 0
    const jumped = delta > maxStep
    bones.push({name, distance: delta, speed: Number.isFinite(speed) ? speed : null, flagged: jumped})
    if (delta > maxDistance) {
      maxDistance = delta
      maxBone = name
    }
    if (jumped) flagged = true
  }
  return {dt, bones, maxBone, maxDistance, flagged}
}

function validateSamples(samples) {
  requireIncreasingTimes(samples, 'samples')
  let referenceNames = null
  for (let i = 0; i < samples.length; i++) {
    const names = normalizePose(samples[i], `samples[${i}]`)
    if (referenceNames === null) referenceNames = names
    else if (names.length !== referenceNames.length ||
             names.some((name, k) => name !== referenceNames[k]))
      throw new RangeError(`samples[${i}].bones must use the same bone names as samples[0]`)
  }
}

function comparePair(previous, next, maxStep, maxSpeed, minDt, absoluteOnly) {
  const dt = next.time - previous.time
  const bones = []
  let maxBone = null
  let maxDistance = 0
  let flagged = false
  for (const name of Object.keys(previous.bones)) {
    const delta = distance(next.bones[name], previous.bones[name])
    const speed = dt > minDt ? delta / dt : delta > 0 ? Infinity : 0
    const jumped = absoluteOnly
      ? delta > maxStep
      : flagBone(delta, dt, maxStep, maxSpeed, minDt)
    if (jumped) bones.push({name, distance: delta, speed: Number.isFinite(speed) ? speed : null})
    if (delta > maxDistance) {
      maxDistance = delta
      maxBone = name
    }
    if (jumped) flagged = true
  }
  return {dt, maxBone, maxDistance, flagged, exceed: bones}
}

// Whole-clip jump scan: flag any adjacent pair whose per-bone motion is both
// large and too fast (or instantaneous). Useful to surface bad data or a pose
// snap that is not tied to a recorded cut time.
export function detectSkeletonJumps(samples, options = {}) {
  validateSamples(samples)
  const {maxStep, maxSpeed, minDt} = resolveJumpOptions(options)
  const intervals = []
  let maxDistance = 0
  let maxBone = null
  for (let i = 1; i < samples.length; i++) {
    const pair = comparePair(samples[i - 1], samples[i], maxStep, maxSpeed, minDt, false)
    if (pair.maxDistance > maxDistance) {
      maxDistance = pair.maxDistance
      maxBone = pair.maxBone
    }
    if (pair.flagged)
      intervals.push({
        prevIndex: i - 1,
        nextIndex: i,
        prevTime: samples[i - 1].time,
        nextTime: samples[i].time,
        ...pair
      })
  }
  return {
    intervals,
    summary: {
      sampleCount: samples.length,
      flaggedIntervals: intervals.length,
      maxDistance,
      maxBone,
      maxStep,
      maxSpeed,
      minDt
    }
  }
}

function straddle(samples, time) {
  const first = samples[0].time
  const last = samples[samples.length - 1].time
  if (time < first) return {inRange: false, reason: 'before'}
  if (time > last) return {inRange: false, reason: 'after'}
  let low = 0
  let high = samples.length - 1
  while (low < high) {
    const mid = (low + high + 1) >> 1
    if (samples[mid].time <= time) low = mid
    else high = mid - 1
  }
  if (low >= samples.length - 1) return {inRange: false, reason: 'at-end'}
  return {inRange: true, prevIndex: low, nextIndex: low + 1}
}

// Per-cut scan: for each instruction time, measure the pose change between the
// last sample at or before the cut and the first sample after it.
export function detectCutJumps(samples, options = {}) {
  validateSamples(samples)
  const {maxStep, maxSpeed, minDt} = resolveJumpOptions(options)
  const cutTimes = options.cutTimes
  if (!Array.isArray(cutTimes) || !cutTimes.length)
    throw new TypeError('detectCutJumps needs a non-empty cutTimes array')
  for (const time of cutTimes)
    if (!Number.isFinite(time)) throw new RangeError('cutTimes must contain finite seconds')

  const cuts = []
  let maxDistance = 0
  let maxBone = null
  let flaggedCount = 0
  let inRangeCount = 0
  for (const cutTime of cutTimes) {
    const span = straddle(samples, cutTime)
    if (!span.inRange) {
      cuts.push({cutTime, inRange: false, reason: span.reason})
      continue
    }
    inRangeCount++
    const previous = samples[span.prevIndex]
    const next = samples[span.nextIndex]
    const pair = comparePair(previous, next, maxStep, maxSpeed, minDt, true)
    if (pair.maxDistance > maxDistance) {
      maxDistance = pair.maxDistance
      maxBone = pair.maxBone
    }
    if (pair.flagged) flaggedCount++
    cuts.push({
      cutTime,
      inRange: true,
      prevIndex: span.prevIndex,
      nextIndex: span.nextIndex,
      prevTime: previous.time,
      nextTime: next.time,
      dt: pair.dt,
      maxBone: pair.maxBone,
      maxDistance: pair.maxDistance,
      flagged: pair.flagged,
      exceed: pair.exceed
    })
  }
  return {
    cuts,
    summary: {
      cutCount: cutTimes.length,
      inRangeCount,
      flaggedCount,
      maxDistance,
      maxBone,
      maxStep,
      minDt
    }
  }
}

// Convenience wrapper. Pass any subset of {frames, samples, cutTimes}. Support
// and jump options are read from options.support and options.jump.
export function analyzeMotion(input = {}, options = {}) {
  const result = {}
  if (input.frames !== undefined)
    result.support = segmentSupport(input.frames, options.support ?? {})
  if (input.samples !== undefined) {
    const jumpOptions = options.jump ?? {}
    const cutTimes = input.cutTimes ?? options.cutTimes
    if (cutTimes !== undefined)
      result.cuts = detectCutJumps(input.samples, {...jumpOptions, cutTimes})
    else
      result.jumps = detectSkeletonJumps(input.samples, jumpOptions)
  }
  if (!result.support && !result.cuts && !result.jumps)
    throw new TypeError('analyzeMotion needs frames and/or samples')
  return result
}

export default segmentSupport
