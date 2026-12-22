# Garment Fit 0.1 · Blender 分区服装权重

[给角色窗口的提示词](INTEGRATION.md) · [AI Skill](../skills/garment-fitting/SKILL.md) · [English](#english)

适合给已有身体和已粗对齐的衣片制作第一份可编辑蒙皮候选。身体、服装的点数和拓扑可以不同。使用 Blender 自带 Python，测试版本 5.2.4。无需联网。保留原装，先在独立副本试用。

## 使用

1. 在一个场景放入身体和单独的衣片，确认单位、骨架静止姿态和身体朝外的法线。使用对象模式。身体须绑定骨架，衣物可未绑定或使用同一骨架。活动修改器仅支持常规单骨架顶点组蒙皮。请先在副本处理镜像、细分、负缩放及不同骨架。
2. 复制 [example.json](example.json)，填写实际对象名。在衣服上建 Waist、Keep 顶点组，在身体上建 Trunk 组。改成自己的组名也可以。Keep 用于锁定裙摆等区域，不需要时删去 protect。组成员按权重大于零判定。Trunk 应包含一圈以上余量，只有三个顶点都入组的三角形会作为来源。
3. 从仓库根目录运行。第一次只检查。核对报告后再添加 --out。必须使用尚不存在的输出路径。

```sh
blender -b --factory-startup --disable-autoexec source.blend --python-exit-code 1 -P garment-fit/garment_fit.py -- local.json
blender -b --factory-startup --disable-autoexec source.blend --python-exit-code 1 -P garment-fit/garment_fit.py -- local.json --out candidate.blend
```

输出文件保留整套场景并新增独立网格，名称带 _fit，实际名称见报告 candidate。对照前交替隐藏原件和候选，避免重叠。原场景包含外部贴图时需保留其引用。每次改参数从同一原件重做，避免叠加位移。

## 参数与边界

| 配置 | 含义 |
| --- | --- |
| group / source | 衣片目标组、身体来源组。星号表示全部，source 默认全部。身体靠近手臂、双腿或衣领时务必限制来源；**来源组名严禁与变形骨骼重名**（请加 `Src_` 前缀，如 `Src_UpperArm_L`、`Src_Foot_R`，否则会覆盖身体同名骨骼权重） |
| protect | 永远跳过的衣物顶点组列表。扣除保护区后各目标组须非空且互不重叠 |
| bones | 可选的变形骨白名单。未指定时使用所有变形骨。目标区旧变形权重被替换，非变形组保留 |
| max_distance_mm | 必填。离来源表面太远或没有合法权重时，整次应用停止 |
| weights | 默认模式。只转移权重，保留版型 |
| fit | 另需 gap_mm、max_move_mm。沿最近三角面法线单次有限移动。已有形态键的衣物请用 weights |
| rigid | 使用 anchor 指定的衣片顶点索引采样，同一区域共享权重。只检查锚点距离。多骨混合仍可产生形变，硬件可限定单一支撑骨 |
| smooth_offset | fit 专用，0–30 次，仅平滑位移向量，默认 0。能缓和三角面法线造成的锯齿，平滑后间距需要复核 |
| smooth | 0–20 次，仅在同一区域内沿相邻边平滑，默认 0。rigid 使用 0 |

权重由最近三角形的重心坐标插值，最多四个变形骨，归一化。距离按场景单位换算为毫米。所有数值是示例，实际间距由版型和叠层决定。配置以 UTF-8 JSON 保存。为避免破坏锁定权重，发现锁定的变形组会停止。

报告的 median_mm、max_mm 为操作前距离。behind_normal 是落在最近面法线背侧的采样数，不能等同实际穿模。rejected 与 first_rejected 指出拒绝点。untouched_without_deform 大于零意味着区域外还有未绑定点，不能直接当作完成品。

此版本不自动识别布片、生成辅助骨、解算物理或保证消除相交。宽袖和裙摆先保护，饰品独立处理。高曲率、凹面、腋窝、双腿之间可能选错面。检查源区、缝线、UV 缝两侧、轮廓和实际动画。运行时可接入[衣层避让](../garment-contact/README.md)。角色专属接颈、精修与验收由角色窗口负责。

## English

This Blender 5.2.4 prototype creates a skinned garment copy for a pre-aligned mesh. Use Object mode, rest pose, outward body normals and positive transforms. Name the body and garment in a UTF-8 copy of example.json. Create the corresponding vertex groups or change their names. Use a padded body source patch and disjoint garment zones. Protected vertices keep their original coordinates and weights.

Run the first command above for inspection. Resolve rejected samples, then use the second command with a new output path. Inspect the _fit copy separately from the original. Check unbound vertices, seams, believable silhouette and motion. The operation is not a collision solver.

Use weights to transfer up to four normalized influences, fit to add a capped normal offset in millimetres, or rigid to sample one garment anchor vertex for the entire zone. A rigid group sharing blended weights can still deform. Use a single support bone where appropriate. Test on a disposable copy before integration.

## Tests

Run in a separate background process. The test resets the in-memory scene. Six synthetic checks share a small fixture and exercise different modes. They do not represent six production outfits.

```sh
blender -b -t 2 --factory-startup --disable-autoexec --python-exit-code 1 -P garment-fit/test_fit.py
```
