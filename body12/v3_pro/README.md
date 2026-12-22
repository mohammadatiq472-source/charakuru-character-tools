# Body12 v3-Pro · 当前主推商业级无头共享素体 (`body12/v3_pro/`)

> **当前默认主推版本（2026-12-22 发布）**：基于 100% 手工四边 **CC0-1.0 Universal** 底盘（`SiroinoSotai v1.0`）打造的商业级跨引擎二次元女性无头共享素体，零 AI 生成网格、零私有 JS 驱动依赖、原生自包含 **VRM 1.0 + MToon 1.0**（glTF `sparse` 无损压缩仅 **`5.29 MB`**，GPU 皮肤显存 **`13.33 MB`**）。  
> 如需兼容既有旧项目，仓库仍完整保留 [v2.1 (`body12/Body12.glb`)](../README.md) 与 [v2.2 (`body12/v2_2/`)](../v2_2/README_SKIN_PACK.md)。

[下载 Body12_v3_pro.vrm](./Body12_v3_pro.vrm) · [下载 GLB (LOD0)](./Body12_v3_pro.glb) · [LOD1](./Body12_v3_pro_LOD1.glb) · [LOD2](./Body12_v3_pro_LOD2.glb) · [颈口契约](./neck_v3_pro.json) · [17 分区遮罩](./anatomical_masks_v3_pro.json) · [换装/鞋跟形态键](./dressup_morphs_v3_pro.json) · [SBOM 溯源](./SBOM.json) · [18 项验收成绩单](./scorecard_v3_pro.json)

---

## 1. 交付清单与指纹

| 文件 | 体积 | 说明 | SHA-256 |
| --- | ---: | --- | --- |
| [`Body12_v3_pro.vrm`](./Body12_v3_pro.vrm) | **5.29 MB** | **主推交付物**：原生自包含 VRM 1.0（内嵌 `VRMC_vrm` + `VRMC_materials_mtoon` + 6 Twist `VRMC_node_constraint` + 2 胸 `VRMC_springBone` + 4 张贴图，LOD0 `16,704` 三角） | `e628a4fdcc887708dbe274c95906fa06f29aac99374591379631f67910a606a3` |
| [`Body12_v3_pro.glb`](./Body12_v3_pro.glb) | 5.29 MB | 标准 glTF 2.0 等价版（LOD0 `16,704` 三角，48 个 `sparse` 形态键 + 内嵌贴图） | `6e7dffc5c8b5e4e3bcc0dababb5fce7937e2052eceae48b1c77acf9621a7bbd6` |
| [`Body12_v3_pro_LOD1.glb`](./Body12_v3_pro_LOD1.glb) | 3.05 MB | 中景档（`8,686` 三角，完整 62 骨 + 48 形态键，跨 LOD 肤色零色差） | `11abe90261374014345914e02c7789bdee0b8b2e51506664e123cc5d78509244` |
| [`Body12_v3_pro_LOD2.glb`](./Body12_v3_pro_LOD2.glb) | 1.55 MB | 远景 / 移动端档（`3,500` 三角，完整 62 骨 + 48 形态键） | `6b78efccfe8757b43893a76811b9a7fc228634b36081f88b2f4de80e94cf0364` |
| [`neck_v3_pro.json`](./neck_v3_pro.json) | 2.8 KB | 12 点水平颈口环（`Y = 1.459 m`，中心 `[0, 1.459, 0.016044]`，半径 `25.0–28.2 mm`）+ 锁定平滑柱面法线 | `03137931e881a6b73284590104e5b6220755463f610abba9c97f496fd7c5b04e` |
| [`anatomical_masks_v3_pro.json`](./anatomical_masks_v3_pro.json) | 394 KB | 17 组标准化解剖遮罩顶点/三角索引（覆盖 `8,421/8,421` 顶点、`0` 重叠、`0` 遗漏、左右完全镜像） | `3a83bd26011fee3353ca87bb3d6e91c9016816093c6c145e7c4910eca4b6cd58` |
| [`dressup_morphs_v3_pro.json`](./dressup_morphs_v3_pro.json) | 16.7 KB | 48 个形态键摘要、`Heels` (`+26.76 mm`) / `Highheels` (`+42.87 mm`) 髋部抬升补偿公式、衣下收肉键与美甲键 | `d81810e5b8e209497dff5f12cddec42e0c0672ac1df37b7e41d9952b881ec549` |
| [`textures/`](./textures/) | 762 KB | 4 张配套贴图原件（与 `.vrm` 内嵌逐字节一致）：`Skin_BaseColor_1k.png`、`Skin_ORM_Mask_1k.png`、`Skin_Normal_512.png`、`Skin_ShadeColor_512.png` | 见 `verify_v3_pro.mjs` |
| [`SBOM.json`](./SBOM.json) / [`scorecard_v3_pro.json`](./scorecard_v3_pro.json) | 3.7 KB | CC0-1.0 版权溯源清单与 18/18 项实测验收成绩单 | — |

