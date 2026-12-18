const TAU = Math.PI * 2
const GOLDEN_RATIO = 1.618033988749895
const INVERSE_GOLDEN_RATIO = 0.618033988749895

const profiles = {
  shy: {
    seed: 0x51a7,
    breath: [-0.05, 0.27, 0.37, 0.22],
    sway: [-0.08, 0.18, 0.113, 0.36],
    tilt: [-0.36, 0.18, 0.087, 0.3],
    gaze: [-0.5, 0.22, 0.173, 0.44]
  },
  sulk: {
    seed: 0x5a1c,
    breath: [-0.14, 0.24, 0.18, 0.2],
    sway: [0.08, 0.12, 0.047, 0.4],
    tilt: [0.44, 0.14, 0.039, 0.32],
    gaze: [0.34, 0.15, 0.061, 0.48]
  },
  warm: {
    seed: 0x6a2d,
    breath: [0.1, 0.36, 0.22, 0.18],
    sway: [0.05, 0.2, 0.091, 0.34],
    tilt: [0.14, 0.16, 0.067, 0.3],
    gaze: [0.26, 0.18, 0.127, 0.4]
  },
  neutral: {
    seed: 0x4e17,
    breath: [0, 0.32, 0.25, 0.16],
    sway: [0, 0.13, 0.071, 0.42],
    tilt: [0, 0.09, 0.053, 0.38],
    gaze: [0, 0.1, 0.097, 0.5]
  }
}

const clampUnit = value => Math.min(1, Math.max(0, value))
const mix = (from, to, amount) => from + (to - from) * amount
const smooth = value => value * value * (3 - 2 * value)

function assertFinite(value, name) {
  if (!Number.isFinite(value)) throw new TypeError(`${name} must be a finite number`)
}

function hash(index, seed) {
  let value = Math.imul(index ^ seed, 0x9e3779b1)
  value = Math.imul(value ^ (value >>> 15), 0x85ebca6b)
  value = Math.imul(value ^ (value >>> 13), 0xc2b2ae35)
  value ^= value >>> 16
  return (value >>> 0) / 0xffffffff * 2 - 1
}

function valueNoise(seconds, rate, seed) {
  const position = seconds * rate
  const left = Math.floor(position)
  const fraction = position - left
  const blend = fraction * fraction * fraction * (fraction * (fraction * 6 - 15) + 10)
  return mix(hash(left, seed), hash(left + 1, seed), blend)
}

function phase(seed) {
  return (hash(0, seed) + 1) * Math.PI
}

function sampleChannel(seconds, [bias, amplitude, frequency, irregularity], seed) {
  const primary = Math.sin(TAU * frequency * seconds + phase(seed))
  const secondary = Math.sin(TAU * frequency * GOLDEN_RATIO * seconds + phase(seed + 1))
  const drift = valueNoise(seconds, frequency * INVERSE_GOLDEN_RATIO, seed + 2)
  const depth = 1 + 0.16 * valueNoise(seconds, frequency * 0.21, seed + 3)
  const motion = (1 - irregularity) * primary + irregularity * (0.55 * secondary + 0.45 * drift)
  return bias + amplitude * depth * motion
}

function normalize(value, level) {
  const result = Math.tanh(value * level)
  return result === 0 ? 0 : result
}

export function sampleEmotion(mood, seconds, level = 1) {
  if (typeof mood !== 'string') throw new TypeError('mood must be a string')
  if (!Object.prototype.hasOwnProperty.call(profiles, mood)) throw new RangeError(`Unsupported mood: ${mood}`)
  assertFinite(seconds, 'seconds')
  assertFinite(level, 'level')
  if (level < 0) throw new RangeError('level must be at least 0')
  if (level === 0) return {breath: 0, sway: 0, tilt: 0, gaze: 0}

  const profile = profiles[mood]
  return {
    breath: normalize(sampleChannel(seconds, profile.breath, profile.seed + 11), level),
    sway: normalize(sampleChannel(seconds, profile.sway, profile.seed + 23), level),
    tilt: normalize(sampleChannel(seconds, profile.tilt, profile.seed + 37), level),
    gaze: normalize(sampleChannel(seconds, profile.gaze, profile.seed + 53), level)
  }
}

export function envelope(t, duration, attack, release) {
  assertFinite(t, 't')
  assertFinite(duration, 'duration')
  assertFinite(attack, 'attack')
  assertFinite(release, 'release')
  if (duration < 0) throw new RangeError('duration must be at least 0')
  if (attack < 0) throw new RangeError('attack must be at least 0')
  if (release < 0) throw new RangeError('release must be at least 0')
  if (duration === 0 || t < 0 || t >= duration) return 0

  let rise = attack
  let fall = release
  const transition = rise + fall
  if (transition > duration) {
    const scale = duration / transition
    rise *= scale
    fall *= scale
  }

  const entering = rise === 0 ? 1 : smooth(clampUnit(t / rise))
  const leaving = fall === 0 ? 1 : smooth(clampUnit((duration - t) / fall))
  return entering * leaving
}
