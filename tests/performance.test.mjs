import test from 'node:test'
import assert from 'node:assert/strict'
import {Bone, Object3D, Quaternion, Vector3} from 'three'
import {createPerformance, blendPose, relaxedHand} from '../motion/performance.mjs'
import {createRetargeter} from '../motion/retarget.mjs'
import {selectMotion} from '../motion/intent.mjs'

const library = {
  wave:{intent:['问候'], intensity:3},
  nod:{intent:['问候'], intensity:1},
  bow:{intent:['致谢'], avoid:['致谢']},
  hidden:{intent:['跳跃'], enabled:false}
}
test('controlled intent, strength, recent history and hard exclusions',()=>{
  assert.equal(selectMotion(library,'问候',1),'nod')
  assert.equal(selectMotion(library,'问候',3,['wave']),'nod')
  for(const q of ['不要问候','问','跳跃','致谢','']) assert.equal(selectMotion(library,q),null)
})
const cue = {at:10,duration:4,intent:'问候',mood:'warm',tail:2,level:3}
test('five minutes, tail after action, independent of sample order',()=>{
  const seq=createPerformance(library,[cue,{...cue,at:80}])
  assert.equal(seq.sample(10).weight,0)
  assert.equal(seq.sample(11).id,'wave')
  assert.equal(seq.sample(81).id,'nod')
  assert.equal(seq.sample(15).id,null)
  assert.ok(seq.sample(15).feeling>0)
  assert.equal(seq.sample(16).feeling,0)
  const first=seq.sample(13)
  for(let i=0;i<=7200;i++){
    const a=seq.sample(i/24)
    assert.ok([a.weight,a.feeling,...Object.values(a.channels)].every(Number.isFinite))
  }
  assert.equal(seq.sample(311).id,'wave')
  assert.deepEqual(seq.sample(13),first)
  assert.equal(Object.keys(relaxedHand('right',first)).length,15)
})
test('invalid timing and unknown cues fail before playback',()=>{
  for(const x of [{at:15},{at:299},{intent:'missing'},{duration:0},{level:6}]){
    assert.throws(()=>createPerformance(library,[cue,{...cue,at:100,...x}]))
  }
})
test('VRMA nodes, scoped reset and idle blend',()=>{
  const root=new Object3D(), a=new Object3D(), b=new Bone(), spare=new Bone()
  root.add(b,spare)
  const r=createRetargeter({arm:a},{arm:b},{allowNodes:true})
  spare.rotation.z=.25
  a.rotation.x=.8
  r.update()
  blendPose({arm:b},{arm:new Quaternion()},.5)
  assert.ok(Math.abs(b.rotation.x-.4)<1e-6)
  r.reset()
  assert.ok(Math.abs(spare.rotation.z-.25)<1e-6)
  assert.ok(Math.abs(b.rotation.x)<1e-6)
  assert.throws(()=>createRetargeter({x:b},{x:b}))
})
