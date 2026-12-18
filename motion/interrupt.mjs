import {Quaternion} from 'three'

function validPose(pose) {
  if (!pose || typeof pose !== 'object' || Array.isArray(pose)) throw new TypeError('Expected pose map')
}
function get(pose,key) {
  return Object.hasOwn(pose,key) ? pose[key] : undefined
}
function interpolate(a,b,prev,amount,carry) {
  if (Number.isFinite(a) && Number.isFinite(b) && Number.isFinite(prev)) {
    const result = (1-amount)*(a+(a-prev)*carry)+amount*b
    if (Number.isFinite(result)) return result
  }
  if ([a,b,prev].every(q=>q?.isQuaternion && Math.abs(q.lengthSq()-1)<1e-4)) {
    const step = a.clone().multiply(prev.clone().invert()).normalize()
    const angle = step.angleTo(new Quaternion())
    const extrapolation = angle ? Math.min(carry,.23/angle) : 0
    const q = new Quaternion().slerp(step,extrapolation).multiply(a)
    return q.normalize().slerp(b,amount).normalize()
  }
  if ([a,b,prev].every(x=>Array.isArray(x) && x.length === a.length && x.length>0)) {
    return Array.from(a,(value,i)=>interpolate(value,b[i],prev[i],amount,carry))
  }
  throw new TypeError('Align keys or supply rest values. Use finite numbers, equal arrays or unit quaternions.')
}

// Pass the last two rendered poses (not raw clip samples) to preserve outgoing velocity.
export function crossfadePose(from,to,seconds,duration=.68,{previous,dt,rest={}}={}) {
  validPose(from); validPose(to); validPose(rest)
  if (!Number.isFinite(seconds)||seconds<0||!Number.isFinite(duration)||duration<=0)
    throw new RangeError('Invalid time')
  if (previous!==undefined) {
    validPose(previous)
    if (!Number.isFinite(dt)||dt<=0) throw new RangeError('Previous frame needs positive dt')
  }
  const x=Math.min(1,seconds/duration)
  const amount=x*x*(3-2*x)
  const carry=previous ? -.096*Math.expm1(-seconds/.096)/dt : 0
  const entries=[]
  for (const key of new Set([...Object.keys(from),...Object.keys(to)])) {
    const a=Object.hasOwn(from,key)?from[key]:get(rest,key)
    const b=Object.hasOwn(to,key)?to[key]:get(rest,key)
    const p=previous && Object.hasOwn(previous,key)?previous[key]:a
    entries.push([key,interpolate(a,b,p,amount,carry)])
  }
  return {amount,pose:Object.fromEntries(entries),done:x===1}
}

// Latest started cue preempts previous cues. An ended cue does not resume its predecessor.
export function interruptTimeline(events,at,duration=.68) {
  if (!Array.isArray(events)||!Number.isFinite(at)||at<0) throw new TypeError('timeline')
  if (!Number.isFinite(duration)||duration<=0) throw new RangeError('duration')
  let target=null
  for (const e of events) {
    const length=e?.duration??e?.length
    if (!Number.isFinite(e?.at)||e.at<0||!Number.isFinite(length)||length<=0)
      throw new RangeError('Invalid cue')
    if (e.at<=at && (!target || e.at>=target.at)) target=e
  }
  if (target && at>=target.at+(target.duration??target.length)) target=null
  return {target,seconds:target?at-target.at:0,duration}
}
