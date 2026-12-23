---
name: couture-procedural-vrm
description: Build production-grade anime couture VRM 1.0 characters on Body12 v3-Pro using a 3-view concept anchor, non-overlapping parallel subagent swarm, 8K-to-2K procedural texture supersampling, zero-leg-weight SpringBone physics, porcelain MToon 1.0 skin lockstep, and 3-tier visual QA gates. 程序化高定二次元 VRM 1.0 角色蜂群管线：三视图锚定、分层建模、8K 超采贴图与分域多子代理协作。
---

# Couture Procedural VRM Swarm Pipeline

Use this skill when building or upgrading an anime 3D character outfit into an editable `.blend` + native self-contained `.vrm` (VRM 1.0 + MToon 1.0) on top of [`Body12_v3_1_pro.vrm`](../../body12/v3_1_pro/README.md) (recommended default; legacy [`Body12_v3_pro.vrm`](../../body12/v3_pro/README.md) also supported). Read [the full technical playbook](../../couture-pipeline/PIPELINE.md) and [the module overview](../../couture-pipeline/README.md) before starting.

Keep all character-specific outputs in an isolated workspace (`COUTURE_WS`). Never overwrite an approved production VRM in place; promote only after every visual and numeric gate passes.

## Core Design Principle

Do **not** ask a single image-to-3D pass or a single monolithic script to solve concept design, garment topology, high-frequency lace textures, skin shading, hero accessories, and physics all at once. Instead, anchor every parallel worker to **one 3-view concept sheet + 4 zoomed crops**, separate tight skin-derived layers from procedural flared manifolds, supersample all procedural atlases `8K -> 2K`, and verify every stage in a real Three.js `@pixiv/three-vrm` MToon 1.0 renderer.

## 6-Stage Workflow

### Stage 1 — Lock the Nude + Head Base Master

1. Start from [`Body12_v3_1_pro.vrm`](../../body12/v3_1_pro/Body12_v3_1_pro.vrm) (`66` identity bones = `51` humanoid + `6` Twist `roll` + `4` `UpperArm_Bend1/2` `rotation` `VRMC_node_constraint`, `Breast_L/R` SpringBone, `48` normal-preserving morphs, 7-loop bare-shoulder/axilla topology). *(Legacy builds on `Body12_v3_pro.vrm` have `62` bones.)*
2. Merge your character head onto the body chassis, keeping all `66` bones, all `10` `VRMC_node_constraint` entries (`6` roll + `4` rotation), and facial expressions intact.
3. Verify proportions on a 90° side profile before building garments:
   - Tuck the neck smoothly into the head base if needed (example reference: `-17 mm` forward, `-8 mm` down, `-4%` radial taper) so there is no forward-jutting step.
   - If the head-to-body ratio looks slightly small after adding high heels and flared couture skirts, scale `Head`, `Hair`, all head morph target deltas, head child bones, and head/hair SpringBone colliders uniformly around the neck pivot (e.g. `1.035x`). Re-verify expressions (`maxLinearError = 0`).

### Stage 2 — Generate the 3-View North Star + 4 Magnified Crops

1. Before writing garment geometry or textures, generate an aligned **Front 0° / Side 90° / Back 180°** turnaround reference sheet and obtain explicit user approval.
2. Crop 4 zoomed detail views from that approved sheet:
   - `crop_01_bodice_front` (neckline, bustier, lacing, sleeve cuffs)
   - `crop_02_skirt_apron_front` (hem length, fold count, apron/emblem orientation, bare-thigh gap)
   - `crop_03_side_profile_heels` (A-line flare angle, heel pitch/lift, back bow & tail silhouette)
   - `crop_04_back_corset_bow` (back lacing, waist bow proportions, hair clearance)
3. Pass the full 3-view sheet + relevant crops to every subagent so all workers build to the exact same visual contract.

### Stage 3 — Layered Procedural Modeling & Strict Skinning Boundaries

Split garments into three mechanical tiers:

