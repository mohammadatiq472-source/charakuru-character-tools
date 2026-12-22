# Charakuru Character Tools

[Motion retargeting and emotional idle](../motion/performance.md#english)

Use the Blender and Three.js modules independently. The primary **[Body12 v3-Pro headless chassis](../body12/v3_pro/README.md)** ships as a CC0-1.0 native self-contained VRM 1.0 (`5.29 MB`, `13.33 MB` VRAM, LOD0/LOD1/LOD2, 17 dress-up masks, zero private JS driver) alongside legacy [v2.1/v2.2](../body12/README.md) and [integration instructions](../body12/INTEGRATION.md). The unit tests generate their own geometry.

## Garment fitting

Use [Garment Fit](../garment-fit/README.md#english) for regional weight transfer and bounded offsets in Blender. See the [character integration brief](../garment-fit/INTEGRATION.md#english-brief).

## Hand poses and motion review

See [hand targets](../motion/README.md), [support and pose continuity](../motion/support.md) and the [review skill](../skills/character-motion-review/SKILL.md). Run `node --test tests/hand.test.mjs tests/support.test.mjs` without a renderer.

## Blender

With Blender 5.2.4, make a single-user copy of a mesh and select it in Object Mode. Add the absolute path of the sungroom folder to Python's sys.path.

```python
import bpy
from sungroom_core import build_sungroom
result = build_sungroom(bpy.context.active_object, vertex_group_names=("left", "right"))
print(result.guide_object.name)
```

Use one group per lock. Exclude accessories. Edit existing guide points without changing their order or count. Split strongly curved locks into sections. Disable the modifier to compare. Test the full export path with one unmistakable change before refining the rest.

## Three.js

Run npm ci --ignore-scripts and npm test with Node 22. Pass two disjoint arrays of live meshes. Omit outlines and accessories. Use metres, Y up and an identity scene root. Update the skeleton, springs and world matrices first.

```js
import {bindContact} from './long-hair-contact/index.mjs'
const contact = bindContact({hair, garments, profile:'long'})
// Each frame before rendering
contact.step(1/60)
// Compare the same pose without advancing time
contact.setEnabled(false)
contact.setEnabled(true)
// On unload
contact.dispose()
```

The short profile limits movement near the scalp and has only been tested on synthetic geometry. For long locks that must remain outside a garment, see the [front-contact integration](../long-hair-contact/README.md). Regenerate runs after any index change. Check motion reversals, raised arms and walking at normal speed. A zero intersection count cannot rule out buried surfaces or tunneling. Contributions with small reproducible examples are welcome.

## Garment layers

[Garment contact](../garment-contact/README.md) supports independent garments or two selections on a fused skinned mesh. Update layers after animation and before refreshing hair colliders. It is a local one-way constraint, with explicit input regions, pinned seams and bounded travel. Validate the lining and exterior separately.

## Unified contact and wardrobe

[Use a single contact stack](../contact/README.md) for garment layers, long locks and short tips. [Build a modular wardrobe](../wardrobe/README.md) with a dedicated original and pre-fitted skinned pieces. The Blender helper exports plain geometry, weights and coverage indices. The host supplies the model, fit profile, materials and rendering.

## Couture procedural VRM swarm pipeline

See [Couture Procedural VRM Pipeline](../couture-pipeline/README.md), [the technical playbook](../couture-pipeline/PIPELINE.md), and the plug-and-play [Agent Skill](../skills/couture-procedural-vrm/SKILL.md) for end-to-end 3-view anchored outfit production on `Body12 v3-Pro` (`8K→2K` procedural atlases & Voronoi-dilated UV skin baking, zero-leg-weight SpringBone skirts/tails, porcelain MToon 1.0 skin lockstep, and 10-view Three.js MToon QA). A verified showcase `.vrm` is attached to [Release v0.4.0](https://github.com/mohammadatiq472-source/charakuru-character-tools/releases/tag/v0.4.0).
