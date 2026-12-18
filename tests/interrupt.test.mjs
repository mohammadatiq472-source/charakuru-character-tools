import test from 'node:test'
import assert from 'node:assert/strict'
import {Quaternion,Vector3} from 'three'
import {crossfadePose,interruptTimeline} from '../motion/interrupt.mjs'
test('bounded crossfade',()=>{const a={arm:new Quaternion(),weight:0},b={arm:new Quaternion().setFromAxisAngle(new Vector3(0,1,0),1.2),weight:1};let old=0;for(let i=0;i<=68;i++){const x=crossfadePose(a,b,i/100).pose;assert.ok(x.weight>=old);old=x.weight}assert.equal(crossfadePose(a,b,1).done,true)})
test('timeline',()=>{const e=[{at:0,duration:2,id:'a'},{at:4,duration:2,id:'b'}];assert.equal(interruptTimeline(e,1).target.id,'a');assert.equal(interruptTimeline(e,3).target,null);assert.equal(interruptTimeline(e,4).target.id,'b')})
