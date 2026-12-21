# Body12 v2.2 — 游戏级二次元皮肤材质、规范化 UV 与腋下重烘套件 (`body12/v2_2/`)

> 本目录是 **Body12 v2.1 的平行发布版**（不覆盖 `body12/Body12.glb` v2.1 `37cab059…`，兼容所有既有 v2.1 下游角色接入）。已通过全管线 9 项自动化门禁、4 真实宿主光照防过曝门禁与 5 板独立视觉终审（`VERDICT: PASS`）。

## 1. 核心交付物

| 文件 | 说明 |
|---|---|
| `Body12_v2_2.glb` | **`2,256,704 B`（`2.15 MB`）**，SHA256 **`f7250b7d3d9daff5fc647f2d5a382a9269f6608f4fa600f97036709f27e91833`**（19,368 原始拓扑 / UV 拆点 `20,955` / `uint16` 索引 / `52` 骨 / `40` glTF `sparse` 形态键 / `22` 点颈环 `[0, 1.459, 0.02946]` / `flippedFaceVsVNorm=0`） |
| `driver_v2_2.mjs` | 升级版运行时驱动：修复垂臂肩部 `reach` 极点奇异与双重叠加、恢复 `mode>=4` 锁骨联动、支持骨名 / VRM Humanoid 骨名查找、仅清零受管 40 键（保留外部表情键） |
| `skin_material_v2_2.mjs` | Three.js `@pixiv/three-vrm-materials-mtoon` 1.0 材质工厂（`normalMap: null`、`matcapTex.flipY = false`），含 4 宿主光照档位、头部对齐、BackSide 描边与 PBR 回退 |
| `neck_v2_2.json` / `parity_gt_v2_2.{json,bin}` | 22 点颈口环与 12 姿势对齐基准（绑定 `f7250b7d…`） |
| `verify_v2_2.mjs` | 12 姿势对齐（`≤ 0.0032 mm`）+ `±60°` 扭转不变性 + 22 点颈环校验 |
| `textures/` | 6 张 2K 皮肤贴图（全画幅 Jump-Flooding Voronoi 外扩，`Mip4 p95=0.00380`）+ 1 张 512 纯黑底丝缎 MatCap |

## 2. 规范化 UV 与腋下绑定升级
- **14 岛全正面积绕向 UV**：接缝藏在腋下、侧线/背脊、大腿内侧、手臂后下侧；`14/14` 正面积绕向（左右肢体切空间手性一致），最小岛间距 `36.9 px`。
- **腋下权重与 40 键重烘**：前腋窝 `upper_arm` 权重柔降 `18.94%` 至 `shoulder/upperChest` 并重烘 `Shoulder_L/R_0..5`；`arms_down [-75, 0]` / `[-75, 20]` / `natural [-62, 4]` 胸部穿透 **`0.0 mm`**、`Standard_Walk` 手臂到外胸净距 **`8.40 mm`**。

## 3. Three.js 多宿主与头部对齐用法

```js
import { MToonMaterial } from '@pixiv/three-vrm-materials-mtoon'
import { attachBody12MToonSkin, matchHeadMToon } from './skin_material_v2_2.mjs'

const { surfaceMat, outlineMat } = attachBody12MToonSkin(
  THREE, MToonMaterial, bodyMesh, textureLoader, './textures',
  {
    preset: 'ivory_peach',          // 'deepseek_soft' | 'fair_porcelain' | 'warm_cream' | 'sunlit_wheat'
    lightingProfile: 'studio_aces', // 'charakuru_stage' | 'jolt_room' | 'world_day'
    outline: { widthMeters: 0.00037, color: '#5a3a3a', lightingMix: 0.12 },
  }
)

// 或直接对齐任意已加载的 VRM 角色头部 MToon 材质：
matchHeadMToon(surfaceMat, headMToonMaterial)
```

> **关键约定**：
> 1. 所有身体 UV 贴图 `tex.flipY = false`，MatCap `tex.flipY = true` 禁用（即 **`matcapTex.flipY = false`**，匹配 MToon `sphereUv.y = 0.5 - 0.5 * dot(y, normal)`）。
> 2. MToon 1.0 二次元皮肤设 **`normalMap: null`**；PBR 回退自动按 `hasTangent` 处理 `normalScale.y`。
> 3. 若需将贴图打入 `.vrm` `VRMC_materials_mtoon`，请调用 `exportBody12VrmMToonExtension()` 并按其 `colorSpaceContract` 处理 `shadingShiftTexture` / `rimMultiplyTexture` 的 sRGB 解码。
