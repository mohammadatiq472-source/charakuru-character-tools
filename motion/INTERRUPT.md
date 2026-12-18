# Interrupting a gesture · 动作抢占

Use local rotations in one calibrated target rig. Read [performance.md](performance.md) first. One transition belongs to one character.

```js
import {crossfadePose, interruptTimeline} from './interrupt.mjs'

// Snapshot two consecutive displayed poses. Do not retain references to mixer buffers.
const previous = {arm: previousArm.clone(), smile: previousSmile}
const from = {arm: currentArm.clone(), smile: currentSmile}
const dt = intervalBetweenThoseFrames
function frame(to, elapsed) {
  return crossfadePose(from, to, elapsed, .68, {previous, dt}).pose
}
```

- Seconds are nonnegative. Duration defaults to 0.68 seconds. Evaluate a fresh destination pose every frame. On a new request capture the last two **displayed** poses again and retain the running clock. Do not insert a duplicate frame.
- Without previous and dt the curve starts with zero velocity. With both, incoming velocity decays over 96 ms. Quaternion extrapolation is capped at 0.23 radians. Scalar channels may overshoot, so clamp bounded controls in the host. Numeric arrays interpolate componentwise. Convert large Euler rotations to quaternions first.
- **Migration from cc1d1ca**. Match bone names before mixing. Align keys or supply missing neutral channels via the rest map in the fifth argument. Missing values, nonfinite inputs, incompatible types and invalid timing throw. Returned arrays and quaternions are independent.
- interruptTimeline accepts at + duration or at + length in seconds. Intervals are half-open. Latest start wins, last in array wins exact ties. An expired winner does not revive older gestures. This function selects a cue only. It does not resolve IK or schedule automatic retries. Do not restart the same action on every input tick.
- Apply foot support, task-space wrist paths, expression limits and contact checks in the host. Avoid applying a saved constraint twice. A hand can move continuously and still pass through the other forearm.

中文接入要点：按当前角色的骨名表校准，在同一局部坐标系保存前两帧真实显示的姿态。第五参数 previous、dt 传入前一帧和采样间隔，支持再打断。没有历史数据时从零速度起步。混合前对齐键或提供 rest。严格检查有限值和数组长度。时间线支持 length 与 duration，按最晚开始时间抢占，结束点不属于该段。持物、松手、避让、接触和情绪延续仍由宿主控制。
