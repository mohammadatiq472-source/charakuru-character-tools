# SunGroom 核心 · Blender 5.2.4

在工程副本中选中单用户网格，切到物体模式。将本目录加入 Blender Python 的 `sys.path`，再执行以下示例。组名换成当前网格的实际名称。

```python
import bpy
from sungroom_core import build_sungroom

obj = bpy.context.active_object
result = build_sungroom(obj, vertex_group_names=("hair_left", "hair_right"))
guide = result.guide_object
print(guide.name, result.selected_strand_ids)
```

每个网格只绑定一次。以下三种输入任选一种。

- `vertex_group_names` 按传入顺序从 0 编号。权重至少为 `threshold`（默认 0.5），重叠取最大权重，同权取靠前组。
- `strand_id_attribute="sections", include_ids=(7, 31)` 读取点域 INT 属性，仅绑定指定 ID。省略 `include_ids` 会绑定所有非负 ID，包括 0。发饰如果也是非负 ID，请显式筛选。
- `strand_ids` 接受顶点索引到整数 ID 的字典或等长整数序列。未列出的顶点或负 ID 跳过。发饰与头发共用顶点时，需将共用点排除。

原网格新增点属性 `sg_a / sg_b / sg_mix / sg_bound / sg_lock` 和栈首几何节点修改器。导向为网格子物体，按曲线域 `lock_id` 定位发束。节点插值两个相邻控制点相对 `sg_rest` 的位移，仅作用于选中顶点。关闭该修改器可查看原形。

在 Hair Curves 编辑模式移动已有控制点，保持曲线和点的数量、顺序及属性。物体变换不驱动梳理。每束默认 `steps=8`，沿局部跨度最大的轴从高到低取截面，可用 `axis` 指定局部根到梢方向。回折发束请先分段。无轴向跨度会拒绝绑定。后续修改器可能扩散位移。此处不处理碰撞或导出。

## 复验

在本目录执行，确保 Blender 5.2.4 已加入 PATH，或使用其完整路径。

```powershell
blender.exe -b -t 2 --factory-startup --disable-autoexec --python-exit-code 1 --python .\smoke_test.py
```

合成样件仅在 Blender 临时目录保存，重开验证后自动清理。三种输入均检查原形、拓扑、单点插值及发饰隔离。实测目标束、邻束、发饰最大局部位移依次为 0.25、0、0。成功标记为 `SUNGROOM_SMOKE_PASS`。

同一网格需要多个接触区时，请参考[区域标记与网页回读](REGIONS.md)。
