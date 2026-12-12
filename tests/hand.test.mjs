import test from 'node:test'
import assert from 'node:assert/strict'
import { handTargets } from '../motion/hand.mjs'
import { segmentSupport, checkCutContinuity } from '../motion/support.mjs'

test('all 15 local rotations mirror across X for each amount', () => {
  for (const amount of [0, 0.4, 1]) {
    const left = handTargets('left', {amount})
    const right = handTargets('right', {amount})
    assert.equal(Object.keys(left).length, 15)
    for (const [key, [x,y,z]] of Object.entries(left)) {
      const [a,b,c] = right[key.replace('left','right')]
      assert.ok([x,y,z].every(Number.isFinite))
      assert.ok(a === x && b === -y && c === -z)
    }
  }
})

test('opening a single digit leaves its neighbours at rest', () => {
  const rest = handTargets('left')
  const out = {head:[0,0,0]}
  assert.equal(handTargets('left', {amount: i => i === 0 ? 1 : 0}, out), out)
  assert.deepEqual(out.head, [0,0,0])
  assert.ok(out.leftIndexIntermediate[2] > rest.leftIndexIntermediate[2])
  assert.deepEqual(out.leftMiddleIntermediate, rest.leftMiddleIntermediate)
  assert.deepEqual(out.leftThumbMetacarpal, rest.leftThumbMetacarpal)
  assert.ok(rest.leftLittleProximal[2] < rest.leftIndexProximal[2])
  handTargets('left', {curl:1}, out)
  assert.ok(out.leftIndexIntermediate[2] < rest.leftIndexIntermediate[2])
  assert.notDeepEqual(out.leftThumbMetacarpal, rest.leftThumbMetacarpal)
})

test('clamps controls and rejects invalid weights', () => {
  assert.deepEqual(handTargets('right',{amount:5}), handTargets('right',{amount:1}))
  assert.throws(() => handTargets('L'))
  assert.throws(() => handTargets('left',{amount:()=>NaN}))
  assert.throws(() => handTargets('left',{curl:Infinity}))
})

test('joint order and inherited property names do not affect measurements', () => {
  const a=[0,1,0], b=[0,2,0]
  assert.equal(checkCutContinuity({bones:{a,b}}, {bones:{b,a}}).maxDistance,0)
  const result = segmentSupport([{time:0,feet:[{id:'__proto__',point:[0,0,0]}]}])
  assert.equal(result.feet.__proto__.windowCount,1)
  assert.equal(Object.hasOwn(Object.prototype,'windowCount'),false)
  assert.throws(() => segmentSupport([{time:0,feet:{L:Array(3)}}]))
})
