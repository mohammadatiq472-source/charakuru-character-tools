# Body12 · 无头共享素体

> **★ 当前默认主推版本：[`body12/v3_1_pro/`（Body12 v3.1-Pro · 2026-12-23）](./v3_1_pro/README.md)**  
> 新项目与角色换装默认请直接使用 **[`Body12_v3_1_pro.vrm`](./v3_1_pro/Body12_v3_1_pro.vrm)**（`4.56 MB` 原生自包含 **VRM 1.0 + MToon 1.0**，100% 手工四边 **CC0-1.0** 底盘，零私有 JS 驱动，完成裸肩/腋下 7 圈加密 + 66 骨 `0°` 静止姿态 + 6 Twist & 4 原生肩弯约束 + 双胸 SpringBone + 三体型校准 + 48 形态键含法线增量 + 17 解剖遮罩 + 0 负 UV LOD0/1/2，GPU 显存 `13.33 MB`）。验证命令：`node body12/v3_1_pro/verify_v3_1_pro.mjs`。  
> 历史基线 [`body12/v3_pro/`（Body12 v3-Pro · 2026-12-22）](./v3_pro/README.md) 原封不动保留以兼容既有接入。

---

## 历史兼容归档版（v2.1 · 本目录）

[下载 Body12.glb (v2.1)](./Body12.glb) · [接入提示词](./INTEGRATION.md) · [颈口数据 (v2.1)](./neck.json) · [Three.js 驱动 (v2.1)](./driver.mjs) · [验证 (v2.1)](./verify.mjs)

Body12 v2.1 is kept here for backward compatibility with existing avatars. For all new work, use **[Body12 v3.1-Pro (`body12/v3_1_pro/Body12_v3_1_pro.vrm`)](./v3_1_pro/README.md)** (legacy [v3-Pro](./v3_pro/README.md) is preserved untouched). Use metres, Y up, +Z forward. Attach your own head at the neck ring. Run `npm ci --ignore-scripts` and `node body12/v3_1_pro/verify_v3_1_pro.mjs` (or `node body12/v3_pro/verify_v3_pro.mjs` / `node body12/verify.mjs` for legacy builds) from the repository root. See [the integration brief](./INTEGRATION.md) for the handoff contract.

> **历史平行归档（`body12/v2_2/`）**：F02 v2.2 皮肤贴图/UV 归档版见 [v2_2/README_SKIN_PACK.md](./v2_2/README_SKIN_PACK.md)（与 v2.1 一并保留以兼容既有接入）。

## 版本与边界

F02 成熟均衡型，正式版 **v2.1**（全四边重构底盘 + 五趾分离双脚 + 无缝重桥接手腕 + 胸/腰/肚脐/锁骨/臀体量精雕 + 双 `Armature` Masked-DQS & `CorrectiveSmooth` 离线烘焙 **40** 个形态键）。此版本按仓库 [MITNC-1.0 许可](../LICENSE) 提供。自行添加的头部、贴图和动作需要各自的使用许可。

| 项目 | 约定 |
| --- | --- |
| 文件 | glTF 2.0 单文件，米制，Y 向上，正面朝 +Z，静止姿态双臂展开 |
| 几何 | 1 个蒙皮网格，38,712 三角形（116,136 索引），19,368 个原始顶点，按 UV 缝拆为 23,456 个顶点 |
| 尺寸 | 脚底到颈口约 1.459 m，不含头部。不要据此推算头身比例 |
| 骨骼 | 52 根，含左右手指与已校准枢轴（肘/膝/踝/跖趾球线）。躯干路径为 root → hips → spine → chest → upperChest → neck |
| 颈口 | 22 个有序边界点，中心 `[0.0, 1.459, 0.02946]`，含 UV 缝的全部索引。坐标为 GLB 网格局部静止空间 |
| 形态键 | **40 个命名修形**：左右髋屈各 3、髋伸各 2、膝各 4、肘屈各 3、肩各 6、**踝背屈/跖屈各 2**（肘/膝/踝由双 Armature + CorrectiveSmooth `LENGTH_WEIGHTED` 离线烘焙，导出零额外骨骼/修饰器） |
| 外观 | 保留第一套 UV（单瓦片 `[0, 1]`）。无皮肤贴图、衣物或头部。颈口开放，适用于接头 |
| SHA-256 | `37cab059079c25a1c614057b836079a06c5b3a9feb5c41a366786982cd956dee` |

## 使用

Blender 可直接导入 GLB，另存为工作副本。导入器可能为骨骼显示自动生成 Icosphere 辅助对象，实际蒙皮对象名为 Body12。导入后核对单位和颈口，关闭自动合并顶点。原始 Blender 工程的约束与程序化修形不会随 GLB 自动运行。

Three.js 使用仓库锁定依赖。以应用自己的加载地址替换路径，先创建驱动并记录绑定姿态，再启动动画。

```js
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { createFoldDriver } from './body12/driver.mjs'

const { scene: avatar } = await new GLTFLoader().loadAsync('/body12/Body12.glb')
const body = avatar.getObjectByName('Body12')
const driver = createFoldDriver(THREE, body)
const neck = body.skeleton.getBoneByName('neck')
scene.add(avatar)

function update(dt) {
  // Update the host animation mixer here, before corrective deformation.
  driver.update(5)
  avatar.updateMatrixWorld(true)
  // Update springs, clothing and hair contacts here before rendering.
}
```

- 使用 Three.js GLTFLoader 时左右骨名中的点可能被移除，例如 GLB 的 `hand.L` 对应 `handL`。先检查实际骨名。颈口中心与颈骨原点不同，给头部单独计算静止姿态偏移。
- 每个角色应使用独立几何和骨架。驱动会写入形态键和髋部权重。若使用 SkeletonUtils.clone，还需克隆身体几何。不要重排顶点、焊接 UV 缝、改变关节顺序或丢弃节点 extras。
- 这是普通 GLB。外部动作需要骨骼映射和静止姿态校准。没有头骨，不能直接作为完整 VRM 人形使用。其他引擎可保留标准蒙皮并自行移植驱动。
- 可接入 [换装](../wardrobe/README.md) 与 [统一接触](../contact/README.md)。真实衣物需先按此体型适配。

## 维护

在仓库根目录运行 `node body12/verify.mjs`。脚本检查文件指纹、无头边界、22 点颈口顶点、骨架、40 个命名修形以及肩臂、肘屈（含前臂 ±60° 扭转不变性）、髋伸、膝屈与踝背屈/跖屈姿势下的蒙皮权重。`driver.mjs` 同时向后兼容 24 目标（`11F`）、34 目标（`12A`）和 40 目标（`v2.1`）模型包。修改拓扑须同时重新生成颈口映射、修形和驱动索引，另立版本并保留旧版。
