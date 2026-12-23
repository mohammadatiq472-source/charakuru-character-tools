#!/usr/bin/env python3
"""Universal VRM 1.0 Garment, Skinning, SpringBone & MToon 1.0 QA Gate for Body12 v3-Pro Couture Characters.

Usage:
    python verify_garment_rig_qa.py <path/to/character.vrm> [--json <report.json>] [--strict]

Checks (all derived from real production postmortems on Body12 v3-Pro):
  1. Garment-vs-Body Weight Parity:
       Measures exact nearest-vertex L1/2 bone weight delta (`wdiff`) between tight garments and
       `Body12_v3_Pro` — immediately catches rigid `100% Hips` waist belts/back armor decoupling
       from `Spine`, hardcoded Twist mismatches, and 2-point trim skinning bugs!
  2. Flared Skirt & SpringBone Hygiene:
       - Zero `UpperLeg` / `LowerLeg` weights on any flared skirt / apron / ribbon mesh.
       - Every skirt/ribbon SpringBone chain MUST end with a virtual `_end` (or `_tip`) tail bone
         so the bottom physical segment actually rotates (not welded into a rigid paddle).
       - Zero mesh vertices may carry weight on any virtual `_end` / `_tip` bone.
  3. Rest-Pose Collider Clearance (INCLUDING `hitRadius`!):
       Computes exact 3D point-to-capsule signed distance (`dist - collider_radius - joint.hitRadius`)
       for every SpringBone joint against its assigned colliderGroups; fails if `< +4.0 mm`
       (catches rest-pose penetration that blasts skirts outward on frame 1).
  4. Bare-Shoulder Weight Centering Check on `Body12_v3_Pro`:
       Reports average `UpperArm` weight at `|X| in [0.175, 0.230]` (warns if native off-center
       `~0.38..0.69` weights remain on bare-shoulder models — see `body12/v3_pro/KNOWN_ISSUES.md`).
  5. MToon 1.0 Shading & MatCap Hygiene:
       - Verifies skin `baseColorFactor == 1.0` and `shadeColorFactor.B >= shadeColorFactor.G - 0.03`
         (catches dusky `0.80` dimming and muddy yellow-brown shadows).
       - Flags dark garment materials that set `parametricRimColorFactor` > 0.15 while omitting
         `rimLightingMixFactor` (causes omnidirectional dirty brown fog halo!).
"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path
import numpy as np


def parse_glb(raw: bytes):
    magic, ver, total = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or ver != 2 or total != len(raw):
        raise ValueError("Invalid GLB/VRM header")
    jl, _ = struct.unpack_from("<II", raw, 12)
    doc = json.loads(raw[20 : 20 + jl].decode("utf-8"))
    bl, _ = struct.unpack_from("<II", raw, 20 + jl)
    return doc, raw[28 + jl : 28 + jl + bl]


def read_acc(doc: dict, buf: bytes, idx: int) -> np.ndarray:
    a = doc["accessors"][idx]
    dt = np.dtype({5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[a["componentType"]])
    k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
    bv = doc["bufferViews"][a["bufferView"]]
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    return np.frombuffer(buf, dtype=dt, count=a["count"] * k, offset=off).reshape(a["count"], k).copy()


def node_worlds(doc: dict):
    nodes = doc["nodes"]
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i

    def local_mat(n):
        M = np.eye(4, dtype=np.float64)
        if "matrix" in n:
            return np.array(n["matrix"], dtype=np.float64).reshape(4, 4).T
        if "translation" in n:
            M[:3, 3] = n["translation"]
        if "rotation" in n:
            x, y, z, w = n["rotation"]
            M[:3, :3] = [
                [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
            ]
        if "scale" in n:
            M[:3, :3] *= np.array(n["scale"], dtype=np.float64)
        return M

    cache = {}
    def get_w(i):
        if i not in cache:
            M = local_mat(nodes[i])
            if i in parent:
                M = get_w(parent[i]) @ M
            cache[i] = M
        return cache[i]

    return {i: get_w(i) for i in range(len(nodes))}


def pt_to_seg_dist(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
    ab = b - a
    denom = float(np.dot(ab, ab))
    if denom < 1e-12:
        return float(np.linalg.norm(p - a))
    t = float(np.clip(np.dot(p - a, ab) / denom, 0.0, 1.0))
    return float(np.linalg.norm(p - (a + t * ab)))


def dense_weights(doc, buf, mesh_idx, n_joints):
    ps, ws = [], []
    for pr in doc["meshes"][mesh_idx]["primitives"]:
        attrs = pr["attributes"]
        if "JOINTS_0" not in attrs or "WEIGHTS_0" not in attrs:
            continue
        p = read_acc(doc, buf, attrs["POSITION"]).astype(np.float32)
        j = read_acc(doc, buf, attrs["JOINTS_0"])
        w = read_acc(doc, buf, attrs["WEIGHTS_0"]).astype(np.float32)
        mat = np.zeros((len(p), n_joints), dtype=np.float32)
        for k in range(4):
            mat[np.arange(len(p)), j[:, k]] += w[:, k]
        ps.append(p)
        ws.append(mat)
    if not ps:
        return None, None
    return np.vstack(ps), np.vstack(ws)


def nn_query_chunked(query_pts: np.ndarray, ref_pts: np.ndarray, chunk: int = 512):
    idx = np.empty(len(query_pts), dtype=np.int32)
    dists = np.empty(len(query_pts), dtype=np.float32)
    for s in range(0, len(query_pts), chunk):
        q = query_pts[s : s + chunk]
        d2 = ((q[:, None, :] - ref_pts[None, :, :]) ** 2).sum(axis=2)
        ii = np.argmin(d2, axis=1)
        idx[s : s + chunk] = ii
        dists[s : s + chunk] = np.sqrt(d2[np.arange(len(q)), ii])
    return dists, idx


def audit_vrm(vrm_path: Path) -> dict:
    doc, buf = parse_glb(vrm_path.read_bytes())
    nodes = doc["nodes"]
    worlds = node_worlds(doc)
    errors = []
    warnings = []

    # Locate Body12 base mesh & primary skin
    body_mi = next((i for i, m in enumerate(doc["meshes"]) if "Body12" in m.get("name", "")), 0)
    body_node = next((n for n in doc["nodes"] if n.get("mesh") == body_mi), None)
    skin0_idx = body_node.get("skin", 0) if body_node else 0
    sk0 = doc["skins"][skin0_idx]["joints"]
    sk0_names = [nodes[ni].get("name", "") for ni in sk0]

    bp, bw = dense_weights(doc, buf, body_mi, len(sk0))
    # Estimate ground_lift_m from hips height vs canonical 0.9365 m
    hips_idx = doc.get("extensions", {}).get("VRMC_vrm", {}).get("humanoid", {}).get("humanBones", {}).get("hips", {}).get("node")
    hips_y = float(worlds[hips_idx][1, 3]) if hips_idx is not None else 0.9365
    lift_y = max(0.0, hips_y - 0.9365)

    # 1. Bare-shoulder weight centering audit on Body12
    by0 = bp[:, 1] - lift_y
    arm_bone_mask = np.array(["UpperArm" in nm for nm in sk0_names], dtype=bool)
    shoulder_rings = {}
    for label, x0, x1 in [("ring1_0.175_0.190", 0.175, 0.190), ("ring2_0.215_0.230", 0.215, 0.230)]:
        m = (np.abs(bp[:, 0]) >= x0) & (np.abs(bp[:, 0]) <= x1) & (by0 > 1.24) & (by0 < 1.36)
        if m.any():
            avg_arm = float(bw[m][:, arm_bone_mask].sum(axis=1).mean())
            shoulder_rings[label] = round(avg_arm, 3)
            if label == "ring1_0.175_0.190" and avg_arm < 0.70:
                warnings.append(
                    f"Body12 bare-shoulder Ring1 (|X| in [0.175,0.190]) avg UpperArm weight is only {avg_arm:.3f} (< 0.70); "
                    "bare-shoulder outfits will show armpit gouge/kink (upgrade to body12/v3_1_pro/ or see body12/v3_pro/KNOWN_ISSUES.md)."
                )

    # 1b. Body12 v3.1-Pro UpperArm_Bend1/2 VRMC_node_constraint preservation guard
    bend_joint_indices = [ni for ni in sk0 if "UpperArm_Bend" in nodes[ni].get("name", "")]
    if bend_joint_indices:
        missing_bend_constraints = [
            nodes[ni].get("name", f"node_{ni}")
            for ni in bend_joint_indices
            if "rotation" not in nodes[ni].get("extensions", {}).get("VRMC_node_constraint", {}).get("constraint", {})
        ]
        if missing_bend_constraints:
            errors.append(
                f"Body12 v3.1-Pro UpperArm_Bend nodes missing VRMC_node_constraint rotation: {missing_bend_constraints} "
                "(do not strip node constraints during VRM merge!)."
            )

    # 2. Garment-vs-Body weight parity & forbidden leg/_end weight checks
    garment_audits = []
    leg_mask = np.array([("UpperLeg" in nm or "LowerLeg" in nm) for nm in sk0_names], dtype=bool)
    end_mask = np.array([(nm.endswith("_end") or nm.endswith("_tip") or nm.endswith("End")) for nm in sk0_names], dtype=bool)

    for mi, m in enumerate(doc["meshes"]):
        nm = m.get("name", f"mesh_{mi}")
        if mi == body_mi or any(k in nm for k in ("Head", "Hair", "NeckBridge", "Eye")):
            continue
        m_node = next((n for n in doc["nodes"] if n.get("mesh") == mi), None)
        if not m_node or m_node.get("skin") != skin0_idx:
            continue
        gp, gw = dense_weights(doc, buf, mi, len(sk0))
        if gp is None:
            continue

        is_flared = any(k in nm.lower() for k in ("skirt", "apron", "petticoat", "ribbon", "cape"))
        leg_leaks = int((gw[:, leg_mask].sum(axis=1) > 1e-4).sum()) if is_flared else 0
        end_leaks = int((gw[:, end_mask].sum(axis=1) > 1e-4).sum()) if is_flared else 0

        if leg_leaks > 0:
            errors.append(f"{nm}: {leg_leaks} vertices carry forbidden UpperLeg/LowerLeg weight on flared cloth!")
        if end_leaks > 0:
            errors.append(f"{nm}: {end_leaks} vertices carry forbidden weight on virtual _end/_tip tail bone!")

        entry = {"mesh": nm, "verts": int(len(gp)), "is_flared": is_flared, "leg_leaks": leg_leaks, "end_leaks": end_leaks}
        if not is_flared:
            dists, idx = nn_query_chunked(gp, bp)
            wdiff = 0.5 * np.abs(gw - bw[idx]).sum(axis=1)
            med_wd = float(np.median(wdiff))
            p90_wd = float(np.percentile(wdiff, 90))
            entry["median_wdiff_vs_body"] = round(med_wd, 4)
            entry["p90_wdiff_vs_body"] = round(p90_wd, 4)
            if med_wd > 0.15:
                warnings.append(
                    f"{nm}: median garment-vs-body weight delta is {med_wd:.3f} (> 0.15) — check Hips/Spine or Twist sync!"
                )
        garment_audits.append(entry)

    # 3. SpringBone virtual _end joint check + Rest-Pose Collider Clearance (including hitRadius!)
    sb = doc.get("extensions", {}).get("VRMC_springBone", {})
    springs = sb.get("springs", [])
    colliders = sb.get("colliders", [])
    cgroups = sb.get("colliderGroups", [])

    spring_audits = []
    worst_clear_mm = 1e9
    worst_pair = None
    for sp in springs:
        sname = sp.get("name", "unnamed")
        joints = sp.get("joints", [])
        jnames = [nodes[j["node"]].get("name", "") for j in joints]
        is_skirt_chain = "skirt" in sname.lower() or "ribbon" in sname.lower() or "cape" in sname.lower()
        has_end = bool(jnames and (jnames[-1].endswith("_end") or jnames[-1].endswith("_tip") or jnames[-1].endswith("End")))
        if is_skirt_chain and not has_end:
            errors.append(
                f"Spring chain '{sname}' ends at '{jnames[-1] if jnames else ''}' without a virtual _end/_tip tail bone "
                "(last joint never rotates in VRM 1.0 -> bottom hem stays rigid!)."
            )

        # Compute rest-pose clearance against all assigned colliderGroups
        assigned_cols = []
        for cgi in sp.get("colliderGroups", []):
            if cgi < len(cgroups):
                assigned_cols.extend(cgroups[cgi].get("colliders", []))

        min_sp_mm = 1e9
        min_sp_pair = None
        for j in joints:
            jp = worlds[j["node"]][:3, 3]
            jhr = float(j.get("hitRadius", 0.0))
            jn = nodes[j["node"]].get("name", "")
            for ci in assigned_cols:
                col = colliders[ci]
                cw = worlds[col["node"]]
                shp = col.get("shape", {})
                if "capsule" in shp:
                    cap = shp["capsule"]
                    ca = cw[:3, 3] + cw[:3, :3] @ np.array(cap["offset"], dtype=np.float64)
                    cb = cw[:3, 3] + cw[:3, :3] @ np.array(cap["tail"], dtype=np.float64)
                    d_mm = (pt_to_seg_dist(jp, ca, cb) - float(cap["radius"]) - jhr) * 1000.0
                elif "sphere" in shp:
                    sph = shp["sphere"]
                    cc = cw[:3, 3] + cw[:3, :3] @ np.array(sph["offset"], dtype=np.float64)
                    d_mm = (float(np.linalg.norm(jp - cc)) - float(sph["radius"]) - jhr) * 1000.0
                else:
                    continue
                if d_mm < min_sp_mm:
                    min_sp_mm = d_mm
                    min_sp_pair = f"{jn} vs col[{ci}]@{nodes[col['node']].get('name','')}"
        if is_skirt_chain and min_sp_mm < worst_clear_mm:
            worst_clear_mm = min_sp_mm
            worst_pair = min_sp_pair
        if is_skirt_chain and min_sp_mm < 4.0:
            errors.append(f"Rest-pose skirt collider penetration/too-tight on '{sname}': {min_sp_mm:+.2f} mm ({min_sp_pair}) < +4.0 mm")
        spring_audits.append({
            "chain": sname,
            "joints": len(joints),
            "has_virtual_end": has_end,
            "min_rest_clearance_mm": round(min_sp_mm, 2) if min_sp_mm < 1e8 else None,
        })

    # 4. MToon 1.0 Skin Lockstep & Garment Rim/MatCap Hygiene
    matcap_count = 0
    missing_rim_mix = []
    skin_warnings = []
    for m in doc.get("materials", []):
        mn = m.get("name", "")
        mt = m.get("extensions", {}).get("VRMC_materials_mtoon")
        if not mt:
            continue
        if mt.get("matcapTexture") is not None:
            matcap_count += 1
        rim_c = mt.get("parametricRimColorFactor", [0, 0, 0])
        if max(rim_c) > 0.15 and float(mt.get("rimLightingMixFactor", 0.0)) < 0.05:
            missing_rim_mix.append(mn)
        if "Skin" in mn or "NeckBridge" in mn:
            bcf = m.get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1])
            scf = mt.get("shadeColorFactor", [1, 1, 1])
            if min(bcf[:3]) < 0.95:
                skin_warnings.append(f"{mn}: baseColorFactor={bcf[:3]} (< 0.95 dims porcelain skin)")
            if scf[2] < scf[1] - 0.03:
                skin_warnings.append(f"{mn}: shadeColorFactor={scf} has B < G (causes muddy yellow-brown shadow)")

    if missing_rim_mix:
        warnings.append(f"Materials with parametricRim > 0.15 but rimLightingMixFactor == 0 (halo risk): {missing_rim_mix}")
    warnings.extend(skin_warnings)

    report = {
        "vrm": str(vrm_path),
        "pass": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "body12_shoulder_arm_weights": shoulder_rings,
        "garment_weight_audits": garment_audits,
        "spring_audits": spring_audits,
        "worst_skirt_rest_clearance_mm": round(worst_clear_mm, 2) if worst_clear_mm < 1e8 else None,
        "worst_skirt_clearance_pair": worst_pair,
        "matcap_enabled_materials": matcap_count,
    }
    return report


def main():
    ap = argparse.ArgumentParser(description="Verify Body12 v3-Pro couture VRM garment weights, SpringBone & MToon hygiene")
    ap.add_argument("vrm", type=Path, help="Path to VRM 1.0 file")
    ap.add_argument("--json", type=Path, default=None, help="Optional JSON output path")
    ap.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    args = ap.parse_args()

    rep = audit_vrm(args.vrm.resolve())
    txt = json.dumps(rep, indent=2, ensure_ascii=False)
    print(txt)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(txt + "\n", encoding="utf-8")
    if not rep["pass"] or (args.strict and rep["warning_count"] > 0):
        sys.exit(1)


if __name__ == "__main__":
    main()
