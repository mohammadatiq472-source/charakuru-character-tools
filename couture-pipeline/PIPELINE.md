# Technical Playbook — Couture Procedural VRM Swarm Pipeline

This document records the exact geometry, UV atlas, skinning, SpringBone physics, MToon 1.0 shading, and multi-agent swarm contracts proven in the `v0.4.0` reference build on [`Body12_v3_pro.vrm`](../body12/v3_pro/README.md).

---

## 1. Architecture Overview

```mermaid
flowchart TD
    A["Stage 1: Base Master\nBody12_v3_pro + Character Head\n62 bones · 6 Twist · 31 expressions"] --> B["Stage 2: North Star Anchor\nAligned 3-View Concept Sheet\n+ 4 Magnified Detail Crops"]
    B --> C1["Texture Artist Subagent\n8192x4096 -> 2048x1024 Atlases"]
    B --> C2["8K Skin Artist Subagent\n8192x8192 Banded UV + Voronoi Dilation"]
    B --> C3["Hero Accessory Subagent\nWatertight Coons-Patch Tail + 6-View QA"]
    B --> C4["Garment & Rig Integrator\nTight Native Layers + Flared Manifolds"]
    C1 --> D["Blender Headless Build\n--python-exit-code 1\nEditable .blend + tmp .glb"]
    C2 --> D
    C3 --> D
    C4 --> D
    D --> E["Binary VRM 1.0 Merger\n91 joints · 18 SpringBones · 16 colliders\nPorcelain MToon 1.0 Lockstep"]
    E --> F["3-Tier Visual QA Gates\n1. Audit JSONs  2. 31/31 Expressions\n3. 10-View Three.js MToon Board"]
```

### Why This Beats Single-Pass Image-to-3D for Dressed VRM Characters

| Failure Mode in Monolithic Image-to-3D | How This Pipeline Prevents It |
| --- | --- |
| Bloated/bulky silhouette around waist & bust | Tight layers (`+0.7–2.6 mm`) are derived directly from `Body12_v3_Pro` native quads with 100% native `Breast_L/R` & torso weights |
| Leg weight leakage tearing flared skirts apart on walk | Zero `UpperLeg/LowerLeg` weights on flared cloth; driven solely by 8-chain `cel_skirt_*` `VRMC_springBone` + 6 pelvis/thigh capsules |
| Blurry 1K textures on lace, gold filigree & emblems | Every atlas is rendered procedurally at `8K` (`8192×4096` / `8192×8192`) and Lanczos-downsampled `4×` to `2K` |
| Visible neck seam & greyish/muddy body skin | Banded 8K UV skin baker matches the Head's sampled cheek sRGB + upper-neck lock + identical MToon 1.0 parameters on Head and Body |
| Subagents overwriting each other's files | Disjoint write-domain table; only the integrator writes `.blend`/`.vrm`, while specialists own standalone texture/asset modules |

---

## 2. Coordinate System & Ground-Lift Contract

All Blender modeling happens in **unlifted Blender Z-up space** (`Front = -Y`, `Back = +Y`, `Left = +X`, `Right = -X`, `SOCK_TOP_Z = 0.655 m`). The VRM binary merger transforms newly added meshes and bones into **lifted VRM 1.0 Y-up space** (`Front = +Z`, `Back = -Z`, `Left = +X`, `Right = -X`):

```text
X_vrm =  X_bl
Y_vrm =  Z_bl + ground_lift_m      (ground_lift_m = +0.0705 m for Highheels = 1.35)
Z_vrm = -Y_bl
```

- **Never double-lift:** Step 1 lifts `Body12_v3_Pro`, `Head`, `Hair`, and `Hips` once (`+0.0705 m`). Step 2 and Step 3 mergers read `ground_lift_m` from `step1-build-audit.json` and lift **only** newly added meshes (and in-place updated meshes like heels) by `+ground_lift_m`.
- **Uniform Head + Hair proportion tuning (`HEAD_SCALE = 1.035`):** When scaling the head around the neck entry pivot (`(0.0, 1.438, 0.008)` unlifted VRM), scale:
  1. `POSITION` of `Head`, `Hair`, `Spring_02_long_hair` relative to the lifted pivot;
  2. **All morph target `POSITION` deltas** (`156` targets in the reference build) by `HEAD_SCALE` so expressions stay exact (`maxLinearError = 0`);
  3. All descendant node translations under `Head`, plus Head/Hair SpringBone collider offsets/tails/radii and joint `hitRadius`.