---

## 2. 核心规格与相比旧版（v2.1 / v2.2）的升级

| 维度 | Body12 v2.1 / v2.2（历史归档） | **Body12 v3-Pro（当前默认主推）** |
| --- | --- | --- |
| 版权底盘 | 仓库 `MITNC-1.0` 归档底盘 | **100% 手工四边 `CC0-1.0 Universal`**（`SiroinoSotai v1.0`），零 AI 几何 |
| LOD0 面数 / 分级 | `38,712` 三角（单档） | **`16,704`（-56.85%）** / LOD1 `8,686` / LOD2 `3,500` 三档齐全 |
| 形态特征 | 均衡写实偏瘦 | 日系丰满曲线美少女（`All_L + Breasts_LL + Breasts_In 0.25` + 小腿外侧协调丰盈 `+5.3 mm`）+ **20 枚真 3D 几何甲床**（4 种美甲形态键） |
| 骨架与标准 | 52/54 骨普通 GLB（需外挂 `driver.mjs`） | **原生 VRM 1.0** `Charakuru_Rig`（62 骨 / 51 人形骨 / 全骨 `0.000°` 单位静止姿态 / **零私有 JS 驱动**） |
| 关节扭转与物理 | 需脚本驱动修形键 | **6 根 Twist 骨**（`VRMC_node_constraint` roll，手腕 120° 均塌缩仅 `3.93%`）+ **双胸 `VRMC_springBone`**（2 链 + 4 碰撞体） |
| 纯 LBS 垂臂表现 | 依赖 40 修形键 | `-75° / -80°` 垂臂**零穿胸（0 顶点）**、前腋窝折叠 `0.00 mm / 0.72 mm`，实测 **20/20 条真实 VRMA 零报错** |
| 形态键法线 | 仅位置增量 | **48/48 全部携带逆蒙皮 `NORMAL` 增量**，glTF `sparse` 无损压缩至 `5.29 MB` |
| UV 与显存 | v2.1 无贴图；v2.2 约 `13.67 MB` 外挂贴图 | UV 利用率 **`72.27%`**、`0` 负面积、岛距 `33.4 px@2K`、全画幅 Voronoi 防渗边；4 张瓷白二次元贴图内嵌，**RGBA8+Mip VRAM 仅 `13.33 MB`** |
| 四宿主光照验收 | 需外挂材质工厂 | 原生 MToon 1.0，在 Studio ACES / Charakuru Stage `NoToneMapping` / Jolt 室内暖光 / World 户外 `PCFSoftShadowMap` 下 **`0.000%` 过曝、`0.000%` 胸下脏灰** |
| 换装基础设施 | v2.2 提供 16 分区 | **17 组标准化解剖遮罩**（100% 覆盖）+ 13 组 `*_Slim` 衣下收肉键 + 18 组 `*_OFF` 一键隐身键 + `Heels`/`Highheels` 高跟抬升契约 |

---

## 3. 快速验证

