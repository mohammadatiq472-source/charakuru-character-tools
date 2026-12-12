import test from 'node:test'
import assert from 'node:assert/strict'
import {
  segmentSupport,
  detectCutJumps,
  detectSkeletonJumps,
  checkCutContinuity,
  analyzeMotion
} from '../motion/support.mjs'

function close(actual, expected, eps = 1e-9) {
  assert.ok(Math.abs(actual - expected) <= eps, `expected ${actual} to be within ${eps} of ${expected}`)
}

function framesFrom(count, footAt) {
  const frames = []
  for (let i = 0; i < count; i++) frames.push({time: i / 30, feet: footAt(i)})
  return frames
}

function summaryOf(windows) {
  return windows.map(w => ({foot: w.foot, startIndex: w.startIndex, endIndex: w.endIndex, frameCount: w.frameCount}))
}

test('airborne gap resets the support window per foot', () => {
  const frames = framesFrom(12, i => ({
    L: i <= 4 ? [0.0003 * (i % 2), 0, 0] : i <= 7 ? [0, 0.05, 0] : [1, 0, 0],
    R: [0.2, 0.05, 0]
  }))
  const {windows, feet, summary} = segmentSupport(frames)
  assert.equal(summary.windowCount, 2)
  assert.deepEqual(summaryOf(windows), [
    {foot: 'L', startIndex: 0, endIndex: 4, frameCount: 5},
    {foot: 'L', startIndex: 8, endIndex: 11, frameCount: 4}
  ])
  // A 1 metre relocation between steps must not read as sliding drift.
  close(summary.maxDrift, 0.0003, 1e-9)
  assert.equal(summary.slidingWindows, 0)
  assert.equal(feet.L.windowCount, 2)
  assert.equal(feet.R, undefined)
})

test('continuous contact with drift is flagged as sliding', () => {
  const frames = framesFrom(6, i => ({L: [0.002 * i, 0, 0]}))
  const {windows, summary} = segmentSupport(frames)
  assert.equal(windows.length, 1)
  close(windows[0].maxDrift, 0.01)
  close(windows[0].netDrift, 0.01)
  assert.equal(windows[0].sliding, true)
  assert.equal(summary.slidingWindows, 1)
})

test('contact tolerance boundary, lift and penetration are reported', () => {
  const atTolerance = framesFrom(3, () => ({L: [0, 0.002, 0]}))
  assert.equal(segmentSupport(atTolerance).windows.length, 1)

  const aboveTolerance = framesFrom(3, () => ({L: [0, 0.0025, 0]}))
  assert.equal(segmentSupport(aboveTolerance).windows.length, 0)

  const sunken = framesFrom(3, () => ({L: [0, -0.001, 0]}))
  const sunkenWindow = segmentSupport(sunken).windows[0]
  close(sunkenWindow.penetration, 0.001)
  close(sunkenWindow.lift, -0.001)
})

test('overlapping double-support feet are tracked independently', () => {
  const frames = framesFrom(10, i => ({
    L: i <= 5 ? [0, 0, 0] : [0, 0.05, 0],
    R: i >= 3 ? [0.2, 0, 0] : [0.2, 0.05, 0]
  }))
  const {windows, feet} = segmentSupport(frames)
  assert.deepEqual(summaryOf(windows), [
    {foot: 'L', startIndex: 0, endIndex: 5, frameCount: 6},
    {foot: 'R', startIndex: 3, endIndex: 9, frameCount: 7}
  ])
  assert.equal(feet.L.windowCount, 1)
  assert.equal(feet.R.windowCount, 1)
})

test('a single contact frame still forms a window', () => {
  const frames = framesFrom(3, i => ({L: i === 1 ? [0, 0, 0] : [0, 0.05, 0]}))
  const {windows} = segmentSupport(frames)
  assert.equal(windows.length, 1)
  assert.equal(windows[0].frameCount, 1)
  assert.equal(windows[0].maxDrift, 0)
})

test('object and array foot forms produce identical support windows', () => {
  const values = [0, 0.001, 0.001, 0.05, 0.05, 0]
  const objectFrames = framesFrom(6, i => ({L: [values[i], i === 3 || i === 4 ? 0.05 : 0, 0]}))
  const arrayFrames = framesFrom(6, i => ([{id: 'L', point: [values[i], i === 3 || i === 4 ? 0.05 : 0, 0]}]))
  assert.deepEqual(
    summaryOf(segmentSupport(objectFrames).windows),
    summaryOf(segmentSupport(arrayFrames).windows)
  )
})

test('segmentSupport rejects malformed input', () => {
  assert.throws(() => segmentSupport([]), /non-empty/)
  assert.throws(() => segmentSupport(null), /non-empty/)
  assert.throws(() => segmentSupport([
    {time: 0, feet: {L: [0, 0, 0]}},
    {time: 0, feet: {L: [0, 0, 0]}}
  ]), /strictly increasing/)
  assert.throws(() => segmentSupport([
    {time: 1, feet: {L: [0, 0, 0]}},
    {time: 0.5, feet: {L: [0, 0, 0]}}
  ]), /strictly increasing/)
  assert.throws(() => segmentSupport([
    {time: 0, feet: {L: [0, 0, 0]}},
    {time: 1, feet: {L: [0, 0, 0], R: [0, 0, 0]}}
  ]), /same foot ids/)
  assert.throws(() => segmentSupport([{time: 0, feet: {L: [0, 0]}}]), /\[x,y,z\]/)
  assert.throws(() => segmentSupport([{time: 0, feet: {L: [0, NaN, 0]}}]), /\[x,y,z\]/)
  assert.throws(() => segmentSupport([{time: 0, feet: [
    {id: 'L', point: [0, 0, 0]},
    {id: 'L', point: [0, 0, 0]}
  ]}]), /repeats foot id/)
  assert.throws(() => segmentSupport([{time: 0, feet: {}}]), /must not be empty/)
  assert.throws(() => segmentSupport([{time: 0, feet: {L: [0, 0, 0]}}], {contactTolerance: -1}), /contactTolerance/)
  assert.throws(() => segmentSupport([{time: 0, feet: {L: [0, 0, 0]}}], {groundY: Infinity}), /groundY/)
  assert.throws(() => segmentSupport([{time: 0, feet: {L: [0, 0, 0]}}], {slideTolerance: -0.1}), /slideTolerance/)
})