---

## 3. Three-Tier Garment Modeling Rules

### Tier A — Tight Skin-Derived Layers + Unified-Manifold High Heels
- **OTK Stockings & Sweetheart Bustier/Corset:** Duplicate active `Body12_v3_Pro` faces, apply bounded normal offset (`+0.7 mm` stockings, `+1.2–2.6 mm` bodice/corset), preserve original vertex groups verbatim.
- **High Heels (`build_step1_socks_heels_blend.py`):**
  - Apply `Body12` `Highheels = 1.35` (verified `0` flipped triangles; pushing to `1.45+` causes sole triangle flips).
  - Build outsole, insole, and closed upper from **one shared 80-point almond-toe / rounded-heel closed contour** — never weld two separate open shells onto a rectangular sole.
  - Measure real 3D per-`(Y, Z)` foot-cloud radii from the morphed white-socked foot mesh to guarantee positive clearance around the calcaneus heel cup and instep vamp.

### Tier B — Flared Romantic Skirt, Petticoat & Apron
- **Romantic Gown Silhouette (`build_step3_skirt_blend.py`):**
  - `SKIRT_WAIST_Z = 1.028 m` → `SKIRT_HEM_Z = 0.706 m`; `PETTICOAT_HEM_Z = 0.684 m` (leaving ~`3.0–3.6 cm` bare thigh above `SOCK_TOP_Z = 0.655 m`).
  - Use `10` broad sweeping folds (`N_ROMANTIC_FOLDS = 10`) blended with multi-harmonic breeze waves instead of uniform corrugated pleats, plus an inverted-box front center panel (`±24°`).
  - Always include a `-2.5 mm` inner lining joined cleanly via a rolled bottom hem.
- **Deterministic Zero-Leg-Weight Skinning & Mandatory `_end` Virtual Tail Bone:**
  - Every vertex below `JOINT_Z_WAIST = 1.005 m` has **zero** `UpperLeg_L/R` or `LowerLeg_L/R` weight.
  - Horizontally, blend across the 2 nearest chains of the 8 radial `cel_skirt_*` chains using a C¹ raised-cosine weight.
  - **Mandatory Virtual `_end` Tail Bone (VRM 1.0 Physics Rule):** In `VRMC_springBone`, only bone segments `[j -> j+1]` rotate physically — the final joint in `joints[]` never rotates! Every skirt/ribbon chain **must** append a virtual `_end` / `_tip` tail bone (e.g., `8 chains × 5 joints = _01.._04 + _04_end`, segment length `9–11 cm`), and **zero** mesh vertices may carry weight on `_end` (otherwise the bottom 35–42% of the hem locks into a stiff board!).
  - **Rest-Pose Collider Clearance Assertion (Including `hitRadius`!):** Every skirt joint must satisfy `dist(joint, collider) - collider.radius - joint.hitRadius >= +8.0 mm` in rest pose (zero frame-1 outward blast!), and high-mobility skirts should include both anatomical front/rear `UpperLeg` capsules (`r ≈ 0.072/0.070`) AND `LowerLeg` knee-calf capsules (`r ≈ 0.048`). For combat half-skirts, open the front thigh slit to `~36°–38°` for zero sprint/squat clipping.
- **Soft Lively Skirt SpringBone Tuning (`merge_step3_vrm.py`):**
  - `_01`: `stiffness = 1.12, dragForce = 0.40, gravityPower = 0.10`
  - `_02`: `stiffness = 0.68, dragForce = 0.35, gravityPower = 0.17`
  - `_03`: `stiffness = 0.48, dragForce = 0.33, gravityPower = 0.24`
  - Slightly stiffen front 3 apron chains (`F / FL / FR`) so the apron stays dignified during brisk walks while rear/side pleats flutter freely.
  - Shift the lower `Spine` collider in the back-hair collider group backward by `-12 mm` in VRM Z so long hair glides cleanly over the satin back waist bow.

