# 长发与服装表面接触

在宿主的 Three.js 场景中运行，依赖由根目录的 npm ci 安装。使用支持 npm 包的构建工具或设置 import map。世界坐标以米为单位，Y 向上，场景根节点保持单位变换。衣面法线朝外。只选择当前实际穿着的衣物、需要接触的身体区域和发束网格，排除描边网格、发饰及重复项。先将角色放在参考姿态，更新全部世界矩阵。

## 基本接入

```js
import {bindContact, createContactAudit} from './long-hair-contact/index.mjs'

scene.updateMatrixWorld(true)
const contact = bindContact({hair, garments, profile: 'long'})
const audit = createContactAudit(garments)

function frame(dt, inspect) {
  // 在此之前完成身体动作、表情和弹簧更新，dt 是正的秒数。
  scene.updateMatrixWorld(true)
  contact.step(dt)
  if (inspect) {
    audit.update()
    console.log(audit.measure(contact.samples()).totals)
  }
  renderer.render(scene, camera)
}

function unload() {
  audit.dispose()
  contact.dispose()
}
```

hair 与 garments 为独立的 Mesh 或 SkinnedMesh 数组。暂停动作，在同一模拟帧用 contact.setEnabled(false) 和 contact.setEnabled(true) 切换原始网格与接触结果，分别渲染，不推进时间。更换服装、发束或拓扑后先卸载旧实例。

长发默认顶部 12% 固定，72% 以下完全可动。实验性 short 配置固定顶部 38%，68% 以下完全可动，间隙 2 mm，单点修正上限 9 mm。分数按参考姿态的垂直范围计算，可用 options.rootY 和 options.floorY 指定范围。避免将短发、刘海与长发混在同一选择里。短发测试针对移动领口，尚未在真实角色上完成动作验收。

## 衣外发束

基础 bindContact 做近表面避让。需要区分衣外与领内的长卷时使用以下独立入口，替代基础绑定。humanoid 需提供 getRawBoneNode，height 为角色高度。hair 中每个网格需有独立的名字。

```js
import {createSurface, createFrontContact, createHairContact} from './long-hair-contact/index.mjs'
const surface = createSurface(garments)
surface.update()
const front = createFrontContact(garments, hair, {humanoid, height, base:surface})
front.update()
front.buildExposure()
console.log(front.authorNames())
const solver = createHairContact(hair, surface, {front, exposure:front.exposure})
function update(dt) {
  surface.update()
  front.update()
  solver.step(dt)
}
function unload() {
  solver.dispose()
  front.dispose()
  surface.dispose()
}
```

1. Blender 面属性 over_garment_front 仅标记应在衣外的面。裁剪、三角化和索引重排完成后保留每个三角对应的源面编号。
2. 调用 sungroom/triangle_runs.py 中的 pack_runs(source_per_triangle, marked_sources)。返回的每段为 [首三角序号, 连续数量]，从零开始。用 expand_runs(runs, triangle_count) 回读核对。
3. 写入 glTF 节点 extras.charakuruOverGarmentTriangleRuns。按每个最终图元独立计算。多图元共享父节点时请拆节点或将各自标记写入各 Mesh 的 userData，避免误用同一组编号。若导入器重排三角，必须重建对应关系。
4. 检查 front.authorNames() 和 front.exposure。缺少标记时系统会估计可见性。显式标记仍受肩胸范围约束。

同一发片需要拆成多个互不重叠的衣外区域时，可在导出节点上同时写入
`charakuruContactRegions`。它的值是区域名到最终三角 run 的映射，顶层
`charakuruOverGarmentTriangleRuns` 仍保留为所有区域的并集。运行期可用
`contactRegions(mesh)` 读取并校验这两层数据，得到每个区域的三角和顶点集合。
区域边界共享顶点会在 `shared` 中报告，接触适配器应明确决定是否允许这种边界。

```js
import {contactRegions} from './long-hair-contact/index.mjs'

const {groups, triangles, shared} = contactRegions(hairMesh)
for (const [name, region] of groups) {
  console.log(name, region.triangles.length / 3, region.vertices.length)
}
```

区域映射只能在最终图元的三角顺序确定后生成。换拓扑、重排图元或换发束
后需要重新计算并回读验证，不能把一个角色的面号配置套到另一个角色。

## 诊断

audit.mjs 在模拟同一时刻比较原始与修正后的三角相交，检查边缘、过量推离和边长变化。相交为零仍可能存在整片埋入和帧间穿越。没有连续碰撞保证。审核耗时和渲染帧率分开报告。测试见 tests/。其余文件是可选的投影、缓存、分层和蒙皮实现。本仓库未包含特定角色的后发修正器。

## 投影衣面快速路径

当宿主已经把头发分区和衣面投影到同一个局部 XY 平面，可用 createProjectedClearance 建立可复用空间哈希。每帧只更新衣面坐标和索引，查询阶段执行精确三角裁剪。它适合由宿主提供区域运动约束，基础 createHairContact 仍保留原有表面流程。

示例调用为 import {createProjectedClearance} from './projected-clearance.mjs'，创建后调用 update，再用 clearance(query, a, b, c) 获取正向抬升量。

createHairContact 可选 directConstraint(state, corr, dt)。宿主需要为每个受控发区提供完整校正，并负责写入三角代理。普通角色不传此选项，行为保持不变。
