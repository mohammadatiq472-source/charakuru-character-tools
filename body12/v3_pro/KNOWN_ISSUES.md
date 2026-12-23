# Body12 v3-Pro · Known Geometry & Skinning Issues (Resolved in [`v3.1-Pro`](../v3_1_pro/README.md))

> **Status (2026-12-23)**: **Issue #1 below is now fully resolved upstream in [`body12/v3_1_pro/Body12_v3_1_pro.vrm`](../v3_1_pro/README.md)** (7 symmetric Hermite shoulder-to-bicep loops, calibrated `|X|=0.1288 m` pivot, 4 native VRM 1.0 `UpperArm_Bend1/2` rotation constraints, `0.0000` breast bleed, `All_M`/`All_Slim` parity).  
> **New character builds should start directly from `Body12_v3_1_pro.vrm` and MUST NOT apply the legacy `v3_pro` bare-shoulder weight re-calibration hack below** (applying it on `v3.1-Pro` would overwrite the 4-bone $C^1$ B-Spline `UpperArm_Bend1/2` weights). Keep the workaround below strictly for legacy `Body12_v3_pro.vrm` builds.

---

## Issue #1 — Bare-Shoulder / Axilla (Armpit) Off-Center Skinning Weights + Missing Transition Edge Loops

### Observed Symptoms (Exposed Only on Sleeveless / Bare-Shoulder Outfits)
When a character wears **sleeveless / bare-shoulder couture** (no puffed sleeves covering `|X| ∈ [0.14, 0.24]`) and lowers the arms (`-60°` relaxed A-pose) or raises them overhead (`+75°` wave):
1. **Armpit gouge ("missing chunk of flesh") & banana kink** along the upper arm (`|X| ∈ [0.16, 0.23]`) under Linear Blend Skinning (LBS).
2. Even after pure weight re-calibration, a subtle polygonal pinch/crease remains at the underside armpit crease (`Y ≈ 1.263 m`) during extreme `-60°` / `+75°` poses.

### Quantitative Root Cause (Verified Directly on `Body12_v3_pro.vrm`)
- **`UpperArm_L/R` bone pivot**: `|X| = 0.142 m, Y = 1.298 m, Z = -0.006 m`.
- **Root Cause A — Skinning transition is shifted `~6 cm` too far outward**:
  - `Ring 0` (`|X| ∈ [0.120, 0.167]`): `avg_arm_weight = 0.098` (only ~13% arm weight right at the pivot!).
  - `Ring 1` (`|X| ∈ [0.177, 0.182]`, `4 cm` past pivot): `avg_arm_weight = 0.378` (`62%` still locked to `Chest` + `Shoulder_L/R`; underside armpit `y=1.263` holds `65.4% Chest+Shoulder`!).
  - `Ring 2` (`|X| ∈ [0.221, 0.222]`, `8 cm` past pivot / mid-bicep): `avg_arm_weight = 0.690` (underside still holds `40.0% Shoulder_L`!).
  - `Ring 3` (`|X| ∈ [0.261, 0.262]`, `12 cm` past pivot): `avg_arm_weight = 0.915`.
- **Root Cause B — Missing transition edge loops across a `4.0 cm` span**:
  - Between `Ring 1 (|X| = 0.182)` and `Ring 2 (|X| = 0.221)`, there are **0 vertices / 0 edge loops** (`4.0 cm` unsubdivided span), and the underside armpit (`Y = 1.263`) meets the lateral ribcage at an abrupt right-angle T-pose corner with no diagonal deltoid-to-axilla support loop.

### Immediate Downstream Workaround (Zero Vertex-Count Change — Safe Today)
Without changing vertex count (preserving 100% of `Body12_v3_pro.vrm`'s `48` sparse morphs & `6` Twist constraints), downstream VRM mergers can re-calibrate `JOINTS_0` / `WEIGHTS_0` on `|X| ∈ [0.118, 0.305], Y_unlifted ∈ [1.235, 1.370]` (skipping any vertex with `Breast_L/R > 0.01`):
- Center the smoothstep weight transition directly on `|X| = 0.142`:
  - Underside armpit (`Y <= 1.268`): `x_lo = 0.128 → x_hi = 0.178` (`100%` arm weight by `Ring 1`, eliminating the 65% chest pull & missing-flesh gouge).
  - Top deltoid cap (`Y >= 1.335`): `x_lo = 0.120 → x_hi = 0.196` (smooth rounded shoulder dome).
  - Split `w_arm` smoothly across `UpperArm_Twist` (proximal) → `UpperArm` (distal, `t = smoothstep(0.175, 0.285, |X|)`), and sync any upper-arm armor/bands (`|X| ∈ [0.20, 0.34]`) to the exact same curve.
- Verify with `couture-pipeline/scripts/verify_garment_rig_qa.py` and `couture-pipeline/scripts/capture_action_stress.cjs`.

### Upstream Fix Checklist for Future `Body12 v3.1-Pro` Chassis Window
1. **Topology**: Insert **2 diagonal deltoid/axilla support edge loops** across `|X| ∈ [0.145, 0.215]` (eliminating the `4.0 cm` zero-loop gap and rounding the 90° under-armpit corner into an anatomical crease).
2. **Weights**: Paint/bake glenohumeral weights centered cleanly on `|X| = 0.142` (`w_arm ≈ 0.50` at pivot, `1.00` by `|X| = 0.190` on underside and `0.205` on deltoid cap), preserving full `UpperArm_Twist` roll attenuation.
3. **Remap Infrastructure**: Re-bake all **48 normal-preserving `sparse` morph targets**, **17 anatomical masks**, **LOD1 / LOD2**, and **`verify_v3_pro.mjs`** hashes.
4. **Acceptance**: Must pass `verify_v3_pro.mjs` + `capture_action_stress.cjs` bare-shoulder `-62°` relaxed, `+75°` overhead raise, and cross-body slash with zero armpit pinch/gouge before promoting as default chassis.