### Tier C — Hero Accessory Sculpting (`build_whale_tail_asset.py`)
- Anchor the stalk root at sacrum `(0, +0.072, 0.855)` under `Hips`, descend cleanly behind glutes, and emerge `>= 25 mm` **below** the lace petticoat hem (`Z = 0.684 m`) before sweeping outward into a poised breaching S-curve visible across all four cardinal angles (`0°`, `45°`, `90°`, `180°`).
- Loft the caudal peduncle seamlessly into the bilobed crescent hydrofoil fluke via a single continuous watertight quad manifold (`0` open edges, `0` non-manifold edges).
- Drive via 5 bones (`cel_whale_tail_01..04` + `cel_whale_tail_tip`) registered as a dedicated `VRMC_springBone` chain (`stiffness: 0.92 -> 0.38`, `dragForce: 0.42 -> 0.30`).

---

## 4. 8K → 2K UV Atlas & Skin Baking Contracts

| Atlas PNG (`2K` runtime, rendered at `8K`) | UV Zone Allocation (`U` ranges) |
| --- | --- |
| `sock_otk_basecolor_2k.png` | Full `[0..1]` cylindrical wrap; top `V=[0.94..1.0]` double-tier Venetian scalloped lace + ice-blue ribbon band |
| `heels_navy_basecolor_2k.png` | `[0.00..0.46]` patent navy damask + gold collar · `[0.46..0.58]` quilted insole · `[0.58..0.70]` outsole/shank · `[0.70..0.82]` champagne gold · `[0.82..0.94]` sapphire satin bow · `[0.94..1.00]` faceted crystal |
| `bodice_corset_2k.png` | 6-zone couture atlas (snow-white blouse, midnight-navy corset, champagne-gold piping/lacing, scalloped lace, sheer puff sleeve, sapphire ribbon/gem) |
| `skirt_navy_gold_2k.png` | `[0.00..0.75]` navy pleats + champagne-gold baroque star/crescent hem · `[0.75..0.90]` royal-sapphire pinstriped center box pleat · `[0.90..1.00]` Venetian scalloped white lace petticoat |
| `apron_whale_lace_2k.png` | `[0.00..0.60]` snow-white apron + upright un-mirrored blue whale emblem (`U=[0.22..0.44]`) · `[0.60..0.85]` scalloped lace frill · `[0.85..1.00]` pearl-white gold-edged satin back bow |
| `whale_tail_2k.png` | `[0.00..0.82]` seamless dorsal navy/sapphire/cyan + ventral creamy-pearl stripe (`U=0.41`) · `[0.82..0.915]` engraved gold cuffs · `[0.915..0.955]` ocean pearls · `[0.955..1.00]` faceted sapphire |
| `body_skin_wuwa_2k.png` (`8192×8192 → 2048×2048`) | Exact `Body12_v3_Pro` native `TEXCOORD_0` in `8` horizontal `1024×8192` bands + `96 px` 8K Euclidean Voronoi dilation (`cv2.distanceTransformWithLabels`) |

---

## 5. Porcelain-Fair MToon 1.0 Skin Lockstep

In `@pixiv/three-vrm`'s MToon 1.0 shader, diffuse shading evaluates `dotNL + shadingShiftFactor`. A low `baseColorFactor` (e.g. `0.80`) combined with a dark grey-mauve `shadeColorFactor` (`[0.56, 0.44, 0.49]`) causes anime skin to appear dusky even when the texture itself is pale.

Apply the **exact same MToon 1.0 block** to `Body12_v3_Pro_Skin_MToon` AND the Head's face/lip skin materials:

```json
{
  "pbrMetallicRoughness": {
    "baseColorFactor": [1.0, 1.0, 1.0, 1.0]
  },
  "extensions": {
    "VRMC_materials_mtoon": {
      "shadeColorFactor": [0.86, 0.76, 0.805],
      "shadingShiftFactor": 0.16,
      "shadingToonyFactor": 0.74,
      "giEqualizationFactor": 0.90,
      "parametricRimColorFactor": [0.18, 0.16, 0.18],
      "parametricRimFresnelPowerFactor": 4.2,
      "parametricRimLiftFactor": 0.06,
      "rimLightingMixFactor": 0.35
    }
  }
}
```

---

## 6. Conflict-Free Multi-Agent Swarm Contract

