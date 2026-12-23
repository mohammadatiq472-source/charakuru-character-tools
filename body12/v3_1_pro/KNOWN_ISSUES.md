# Body12 v3.1-Pro — Resolved Upstream Issues & Remaining Known Boundaries

> Last updated: **2026-12-23**  
> Scope: `body12/v3_1_pro/Body12_v3_1_pro.vrm` (`sha256: dd1b478c44debe9e5d3e5fe34336c90548d47569eecd21e7ca883266a9707f94`)

---

## 1. Resolved Issues from `body12/v3_pro/KNOWN_ISSUES.md` (All 4 Checklist Items Closed)

1. **[RESOLVED] Bare-shoulder / axilla 4.0 cm zero-loop gap & 90° underarm corner**  
   - Inserted 7 symmetric Hermite loops across 4 arm strips (`R0→R4`), giving 11 smooth rings (`10–14 mm` spacing across shoulder → axilla → mid-bicep; `8,607` verts, `17,076` tris) plus anatomical rest-pose trapezius slope, anterior/posterior axillary fold walls, and diagonal underside fillet.
2. **[RESOLVED] Lateralized shoulder pivot & two-bone LBS volume collapse / sharp creases**  
   - Calibrated `UpperArm_L/R` pivot to glTF Y-up `(|X|=0.1288 m, Y=1.302 m, Z=-0.006 m)` / Blender Z-up `(|X|=0.1288 m, Y=0.006 m, Z=1.302 m)` (synced Breast SpringBone capsule offset `±0.0437 m`) and added 4 native VRM 1.0 `VRMC_node_constraint` (`rotation`) helpers `UpperArm_Bend1_L/R` (`1/3`) & `UpperArm_Bend2_L/R` (`2/3`) driven by clamped $C^1$ Quadratic B-Spline weights (`0.0000` Breast weight bleed, `1.10% mean / 2.77% worst` upper-arm 90° twist collapse).
3. **[RESOLVED] Three-body-type inconsistencies (`All_M` stacking bug & `All_Slim` anterior spikes)**  
   - Recomputed true `All_M` deltas (`orig_All_M - orig_All_L`) from CC0 `SiroinoSotai.blend`, applied 5-pass shoulder/axilla morph-delta Laplacian smoothing on `All_Slim` & `All_M` (eliminating original CC0 zero-delta spikes `v1333` & `v1231`), softened shoulder/axilla custom normals (4-pass, 12 neck normals locked), and feathered MToon `OutlineWidthMultiply` (G channel of `Skin_ORM_Mask_1k.png`) strictly inside the deep armpit fold.
4. **[RESOLVED] Full asset remapping & verification gates**  
   - Re-baked 48 normal-preserving `sparse` morphs (`4.556 MB`), 17 anatomical masks (`8,607/8,607`, 0 overlap, 0 L/R diff), `neck_v3_1_pro.json`, LOD0/LOD1/LOD2 (`0` neg UV faces across all 3 LODs). Verified green across `verify_v3_1_pro.mjs`, `verify_garment_rig_qa.py --strict` (`0 errors, 0 warnings`), `capture_action_stress.cjs`, and `20/20` real VRMA clips.

---

## 2. Transparent Technical Notes & Remaining Boundaries

1. **Skeleton Joint Count (`62 → 66`, 100% Native VRM 1.0)**
   - The 51 VRM 1.0 humanoid bones and all humanoid APIs are completely unchanged. The 4 added non-humanoid sibling nodes (`UpperArm_Bend1_L/R`, `UpperArm_Bend2_L/R`) use standard VRM 1.0 `VRMC_node_constraint` (`rotation`), natively evaluated by `@pixiv/three-vrm 3.5+`, Unity UniVRM 1.0, and Blender VRM Add-on with **zero custom JS**.
   - Downstream garment weight transfer scripts targeting `Body12_v3_1_pro.vrm` should preserve those 4 helper bone weights when transferring weights near the shoulder/sleeve cap, or run `verify_garment_rig_qa.py --strict`.
2. **Extreme Clamped Arm Adduction (`-75° / -80°`) vs Normal Standing (`-62° / -70°`)**
   - At normal A-pose (`-62°`) and relaxed standing (`-70°`), all 3 body types (`Basis`, `All_M`, `All_Slim`) have clean silhouette clearance and natural armpit closure (`Basis -62° gap = 5.0 mm`).
   - Under extreme forced ribcage clamping (`-75°` beyond normal standing), 2 inner-arm vertices show `3.95 mm` soft ribcage contact (`armpit_min_edge_ratio = 0.3854`).
3. **Lower-Body & Elbow Pure-LBS Limits (Unchanged from v3-Pro Scope)**
   - This upgrade specifically targeted the bare-shoulder / armpit chassis. Deep squat (`110°/115°`) hip/knee LBS folding (`hip_lbs_vs_dqs_max_mm = 54.39 mm`, `knee_min_edge_ratio = 0.14`) and elbow pure-LBS bending remain inherited from the CC0 v3-Pro base mesh for a future lower-body/limb pass if needed.
4. **Unity UniVRM 1.0 Roll Constraint Note**
   - Same as v3-Pro: `UpperArm_Twist` / `UpperLeg_Twist` use negative `roll` weights (`-0.30` / `-0.50`, natively supported by `@pixiv/three-vrm 3.5.5`). If an older Unity UniVRM version clamps `roll` weights to `[0, 1]`, use an inverse-axis Aim+Roll helper in Unity.
