# Body12 接入提示词

## 1. 当前主推版：Body12 v3-Pro（原生 VRM 1.0 · 默认使用）

> **新角色与统一换装请默认接入 `body12/v3_pro/Body12_v3_pro.vrm`**（SHA-256 `e628a4fdcc887708dbe274c95906fa06f29aac99374591379631f67910a606a3`，`5.29 MB`，CC0-1.0 手工四边底盘，零私有驱动）：
> 1. 读取 `body12/v3_pro/README.md`、`body12/v3_pro/neck_v3_pro.json`、`body12/v3_pro/anatomical_masks_v3_pro.json`、`body12/v3_pro/dressup_morphs_v3_pro.json`，先在仓库根目录运行 `node body12/v3_pro/verify_v3_pro.mjs`；
> 2. Three.js 侧使用 `@pixiv/three-vrm` 3.5+ 的 `VRMLoaderPlugin` 直接加载 `Body12_v3_pro.vrm`，**不再挂载旧版 `driver.mjs`**；每帧先更新动画再调用 `vrm.update(dt)`，自动求解 6 根 Twist 骨与双胸 SpringBone；
> 3. 接颈契约：水平 12 点开放颈口位于 **`Y = 1.459 m`**，中心 **`[0.0, 1.459, 0.016044]`**（半径 `25.0–28.2 mm`），已锁定平滑柱面法线；把角色自有头部挂到 `neck` 节点并按 `neck_v3_pro.json` 对齐；
> 4. 换装与高跟：按 `anatomical_masks_v3_pro.json`（17 组）或 `*_OFF` / `*_Slim` 形态键遮蔽/收肉；启用 `Heels=1` 或 `Highheels=1` 时，将 `hips.position.y` 分别上抬 `+26.76 mm` / `+42.87 mm` 保持脚底接地；
> 5. 远景/移动端可无缝切换同骨架、同 48 形态键的 `Body12_v3_pro_LOD1.glb`（`8,686` 三角）与 `Body12_v3_pro_LOD2.glb`（`3,500` 三角）。

把以下提示词交给开发者或编程助手（补充目标角色与工程路径）：

> 将 https://github.com/mohammadatiq472-source/charakuru-character-tools 的 `body12/v3_pro/Body12_v3_pro.vrm` 作为默认共享无头素体接入当前角色工程。先读取 `body12/v3_pro/README.md`、`neck_v3_pro.json`、`anatomical_masks_v3_pro.json` 与 `dressup_morphs_v3_pro.json`，并运行 `node body12/v3_pro/verify_v3_pro.mjs`。建立可回退副本，使用标准 `@pixiv/three-vrm` 1.0 加载（无需旧版 `driver.mjs`）。保留 62 骨 `0°` 静止姿态、6 根 Twist 约束、双胸 SpringBone、48 个含法线增量的形态键与内嵌 MToon 1.0 瓷白皮肤材质。用角色自有头部对齐 12 点颈口环（`Y=1.459 m`，中心 `[0, 1.459, 0.016044]`），换装时按 17 分区遮罩或 `*_Slim`/`*_OFF` 处理衣下防穿模，高跟鞋按 `dressup_morphs_v3_pro.json` 抬升 `hips.position.y`。用角色获准动作验证垂手、抬臂、走跑、坐姿、转头与衣发接触，输出四视角、原速动作对照、改动文件与复验命令。

---

## 2. 历史兼容版：Body12 v2.1（`body12/Body12.glb`）

