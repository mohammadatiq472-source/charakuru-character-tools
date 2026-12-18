import {sampleEmotion, envelope} from './emotion.mjs'
import {selectMotion} from './intent.mjs'
import {handTargets} from './hand.mjs'

// A seekable timeline: no per-frame randomness and no dependence on frame rate.
export function createPerformance(catalog, cues, {duration=300, idle='neutral'}={}) {
  if (!Number.isFinite(duration) || duration<=0) throw new RangeError('Invalid duration')
  sampleEmotion(idle,0)
  const history = []
  let end = 0
  const events = cues.map(cue => {
    const {at, intent, level=3, mood=idle, tail=2, attack=.35, release=.55} = cue
    const id = selectMotion(catalog,intent,level,history)
    const length = cue.duration
    if (!id) throw new Error('Unresolved intent: '+intent)
    if (![at,length,tail,attack,release].every(Number.isFinite) ||
        at<end || length<=0 || tail<0 || attack<=0 || release<=0 ||
        at+length+tail>duration) throw new RangeError('Invalid or overlapping cue')
    sampleEmotion(mood,0)
    history.push(id)
    end = at+length+tail
    return Object.freeze({at,id,length,tail,attack,release,mood,level})
  })
  function sample(time) {
    if (!Number.isFinite(time) || time<0) throw new RangeError('Invalid time')
    const t = time % duration
    const e = events.find(x=>x.at<=t && t<x.at+x.length+x.tail)
    const local = e ? t-e.at : 0
    const weight = e ? envelope(local,e.length,e.attack,e.release) : 0
    const feeling = e ? envelope(local,e.length+e.tail,e.attack,e.tail||e.release)*e.level/5 : 0
    const channels = sampleEmotion(idle,time)
    if (e) {
      const expressive = sampleEmotion(e.mood,time)
      for (const k of Object.keys(channels)) channels[k] += feeling*(expressive[k]-channels[k])
    }
    return {id:e && local<e.length ? e.id : null, seconds:e ? Math.min(local,e.length) : 0,
      mood:e?.mood??idle, weight, feeling, channels}
  }
  return {events:Object.freeze(events),sample}
}

// Caller supplies the idle local rotations, not the skeleton's T pose.
// The mixer and retargeter must supply a fresh action pose before each call.
export function blendPose(bones, idle, weight) {
  if (!Number.isFinite(weight) || weight<0 || weight>1) throw new RangeError('Invalid weight')
  for (const [name,node] of Object.entries(bones)) {
    if (idle[name]) node.quaternion.slerp(idle[name],1-weight)
  }
}

export function relaxedHand(side, frame) {
  const tension = frame.mood==='shy' ? .32 : frame.mood==='sulk' ? .45 : .12
  return handTargets(side,{amount:.08,spread:.55,curl:tension*frame.feeling})
}
