# Modular wardrobe · 素体与模块化换装

One rig per character. Keep the dedicated original outfit intact. Fit additional pieces to a fixed, versioned body before mounting. When an outfit changes, rebuild contacts on the visible pieces, keep the same skeleton and restore the last outfit if binding fails.

## 使用范围

- 专属原装可以保留现有衣身组合。可拆换的原装部分交给 original，始终可见的原部件交给 fixed。角色的头、表情、发饰和弹簧仍由宿主维护。
- 为每个角色保存独立体型版本。记录绑定姿态、骨长、颈肩、腕、腰和脚底锚点。同系列服饰允许多尺码。此模块负责安装已适配的衣片，无法自动把任意网格裁剪成合身版型。
- 贴身衣片在制作阶段传递权重，宽松衣片可用控制笼。肩肘和腋下做动作修形。只换衣时保持身体基准和绑定不动。
- 默认试装包描述基础网格、材质槽和权重。贴图、UV 接缝拆分、布料动画和打包 VRM 的步骤由各自工程提供。

## Blender 导出

在 Blender 的 Python 环境把本目录加入 sys.path。使用单一骨架，米为单位。输出使用世界坐标 (X, Z, -Y)。模型绑定空间必须与宿主源网格一致。对象名称、关节语义和可见顶点组选用自己工程的实际名称。

```python
from blender_pack import pack_wardrobe, save_pack
pack = pack_wardrobe(
    profile="example/body/1", rig=armature, names=joint_names,
    pieces={"body": skin_mesh, "shirt": shirt_mesh, "sleeves": sleeve_mesh},
    visible_groups={"body": "visible_with_shirt"})
save_pack(output_file, pack)
```

导出基础网格，不应用遮罩和修改器。每个顶点保留权重最大的四骨并归一，检查骨名和未绑定点。可见组使用大于 0.5 的顶点，仅保留三个顶点都可见的面，其余面序号写入 covered，完整素体仍在包中。不同上衣可分配不同隐藏面列表，按装备组合取并集。遮罩只用于确定被衣物覆盖的区域。

## Web integration

Use a Three.js host with a loaded skeleton. Provide a material array for each part. Supply an author-verified fit revision and live meshes in the same bind space. The source mesh must already have a parent. Match joint names directly or supply an unambiguous alias function. makePiece keeps face order. When pre-sorting material groups, remap every face selection as well.

```js
import { makePiece, createWardrobe } from './wardrobe/index.mjs'
import { createContactStack } from './contact/index.mjs'

const profile = 'example/body/1'
if (pack.profile !== profile) throw new Error('Unfitted item')
const make = name => makePiece({
  source: originalUpper, name, data: pack.pieces[name],
  bones: pack.skeleton, materials: palettes[name]
})
const body = make('body')
const stack = createContactStack()
const closet = createWardrobe({
  profile, body, stack, original: [originalUpper], fixed: [skirt],
  pieces: {
    shirt: {mesh: make('shirt'), profile, slot:'top', hide:pack.pieces.body.covered},
    sleeves: {mesh: make('sleeves'), profile, slot:'arms', requires:['top']}
  },
  contacts(visible, items) {
    return {
      layers: items.length ? [] : originalLayers,
      hair: [{profile:'long', hair: longLocks, garments:visible}]
    }
  }
})
closet.wear(['shirt','sleeves'])
closet.wear(['shirt'])
closet.wear([]) // Original outfit
// Each frame after native animation and spring updates
scene.updateMatrixWorld(true)
stack.update(dt)
// Before unloading
closet.dispose()
```

The host owns the added meshes and materials. Dispose those when the whole character unloads. Use one stack per character. A short-hair avatar uses profile 'short'. Both profiles can coexist on disjoint hair meshes. For a fused garment use explicit inner and lining face IDs in originalLayers. Include item-specific contact pairs when the selected parts need them. Initialize rest-dependent contacts at the intended fitting pose. Restore the current pose after binding. Avoid showing the fully unmasked body while switching.

## 验收

保持同一人物实例，依次从原装切到两套衣片，装卸披袖并恢复。验证骨架标识、基础顶点、可见面、衣外发束标记、接触列表、材质和原装恢复。抬臂中途换装，侧面检查颈肩、腋下与腰线。衣片对可见身体、衣片之间、头发对当前衣面分开统计。零交线不能证明没有整片埋入。明确记录未测部位。

在仓库根目录运行 `npm test`。测试包含遮罩还原、槽位冲突、错误回退、骨骼绑定和换装后接触重建。