- **Tier A — Tight Layers (`+0.7 mm` to `+2.6 mm`, e.g., OTK stockings, bustier, underbust corset):**
  - Derive directly from `Body12_v3_Pro` native topology with bounded normal offsets.
  - Inherit native 62-bone weights (`Spine`, `Chest`, `UpperChest`, `Breast_L/R`, `UpperLeg/LowerLeg/Foot`) verbatim — zero bulky shrinkage or weight-transfer artifacts.
  - For high heels, apply `Body12` native `Highheels` morph within its clean non-flipping range (verified `Highheels = 1.35`, `0` flipped triangles, `+7.05 cm` lift), then generate outsole, insole, and closed upper from **one single unified closed contour manifold** (e.g., 80-point almond toe + rounded heel) using real per-`(Y, Z)` foot-cloud radial clearance so there is zero front toe slit and zero sock poke-through.
- **Tier B — Flared Cloth & Soft Dynamics (e.g., A-line skirt, scalloped petticoat, front apron):**
  - Build as watertight quad manifolds with inner linings and rolled hems so low angles never show hollow backfaces.
  - Prefer broad, sweeping folds (e.g., `10` romantic princess-gown folds + multi-harmonic breeze waves) over uniform dense corrugation (`24+` identical knife pleats).
  - **Hard skinning & physics rule:** **ZERO `UpperLeg_L/R` or `LowerLeg_L/R` weights** on any flared skirt, petticoat, or apron below the waistband. Bind exclusively to `Hips` + dedicated `cel_skirt_*` SpringBone chains that **MUST terminate in a virtual `_end` / `_tip` tail bone** (e.g., `8 chains × 5 joints = _01.._04 + _04_end`, zero mesh vertex weights on `_end`!) so the hem rotates freely instead of locking into a stiff paddle. Assert rest-pose clearance `dist - col_r - hitRadius >= +8 mm` across pelvis, front/rear `UpperLeg`, and `LowerLeg` capsules.
- **Tier C — Rigid Hardware, Belts & Dedicated Hero Accessories (e.g., double belts, back armor crests, clasps, sculpted tail):**
  - **Waist belts & back crests (`Y ∈ [0.98, 1.10]`)**: inherit `Body12`'s exact torso **`Hips / Spine / Chest`** weight blend (still `0` leg weight!) instead of hardcoding `100% Hips`, because `Body12` is `50–82% Spine` above `Y = 1.00 m`; hardcoding `100% Hips` detaches belts/crests during crouch/lean/twist!
  - **Sleeveless / bare-shoulder outfits**: on **`Body12_v3_1_pro.vrm`**, preserve the native `UpperArm_Bend1/2_L/R` weights & `VRMC_node_constraint` rotation constraints verbatim (do **not** apply the legacy `v3_pro` shoulder weight patch!). Only legacy **`Body12_v3_pro.vrm`** builds should apply the bare-shoulder weight re-calibration in [`body12/v3_pro/KNOWN_ISSUES.md`](../../body12/v3_pro/KNOWN_ISSUES.md) and sync upper-arm bands/shields (`|X| ∈ [0.20, 0.34]`) to the same curve.
  - Sculpt hero organic accessories (such as a cetacean tail or wings) as a single continuous watertight manifold (e.g., Catmull-Rom stalk + Coons-patch seamless fluke) with its own SpringBone chain (`cel_whale_tail_01..tip`) and >= `25 mm` rest clearance below the lowest petticoat hem.

### Stage 4 — 8K -> 2K Supersampled Textures & 8K Banded UV Skin Bake

1. Render every procedural garment, lace, filigree, emblem, and accessory texture atlas at **`8192 x 4096`** with explicit non-overlapping UV zone contracts, then downsample via Lanczos to **`2048 x 1024`** runtime PNGs.
2. Never leave flat vertex colors or unbaked solid fills on exposed anime skin. Rasterize `Body12_v3_Pro` UVs in **`8192 x 8192` bands** (`8 x 1024` rows) using exact barycentric 3D `(x, y, z, normal)` interpolation, paint delicate anatomy cues (collarbone hollows, ivory upper-bust sheen, shoulder/elbow/fingertip coral blush, snug stocking-cuff thigh blush), lock the upper neck (`y > 1.385 m`) 100% to the Head's sampled lit jaw color, apply `>= 96 px` Euclidean Voronoi seam dilation at 8K (`>= 24 px` at 2K), and Lanczos-downsample to `2048 x 2048`.

