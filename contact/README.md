# Unified contact · 统一接触

One controller per avatar. Use the host's animation, skeleton and VRM springs first. Then update the clothing layers and refresh both hair profiles against the resulting surfaces. Select only the meshes worn by this character, excluding outlines. No global service is needed.

```js
import {createContactStack} from './contact/index.mjs'

const contact = createContactStack()
contact.configure({
  layers:[{
    outerMesh:cape, innerMesh:sleeve, liningFaces, innerFaces,
    gap:.001, reach:.006, limit:.005
  }],
  hair:[
    {profile:'long', hair:longLocks, garments:[cape,sleeve]},
    {profile:'short', hair:bobTips, garments:[collar]}
  ]
})
scene.updateMatrixWorld(true)
const result = contact.update(1/60)
console.log(contact.stats(),result.layers[0]?.peak)
contact.setEnabled('short',false)
contact.setEnabled('layers',false)
contact.setEnabled('long',true)
// When the avatar unloads
contact.dispose()
```

- Omit absent profiles. Long and short require disjoint meshes. Do not bind one hair mesh twice. Use one garment binding per modified inner mesh. In a fused mesh, supply separate face lists and pin shared seams. Preserve correct lining orientation. See [layer selection](../garment-contact/README.md).
- configure releases old contacts and queues new hair bindings. The first update computes all clothing layers before binding hair. Call update with positive seconds on each frame. The three switches remain independent across outfit changes. A disabled garment layer reports null. Hair toggles switch displayed geometry while retaining simulation for comparisons.
- Use standard hair entries for basic surface contact. For custom front/back constraints supply a profile plus create() returning step(dt), setEnabled(on), dispose() and optional samples(). Refresh its surfaces from live meshes each step. See [hair profiles](../long-hair-contact/README.md).
- A failed binding releases partially created contacts. Use [the wardrobe](../wardrobe/README.md) to restore the previous valid selection. For a new character regenerate face lists, mobility weights, hair exposure and fit data. The short profile has synthetic coverage only.

## 接入顺序

每个角色创建一个实例。换装时提交当前衣物之间的配对与实际发型，原有实例先释放。以参考姿态做首次更新，再恢复动作。在每帧骨骼、蒙皮与弹簧更新后调用 update。先做衣物单向避让，再由长发和短发读取更新后的表面。带衣外标记的长发可通过 create 接入定制约束。多套衣物、体型、发型仍需分别验收。

运行 `npm test`。合成测试覆盖双向换装往返、先衣后发、长短发并存、独立开关和异常清理。