1. **Assign disjoint write paths** before launching any subagent. No two workers may write to the same `.py`, `.json`, `.png`, `.blend`, or `.vrm`.
2. **Limit heavy concurrent workers** to `1–2` specialists (e.g. a dedicated Hero Accessory Sculptor iterating on its own 6-view Workbench QA board) to avoid API rate-limit (`429`) contention; execute deterministic local CPU scripts (`generate_*_8k.py`, `merge_*_vrm.py`) directly in the coordinator.
3. **Require machine-checkable audit JSONs** (`step*-build-audit.json`, `step*-vrm-audit.json`, `expressions-verify.json`) alongside rendered JPG contact sheets before accepting any worker's handoff.
4. **Always pass `--python-exit-code 1` to Blender** on Windows PowerShell, because Blender otherwise returns exit code `0` even when a Python exception aborts the script.

---

## 7. 3-Tier Visual QA Gates

1. **Geometry & Rig Audit (`step3-build-audit.json` & `step3-vrm-audit.json`):**
   - `missing_bone_fallbacks == []`
   - `forbidden_leg_weight_leak_verts == 0` for all flared skirt/apron/petticoat/bow/tail meshes
   - `max_skirt_bone_world_pos_err_mm == 0.0`
   - `body12_masked_hip_tris` strictly within `Z_unlifted ∈ [0.850, 1.000]` (bare upper thighs untouched)
2. **Expression Linearity Audit (`expressions-verify.json`):**
   - All preset + custom expressions (`31/31`) pass finite & half-strength linearity checks (`maxLinearError == 0`).
3. **Real Three.js MToon 1.0 10-View Board (`capture_step3_board.cjs` + `compose_step3_board.py`):**
   - Row 1: `full_front (0°)`, `full_45 (40°)`, `full_side90 (90°)`, `full_back (180°)`, `macro_wuwa_bust`
   - Row 2: `macro_apron_whale`, `macro_back_bow`, `pose_walk`, `pose_wave + happy`, `pose_turn + blink_smile`
   - Every dynamic pose settles `36` ticks of `vrm.update(1/60)` (or uses a 20-frame inertial wind-up sweep!) before screenshot capture so SpringBone sag, collider lift, and hair-over-bow clearance are judged honestly.
4. **Universal Rig/Weight/Physics/MToon QA Gate & 6-Pose Action Stress Board (`verify_garment_rig_qa.py` + `capture_action_stress.cjs`):**
   - Run `python couture-pipeline/scripts/verify_garment_rig_qa.py <character.vrm>` to assert:
     * **Garment-vs-Body Weight Parity**: tight layers (socks, shorts, corset, garters, gauntlets) AND **waist belts / back armor crests (`Y ∈ [0.98, 1.10]`, where Body12 is `50–82% Spine + Hips`!)** must match Body12's native `Hips/Spine/Chest` & `Twist` curves (never hardcode `100% Hips` on high belts or back crests — they will detach on torso bend/squat!).
     * **Bare-Shoulder Chassis & Weight Centering**: new builds should start from [`Body12_v3_1_pro.vrm`](../body12/v3_1_pro/README.md) (`66` bones with 4 native `UpperArm_Bend1/2` `VRMC_node_constraint` rotation helpers — **preserve those 4 constraints & weights verbatim** and do **not** overwrite them with legacy hacks). For legacy sleeveless builds still on `Body12_v3_pro.vrm`, apply the downstream shoulder weight re-calibration in [`body12/v3_pro/KNOWN_ISSUES.md`](../body12/v3_pro/KNOWN_ISSUES.md).
     * **Multi-Slot Semantic MToon 1.0 + Additive MatCap + Mandatory `rimLightingMixFactor`**: split metal, satin leather, patent leather, sheer 35D stockings, ruby gems, and `alphaMode: "MASK"` lace into distinct MToon materials with pure-black-background additive `matcapTexture`s, and **always set `rimLightingMixFactor >= 0.20`** whenever `parametricRimColorFactor > 0.15` (omitting it defaults to `0.0` and casts an omnidirectional dirty brown fog halo around dark leather!).
   - Run `node couture-pipeline/scripts/capture_action_stress.cjs <character.vrm>` using verified **VRM 1.0 normalized right-hand-rule axes** (`UpperLeg.rotation.x < 0` lifts thigh forward `+Z`; `LowerLeg.rotation.x > 0` bends knee backward naturally; `Spine/Hips.rotation.x > 0` leans forward) to verify bare shoulders (`-62°`), overhead wave (`+75°`), cross-body slash, sprint, forward high kick (`-72°`), and deep agile crouch (`-68°/+86°`) with zero clipping and zero broken knees.