### Stage 5 — Porcelain-Fair MToon 1.0 Skin Lockstep

Check your target viewer's exact MToon 1.0 shading math (`dotNL + shadingShiftFactor`) before guessing colors. Keep Head skin materials and `Body12_v3_Pro_Skin_MToon` on the **exact same MToon 1.0 parameters** so the neck seam reads `[0, 0, 0]`:

- `baseColorFactor = [1.0, 1.0, 1.0, 1.0]` (never dim skin to `0.80` — it turns greyish under neutral lighting)
- Bright pastel-rose `shadeColorFactor` (reference: `[0.86, 0.76, 0.805]`) instead of dark mauve/grey
- `shadingShiftFactor = +0.16`, `shadingToonyFactor = 0.74`, `giEqualizationFactor = 0.90`
- Subtle pearl rim (`parametricRimColorFactor = [0.18, 0.16, 0.18]`, `FresnelPower = 4.2`, `Lift = 0.06`, `LightingMix = 0.35`)
- Split garments into distinct semantic MToon 1.0 materials (gold metal, satin leather, patent leather, sheer 35D stockings, gems, and `alphaMode: "MASK"` scalloped lace) with pure-black-background additive `matcapTexture`s, and **always set `rimLightingMixFactor >= 0.20`** whenever `parametricRimColorFactor > 0.15` (omitting it defaults to `0.0` and causes an omnidirectional muddy halo around dark leather!).
- Deduplicate embedded PNGs by SHA-256 during VRM merge and mask only strictly covered body triangles (never mask bare thighs below the skirt hem).

### Stage 6 — Conflict-Free Parallel Subagent Swarm & 3-Tier Visual QA Gates

When delegating to subagents, enforce **strictly disjoint write domains** and cap heavy concurrent workers to avoid API quota saturation (1-2 heavy specialists at a time; run pure CPU texture/merge scripts directly in the coordinator):

| Worker Role | Exclusive Write Domain | Deliverable |
| --- | --- | --- |
| Concept Artist | `design_refs/` | 3-view sheet + 4 detail crops |
| Couture Texture Artist | `step*/textures/*.png`, `scripts/generate_*_8k.py` | 8K->2K atlases + UV contract JSON |
| 8K Skin Artist | `step3_skirt_final/textures/body_skin_*.{png,json}` | Banded 8K->2K UV skin + color-match audit |
| Hero Accessory Sculptor | `scripts/build_<hero>_asset.py`, `<hero>_spec.json` | Watertight hero mesh + dedicated 6-view QA board |
| Garment & Rig Integrator | `scripts/build_step*_blend.py`, `scripts/merge_step*_vrm.py` | Editable `.blend` + native VRM 1.0 + JSON audits |

Run **all three QA gates** before calling a stage done:

1. **Gate 1 — Blender Headless Geometry & Audit Check:** run `blender -b --python-exit-code 1 -P ...` (mandatory `--python-exit-code 1` on Windows PowerShell). Verify 0 non-manifold edges on hero parts, 0 missing bone fallbacks, 0 forbidden leg weights on flared garments, and exact bone world positions (`err = 0.0 mm`).
2. **Gate 2 — VRM Runtime Expression & Spec Audit:** verify every preset + custom expression is finite and linear (`maxLinearError = 0`), Twist `VRMC_node_constraint` entries survive, and SpringBone counts/colliders match spec.
3. **Gate 3 — Real Three.js MToon 1.0 Multi-View Board & 6-Pose Action Stress Sheet:** capture the 10-view board (`capture_step3_board.cjs` + `compose_step3_board.py`) AND run both `python couture-pipeline/scripts/verify_garment_rig_qa.py <vrm>` and `node couture-pipeline/scripts/capture_action_stress.cjs <vrm>` (verified VRM 1.0 axes: `UpperLeg.x < 0` forward, `LowerLeg.x > 0` backward knee flex!) to verify bare shoulders (`-62°`), overhead wave (`+75°`), slash, sprint, forward high kick (`-72°`), and deep crouch (`-68°/+86°`), then **inspect every rendered JPG visually** before reporting completion.
