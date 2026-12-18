# Motion 0.1 · 动作重定向与情绪待机

[角色窗口接入提示词](INTEGRATION.md) · [五分钟可执行示例](example.mjs) · [手势](README.md) · [支撑与切换检查](support.md)

从仓库根目录运行以下命令。示例用一根合成骨骼演示调用顺序，按 24 Hz 计算 7200 帧，不含角色动画。使用 Node.js 22 和仓库锁定的 Three.js。

```sh
npm ci --ignore-scripts
node motion/example.mjs
npm test
```

## 接入顺序

1. 为每个角色准备自己的骨名表和自然待机。让源和目标都处于静止姿态、相同朝向、正的均匀缩放。在角色局部场景完成校准，角色世界朝向另由宿主管理。
2. 用相同语义键建立两个对象，值为实际 THREE.Bone 实例。源和目标各自独立，不能互相挂接。VRMA 的 GLTFLoader 节点可以显式启用 allowNodes。源动画混合器第一次播放前创建重定向器，切换来源骨架时重新校准。
3. 逐帧先设置源动画时间，调用 update，再与已准备的目标待机局部四元数混合。只对已映射的骨骼混合。每帧从新姿态出发，避免叠加上一帧的偏移。
4. 最后应用角色手部目标、关节修形、足部支撑和衣发接触，更新世界矩阵后渲染。Body12 驱动见 [身体说明](../body12/README.md)。头部与表情由角色窗口适配。

```js
import {createRetargeter} from './motion/retarget.mjs'
import {createPerformance, blendPose} from './motion/performance.mjs'

// sourceHip、sourceArm、targetHip 和 targetArm 是宿主已经取得的节点。
const target = {hips:targetHip, leftUpperArm:targetArm}
const stream = createRetargeter(
  {hips:sourceHip, leftUpperArm:sourceArm}, target, {allowNodes:true}
)
const plan = createPerformance(
  {wave:{intent:['打招呼'],intensity:3}},
  [{at:2,intent:'打招呼',duration:4,mood:'warm',tail:2}]
)
function update(time, idleRotations, setClipTime) {
  const f = plan.sample(time)
  if (f.id) {
    setClipTime(f.id, f.seconds)
    stream.update()
  } else stream.reset()
  blendPose(target, idleRotations, f.weight)
  return f.channels
}
```

## 中途打断

Use motion/interrupt.mjs to blend a captured local pose to the first pose of the next action for up to 0.68 seconds.

## 接口与限制

- retarget.mjs 将每个源骨当前世界旋转乘以源静止世界旋转的逆，再乘目标静止世界旋转。按目标层级转回局部。只处理共同键的旋转。reset 只恢复这些目标骨骼。未映射节点由宿主管理。根位移、比例补偿、接触 IK、扭转分摊和 T/A 姿势差异要单独校准。使用普通自动更新的节点，手动矩阵和镜像骨架不属于测试范围。
- intent.mjs 的 selectMotion(catalog, intent, level, recent) 按规范化后完整意图或标签匹配，返回 ID 或 null。每条记录用 intent 字符串数组，可附 label、intensity、avoid 和 enabled。强度 1–5，最近三个 ID 降权，同分按目录顺序。未知请求保持待机。请先在对话层把自然语言解析为受控意图，并处理否定与歧义。
- performance.mjs 的 createPerformance 接受按时间排序的 cues。at 为起点，duration 为动作长度，attack 和 release 默认 0.35 和 0.55 秒，tail 默认为 2 秒。下一段要在前一段含尾段结束后开始。循环默认 300 秒。选择在建表时完成，循环重复同一编排。临时打断需宿主自行混合。
- sample 接受非负秒数。id 在空闲和情绪尾段为 null。weight 控制动作混合，feeling 控制情绪延续。channels 输出 breath、sway、tilt、gaze 四个归一化信号，按角色幅度映射到呼吸、重心、头部与视线。动作时间循环，呼吸使用连续时间。调用者应传入累计时间。
- emotion.mjs 的 sampleEmotion 支持 neutral、shy、sulk、warm。envelope 处理进入与衰减。relaxedHand 输出局部手指目标，单位和姿态约定见手势文档。切勿无条件覆盖原动作的手指关键帧。
- 无源动作、贴图、语音或第三方角色随此模块分发。按项目实际许可自行准备。示例通过不能证明某个角色视觉验收通过。

## English

Run the commands above from the repository root. The example evaluates a five-minute timeline using one synthetic bone. Supply your own clips and calibrated idle rotations. Map independent rest-pose rigs by semantic keys before starting playback. Set allowNodes for ordinary Three.js animation nodes. Update the source mixer before calling update, blend the mapped local rotations toward idle, then apply character-specific contacts and correctives. Root translation and IK remain host responsibilities.

Use controlled intents with exact labels, levels 1–5 and non-overlapping cues including emotional tails. Times are in seconds. The schedule repeats, while idle channels use elapsed time. The library supplies normalized signals and rotation helpers, not an animation player. Check actual motion in the target renderer.
