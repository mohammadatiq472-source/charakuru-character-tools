# Body12 · 无头共享素体

[下载 Body12.glb](./Body12.glb) · [接入提示词](./INTEGRATION.md) · [颈口数据](./neck.json) · [Three.js 驱动](./driver.mjs) · [验证](./verify.mjs)

Body12 is an editable headless skinned body for Blender and Three.js. Use metres, Y up, +Z forward. Attach your own head at the neck ring. The GLB includes no character head, hair, garments, textures or animations. Run `npm ci --ignore-scripts` and `node body12/verify.mjs` from the repository root. See [the integration brief](./INTEGRATION.md) for the handoff contract.

## 版本与边界

F02 成熟均衡型，正式版 1.0（12A），在 10R-D 基础上完成胸下缘法线场、臀下缘与锁骨精修，并补齐手肘与髋伸修形。初始网格由 Tripo 辅助生成，经过本项目的局部修形、UV、绑定、关节修正及导出处理。此版本按仓库 [MIT 许可](../LICENSE) 提供。自行添加的头部、贴图和动作需要各自的使用许可。

| 项目 | 约定 |
| --- | --- |
| 文件 | glTF 2.0 单文件，米制，Y 向上，正面朝 +Z，静止姿态双臂展开 |
| 几何 | 1 个蒙皮网格，27,656 三角形，13,866 个原始顶点，按 UV 缝拆为 17,018 个顶点 |
| 尺寸 | 脚底到颈口约 1.459 m，不含头部。不要据此推算头身比例 |
| 骨骼 | 52 根，含左右手指。躯干路径为 root → hips → spine → chest → upperChest → neck |
| 颈口 | 74 个有序边界点，含 UV 缝的全部索引。坐标为 GLB 网格局部静止空间 |
| 形态键 | 34 个命名修形：左右肩各 6 个、左右髋屈各 3 个、左右膝各 3 个、左右肘屈各 3 个、左右髋伸各 2 个。肩部为联动基，不宜单独拉到最大值 |
| 外观 | 保留第一套 UV。无皮肤贴图、衣物或头部。颈口开放，适用于接头 |
| SHA-256 | `b295cb89de03e89360728d1e3d34c52c3b2f695fd3dc043298bd108f1aa4a92a` |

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

在仓库根目录运行 `node body12/verify.mjs`。脚本检查文件指纹、无头边界、颈口顶点、骨架、34 个命名修形以及肩臂、肘屈（含前臂 ±60° 扭转不变性）与髋伸姿势下的蒙皮权重。`driver.mjs` 同时向后兼容 24 目标（`11F`）和 34 目标（`12A`）模型包。修改拓扑须同时重新生成颈口映射、修形和驱动索引，另立版本并保留旧版。
