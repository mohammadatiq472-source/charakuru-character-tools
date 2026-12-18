---
name: garment-fitting
description: Use for Blender garment fit checks, body-to-cloth weight transfer and local candidate review on an existing rig.
---

# Garment fitting

Read the target character handoff and [the tool guide](../../garment-fit/README.md). Keep character-specific changes in that character's workspace. Preserve the original outfit and rig.

1. Confirm the rest pose, scene scale, body and cloth names, skinning and visible source surfaces. Isolate stacked garments. Decide which parts need clearance, a loose silhouette, rigid attachment or separate dynamics.
2. Copy the [config](../../garment-fit/example.json) locally. Select actual vertex groups, restrict source surfaces and protect loose areas. Start with weights for an acceptable silhouette. Use fit only for bounded local moves. Sample rigid attachments from an appropriate support point.
3. Inspect without --out. Fix rejected points and review unweighted regions. Generate a candidate in a new file. Compare originals and candidates separately. Check seams and folds before adding runtime corrections.
4. Inspect full-speed movement, including turns, raised arms, a bow, seated motion and close contact where applicable. Document untested poses, residual clipping and unsupported parts.
5. Save the config, editable candidate, matched views, tool revision and rollback path. Only publish distributable examples. The character owner decides visual acceptance.