在仓库根目录执行（仅依赖仓库锁定的 `three@0.180.0` 与 Node.js 22）：

```sh
node body12/v3_pro/verify_v3_pro.mjs
```

脚本会逐项校验 SHA-256 指纹、`VRMC_vrm 1.0` / `VRMC_materials_mtoon` / `VRMC_node_constraint`（6 Twist）/ `VRMC_springBone`（2 胸链 + 4 碰撞体）、62 骨 `0.000°` 静止姿态、4 张内嵌 PNG 逐字节一致与 `≤ 15 MB` 显存、48 个 `sparse` 形态键无 NaN 解码、12 点颈口环与自定义法线、17 组遮罩以及 LOD0/LOD1/LOD2 完整性。

---

## 4. Three.js (`@pixiv/three-vrm` 3.5+) 接入示例

`Body12_v3_pro.vrm` 为原生自包含 VRM 1.0，**无需任何私有驱动脚本**，标准 `VRMLoaderPlugin` 加载后即可直接播放 VRMA 动作并运行 Twist 约束与胸部物理：

```js
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { VRMLoaderPlugin } from '@pixiv/three-vrm'

const loader = new GLTFLoader()
loader.register((parser) => new VRMLoaderPlugin(parser))

const gltf = await loader.loadAsync('/body12/v3_pro/Body12_v3_pro.vrm')
const vrm = gltf.userData.vrm
scene.add(vrm.scene)

// 1. 挂载自有角色头部到 humanoid neck / head 节点（颈口基准见 neck_v3_pro.json：Y=1.459m，中心 [0, 1.459, 0.016044]）
const neckNode = vrm.humanoid.getNormalizedBoneNode('neck')

// 2. 可选：穿高跟鞋时同步抬升 hips.position.y 保持脚底接地（见 dressup_morphs_v3_pro.json）
//    Heels=1.0     -> +0.02676 m (+26.76 mm)
//    Highheels=1.0 -> +0.04287 m (+42.87 mm)

// 3. 每帧驱动（先更新 AnimationMixer，再更新 vrm：自动求解 6 根 Twist 约束与胸部 SpringBone）
function update(dt) {
  mixer.update(dt)
  vrm.update(dt)
}
```

### 跨引擎与 DCC 注意事项
- **Blender 4.2 / 5.2**：可直接导入 `Body12_v3_pro.glb`（或安装 VRM Add-on 导入 `.vrm`），保留 `48` 个形态键、62 根 `Charakuru_Rig` 骨骼与锁定颈口平滑法线；导入时请勿合并 UV 缝顶点。
- **衣下皮肤隐藏**：换装时按 [`anatomical_masks_v3_pro.json`](./anatomical_masks_v3_pro.json) 的 17 组三角索引剔除衣下皮肤，或直接拉满对应 `*_OFF` 形态键 / 局部 `*_Slim` 防穿模收肉键（所有收肉/高跟键在颈口 12 顶点处位移严格为 `0.000 mm`）。
- **裸肩 / 露腋角色注意（待 `v3.1-Pro` 上游拓扑修复）**：原生 `Body12_v3_pro.vrm` 在上臂根部 `|X| ∈ [0.182, 0.221]` 存在 `4.0 cm` 过渡环缺失与肩臂权重外偏（详见 [`KNOWN_ISSUES.md`](./KNOWN_ISSUES.md)）。制作无袖/露肩服装时请在合包阶段执行裸肩权重中心化重校，并通过 `couture-pipeline/scripts/verify_garment_rig_qa.py` 与 `capture_action_stress.cjs` 复核。
- **Unity UniVRM 1.0 提示**：`UpperArm_Twist` / `UpperLeg_Twist` 在 VRM 1.0 中使用 `weight = -0.5` 的 `roll` 约束（`@pixiv/three-vrm 3.5.5` 原生精确支持）；若目标 Unity UniVRM 版本将 roll 权重硬钳位到 `[0, 1]`，请在该工程侧为上臂/大腿 Twist 改挂反轴 Aim+Roll 辅助节点。
