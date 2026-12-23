# Body12 v3.1-Pro · 当前主推商业级无头共享素体 (`body12/v3_1_pro/`)

> **当前默认主推版本（2026-12-23 发布）**：在 [v3-Pro (`body12/v3_pro/`)](../v3_pro/README.md) 基础上完成**裸肩 / 腋下全链路根治升级**的商业级跨引擎二次元女性无头共享素体——100% 手工四边 **CC0-1.0 Universal** 底盘（`SiroinoSotai v1.0`）、零 AI 几何、零私有 JS 驱动、原生自包含 **VRM 1.0 + MToon 1.0**（glTF `sparse` 无损压缩仅 **`4.56 MB`**，GPU 皮肤显存 **`13.33 MB`**）。  
> 为兼容既有项目，仓库完整保留 [v3-Pro (`body12/v3_pro/`)](../v3_pro/README.md)、[v2.2 (`body12/v2_2/`)](../v2_2/README_SKIN_PACK.md) 与 [v2.1 (`body12/Body12.glb`)](../README.md)，均未改动。

[下载 Body12_v3_1_pro.vrm](./Body12_v3_1_pro.vrm) · [下载 GLB (LOD0)](./Body12_v3_1_pro.glb) · [LOD1](./Body12_v3_1_pro_LOD1.glb) · [LOD2](./Body12_v3_1_pro_LOD2.glb) · [颈口契约](./neck_v3_1_pro.json) · [17 分区遮罩](./anatomical_masks_v3_1_pro.json) · [换装/鞋跟形态键](./dressup_morphs_v3_1_pro.json) · [SBOM 溯源](./SBOM.json) · [验收成绩单](./scorecard_v3_1_pro.json) · [已知边界与变更说明](./KNOWN_ISSUES.md)

---

## 1. 交付清单与指纹

| 文件 | 体积 | 说明 | SHA-256 |
| --- | ---: | --- | --- |
| [`Body12_v3_1_pro.vrm`](./Body12_v3_1_pro.vrm) | **4.56 MB** | **主推交付物**：原生自包含 VRM 1.0（内嵌 `VRMC_vrm` + `VRMC_materials_mtoon` + 6 Twist `roll` + 4 肩弯 `rotation` `VRMC_node_constraint` + 2 胸 `VRMC_springBone` + 4 张贴图，LOD0 `17,076` 三角） | `dd1b478c44debe9e5d3e5fe34336c90548d47569eecd21e7ca883266a9707f94` |
| [`Body12_v3_1_pro.glb`](./Body12_v3_1_pro.glb) | 4.55 MB | 标准 glTF 2.0 等价版（LOD0 `17,076` 三角，48 个 `sparse` 形态键 + 内嵌贴图） | `78a8da400abc81881cfdc164e92f949e333778659774f2ed2bd5c8d5eb8961cd` |
| [`Body12_v3_1_pro_LOD1.glb`](./Body12_v3_1_pro_LOD1.glb) | 2.92 MB | 中景档（`8,876` 三角，完整 66 骨 + 48 形态键，`0` 负 UV） | `05ac1522b0303d11ca4f41227b1bd4215426d9e074b9856560fb608e32f6da0e` |
| [`Body12_v3_1_pro_LOD2.glb`](./Body12_v3_1_pro_LOD2.glb) | 1.51 MB | 远景 / 移动端档（`3,500` 三角，完整 66 骨 + 48 形态键，`0` 负 UV） | `7204a6738f8235fdeb9ab44669492c441826f6cc86b0127f5d058dda7eac67dc` |
| [`neck_v3_1_pro.json`](./neck_v3_1_pro.json) | 2.8 KB | 12 点水平颈口环（`Y = 1.459 m`，中心 `[0, 1.459, 0.016044]`）+ 锁定平滑柱面法线（与 v3-Pro 头部无缝兼容） | `752bf9a6746c84f231989bd4ed5f3ee81601fc120c5666e68e1e6e13b1934f71` |
| [`anatomical_masks_v3_1_pro.json`](./anatomical_masks_v3_1_pro.json) | 403 KB | 17 组标准化解剖遮罩顶点/三角索引（覆盖 `8,607/8,607` 顶点、`0` 重叠、`0` 遗漏、左右完全镜像） | `8c00084f45583d777e20707e4fc5e436dc21aa3459c8bab8094f65da3781f5c8` |
| [`dressup_morphs_v3_1_pro.json`](./dressup_morphs_v3_1_pro.json) | 16.7 KB | 48 个形态键摘要（含 `All_M` 真中体型与 `All_Slim` 去刺平滑）、`Heels` (`+26.76 mm`) / `Highheels` (`+42.87 mm`) 髋部抬升公式 | `1a5eb59a018e5854cc63050ac446fbdb3626a24049d07edfe28dcf696371b6e1` |
| [`textures/`](./textures/) | 774 KB | 4 张配套贴图原件（与 `.vrm` 内嵌逐字节一致；`Skin_ORM_Mask_1k.png` G 通道已对深腋窝褶皱柔化描边，R/B/A 与外轮廓 100% 保留） | 见 `verify_v3_1_pro.mjs` |
| [`SBOM.json`](./SBOM.json) / [`scorecard_v3_1_pro.json`](./scorecard_v3_1_pro.json) | 5.2 KB | CC0-1.0 版权溯源清单与全量验收成绩单 | — |

