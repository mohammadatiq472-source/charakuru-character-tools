// Normalized T pose, Y up, left fingers along +X and palm facing -Y.
// All output channels are local degrees, applied in YXZ Euler order.
const digits = ['Index', 'Middle', 'Ring', 'Little']
const joints = ['Proximal', 'Intermediate', 'Distal']
const rest = [[6, 6, 3], [7, 8, 4], [9, 10, 5], [10, 10, 6]]
const open = [[2, 1, 1], [0, 2, 1], [2, 4, 2], [3, 6, 3]]
const fan = [-6, -1, 3, 8]
const clamp = x => Math.min(1, Math.max(0, x))
const mix = (a, b, t) => a + (b - a) * t

/**
 * Fill all fifteen joints even while releasing a gesture. Leave wrist ownership
 * to the arm controller. amount may be a number or a per-digit function
 * (index 0..3, thumb 4). Blend these targets before applying to a live rig.
 */
export function handTargets(side, { amount = 0, curl = 0, spread = 1, thumb = 0 } = {}, out = {}) {
  if (side !== 'left' && side !== 'right') throw new TypeError('Invalid hand side')
  if (![curl, spread, thumb].every(Number.isFinite)) throw new TypeError('Invalid hand controls')
  const sign = side === 'left' ? 1 : -1
  const bend = clamp(curl)
  const width = clamp(spread)
  const weight = i => {
    const value = typeof amount === 'function' ? amount(i) : amount
    if (!Number.isFinite(value)) throw new TypeError('Invalid digit weight')
    return clamp(value)
  }
  for (let i = 0; i < 4; i++) {
    const a = weight(i)
    for (let j = 0; j < 3; j++) {
      const flex = mix(rest[i][j], open[i][j], a) + bend * (1 + i * .11) * [17, 23, 12][j]
      const splay = j === 0 ? mix([1, 0, -1, -2][i], fan[i] * width, a) : 0
      out[side + digits[i] + joints[j]] = [0, sign * splay, -sign * flex]
    }
  }
  // The thumb points diagonally forward. Keep its web open and rotate
  // toward the palm independently of the other four digits.
  const a = weight(4)
  const tuck = clamp(.55 * bend + thumb)
  out[side + 'ThumbMetacarpal'] = [mix(12, 4, a) + 9 * tuck, sign * (mix(10, -3, a) + 8 * tuck), -sign * (5 + 7 * tuck)]
  out[side + 'ThumbProximal'] = [4 + 5 * tuck, sign * (4 + 6 * tuck), -sign * mix(6, 2, a)]
  out[side + 'ThumbDistal'] = [3 + 7 * tuck, sign * (4 + 8 * tuck), -sign * mix(4, 1, a)]
  return out
}
