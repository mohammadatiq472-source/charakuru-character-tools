# Skirt diagnostics · 裙摆碰撞与权重诊断

Read-only helpers for Three.js and world-space buffers. Reproduce with Node 22 and `node --test tests/skirt-*.test.mjs` from the repository root after `npm ci --ignore-scripts`.

## 如何区分权重和碰撞

1. 在最终导出的模型上选择裙片顶点。对同一姿势分别测量关闭物理、开启物理和单独停用候选碰撞体的结果。每组从相同初态独立预热，保留各自的静止样本。
2. 骨骼与弹簧更新后调用 `scene.updateMatrixWorld(true)`。在世界坐标中按同一顶点顺序取样，使用米作为输入。移动角色时先把各帧变换到同一参考系，避免把根节点平移算进裙摆。
3. 先看权重影响，再比较分区位移和碰撞间隙。特别检查前裙同帧差异、后裙跟随及静止轮廓。分别测试左右侧、快慢动作和停顿。角色更换或拓扑重排后重建选择。

```js
import { Vector3 } from 'three'
import { auditSkirtWeights, compareSkirtMotion, measureSkirtClearance } from './skirt-diagnostics/index.mjs'

function capture(mesh) {
  const xyz = new Float64Array(mesh.geometry.attributes.position.count * 3)
  const p = new Vector3()
  for (let i = 0; i < xyz.length / 3; i++) {
    mesh.getVertexPosition(i, p).applyMatrix4(mesh.matrixWorld).toArray(xyz, 3 * i)
  }
  return xyz
}

// The host supplies the live mesh, actual Bone references and panel indices.
function inspect(mesh, legRoots, front, rear, restA, poseA, restB) {
  const weights = auditSkirtWeights(mesh, {legRoots, vertexIndices: [...front, ...rear]})
  const motion = compareSkirtMotion(restA, poseA, restB, capture(mesh), {front, rear})
  return {weights, motion}
}

// A sphere and a capsule. Supply their current world centres at each frame.
const gaps = measureSkirtClearance([0, 0.5, 0.15], [
  {start: [0, 0.5, 0], radius: 0.1},
  {start: [0, 0.8, 0], end: [0, 0.2, 0], radius: 0.1}
], 0.01)
console.log(gaps[0].minGapMm) // approximately 40
```

## API and limits

- `auditSkirtWeights(mesh, {vertexIndices, legRoots, threshold = 1e-6})` checks four skin influences on each selected vertex once. Supply actual bones from the mesh hierarchy. Direct influence takes precedence over descendant-only influence. The threshold also sets the normalization tolerance. Affected indices identify leg influence, which may be intentional. Inspect raw attributes separately if a loader already normalized the weights.
- `measureSkirtMotion(restXYZ, poseXYZ, regions)` takes flat XYZ arrays in metres and named arrays of unique vertex indices. It reports count, median, interpolated p95, maximum in mm and the peak vertex per region. `compareSkirtMotion(restA, poseA, restB, poseB, regions)` returns baseline, candidate, restDrift and poseDrift. Equal vertex counts alone cannot establish correspondence.
- `measureSkirtClearance(points, colliders, hitRadius = 0)` returns the closest point index, minimum signed gap in mm and strictly inside count per collider in input order. Omit end for spheres. Use the active collider set for each chain and its effective world radius. Split points by hit radius if needed. Negative gap indicates overlap with the proxy. These snapshots do not detect between-frame crossings, triangle intersections or screen visibility. Use the geometry audit and matched camera views for those checks.

No simulation, file loading, mesh changes or character-specific rules are included.