> **仅当维护既有 v2.1 角色接入时使用以下流程**（新项目请使用上方 **v3-Pro**）：
> 1. 同步替换 `body12/Body12.glb`（SHA256 `37cab059079c25a1c614057b836079a06c5b3a9feb5c41a366786982cd956dee`）、`body12/driver.mjs`（**双兼容** `40` 目标 `foldV21` 与旧版 `24/34` 目标 `fold10M`）和 `body12/neck.json`；
> 2. 颈口现为 **22 个有序点**（中心 `[0, 1.459, 0.02946]`），接入自有头部时必须按新 `neck.json` 重新对齐颈圈；
> 3. 切换后先跑 `node body12/verify.mjs`，再用角色自有动作复核肩胸、肘、膝、踝与衣发接触（保留旧版可回退副本）；
> 4. **角色副本颈桩压收建议**：公版保留 `1.459 m` 颈高契约（`neck` 原点 `1.365 m`，前缘 glTF `Z = +0.0574`）作为余量。若对接常规二次元头后裸颈偏长 `1–1.5 cm`，**勿直接把头下压到原始顶口**（前缘 `+0.0574` 会逼近口腔区）；应在角色副本内平滑压收颈柱上段 `1.405–1.459 m` 至 `~1.444 m` 并将前缘后收 `~4–6 mm`（至 `Z_front ≈ +0.051`）。**实测 40 个形态键在高度 `>= 1.40 m` 处位移严格为 `0.000 mm`**，压收无需改动 52 根骨骼、权重或 `driver.mjs`。

把以下内容交给有权访问目标工程和此仓库的开发者或编程助手。请补充目标角色与工程路径。

> 将 https://github.com/mohammadatiq472-source/charakuru-character-tools 的 body12/Body12.glb 作为独立无头素体接入当前角色工程。读取 body12/README.md、body12/neck.json、body12/driver.mjs 以及目标工程的现行交接和导入规则。先运行仓库的 node body12/verify.mjs。保留原角色、专属衣装和动画控制器，建立可回退的接入副本。
>
> 保持身体原比例、骨骼顺序、UV、权重、形态键和 extras。按米制导入，核对 Y 向上、+Z 朝前及目标引擎的坐标转换。用角色自有头部与表情，先检查头部颈圈。使用 neck.json 的 22 个有序点（中心 `[0, 1.459, 0.02946]`）及同点的全部 UV 副本做静止姿态对齐。以颈骨为父级保留偏移。先配准再处理接缝，禁止直接把头部中心放到颈骨原点。没有可用头部时保留开放颈口，并报告缺项。
>
> 建立源骨到目标骨的映射，核对左右、手指、骨长和静止姿态。让一个骨架负责身体运动，避免重复应用根运动。使用 Three.js 时先在绑定姿态建立 createFoldDriver，动画混合后执行 update(5)，更新世界矩阵后再处理弹簧和衣发接触。适配真实衣面时阅读 wardrobe/README.md 和 contact/README.md。
>
> 用角色获准使用的动作验证自然垂手、抬臂、转头、屈膝和转身。交付正面、侧面、背面、斜侧面与原速动作对照。说明接颈、肩髋、手指、足底和穿插情况，列出改动文件、复验命令、未验证项和回退方法。没有通过验收前保留原角色默认入口。

## English brief

For all new integrations, use the current primary release **`body12/v3_pro/Body12_v3_pro.vrm`** (CC0-1.0 handcrafted quad base, native self-contained VRM 1.0 + MToon 1.0, `5.29 MB` with glTF sparse morphs, `13.33 MB` GPU VRAM, 62 normalized `0°` bones, 6 Twist constraints, 2 breast SpringBone chains, 48 morph targets with `NORMAL` deltas, 17 anatomical dress-up masks, LOD0/LOD1/LOD2). Run `node body12/v3_pro/verify_v3_pro.mjs`, load directly with `@pixiv/three-vrm` 3.5+ (no private JS driver needed), align your own head to the 12-vertex neck ring in `neck_v3_pro.json` (`Y = 1.459 m`, center `[0, 1.459, 0.016044]`), and apply the `Heels`/`Highheels` hip lift offsets in `dressup_morphs_v3_pro.json` when wearing heels.

For legacy `body12/Body12.glb` (v2.1) avatars, integrate the GLB into an isolated copy, run `node body12/verify.mjs`, fit a separately authorized head to the 22-vertex neck ring in `neck.json`, and initialize `createFoldDriver` in bind pose before animation and world-space contact. Deliver four views, full-speed motion checks, known issues, a verification command and rollback steps. Do not ship third-party assets without permission.
