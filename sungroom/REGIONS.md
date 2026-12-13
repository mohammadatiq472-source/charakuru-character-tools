# SunGroom 多分区面标记 · 可复用映射与校验

同一导出网格里，一个三角来自某个源多边形，多个互不重叠的发束区可以共用同一份 `source_per_triangle` 映射。本模块把「区名 → 源面号」的选择打包成压缩的三角 run，并严格校验结果。

纯 Python，无 I/O，不依赖 Blender 或任何角色资产。复用 `triangle_runs.py` 的 `pack_runs` / `expand_runs`。

## 接口

```python
from regions import pack_regions, validate_regions

payload = pack_regions(source_per_triangle, regions)
ok = validate_regions(payload, triangle_count)
```

- `source_per_triangle`：按最终图元三角顺序，每项是该三角的源面号。
- `regions`：`dict[str, iterable[int]]`，区名 → 非负源面号集合。区名非空，各区互不重叠。
- 返回 `{'runs': union_runs, 'regions': {name: runs}}`。每段 run 为 `[首三角序号, 连续数量]`，从 0 开始，升序、不重叠、不越界。

## 行为与不变量

- 按最终三角顺序连续打包，单个源面被拆成多个三角时保持原样。
- 不允许静默漏源面：区里列出的源面若不在 `source_per_triangle`，抛 `ValueError`。
- 不允许跨区重叠：同一源面出现在两个区，抛 `ValueError`。每个三角只属于一个源面，因此源面不相交等价于三角区不相交。
- 不接受布尔索引：面号必须是整数，`bool`、字符串、负数都抛 `ValueError`。
- 区/区面为空、区名空串或纯空白、`regions` 非 dict 或为空，均抛 `ValueError`。

## validate_regions

严格校验 `payload` 与三角总数 `triangle_count`：

- 结构类型：`payload` 为 dict，含 `runs` 与 `regions`；`regions` 为非空 dict；每个区名为非空字符串。
- run 类型：每段为二元 `[first, size]`，整数值（拒绝 bool），升序、不重叠、不越界。
- 空分区：任何区展开后没有任何三角即报错。
- 跨区重叠：逐三角检查，任一三角被两个区标记即报错。
- union 逐三角等价：逐三角比较 `runs` 展开结果与各区展开的并集，任何差异报错。

成功返回 `True`；失败抛 `ValueError` 并给出具体位置。

## 示例

```python
source = [5, 5, 5, 2, 2, 9, 9, 5]
payload = pack_regions(source, {"bundle": [5, 2]})
# payload["regions"]["bundle"] == [[0, 5], [7, 1]]
# payload["runs"] == [[0, 5], [7, 1]]
assert validate_regions(payload, len(source)) is True
```

## 复验

```sh
python sungroom/test_regions.py
```

或 Blender 内部 Python：`blender -b --factory-startup --python-exit-code 1 --python sungroom/test_regions.py`

成功输出 `SUNGROOM_REGIONS_PASS`。

## 传到网页

每个最终图元各自打包。把 runs 和 regions 分别写入节点 extras 的 charakuruOverGarmentTriangleRuns 和 charakuruContactRegions。多个图元共用节点时，在加载后按图元分别设置 Mesh.userData。旧版读取器仍可使用所有标记的并集。新版本可用 [contactRegions](../long-hair-contact/README.md) 取得每个区的顶点及三角。不同区域可共享边界顶点，修改前应固定这些点或显式协调位移。

运行 npm test 检查自定义前方接触约束、共享边界与原网格恢复。各角色需要独立定义避让参数。标记本身不改变物理和渲染。
