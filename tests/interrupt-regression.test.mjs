import test from 'node:test'
import assert from 'node:assert/strict'
import {Quaternion,Vector3} from 'three'
import {crossfadePose, interruptTimeline} from '../motion/interrupt.mjs'
import {createPerformance} from '../motion/performance.mjs'

test('moving wrist carries angular velocity through repeated interruptions',()=>{
  const dt=1/240
  const spin=t=>new Quaternion().setFromAxisAngle(new Vector3(.3,1,.2).normalize(),t*2.4)
  let a={w:spin(.37)},p={w:spin(.37-dt)}
  for(const t of [.13,.37,.61,.21]){
    const b={w:new Quaternion().setFromAxisAngle(new Vector3(1,0,0),t*2)}
    const at=x=>crossfadePose(a,b,x,.68,{previous:p,dt}).pose
    assert.ok(at(0).w.angleTo(a.w)<1e-6)
    const v0=a.w.angleTo(p.w)/dt,v1=at(dt).w.angleTo(a.w)/dt
    assert.ok(Math.abs(v1-v0)<.16)
    assert.ok(at(.68).w.angleTo(b.w)<1e-6)
    const next=at(t)
    p=at(t-dt)
    a=next
  }
})
test('hand arrays and asymmetric keys need rest values and independent storage',()=>{
  const a={f:[1,2,3],extra:new Quaternion()},b={f:[2,3,4],smile:.8}
  assert.throws(()=>crossfadePose(a,b,.34))
  const rest={smile:0,extra:new Quaternion()}
  const {pose}=crossfadePose(a,b,.34,.68,{rest})
  assert.deepEqual(pose.f,[1.5,2.5,3.5])
  assert.equal(pose.smile,.4)
  pose.extra.x=1
  assert.equal(a.extra.x,0)
  for (const value of [NaN,null,new Quaternion(),[],Infinity])
    assert.throws(()=>crossfadePose({x:1},{x:value},.68))
})
test('preemption respects time, gaps and plan length',()=>{
  const a={at:0,duration:8},b={at:2,duration:1}
  for(const list of [[a,b],[b,a]]){
    assert.equal(interruptTimeline(list,2).target,b)
    assert.equal(interruptTimeline(list,3).target,null)
  }
  const plan=createPerformance({wave:{intent:['hello']}},[{at:1,intent:'hello',duration:3}])
  assert.equal(interruptTimeline(plan.events,2).target.id,'wave')
  for(const duration of [0,Infinity,NaN,undefined])
    assert.throws(()=>interruptTimeline([{at:0,duration}],0))
})
