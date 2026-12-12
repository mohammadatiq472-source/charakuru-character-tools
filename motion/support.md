# 足底支撑滑动与切指令骨架跳变检测

纯 JavaScript，无渲染器依赖。世界坐标以米为单位、Y 向上。模块只读取数值样本，不接触网格、骨骼对象或渲染帧。提供两类运动检查：连续支撑阶段脚底是否水平滑动，以及切换指令瞬间骨架是否出现位置跳变。

English: pure JavaScript with metre world coordinates, Y up. The module reads numeric samples only. It checks horizontal foot sliding during continuous contact and per-bone pose jumps across an instruction change.

## 输入约定

- 每只脚每帧提供一个代表点 `[x, y, z]`（米），例如脚跟或足底投影中心。水平漂移在 XZ 平面计算，Y 用于判断是否着地。
- 地面是水平面 `y = groundY`（默认 0）。脚点满足 `y - groundY <= contactTolerance` 即视为着地，低于地面也算着地并计入 `penetration`。
- 帧时间与采样时间必须严格递增，单位秒。
- 每个样本的脚 id 集合或骨骼名集合必须一致，否则抛错。
- 未知或非法输入（空数组、时间倒退、坐标非有限数、重复脚 id 等）会抛出 `TypeError` 或 `RangeError`。

导出：`segmentSupport`、`checkCutContinuity`、`detectCutJumps`、`detectSkeletonJumps`、`analyzeMotion`，以及常量 `SUPPORT_DEFAULTS`、`JUMP_DEFAULTS`。

## 足底支撑滑动

`segmentSupport(frames, options)` 把连续帧切成“同一只脚持续着地”的窗口。脚一旦离地，该窗口关闭，下次落地重新开窗，因此一个跨腾空的步伐位移不会被误算为滑动。不同脚分别成窗，双支撑阶段两脚各自统计。

```js
import {segmentSupport} from './motion/support.mjs'

// 每帧：时间（秒）+ 每只脚的足底代表点（米）
const frames = [
  {time: 0.00, feet: {L: [0.00, 0, 0], R: [0.20, 0.05, 0]}},
  {time: 0.03, feet: {L: [0.00, 0, 0], R: [0.20, 0.05, 0]}},
  {time: 0.06, feet: {L: [0.00, 0.05, 0], R: [0.20, 0, 0]}}
]

const report = segmentSupport(frames, {groundY: 0, contactTolerance: 0.002, slideTolerance: 0.003})
console.log(report.summary.maxDrift)   // 米，最大水平漂移
console.log(report.windows[0].sliding) // 超过 slideTolerance 即 true
```

English:

```js
import {segmentSupport} from './motion/support.mjs'

const report = segmentSupport(frames) // defaults: ground 0, contact 2 mm, slide 3 mm
for (const window of report.windows) {
  console.log(window.foot, window.frameCount, window.maxDrift, window.sliding)
}
```

窗口字段：`foot`、`startIndex`、`endIndex`、`startTime`、`endTime`、`frameCount`、`maxDrift`（相对窗口首点的最大水平位移）、`netDrift`（首末水平距离）、`pathLength`（水平路径长）、`penetration`（最大入地深度）、`lift`（窗口内最高点相对地面）、`sliding`（`maxDrift > slideTolerance`）。`summary` 给出帧数、窗口数、滑动窗口数、全局最大漂移与最大入地深度。

## 切指令骨架跳变

三条路径：

- `checkCutContinuity(before, after, options)`：给定切换瞬间新旧两个姿势快照，逐骨骼比较位置差。切换应保持关节位置连续，任何超过 `maxStep` 的骨骼都判为跳变。这是最严格的姿态连续性检查，时间可相同（`dt = 0`）。
- `detectCutJumps(samples, {cutTimes, ...})`：对一条已采样时间序列，在每个 `cutTime` 处取“切点前最后一个样本”和“切点后第一个样本”，报告跨切点的逐骨骼位移，默认按绝对位移 `maxStep` 判定。
- `detectSkeletonJumps(samples, options)`：整段扫描，只把“位移既超过 `maxStep` 又超过 `maxSpeed`，或零时间位移”的相邻对判为异常，用于发现脱离指令时间的坏数据或瞬移。

