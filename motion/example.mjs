// No motion assets required. Run from the repository with Node.js 22.
import {Bone, Quaternion} from 'three'
import {createRetargeter} from './retarget.mjs'
import {createPerformance, blendPose, relaxedHand} from './performance.mjs'

const library = {
  hello: {intent:['greet'], intensity:3},
  nod: {intent:['greet'], intensity:2},
  turn: {intent:['embarrassed'], intensity:4},
  cross: {intent:['pout'], intensity:3}
}
const plan = createPerformance(library,[
  {at:19, intent:'greet', mood:'warm', duration:3},
  {at:81, intent:'embarrassed', mood:'shy', duration:5, tail:4},
  {at:170, intent:'pout', mood:'sulk', duration:6},
  {at:247, intent:'greet', mood:'warm', duration:3}
])
const source = {arm:new Bone()}
const avatar = {arm:new Bone()}
const transfer = createRetargeter(source,avatar)
const idle = {arm:new Quaternion()}
let peak = 0
for (let i=0;i<7200;i++) {
  const frame = plan.sample(i/24)
  // Replace this synthetic rotation with the user's animation mixer.
  source.arm.rotation.x = frame.id ? .4*Math.sin(frame.seconds*3) : 0
  transfer.update()
  idle.arm.setFromAxisAngle(avatar.arm.up, frame.channels.sway*.05)
  blendPose(avatar,idle,frame.weight)
  const hand = relaxedHand('left',frame)
  if (!Number.isFinite(hand.leftIndexProximal[0])) throw Error('Invalid hand target')
  peak = Math.max(peak,avatar.arm.quaternion.angleTo(idle.arm))
}
if (!(peak>.35 && peak<.5)) throw Error('Invalid rotation')
console.log('7200 frames',plan.events.map(e=>e.id),{peak})
