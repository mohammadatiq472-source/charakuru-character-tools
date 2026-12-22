# Body12 v3-Pro 存量服装迁移指南（补充思路）

> **定位说明**：本仓库的**主思路（默认推荐）**仍是保持原版 [`Body12_v3_pro.vrm`](../body12/v3_pro/Body12_v3_pro.vrm) 不动、走程序化服装管线或通用衣橱——这样能保留完整的跨角色零成本混穿能力与形态键行程。  
> 本文档提供一条**可选的补充思路（Legacy Outfit Migration）**：当某个存量角色已经拥有高精贴图（如 4K 贴图）、复杂硬饰件和已验收造型，不想从头程序化重建整套服装时，可通过「**拆原件 + 剔旧皮 + 局部补件 + `garment_fit` 贴合重绑**」将其迁移到 `Body12 v3-Pro` 共享底盘上。  
> 两条路线完全兼容、可按场景并存。

---

## 1. 两条路线选型对照

| 维度 | 主思路：程序化新建 / 通用衣橱（默认推荐） | 补充思路：存量服装迁移（本文档） |
| --- | --- | --- |
| 适用场景 | 新服装、通用衣橱、结构规整/批量服装 | 已有高精贴图/复杂配饰的存量角色换素体 |
| 素体基准 | 原版 `Body12_v3_pro` 保持不变 | 推荐原版；仅在体型差距较大时记录角色 `bodyProfile` |
| 跨角色混穿 | **零成本直接互换** | 若烘焙了角色 `bodyProfile`，需按目标体型再拟合一次 |
| 形态键行程 | **100% 完整保留** | 烘焙部分瘦身/平胸键后，对应滑块剩余行程会缩短 |
| 贴图与细节 | 按新拓扑重新烘焙/绘制 | 直接复用原 UV 与高精贴图，保留已有纹样与观感 |
| 常见风险 | 程序化复杂刺绣/叠层饰件耗时高 | 旧皮残留、骨位旋转丢失、来源组撞名、物理锚点错位 |

---

## 2. 推荐三阶段流程（Phase 0 → 1 → 2）

### Phase 0：先修清并冻结只读素体基线
**务必在素体 100% 定型并冻结只读副本后再碰服装**，避免一边改素体一边服装反复错位。

1. **用完整 4×4 TRS 矩阵传播骨位**  
   从旧 VRM 迁移头骨、眼球骨和发束弹簧链时，**切勿只累加 `translation`**。旧模型常携带非单位绑定旋转（如 180° Y 或发根倾角），忽略旋转会导致发束倒插、左右眼互换、`lookAt` Z 轴反转和碰撞球错位。应计算完整 4×4 世界矩阵后再重建克隆骨局部偏移与匹配的 `inverseBindMatrices`。
2. **修复接颈过渡与节点命名**  
   - 颈桥网格必须确认法线绕序朝外（`geomNormal · storedNormal > +0.95`）；
   - 不要把颈桥所有顶点退化挤在单一 UV 点（如 `(0.5, 0.5)`），若使用非平法线贴图会破坏 TBN，可改用颈部皮肤 UV 岛内小矩形或去 `normalTexture`；
   - 颈桥与上颈使用同一套 `Neck ↔ Head` 高度渐变权重，防止 ±30° 点头/转头裂口；
   - 重命名头网格节点（如 `Avatar_Head`），避免与 `Head` 骨骼节点重名冲突。
3. **可选的 `bodyProfile` 记录（权衡见第 3 节）**  
   若必须压低默认胸围/臀围以贴合原角色立绘，应将目标比例（如 `All_Slim` / `Breasts_flat` / `Hips_Slim` / `UpperLeg_Slim`）明确记为该角色的 `bodyProfile`，同步更新胸骨末梢/IBM 与躯干碰撞球，并对已烘焙的稀疏形态键按 `(1 - weight)` 缩放剩余增量以防滑块双倍叠加。
4. **重算压颈/平滑区法线，统一肤色与 MToon 阴影层次**  
   对变形过的颈环和头壳开放边重算平滑法线，衰减顶部颈部形态键增量以防顶环撕裂；对齐头部与身体皮肤贴图的明度及 `shadeColorFactor` / `shadingToonyFactor` / `giEqualizationFactor`。