```js
import {checkCutContinuity, detectCutJumps, detectSkeletonJumps} from './motion/support.mjs'

// 1) 同一时刻的切换前后两个姿势
const jump = checkCutContinuity(
  {time: 0.50, bones: {hip: [0, 1.0, 0], hand: [0, 1.2, 0]}},
  {time: 0.50, bones: {hip: [0, 1.0, 0], hand: [0.05, 1.2, 0]}},
  {maxStep: 0.01}
)
console.log(jump.flagged, jump.maxBone, jump.maxDistance) // true 'hand' 0.05

// 2) 一条时间序列，只在给定指令时刻检查
const cuts = detectCutJumps(samples, {cutTimes: [0.50, 1.20], maxStep: 0.01})
for (const cut of cuts.cuts) console.log(cut.cutTime, cut.inRange, cut.maxDistance, cut.flagged)

// 3) 整段异常扫描
const scan = detectSkeletonJumps(samples)
console.log(scan.summary.flaggedIntervals, scan.summary.maxBone)
```

English:

```js
const jump = checkCutContinuity(beforePose, afterPose, {maxStep: 0.001})
if (jump.flagged) console.warn('pose snap on', jump.maxBone, jump.maxDistance, 'm')
```

`checkCutContinuity` 返回 `{dt, bones, maxBone, maxDistance, flagged}`。`detectCutJumps` 返回 `{cuts, summary}`，每个 cut 含 `inRange`（切点是否落在采样区间内）、`prevTime`、`nextTime`、`dt`、`maxBone`、`maxDistance`、`flagged` 与 `exceed`（超阈值骨骼列表）。`detectSkeletonJumps` 返回 `{intervals, summary}`。切点落在采样区间之前或之后时 `inRange` 为 false 且给出 `reason`。

## 合并入口

`analyzeMotion({frames, samples, cutTimes}, {support, jump})` 按传入内容分别运行。返回 `support`（脚底），以及 `cuts`（给了 `cutTimes`）或 `jumps`（未给 `cutTimes`）。两类输入都给时同时返回。

## 默认阈值

| 选项 | 默认 | 单位 | 含义 |
| --- | --- | --- | --- |
| groundY | 0 | 米 | 地面高度 |
| contactTolerance | 0.002 | 米 | 距地不超过此值视为着地 |
| slideTolerance | 0.003 | 米 | 水平漂移超过此值判为滑动 |
| maxStep | 0.01 | 米 | 单骨骼绝对位移阈值 |
| maxSpeed | 6 | 米/秒 | 整段扫描的速度阈值 |
| minDt | 1e-6 | 秒 | 不大于此间隔视为零时间位移 |

所有阈值都可按参数覆盖。

## 限制

- 每只脚只用一个代表点。多点足底、滚动着地或形变脚需先自行聚合为一个稳定参考点，否则结果只反映该点。
- 地面按单一水平面 `y = groundY` 处理，不支持斜面、台阶或地形起伏。
- 只统计水平（XZ）漂移，垂直方向仅用于判断着地与报告入地深度，不分析抬脚高度轨迹。
- 滑动判定是窗口内相对首点的几何最大位移，不代表受力或真实滑移速度。
- 采样率直接影响结果。稀疏采样可能漏掉细小滑动，也可能把相邻两步合并或拆分。
- 切点跳变依赖采样是否刚好跨在指令边界。要做“切换前后位置应完全一致”的严格判断，请用同一时刻的两个姿势快照调用 `checkCutContinuity`。
- `detectCutJumps` 按绝对位移判定，正常快速动作也可能超过 `maxStep`，需按动作幅度调整。整段扫描 `detectSkeletonJumps` 额外用 `maxSpeed` 抑制正常快速运动的误报。
- 本工具只做数值检查，不做骨骼求解、蒙皮、修正或渲染，也不涉及手部或页面。
- 不保证连续碰撞或帧间穿越检测，只比较给定采样点。

## 测试

```sh
node --test tests/support.test.mjs
```

覆盖：腾空重置、双支撑并行窗口、接触容差边界、入地深度、单帧窗口、对象与数组两种脚形、滑动判定、切点干净与瞬移对照、异常输入拒绝。
