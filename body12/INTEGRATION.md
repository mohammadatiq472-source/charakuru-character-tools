# Body12 接入提示词

> **从旧版（11F / 12A）替换升级到 F02 v2.1（2026-12-20）**：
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

Integrate the headless Body12 GLB into an isolated copy of the target avatar. Read the adjacent README, verify the binary and preserve the original character. Fit a separately authorized head to the ordered neck ring, including every UV seam copy, retaining the rest offset relative to the neck. Preserve the body proportions, joint order, extras and vertex indices. Map and calibrate the source rig before retargeting. For Three.js, initialize the corrective driver in bind pose, apply it after animation and before world-space contact. Deliver four views, full-speed motion checks, known issues, a verification command and rollback steps. Do not ship third-party assets without permission.
