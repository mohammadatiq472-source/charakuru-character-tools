# 手部姿势与动作检查 · Hand poses and motion checks

[共享动作与待机](performance.md) · [接入提示词](INTEGRATION.md)

[支撑脚与切换检查](support.md) · [动作验收流程](../skills/character-motion-review/SKILL.md)

手部模块生成局部旋转目标，调用者负责时间、手腕、手臂和骨架适配。先用一个食指检查屈曲方向，再接入整只手。标准化 T 姿下，角色左手指尖朝 +X，掌心朝 −Y，拇指斜向 +Z。右手关于 X 镜像。输出为角度，旋转顺序 YXZ。

```js
import { handTargets } from './motion/hand.mjs'

const pose = {}
function raiseHand(t) {
  // t in seconds, measured from the start of the gesture
  handTargets('left', {
    amount: i => {
      const u = Math.max(0, Math.min(1, (t - .04 * i) / .42))
      return u * u * (3 - 2 * u)
    },
    spread: .75
  }, pose)
  return pose
}
console.log(raiseHand(.20).leftIndexProximal)
```

| 控制 | 用法 |
| --- | --- |
| amount | 0 为自然下垂，1 为展开。也可传函数，食、中、无名、小指依次为 0–3，拇指为 4 |
| curl | 0–1，额外弯曲四指并带动拇指，最大值用于松握 |
| spread | 0–1，控制张开时的分指角度 |
| thumb | 0–1，额外收拇指，虎口形状需在实模确认 |

动作被打断时，保留当前角度和角速度，让手指、腕、肘分别追踪新目标。直接写入目标会跳变。举手时可先动肩肘，再展腕、分指，收手时让小指先回弯。逐帧检查虎口、指缝和袖口。

### Integration notes

The example generates all 15 finger targets on one hand. Use a normalized T pose with left fingers along +X, palm down (−Y), thumb toward +Z. Mirror across X for the right hand. Convert degrees to radians and apply local YXZ rotations **after smoothing**. Map names to your rig and skip missing joints. Verify your axes before applying these values to raw armatures. No contact solver or grip constraints are included.

Use `segmentSupport` for a fixed sole landmark per foot in world metres. Compare simultaneous before/after bone snapshots with `checkCutContinuity`. A cut between successive frames also contains intentional motion.

```sh
node --test tests/hand.test.mjs tests/support.test.mjs
```
