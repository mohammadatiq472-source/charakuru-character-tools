import test from 'node:test'
import assert from 'node:assert/strict'
import { envelope, sampleEmotion } from '../motion/emotion.mjs'

const moods = ['shy', 'sulk', 'warm', 'neutral']
const channels = ['breath', 'sway', 'tilt', 'gaze']

function assertNormalized(sample) {
  assert.deepEqual(Object.keys(sample).sort(), [...channels].sort())
  for (const channel of channels) {
    assert.ok(Number.isFinite(sample[channel]), `${channel} must be finite`)
    assert.ok(sample[channel] >= -1 && sample[channel] <= 1, `${channel} must stay normalized`)
  }
}

test('emotion samples are deterministic and normalized', () => {
  for (const mood of moods) {
    for (let index = -20; index <= 240; index++) {
      const seconds = index / 7
      const sample = sampleEmotion(mood, seconds, 0.75)
      assertNormalized(sample)
      assert.deepEqual(sample, sampleEmotion(mood, seconds, 0.75))
    }
  }
})

test('level controls strength and zero removes the idle', () => {
  for (const mood of moods) {
    assert.deepEqual(sampleEmotion(mood, 12.345, 0), {breath: 0, sway: 0, tilt: 0, gaze: 0})
    assert.notDeepEqual(sampleEmotion(mood, 12.345, 0.5), sampleEmotion(mood, 12.345, 1))
  }
})

test('moods produce distinct idle signatures', () => {
  const samples = moods.map(mood => sampleEmotion(mood, 18.75))
  for (let left = 0; left < samples.length; left++) {
    for (let right = left + 1; right < samples.length; right++) {
      assert.notDeepEqual(samples[left], samples[right])
    }
  }
})

test('idle remains continuous without a short repeating period', () => {
  for (const mood of moods) {
    const step = 1 / 120
    let previous = sampleEmotion(mood, 0)
    for (let index = 1; index <= 2400; index++) {
      const current = sampleEmotion(mood, index * step)
      for (const channel of channels) {
        assert.ok(Math.abs(current[channel] - previous[channel]) < 0.05, `${mood} ${channel} jumped`)
      }
      previous = current
    }

    for (let period = 1; period <= 30; period++) {
      let differs = false
      for (let seconds = 0; seconds <= 120; seconds++) {
        const first = sampleEmotion(mood, seconds)
        const repeated = sampleEmotion(mood, seconds + period)
        if (channels.some(channel => Math.abs(first[channel] - repeated[channel]) > 1e-3)) {
          differs = true
          break
        }
      }
      assert.equal(differs, true, `${mood} repeated with a ${period} second period`)
    }
  }
})

test('sampleEmotion rejects invalid inputs', () => {
  assert.throws(() => sampleEmotion(null, 0), TypeError)
  assert.throws(() => sampleEmotion('angry', 0), RangeError)
  assert.throws(() => sampleEmotion('shy', NaN), TypeError)
  assert.throws(() => sampleEmotion('shy', Infinity), TypeError)
  assert.throws(() => sampleEmotion('shy', 0, NaN), TypeError)
  assert.throws(() => sampleEmotion('shy', 0, -0.1), RangeError)
})

test('envelope enters, holds and releases in seconds', () => {
  assert.equal(envelope(-1, 10, 2, 3), 0)
  assert.equal(envelope(0, 10, 2, 3), 0)
  assert.equal(envelope(1, 10, 2, 3), 0.5)
  assert.equal(envelope(2, 10, 2, 3), 1)
  assert.equal(envelope(5, 10, 2, 3), 1)
  assert.equal(envelope(7, 10, 2, 3), 1)
  assert.equal(envelope(8.5, 10, 2, 3), 0.5)
  assert.equal(envelope(10, 10, 2, 3), 0)
  assert.equal(envelope(11, 10, 2, 3), 0)
})

test('envelope transitions are smooth and monotonic', () => {
  let previous = envelope(0, 12, 3, 4)
  for (let index = 1; index <= 1200; index++) {
    const current = envelope(index / 100, 12, 3, 4)
    assert.ok(Math.abs(current - previous) < 0.01)
    previous = current
  }

  let attack = envelope(0, 12, 3, 4)
  for (let index = 1; index <= 300; index++) {
    const current = envelope(index / 100, 12, 3, 4)
    assert.ok(current >= attack - 1e-12)
    attack = current
  }

  let release = envelope(8, 12, 3, 4)
  for (let index = 801; index < 1200; index++) {
    const current = envelope(index / 100, 12, 3, 4)
    assert.ok(current <= release + 1e-12)
    release = current
  }
})

test('envelope handles zero transitions and overlapping windows', () => {
  assert.equal(envelope(0, 5, 0, 1), 1)
  assert.equal(envelope(4.5, 5, 0, 1), 0.5)
  assert.equal(envelope(4.999, 5, 1, 0), 1)
  assert.equal(envelope(5, 5, 1, 0), 0)
  assert.equal(envelope(0, 2, 3, 1), 0)
  assert.equal(envelope(1.5, 2, 3, 1), 1)
  assert.equal(envelope(2, 2, 3, 1), 0)
  assert.equal(envelope(3, 0, 1, 1), 0)
})

test('envelope rejects invalid inputs', () => {
  assert.throws(() => envelope(NaN, 1, 0.1, 0.1), TypeError)
  assert.throws(() => envelope(0, Infinity, 0.1, 0.1), TypeError)
  assert.throws(() => envelope(0, 1, NaN, 0.1), TypeError)
  assert.throws(() => envelope(0, 1, 0.1, Infinity), TypeError)
  assert.throws(() => envelope(0, -1, 0.1, 0.1), RangeError)
  assert.throws(() => envelope(0, 1, -0.1, 0.1), RangeError)
  assert.throws(() => envelope(0, 1, 0.1, -0.1), RangeError)
})