test('custom ground height moves the contact plane', () => {
  const frames = framesFrom(4, () => ({L: [0, 0.1, 0]}))
  assert.equal(segmentSupport(frames).windows.length, 0)
  assert.equal(segmentSupport(frames, {groundY: 0.1}).windows.length, 1)
})

test('checkCutContinuity flags a same-instant pose snap', () => {
  const before = {time: 0.5, bones: {hip: [0, 1, 0], hand: [0, 1.2, 0]}}
  const steady = checkCutContinuity(before, {time: 0.5, bones: {hip: [0, 1, 0], hand: [0, 1.2, 0]}})
  assert.equal(steady.flagged, false)
  assert.equal(steady.maxDistance, 0)

  const snapped = checkCutContinuity(before, {time: 0.5, bones: {hip: [0, 1, 0], hand: [0.05, 1.2, 0]}})
  assert.equal(snapped.flagged, true)
  assert.equal(snapped.maxBone, 'hand')
  close(snapped.maxDistance, 0.05)
  const hand = snapped.bones.find(b => b.name === 'hand')
  assert.equal(hand.flagged, true)

  assert.throws(() => checkCutContinuity(
    {bones: {hip: [0, 1, 0]}},
    {bones: {hip: [0, 1, 0], hand: [0, 1, 0]}}
  ), /same bone names/)
  assert.throws(() => checkCutContinuity({time: NaN, bones: {hip: [0, 1, 0]}}, {time: 0, bones: {hip: [0, 1, 0]}}), /finite/)
  assert.throws(() => checkCutContinuity({time: 1, bones: {hip: [0, 1, 0]}}, {time: 0.5, bones: {hip: [0, 1, 0]}}), /earlier/)
})

function boneSeries(count, handAt) {
  const samples = []
  for (let i = 0; i < count; i++)
    samples.push({time: i / 30, bones: {hip: [0, 1, 0], hand: handAt(i)}})
  return samples
}

test('detectCutJumps separates clean and teleport cuts and reports range', () => {
  const clean = boneSeries(8, i => [0.001 * i, 1.2, 0])
  const cleanCut = detectCutJumps(clean, {cutTimes: [clean[4].time]}).cuts[0]
  assert.equal(cleanCut.inRange, true)
  assert.equal(cleanCut.flagged, false)
  close(cleanCut.maxDistance, 0.001)

  const snapped = boneSeries(8, i => i === 5 ? [0.5, 1.2, 0] : [0.001 * i, 1.2, 0])
  const snapCut = detectCutJumps(snapped, {cutTimes: [snapped[4].time]}).cuts[0]
  assert.equal(snapCut.flagged, true)
  assert.equal(snapCut.maxBone, 'hand')
  assert.ok(snapCut.maxDistance > 0.4)

  const outOfRange = detectCutJumps(clean, {cutTimes: [-1, 100]})
  assert.deepEqual(outOfRange.cuts.map(c => c.reason), ['before', 'after'])
  assert.equal(outOfRange.summary.inRangeCount, 0)

  assert.throws(() => detectCutJumps(clean, {}), /cutTimes/)
  assert.throws(() => detectCutJumps(clean, {cutTimes: [NaN]}), /finite/)
})

test('detectSkeletonJumps only flags anomalous intervals', () => {
  const smooth = boneSeries(8, i => [0.001 * i, 1.2, 0])
  assert.equal(detectSkeletonJumps(smooth).summary.flaggedIntervals, 0)

  // Jump to a new baseline and keep moving: exactly one interval is discontinuous.
  const anomaly = boneSeries(8, i => i < 5 ? [0.001 * i, 1.2, 0] : [10 + 0.001 * (i - 5), 1.2, 0])
  const report = detectSkeletonJumps(anomaly)
  assert.equal(report.summary.flaggedIntervals, 1)
  assert.equal(report.intervals[0].maxBone, 'hand')
  assert.ok(report.summary.maxDistance > 9)

  assert.throws(() => detectSkeletonJumps([
    {time: 0, bones: {hip: [0, 1, 0]}},
    {time: 0.1, bones: {hip: [0, 1, 0], hand: [0, 1, 0]}}
  ]), /same bone names/)
  assert.throws(() => detectSkeletonJumps([{time: 0, bones: {hip: [0, 1, 0]}}], {maxStep: -1}), /maxStep/)
})

test('analyzeMotion combines checks and validates its input', () => {
  const frames = framesFrom(4, () => ({L: [0, 0, 0]}))
  const samples = boneSeries(4, i => [0.001 * i, 1.2, 0])
  const combined = analyzeMotion({frames, samples, cutTimes: [samples[1].time]})
  assert.ok(combined.support)
  assert.ok(combined.cuts)
  assert.equal(combined.jumps, undefined)

  const jumpsOnly = analyzeMotion({samples})
  assert.ok(jumpsOnly.jumps)
  assert.equal(jumpsOnly.cuts, undefined)

  assert.throws(() => analyzeMotion({}), /frames and\/or samples/)
})