---

## 2. 相比 Body12 v3-Pro 的核心升级（根治 `v3_pro/KNOWN_ISSUES.md` 全 4 项）

| 维度 | Body12 v3-Pro（历史基线） | **Body12 v3.1-Pro（当前默认主推）** |
| --- | --- | --- |
| 肩臂拓扑密度 | 上臂根部 `|X| ∈ [0.182, 0.221]` 存在 `4.0 cm` 零环线空档、中臂长达 `51 mm` 单边（`16,704` 三角） | **7 圈对称 Hermite 加密**（肩帽→腋窝→中臂共 11 环，环距 `10–14 mm`，`8,607` 顶 / `17,076` 三角），彻底消除裸肩近景折线与腋下 $90^\circ$ 硬折 |
| 枢轴与肩弯辅助 | 62 骨，`UpperArm` 枢轴偏外 `|X|=0.142 m`（垂臂呈衣架悬挑 + 腋下空洞） | **66 骨原生 VRM 1.0**（51 人形 + 6 Twist `roll` + **4 根 `UpperArm_Bend1/2_L/R`（$1/3, 2/3$）原生 `rotation` 约束**，0 自定义 JS），枢轴校准至 **glTF Y-up `(|X|=0.1288 m, Y=1.302 m, Z=-0.006 m)`**（胸部 SpringBone 胶囊偏移同步 `±0.0437 m`） |
| 蒙皮权重与扭转 | 两骨直混，上臂 90° 扭转塌缩 `5.47% / 11.43%`，`+75°` 外腋鼓出大尖角 | **四骨分段 $C^1$ B-Spline 蒙皮** + 腋底弧线回收，上臂 90° 扭转塌缩压至 **`1.10% 均值 / 2.77% 最差`**，`Breast_L/R` 串权严格 **`0.0000`** |
| 三体型协同 | `All_M` 误叠加 `All_L+All_M` 比大体型更壮；`All_Slim` 前腋 `v1333/v1231` 零增量突刺导致 `96°` 刀口裂线 | **三体型全校准**：`Basis`（丰满）、`All_M`（还原真实 Medium + 形态键增量平滑）、`All_Slim`（拔除 `v1333/v1231` 突刺 + 腋顶/肋侧协调）均通过 `-62° / -70° / +75° / slash` 实测 |
| MToon 法线与描边 | 肩腋原始几何法线零柔化；深腋窝全宽描边产生黑/棕裂线 | **4 轮胸–腋–肩自定义法线柔化**（锁死 12 点颈口）+ **`Skin_ORM_Mask_1k.png` G 通道深腋窝描边柔化**（外肩/胸部轮廓 100% 锐利） |
| LOD 质量 & 体积 | `.vrm` `5.29 MB`；LOD1 残留负 UV 碎片 | `.vrm` **`4.56 MB`**（`-13.9%`），**LOD0 / LOD1 / LOD2 全部 `0` 负 UV、`0` 非流形、`0.0000 mm` 左右对称** |

---

## 3. 快速验证

在仓库根目录执行（仅依赖仓库锁定的 `three@0.180.0` 与 Node.js 22）：

```sh
node body12/v3_1_pro/verify_v3_1_pro.mjs
python couture-pipeline/scripts/verify_garment_rig_qa.py body12/v3_1_pro/Body12_v3_1_pro.vrm --strict
```

---

## 4. Three.js (`@pixiv/three-vrm` 3.5+) 接入示例

`Body12_v3_1_pro.vrm` 为原生自包含 VRM 1.0，**无需任何私有驱动脚本**，与 `v3-Pro` 100% 同接口热替换：

```js
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { VRMLoaderPlugin } from '@pixiv/three-vrm'

const loader = new GLTFLoader()
loader.register((parser) => new VRMLoaderPlugin(parser))

const gltf = await loader.loadAsync('/body12/v3_1_pro/Body12_v3_1_pro.vrm')
const vrm = gltf.userData.vrm
scene.add(vrm.scene)

// 1. 挂载自有角色头部到 humanoid neck / head 节点（颈口基准见 neck_v3_1_pro.json：Y=1.459m）
const neckNode = vrm.humanoid.getNormalizedBoneNode('neck')

// 2. 可选：穿高跟鞋时同步抬升 hips.position.y 保持脚底接地（见 dressup_morphs_v3_1_pro.json）
//    Heels=1.0     -> +0.02676 m (+26.76 mm)
//    Highheels=1.0 -> +0.04287 m (+42.87 mm)

// 3. 每帧驱动（先更新 AnimationMixer，再更新 vrm：自动求解 6 根 Twist + 4 根肩弯约束与双胸 SpringBone）
function update(dt) {
  mixer.update(dt)
  vrm.update(dt)
}
```
