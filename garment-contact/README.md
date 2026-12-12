# Garment layers · 服装与服装表面避让

One-way, local contact between a moving inner garment and the lining of an outer garment. Both surfaces are evaluated after skinning. The outer layer keeps its silhouette. Use explicit triangle selections for each character. No models, face IDs, bone names, cameras or host application are bundled.

## 接入

从仓库根目录安装依赖，运行 `npm ci --ignore-scripts` 和 `npm test`。使用支持 npm 模块的构建工具或 import map。单位为米。按实际导出几何选择贴近袖山的披肩内衬和对应的袖片。选双层衣料时只把朝向袖子的内壁交给求解器，外表面留作独立检查。

```js
import {bindGarmentLayers} from './garment-contact/three.mjs'

const layers = bindGarmentLayers({
  outerMesh: cape,
  innerMesh: shirt,
  liningFaces, innerFaces,
  side: 1, gap: .001, reach: .006, limit: .005, iterations: 3,
  weld, weights
})

function afterAnimation() {
  scene.updateMatrixWorld(true)
  const {peak, moved} = layers.update()
  // Refresh hair colliders from the corrected clothes, then render.
  return {peak, moved}
}

// Pause time and render after each toggle.
layers.setEnabled(false)
layers.setEnabled(true)
// Before swapping outfits or unloading
layers.dispose()
```

- `liningFaces` and `innerFaces` contain zero-based triangle IDs in the final mesh. Omit for a whole mesh. For two regions on one mesh, pass the same Mesh for both and select disjoint faces. Freeze shared vertices with weight zero or split the seam. Use one binding per modified geometry. UV seam copies must all be selected.
- `weld` optionally supplies one integer group per inner vertex. Members move together. Use different groups for coincident independent layers. `weights` is optional mobility in [0,1] per inner vertex. Pin seams with zero. A group takes the minimum mobility among selected members.
- `side` is +1 when the lining triangle normal points toward the desired side of the inner garment and −1 otherwise. Ensure consistent winding. `gap` is the desired distance. `reach` bounds local recovery and `limit` caps each displacement. `smoothing` is the neighbour blend between passes.
- The adapter needs an unpacked Float32 inner position attribute, no inner position morphs, and invertible transforms. It preserves original UVs, materials and shading normals. It changes the inner geometry reference while active. Reacquire geometry references when updating downstream colliders. Refresh any separately managed outlines or culling bounds if needed.
- For other renderers use `createLayerSolver` in solver.mjs. Supply `lining` and `inner` as flat lists of vertex-index triples, plus `liningCount` and `innerCount` in **vertices**. Call `solve(outerXYZ, innerXYZ, output)` with fresh world-space coordinates and a separate optional Float32 output. The returned positions cover the entire inner vertex buffer. The adapter exposes reusable before and after buffers, overwritten on each update.

## 方法和边界

将内层三角形裁到外层三角形沿法线延伸的棱柱内，在重叠多边形上找最小有符号间距。沿内衬法线按重心权重收回袖面，使完全落在边缘之间的交叉也能被发现。相邻点的修正量在迭代间平滑，重复顶点可共用位移。每帧从原蒙皮重新求解，保留原始动作。

这是局部单向约束。外层不会被顶起。深度超过 reach、固定点冲突、内衬两侧绕入、快速穿越、层间摩擦和布料自碰撞不保证解决。解算器以包围盒筛选局部三角对，避免把整件多层衣服无差别配对。大网格需按区域划分。换角色、改拓扑或换装后重建选择。代码不负责服装拆分或自动分层。

## 验收

用 tests/garment.test.mjs 的合成几何复现独立衣物、同网格分区、活动骨骼、镜像法线、边缘交叉、固定点、接缝和回退。在自有模型上保持同姿态同时间，单独切换衣物避让。对实际重新蒙皮的结果做三角相交、翻面和边长检查。结合原速正侧画面检查袖褶和饰边，再核对头发接触。整片埋入仅凭交线无法判断。

一次本地角色验证覆盖左右抬落各 72 个连续时刻，每秒 24 帧。在选定的内衬和袖面上，关闭时累计相交 3185 对，开启时为 0。外层印花面开关前后为 0，最大修正约 1.35 mm。其余衣身、腋窝连接和任意动作不在结论范围。角色专属资产与验证适配没有公开。其他角色需要独立验收。