### Phase 1：按槽位拆件、剔旧皮、局部补件与分治贴合
将现有服装按独立换装槽位（如上衣、袖子、裙装、腰饰、鞋靴）拆开，可在多个独立目录并行推进：

1. **彻底剔除旧皮肤，只留纯布料与饰件**  
   旧模型里的裸腿、裸手、裸颈以及与上衣粘连的裸肩/裸上臂皮肤必须**全部删除或切分剔除**，所有露肤区域 100% 由 `Body12 v3-Pro` 承接，防止“两层皮”穿插与色差。
2. **补齐融模缺失的对称件/细带**  
   早期生成网格常把薄飘带、鞋带或对称蝴蝶结融进旧腿脚或旧衣身。剔除旧皮后，应镜像对称件（注意翻转法线、保证 `determinant > 0`）或程序化补建 3D 细带/包边，避免隐藏素体脚趾或肩臂后出现镂空断层。
3. **按物理特性分治使用 [`garment-fit`](../garment-fit/README.md)**（**不要一刀切刷权重**）：
   - **硬饰件**（胸扣、宝珠、臂钏、鞋跟、蝴蝶结）：使用 `mode: "rigid"` 锚定单一支撑骨或对应区块，防止弯曲拉伸变形；
   - **宽松袖摆 / 荷叶边 / 裙摆**：使用 `protect` 保护原轮廓与拓扑（如裙摆保留完整 1:1 拓扑以对接物理代理），仅对贴身锚点区（如腰封、上胸）做贴合；
   - **袖子权重净化**：显式通过 `bones` 白名单限制为 `UpperArm_*` / `LowerArm_*`（含 Twist 骨），彻底剔除原网格常出现的拇指/手掌误绑权重；
   - **高跟鞋贴合合同**：`garment_fit.py` 要求目标身体无活动形态键。应先拷出无形态键的临时参考体（烘焙 `Highheels = 1.0` 并沿竖直轴抬升 `hips +0.04287 m`；中跟 `Heels = 1.0` 则抬升 `+0.02676 m`），贴合完成后再反向减去抬升量绑回活体骨架；
   - **解剖遮罩策略**：对上衣保留裸肩/锁骨/上背且禁用 `Neck_OFF = 0.0`；对裙装隐藏腹部/骨盆而保留大腿可见以支持高抬腿；对高跟鞋仅隐藏脚底与鞋头覆盖面、保留脚背与脚踝可见。

### Phase 2：无损总装、物理重绑与门禁验收
1. **以冻结的素体基线 VRM 为二进制底座**合并各服装槽位，复用并去重服装贴图，统一升级/对齐 `VRMC_materials_mtoon` 参数，确保全局节点名唯一。
2. **用完整 4×4 TRS 坐标重挂所有弹簧链与碰撞体**（发束、裙摆、腰部流苏），去掉不存在的 `upperChest` 引用并改用 `Hips / Spine / Chest`；如有布料/软体代理，按 `Body12` 实际骨高重采刚体碰撞器并锁定最终 VRM SHA-256。
3. **同步交付两份等价产物**：完整穿戴候选 `.vrm` + `.blend`，以及共享骨架的模块化 `.glb` 槽位 + 清单 JSON。
4. **运行程序化硬断言与实机截图闭环**（见第 4 节）。

---

## 3. 若烘焙了 `bodyProfile`（瘦身/平胸），有哪些真实代价？

如果为了贴合立绘把形态键直接烘进素体基础坐标，需要清楚以下 4 个权衡：

1. **通用衣橱无法零成本直穿**：按原版丰满 `Body12_v3_pro` 做的紧身通用装穿到瘦身角色身上会偏松，反之会偏紧，跨角色混穿需再跑一次轻量 `garment_fit` 重贴合。
2. **滑块行程缩短**：为防双倍叠加而按 `(1 - weight)` 缩减剩余增量后，无法再通过滑块调回默认丰满体型。
3. **骨骼与碰撞器会特化**：胸部末梢骨、`IBM` 和躯干碰撞球需随新截面调整，直接套用外部默认胸部物理预设可能有轻微偏移。
4. **母版升级需重跑嫁接脚本**：无法直接二进制热替换底层 `Body12_v3_pro.vrm`，但只要保留参数化嫁接脚本即可几十秒重建。

