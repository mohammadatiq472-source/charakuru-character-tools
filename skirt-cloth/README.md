# Skirt Cloth & Two-Way Arm Deflection · 双向软体裙与手臂轻外让（实验模块 · v0.1）

> **Experimental / 实验阶段提示**：本模块当前为 **v0.1 实验实现**，**尚未最终定型**，仍在持续调优与跨裙型验证中。接入正式角色前请务必在独立副本上做同姿态对照与目检，并保留一键回退开关。

零角色硬编码的实时软体裙摆原型，组合了四层能力：

1. **`proxy.mjs`**：自动识别裙网格（`detectSkirtMesh`），按 `hips` 高度相对推导腰线固定带与过渡区，焊接提取最大连通布面代理（保留前开衩，不做圆柱包裹），并编译 4 权重位移回传（`bindClothTransfer` / `updateRenderSkirt`）。
2. **`colliders.mjs`**：仅用 `vrm.humanoid` 骨骼引用扫描非裙 `SkinnedMesh`，自动拟合手臂、手部及可选的喇叭袖口碰撞胶囊半径（带保守封顶，常规袖不误加袖口球）。
3. **`companions.mjs`**：自动识别拆分在其余 `SkinnedMesh` 上、纯权重（≥95%）属于主裙非躯干骨骼的伴生裙摆/荷叶边顶点，在克隆几何上重定向到 `hips` 并跟随同一软体代理；`dispose()` 无损恢复原几何引用。
4. **`arm-deflection.mjs`**：基于真实弹性裙面与手臂采样点嵌入深度的**二阶临界阻尼手臂轻外让**（含 `deadzone` 与收紧的前后扫描窗）；无接触时严格输出 `0.000°` 零扰动。

`jolt-controller.mjs` 将前 3 层接到宿主提供的 `jolt-physics` WASM 软体求解器。本仓库 **`package.json` 不捆绑 `jolt-physics`**，请由宿主通过 `options.jolt`、`options.initJolt` 或 `'jolt-physics/wasm-compat'` import map 提供。

## 快速接入

```js
import {createJoltSkirtController, createSoftArmDeflector} from './skirt-cloth/index.mjs'
import {createContactStack} from './contact/index.mjs'

const skirt = await createJoltSkirtController(vrm, scene, {
  initJolt: () => initJoltWasm(), // 宿主提供 jolt-physics 实例或工厂
})
const deflector = createSoftArmDeflector(vrm, skirt)
const contacts = createContactStack()
// Optional: configure garment-contact layer on skirt.getRenderMesh() for final mm-level cuff cleanup

function onFrame(dt) {
  mixer.update(dt)
  deflector.apply(dt)  // 无接触时为 0°；碰到蓬松裙撑时平滑轻外让
  vrm.update(dt)
  skirt.step(dt, 4)
  contacts.update(dt)  // 末段微距消穿
}

// 卸载时无损恢复
contacts.dispose()
skirt.dispose()
```

## 已知边界与待完善项

- **已验证范围**：仅完成 2 类差异明显的离线人形 VRM 步行样件验证——(1) 宽大蓬松礼服（含分材质底部荷叶边与喇叭袖口），(2) 修身及地长裙（常规袖）。
- **尚未覆盖**：短裙、百褶裙、贴身包臀裙、多层蛋糕裙、高速转身/奔跑/坐姿以及多角色同屏场景尚未完成系统验收。
- **参数仍在调优**：修身裙上的手臂外让死区（`deadzone` / `zPad` / `armShare`）仍需在更多裙型上继续收敛。
- **伴生网格限制**：`bindCompanionSkirtMeshes` 目前只接管 `>=95%` 纯主裙骨权重的顶点，不处理大腿与裙骨混合权重区域。
- **性能预算**：单线程 Node 约 `20–45 ms`/帧，浏览器单角色预览约 `14 ms`/帧；同屏多角色需引入 Web Worker、降子步或距离 LOD。
- **腰线固定（`useSkinPin`，默认 `true`）**：若裙摆同时包含裙骨与 `hips`/`spine` 等刚性骨权重，自动提高刚性主导顶点的固定权重，防止后腰缝随动作脱离。
- **拓扑保持聚类（`proxyCellSize`，默认 `0`）**：可选参数；默认使用完整焊接代理壳以保持褶皱边 `p99` 收敛（实测 `1.048 / 1.193`），需要进一步压低顶点数时可手动传入 `0.020–0.028`。
- **Jolt 求解优化（默认 `substeps=2, iterations=6`）**：复用 WASM 临时向量/四元数、预筛自由顶点索引、轮廓弹簧每帧施加一次并做 `dSq` 提前剪枝。实测单帧耗时从 `24.27–28.12 ms` 降至 **`8.68–8.76 ms`（提速约 `3×`）**。
- **裙幅自适应臂让位（`autoFlareScale`，默认 `true`）**：基于 `p99(skirtHalfW) / shoulderHalfW` 在修身裙与大裙摆间平滑插值 `maxDeflectDeg`、`armShare`、`deadzone`；配合椭圆接触窗、Top-3 抗噪均值与 `softKnee` 软膝曲线，避免修身裙过度外抬同时保持大裙摆消穿率。

### 当前已知限制（待继续调优）
- 不对称走姿或单侧贴近较紧的修身裙仍可能出现单侧让位角偏高（当前样本左臂均值 `4.81° / 峰值 6.34°`，右臂均值 `6.64° / 峰值 8.11°`）。
- 仅验证了常规行走动作与少量角色，尚需补充跑/坐/大幅挥臂回归。
- **导出说明**：本模块仅作运行时解算，不修改原始 `.blend` / `.vrm` 文件。