**兼顾建议**：始终保持共享母版 `Body12_v3_pro.vrm` 原样不动，将 `bodyProfile` 仅保存在角色侧元数据/候选目录中。

---

## 4. 关键避坑与通用门禁清单

- [ ] **避坑：`garment_fit` 来源顶点组绝不可与骨骼重名**  
  新建区域组时若直接命名为 `UpperArm_L/R`、`LowerArm_L/R`、`Foot_L/R`，会覆盖网格上同名变形骨骼顶点组权重为 `1.0`。**来源组一律加前缀（如 `Src_UpperArm_L`、`Src_Foot_R`）**，总装时以只读冻结素体 VRM 的原始蒙皮为准。
- [ ] **硬断言：节点名全局唯一**（头网格节点不与 `Head` 骨重名）。
- [ ] **硬断言：重力弹簧链世界 Y 单调下降**（发束、裙摆、流苏均满足 `joint[k+1].y < joint[k].y`），且左右对称链 X 符号正确。
- [ ] **硬断言：眼球左右手系与 `lookAt` 前向**（`leftEye.x > 0`、`rightEye.x < 0`、`lookAt.offsetFromHeadBone.z > 0`）。
- [ ] **硬断言：颈桥绕序与动态裂口**（`geomNormal · storedNormal > 0.95`、UV 非退化、`±30°` 点头/摇头裂口增量 `< 4 mm`）。
- [ ] **硬断言：零未绑定 / 零超 4 骨顶点**，袖子零手掌/手指越权权重，刚体饰件组内权重一致。
- [ ] **实机核验**：至少覆盖四视角、裸素体↔全套↔单脱袖↔单脱鞋（验证抬胯归零接地）、85° 抬膝、行走转身与 ±30° 颈领特写。

---

## English Summary

This repository's **primary (default) workflow** keeps the canonical [`Body12_v3_pro.vrm`](../body12/v3_pro/Body12_v3_pro.vrm) unmodified and builds outfits procedurally or through shared wardrobe assets for zero-cost cross-character reuse and full morph range.

This guide documents an **optional alternative workflow (Legacy Outfit Migration)** for existing high-detail characters whose textures, ornaments, and silhouettes are already finalized and should be reused rather than rebuilt from scratch:

1. **Phase 0 — Fix & freeze the base chassis first**: Propagate bone hierarchies with full **4×4 TRS matrices** (never translation-only), repair neck-bridge winding/UVs/blended `Neck↔Head` weights, rename head mesh nodes to avoid bone-name collisions, harmonize skin tones/MToon settings, and (only if needed) bake a character-specific `bodyProfile` while scaling remaining sparse morph deltas by `(1 - weight)`.
2. **Phase 1 — Split, strip old skin, patch, and fit per physical behavior**: Remove all legacy skin geometry (hands, feet, neck, shoulder/upper-arm patches) so exposed skin comes 100% from `Body12 v3-Pro`; restore missing ribbons/straps symmetrically; run [`garment-fit`](../garment-fit/README.md) with `mode: "rigid"` for hard ornaments, `protect` for flowing skirts/sleeves, arm-only `bones` whitelists for sleeves, and a shape-key-free lifted reference (`Highheels=1.0`, `+0.04287 m` hip lift) for heels. **Always prefix `source` vertex groups (e.g., `Src_Foot_L`) so they never collide with and overwrite deform bone vertex groups.**
3. **Phase 2 — Lossless assembly, physics rebind & hard gates**: Merge slots onto the frozen base VRM, re-anchor spring chains/colliders without `upperChest`, verify monotonic downward Y on hanging chains, correct eye handedness and `+Z` `lookAt`, outward neck-bridge normals, `±30°` head-pitch gap delta, and run live multi-view/wardrobe-toggle GPU checks.
