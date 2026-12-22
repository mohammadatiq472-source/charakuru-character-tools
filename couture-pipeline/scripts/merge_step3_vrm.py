"""Merge Step 3 (Pleated Mini-Skirt + Venetian Lace Petticoat + Victorian DeepSeek Whale Apron +
Aristocratic Satin Back Waist Bow + Smoothed Heel Counter + 24 Skirt Bones & 8-Chain VRMC_springBone
Physics) onto Step 2 VRM -> step3_couture_final.vrm:

  1. Reads ground_lift_m (+0.0705 m) dynamically from step1_legs_heels/step1-build-audit.json and
     lifts ONLY the newly added Step 3 meshes (+ in-place updated Maid_MaryJane_Heels) by +lift_y
     (does NOT double-lift Body12_v3_Pro, Head, Hair, Step 1 socks, Step 2 bodice, or Hips!).
  2. Adds the 24 cel_skirt_{F,FL,L,BL,B,BR,R,FR}_{01,02,03} bone nodes to v_doc["nodes"] parented
     under Hips with exact parent-relative lifted translations from skirt_design_spec.json, appends
     them to v_doc["skins"][0]["joints"] (62 -> 86 joints), AND rebuilds ALL skin IBMs cleanly!
  3. Appends the 6 capsule colliders (pelvis_upper_core, pelvis_glute_core, thigh_upper_L/R,
     thigh_lower_L/R) into VRMC_springBone.colliders, creates colliderGroup
     DeepSeek_MiniSkirt_Legs_Pelvis, and appends the 8 cel_skirt_* spring chains into
     VRMC_springBone.springs (preserving all 9 existing Breast/Hair springs & 10 colliders ->
     total 17 springs, 16 colliders, 4 colliderGroups!).
  4. Gently pushes back the lower Spine collider inside DeepSeek_Back_Hair by +12 mm backward
     (Z_vrm -= 0.012 m) so long blue back hair glides gracefully over/around the white satin back
     waist bow without clipping through the bow loops or rest-pose popping!
  5. Masks ONLY strictly covered upper-hip/pelvis skin triangles on Body12_v3_Pro (Z_unlifted in
     [0.850, 1.000], |X| <= 0.20), keeping 100% of bare upper-thighs below Z = 0.850 intact so
     bare thighs & lower hips look 100% complete and natural even when the skirt sways high!
  6. Converts Step 3 materials to crisp MToon 1.0 (midnight-navy outline 0.00038, snow-white soft
     cool-lavender outline 0.00036), deduplicates shared PNG images by SHA256 so ONLY 2 unique
     Step 3 PNGs are embedded, preserves ALL 31+ expressions (maxLinearError=0) & 6 Twist
     constraints, verifies zero UpperLeg weight leakage on Step 3 skirt/apron/petticoat/bow, and
     writes step3_skirt_final/step3-vrm-audit.json.
"""
import os
import hashlib
import json
import numpy as np
import struct
from pathlib import Path

WS = Path(os.environ.get("COUTURE_WS", ".")).resolve()
STEP1_AUDIT = WS / "step1_legs_heels" / "step1-build-audit.json"
STEP2_VRM = WS / "step2_bodice_sleeves" / "step2_bodice_sleeves.vrm"
STEP3_DIR = WS / "step3_skirt_final"
STEP3_SPEC = STEP3_DIR / "skirt_design_spec.json"
WHALE_SPEC = STEP3_DIR / "whale_tail_spec.json"
BODY_SKIN_PNG = STEP3_DIR / "textures" / "body_skin_wuwa_2k.png"
BODY_SKIN_META = STEP3_DIR / "textures" / "body_skin_meta.json"
STEP3_GLB = STEP3_DIR / "tmp_step3_skirt.glb"

OUT_VRM = STEP3_DIR / "step3_couture_final.vrm"
OUT_AUDIT = STEP3_DIR / "step3-vrm-audit.json"

STEP3_NEW_MESH_NAMES = {
    "Maid_Pleated_MiniSkirt",
    "Maid_White_Lace_Petticoat",
    "Maid_Whale_Apron",
    "Maid_Back_Waist_Bow",
    "Maid_DeepSeek_Whale_Tail",
    "Maid_Couture_Ornaments",
}
STEP3_INPLACE_UPDATE_NAMES = {"Maid_MaryJane_Heels"}

# Luminous Porcelain-Fair Wuthering Waves Skin Lockstep ("白白净净 + 有材质有层次"!)
# Applied identically to Body12_v3_Pro_Skin_MToon, MToon · Face skin lighting & Lip/mouth transition:
#   - Full 1.0 baseColorFactor (eliminates old -20% linear dimming -> crisp snow-fair porcelain ivory!)
#   - Clean bright pastel-rose shadeColorFactor [0.86, 0.76, 0.80] (eliminates old dark grey-mauve [0.56, 0.44, 0.49]!)
#   - Soft sculpted shadingToonyFactor 0.74 + wider lit shift +0.16 + delicate pearl rim for luminous 3D skin depth!
FAIR_SKIN_BASE_FACTOR = [1.000, 1.000, 1.000, 1.0]
FAIR_SKIN_SHADE_FACTOR = [0.860, 0.760, 0.805]
FAIR_SKIN_SHIFT = 0.16
FAIR_SKIN_TOONY = 0.74
FAIR_SKIN_GI = 0.90
FAIR_SKIN_RIM_COLOR = [0.18, 0.16, 0.18]
FAIR_SKIN_RIM_POWER = 4.2
FAIR_SKIN_RIM_LIFT = 0.06
FAIR_SKIN_RIM_MIX = 0.35
HEAD_SKIN_MAT_NAMES = {"MToon · Face skin lighting", "MToon · Lip and mouth transition"}

# Harmonious +3.5% uniform scale for Head, Hair, Spring_02_long_hair & Head rig/morphs/colliders around neck entry!
HEAD_SCALE = 1.035
HEAD_PIVOT_UNLIFTED_VRM = np.array([0.0, 1.438, 0.008], dtype=np.float64)
HEAD_SCALED_MESH_NAMES = {"Head", "Hair", "Spring_02_long_hair"}

# Lively soft anime fluttering spring overrides for the 8 cel_skirt_* chains
SKIRT_SOFT_TUNING = {
    "01": {"stiffness": 1.12, "dragForce": 0.40, "gravityPower": 0.10},
    "02": {"stiffness": 0.68, "dragForce": 0.35, "gravityPower": 0.17},
    "03": {"stiffness": 0.48, "dragForce": 0.33, "gravityPower": 0.24},
}
FRONT_APRON_CHAIN_NAMES = {"cel_skirt_F", "cel_skirt_FL", "cel_skirt_FR"}

# Upper-hip / pelvis strict skin mask bounds (Blender unlifted Z): keeps 100% bare thighs < 0.850 intact!
HIP_MASK_Z_MIN = 0.850
HIP_MASK_Z_MAX = 1.000
HIP_MASK_X_MAX = 0.200

# Back-hair Spine collider backward shift (+12 mm in Blender +Y == -0.012 m in VRM Z)
BACK_HAIR_SPINE_DZ_VRM = -0.012


def parse_glb(raw: bytes):
    magic, version, total = struct.unpack_from("<III", raw, 0)
    assert magic == 0x46546C67 and version == 2 and total == len(raw)
    jl, _ = struct.unpack_from("<II", raw, 12)
    doc = json.loads(raw[20 : 20 + jl].decode("utf-8"))
    bl, _ = struct.unpack_from("<II", raw, 20 + jl)
    return doc, bytearray(raw[28 + jl : 28 + jl + bl])


def pack_glb(doc: dict, bin_data: bytes) -> bytes:
    js = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    js += b" " * (-len(js) % 4)
    pb = bytes(bin_data) + b"\0" * (-len(bin_data) % 4)
    return (
        struct.pack("<5I", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(pb), len(js), 0x4E4F534A)
        + js
        + struct.pack("<2I", len(pb), 0x004E4942)
        + pb
    )


def read_accessor_np(doc, buf, acc_idx):
    a = doc["accessors"][acc_idx]
    dt = np.dtype({5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[a["componentType"]])
    k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
    if "bufferView" in a:
        bv = doc["bufferViews"][a["bufferView"]]
        off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        arr = np.frombuffer(buf, dtype=dt, count=a["count"] * k, offset=off).reshape(a["count"], k).copy()
    else:
        arr = np.zeros((a["count"], k), dtype=dt)
    if "sparse" in a:
        sp = a["sparse"]
        ic = sp["count"]
        idt = np.dtype({5121: "u1", 5123: "<u2", 5125: "<u4"}[sp["indices"]["componentType"]])
        ibv = doc["bufferViews"][sp["indices"]["bufferView"]]
        ioff = ibv.get("byteOffset", 0) + sp["indices"].get("byteOffset", 0)
        idx = np.frombuffer(buf, dtype=idt, count=ic, offset=ioff)
        vbv = doc["bufferViews"][sp["values"]["bufferView"]]
        voff = vbv.get("byteOffset", 0) + sp["values"].get("byteOffset", 0)
        vals = np.frombuffer(buf, dtype=dt, count=ic * k, offset=voff).reshape(ic, k)
        arr[idx] = vals
    return arr


def node_worlds(doc):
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
        if i in cache:
            return cache[i]
        M = local_mat(nodes[i])
        if i in parent:
            M = get_w(parent[i]) @ M
        cache[i] = M
        return M

    return {i: get_w(i) for i in range(len(nodes))}, parent


def make_step3_mtoon_ext(mname: str, shade_tex):
    """Crisp MToon 1.0 cel parameters tailored per Step 3 couture garment & whale tail."""
    if "Ornament" in mname:
        # Crisp couture gold filigree, sapphire mini-bows & sparkling ice-sapphire crystals (delicate hairline outline!)
        ext = {
            "specVersion": "1.0",
            "transparentWithZWrite": False,
            "renderQueueOffsetNumber": 0,
            "shadeColorFactor": [0.78, 0.81, 0.92],
            "shadingShiftFactor": -0.04,
            "shadingToonyFactor": 0.88,
            "giEqualizationFactor": 0.88,
            "parametricRimColorFactor": [0.42, 0.52, 0.72],
            "parametricRimFresnelPowerFactor": 3.8,
            "parametricRimLiftFactor": 0.08,
            "outlineWidthMode": "worldCoordinates",
            "outlineWidthFactor": 0.00022,
            "outlineColorFactor": [0.12, 0.14, 0.24],
            "outlineLightingMixFactor": 0.12,
        }
    elif "Whale_Tail" in mname or "Tail" in mname:
        # Glossy luminous DeepSeek sapphire->cyan marine whale tail with crisp ocean rim highlight!
        ext = {
            "specVersion": "1.0",
            "transparentWithZWrite": False,
            "renderQueueOffsetNumber": 0,
            "shadeColorFactor": [0.66, 0.76, 0.90],
            "shadingShiftFactor": -0.04,
            "shadingToonyFactor": 0.86,
            "giEqualizationFactor": 0.86,
            "parametricRimColorFactor": [0.36, 0.82, 1.00],
            "parametricRimFresnelPowerFactor": 3.4,
            "parametricRimLiftFactor": 0.08,
            "outlineWidthMode": "worldCoordinates",
            "outlineWidthFactor": 0.00038,
            "outlineColorFactor": [0.04, 0.08, 0.22],
            "outlineLightingMixFactor": 0.14,
        }
    elif "Skirt" in mname or "MiniSkirt" in mname:
        # Midnight-navy pleated skirt + royal-sapphire center box-pleat + champagne-gold baroque hem
        ext = {
            "specVersion": "1.0",
            "transparentWithZWrite": False,
            "renderQueueOffsetNumber": 0,
            "shadeColorFactor": [0.74, 0.78, 0.90],
            "shadingShiftFactor": -0.05,
            "shadingToonyFactor": 0.86,
            "giEqualizationFactor": 0.86,
            "parametricRimColorFactor": [0.18, 0.28, 0.54],
            "parametricRimFresnelPowerFactor": 4.5,
            "parametricRimLiftFactor": 0.04,
            "outlineWidthMode": "worldCoordinates",
            "outlineWidthFactor": 0.00038,
            "outlineColorFactor": [0.06, 0.09, 0.21],
            "outlineLightingMixFactor": 0.12,
        }
    else:
        # Snow-white Venetian lace petticoat, Victorian whale apron, & pearl-white gold-edged satin back bow
        ext = {
            "specVersion": "1.0",
            "transparentWithZWrite": False,
            "renderQueueOffsetNumber": 0,
            "shadeColorFactor": [0.85, 0.87, 0.95],
            "shadingShiftFactor": -0.06,
            "shadingToonyFactor": 0.84,
            "giEqualizationFactor": 0.88,
            "outlineWidthMode": "worldCoordinates",
            "outlineWidthFactor": 0.00036,
            "outlineColorFactor": [0.36, 0.39, 0.53],
            "outlineLightingMixFactor": 0.16,
        }
    if shade_tex is not None:
        ext["shadeMultiplyTexture"] = shade_tex
    return ext


def main():
    for req_p in (STEP1_AUDIT, STEP2_VRM, STEP3_SPEC, STEP3_GLB):
        if not req_p.exists():
            raise FileNotFoundError(f"Required input not found: {req_p}")

    s1_info = json.loads(STEP1_AUDIT.read_text(encoding="utf-8"))
    lift_y = float(s1_info["ground_lift_m"])
    spec = json.loads(STEP3_SPEC.read_text(encoding="utf-8"))
    spec_lift = float(spec["coordinate_system"]["ground_lift_m"])
    if abs(lift_y - spec_lift) > 5e-4:
        print(f"WARNING: ground_lift_m ({lift_y:.5f}) differs slightly from spec ({spec_lift:.5f})")

    v_doc, v_buf = parse_glb(STEP2_VRM.read_bytes())
    o_doc, o_buf = parse_glb(STEP3_GLB.read_bytes())

    def append_bytes(data: bytes, target=None) -> int:
        pad = (-len(v_buf)) % 4
        if pad:
            v_buf.extend(b"\x00" * pad)
        off = len(v_buf)
        v_buf.extend(data)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        v_doc["bufferViews"].append(bv)
        return len(v_doc["bufferViews"]) - 1

    def append_array(arr: np.ndarray, comp_type: int, acc_type: str, calc_minmax=False, target=None) -> int:
        arr = np.ascontiguousarray(arr)
        bv_idx = append_bytes(arr.tobytes(), target=target)
        acc = {"bufferView": bv_idx, "componentType": comp_type, "count": int(arr.shape[0]), "type": acc_type}
        if calc_minmax:
            acc["min"] = [float(x) for x in arr.min(axis=0)] if arr.ndim > 1 else [float(arr.min())]
            acc["max"] = [float(x) for x in arr.max(axis=0)] if arr.ndim > 1 else [float(arr.max())]
        v_doc["accessors"].append(acc)
        return len(v_doc["accessors"]) - 1

    # ------------------------------------------------------------------
    # 1. Harmonious +3.5% Uniform Scale on Head, Hair, Spring_02_long_hair + Head Rig/Morphs/Colliders
    #    & 8K->2K Wuthering Waves Body Skin Texture Parity on Body12_v3_Pro_Skin_MToon!
    # ------------------------------------------------------------------
    hb = v_doc["extensions"]["VRMC_vrm"]["humanoid"]["humanBones"]
    hips_node = hb["hips"]["node"]
    spine_node = hb["spine"]["node"]
    head_node = hb["head"]["node"]
    uleg_l_node = hb["leftUpperLeg"]["node"]
    uleg_r_node = hb["rightUpperLeg"]["node"]

    # 1a. Scale Head, Hair, Spring_02_long_hair vertices & ALL Head morph deltas by HEAD_SCALE (1.035) around neck pivot!
    pivot_vrm = HEAD_PIVOT_UNLIFTED_VRM.copy()
    pivot_vrm[1] += lift_y
    v_worlds_pre, _ = node_worlds(v_doc)

    # Collect Head bone + ALL descendant bone nodes (eye_L/R, all 7 hair SpringBone chains!)
    head_descendants = set()
    def collect_desc(ni):
        for ch_i in v_doc["nodes"][ni].get("children", []):
            head_descendants.add(ch_i)
            collect_desc(ch_i)
    collect_desc(head_node)

    # Shift Head node translation slightly around pivot_vrm & scale ALL descendant local translations by HEAD_SCALE
    p_head_old = v_worlds_pre[head_node][:3, 3].copy()
    p_head_new = pivot_vrm + HEAD_SCALE * (p_head_old - pivot_vrm)
    dp_head = p_head_new - p_head_old
    ht = list(v_doc["nodes"][head_node].get("translation", [0.0, 0.0, 0.0]))
    v_doc["nodes"][head_node]["translation"] = [float(ht[k] + dp_head[k]) for k in range(3)]
    for di in head_descendants:
        if "translation" in v_doc["nodes"][di]:
            v_doc["nodes"][di]["translation"] = [float(x * HEAD_SCALE) for x in v_doc["nodes"][di]["translation"]]

    # Scale Head / Head-descendant SpringBone colliders by HEAD_SCALE
    sb_ext = v_doc["extensions"].setdefault("VRMC_springBone", {"specVersion": "1.0", "colliders": [], "colliderGroups": [], "springs": []})
    head_col_nodes = head_descendants | {head_node}
    scaled_head_cols = 0
    for col in sb_ext.get("colliders", []):
        if col.get("node") in head_col_nodes:
            sh = col.get("shape", {})
            for kind in ("sphere", "capsule"):
                if kind in sh:
                    if "offset" in sh[kind]:
                        sh[kind]["offset"] = [float(x * HEAD_SCALE) for x in sh[kind]["offset"]]
                    if "tail" in sh[kind]:
                        sh[kind]["tail"] = [float(x * HEAD_SCALE) for x in sh[kind]["tail"]]
                    if "radius" in sh[kind]:
                        sh[kind]["radius"] = float(sh[kind]["radius"] * HEAD_SCALE)
                    scaled_head_cols += 1

    # Scale Head, Hair, Spring_02_long_hair mesh POSITIONs and ALL morph target POSITION deltas by HEAD_SCALE!
    scaled_head_meshes = []
    scaled_morph_targets = 0
    for m in v_doc["meshes"]:
        if m.get("name") in HEAD_SCALED_MESH_NAMES:
            for pr in m["primitives"]:
                pos = read_accessor_np(v_doc, v_buf, pr["attributes"]["POSITION"]).astype(np.float64)
                pos_s = pivot_vrm + HEAD_SCALE * (pos - pivot_vrm)
                pr["attributes"]["POSITION"] = append_array(pos_s.astype(np.float32), 5126, "VEC3", calc_minmax=True, target=34962)
                for tgt in pr.get("targets", []):
                    if "POSITION" in tgt:
                        td = read_accessor_np(v_doc, v_buf, tgt["POSITION"]).astype(np.float64) * HEAD_SCALE
                        tgt["POSITION"] = append_array(td.astype(np.float32), 5126, "VEC3", calc_minmax=True, target=34962)
                        scaled_morph_targets += 1
            scaled_head_meshes.append(m.get("name"))
    print(f"Scaled {scaled_head_meshes} by {HEAD_SCALE}x around {np.round(pivot_vrm,4).tolist()} (morph_targets={scaled_morph_targets}, head_desc_bones={len(head_descendants)}, head_cols={scaled_head_cols})")

    # 1b. Bind 8K->2K Wuthering Waves Body Skin Texture & Exact Head MToon Parity onto Body12_v3_Pro_Skin_MToon!
    body_skin_applied = False
    if BODY_SKIN_PNG.exists() and BODY_SKIN_META.exists():
        skin_meta = json.loads(BODY_SKIN_META.read_text(encoding="utf-8"))
        rec = skin_meta["recommended_body_material_mtoon"]
        raw_skin = BODY_SKIN_PNG.read_bytes()
        nbv_skin = append_bytes(raw_skin)
        v_doc["images"].append({"bufferView": nbv_skin, "mimeType": "image/png", "name": "Body12_v3_Pro_WuWa_Skin_2k"})
        skin_img_idx = len(v_doc["images"]) - 1
        nt_skin = {"source": skin_img_idx}
        if len(v_doc.get("samplers", [])) > 0:
            nt_skin["sampler"] = 0
        v_doc["textures"].append(nt_skin)
        skin_tex_idx = len(v_doc["textures"]) - 1

        m_skin = v_doc["materials"][0]
        m_skin["pbrMetallicRoughness"]["baseColorFactor"] = FAIR_SKIN_BASE_FACTOR
        m_skin["pbrMetallicRoughness"]["baseColorTexture"] = {"index": skin_tex_idx}
        mt_rec = rec["VRMC_materials_mtoon"]
        mt_skin = m_skin["extensions"]["VRMC_materials_mtoon"]
        mt_skin["shadeColorFactor"] = FAIR_SKIN_SHADE_FACTOR
        mt_skin["shadeMultiplyTexture"] = {"index": skin_tex_idx}
        mt_skin["shadingShiftFactor"] = FAIR_SKIN_SHIFT
        mt_skin["shadingToonyFactor"] = FAIR_SKIN_TOONY
        mt_skin["giEqualizationFactor"] = FAIR_SKIN_GI
        mt_skin["parametricRimColorFactor"] = FAIR_SKIN_RIM_COLOR
        mt_skin["parametricRimFresnelPowerFactor"] = FAIR_SKIN_RIM_POWER
        mt_skin["parametricRimLiftFactor"] = FAIR_SKIN_RIM_LIFT
        mt_skin["rimLightingMixFactor"] = FAIR_SKIN_RIM_MIX
        mt_skin["outlineWidthMode"] = mt_rec["outlineWidthMode"]
        mt_skin["outlineWidthFactor"] = mt_rec["outlineWidthFactor"]
        mt_skin["outlineColorFactor"] = mt_rec["outlineColorFactor"]
        mt_skin["outlineLightingMixFactor"] = mt_rec["outlineLightingMixFactor"]
        mt_skin.pop("outlineWidthMultiplyTexture", None)

        # Lockstep brighten Head face & lip-transition skin materials identically so Face & Neck/Chest stay 100% seamless!
        fair_head_mats = []
        for hm in v_doc["materials"]:
            if hm.get("name") in HEAD_SKIN_MAT_NAMES:
                hm["pbrMetallicRoughness"]["baseColorFactor"] = FAIR_SKIN_BASE_FACTOR
                hmt = hm.get("extensions", {}).get("VRMC_materials_mtoon")
                if hmt is not None:
                    hmt["shadeColorFactor"] = FAIR_SKIN_SHADE_FACTOR
                    hmt["shadingShiftFactor"] = FAIR_SKIN_SHIFT
                    hmt["shadingToonyFactor"] = FAIR_SKIN_TOONY
                    hmt["giEqualizationFactor"] = FAIR_SKIN_GI
                    hmt["parametricRimColorFactor"] = FAIR_SKIN_RIM_COLOR
                    hmt["parametricRimFresnelPowerFactor"] = FAIR_SKIN_RIM_POWER
                    hmt["parametricRimLiftFactor"] = FAIR_SKIN_RIM_LIFT
                    hmt["rimLightingMixFactor"] = FAIR_SKIN_RIM_MIX
                fair_head_mats.append(hm.get("name"))
        body_skin_applied = True
        print(f"Applied porcelain-fair 8K->2K WuWa skin lockstep to {m_skin.get('name')} + {fair_head_mats}")

    # 1c. Add 24 cel_skirt_* Bones (extended dynamically for longer Z=0.706m / wider rx=0.348 romantic bell!)
    #     + 5 cel_whale_tail_* Bones under Hips & Rebuild ALL Skin IBMs!
    sb_spec = spec["vrmc_springbone_spec"]
    chains_spec = sb_spec["chains"]

    hips_world_vrm = v_worlds_pre[hips_node][:3, 3].copy()
    skirt_node_map = {}
    existing_node_names = {n.get("name"): i for i, n in enumerate(v_doc["nodes"]) if n.get("name")}
    expected_skirt_world = {}
    dir_deg = {"F": 0.0, "FL": 45.0, "L": 90.0, "BL": 135.0, "B": 180.0, "BR": 225.0, "R": 270.0, "FR": 315.0}
    for ch in chains_spec:
        phi_ch = np.deg2rad(dir_deg[ch["name"].split("_")[-1]])
        parent_idx = hips_node
        prev_w = hips_world_vrm
        for idx, js in enumerate(ch["joints"]):
            bname = js["name"]
            if bname in existing_node_names:
                raise RuntimeError(f"Bone node {bname} already exists in Step 2 VRM — refusing duplicate!")
            if idx == 0:
                w_target = np.array(js["pos_vrm_lifted"], dtype=np.float64)
            elif idx == 1:
                # Longer/wider _02 at Z_bl=0.850 (rx=0.256, ry=0.202, cy=-0.013)
                w_target = np.array([0.246 * np.sin(phi_ch), 0.850 + lift_y, -(-0.013 - 0.194 * np.cos(phi_ch))], dtype=np.float64)
            else:
                # Longer/wider _03 at Z_bl=0.706 (rx=0.348, ry=0.286, cy=-0.0145)
                w_target = np.array([0.334 * np.sin(phi_ch), 0.706 + lift_y, -(-0.0145 - 0.274 * np.cos(phi_ch))], dtype=np.float64)
            t_local = [float(x) for x in (w_target - prev_w)]
            expected_skirt_world[bname] = w_target
            v_doc["nodes"].append({"name": bname, "translation": t_local})
            new_ni = len(v_doc["nodes"]) - 1
            v_doc["nodes"][parent_idx].setdefault("children", []).append(new_ni)
            v_doc["skins"][0]["joints"].append(new_ni)
            skirt_node_map[bname] = new_ni
            parent_idx = new_ni
            prev_w = w_target

    # Also add 5 cel_whale_tail_* nodes under Hips when whale_tail_spec.json exists!
    whale_node_map = {}
    whale_spec_data = None
    if WHALE_SPEC.exists():
        whale_spec_data = json.loads(WHALE_SPEC.read_text(encoding="utf-8"))
        parent_idx = hips_node
        for js in whale_spec_data["joints"]:
            bname = js["name"]
            t_local = [float(x) for x in js["node_local_translation_vrm"]]
            v_doc["nodes"].append({"name": bname, "translation": t_local})
            new_ni = len(v_doc["nodes"]) - 1
            v_doc["nodes"][parent_idx].setdefault("children", []).append(new_ni)
            v_doc["skins"][0]["joints"].append(new_ni)
            whale_node_map[bname] = new_ni
            parent_idx = new_ni

    # Verify computed world positions of all 24 cel_skirt_* nodes!
    v_worlds, _ = node_worlds(v_doc)
    max_bone_pos_err_mm = 0.0
    for ch in chains_spec:
        for js in ch["joints"]:
            ni = skirt_node_map[js["name"]]
            w_pos = v_worlds[ni][:3, 3]
            exp_pos = expected_skirt_world[js["name"]]
            err_mm = float(np.linalg.norm(w_pos - exp_pos) * 1000.0)
            if err_mm > max_bone_pos_err_mm:
                max_bone_pos_err_mm = err_mm
    assert max_bone_pos_err_mm < 1.0, f"Skirt bone world pos mismatch: {max_bone_pos_err_mm:.3f} mm!"

    # Rebuild ALL skin IBMs cleanly (both skin[0] 91-joint body+skirt+tail AND skin[1] +3.5% Head/Hair!)
    for sk in v_doc["skins"]:
        ibms = np.zeros((len(sk["joints"]), 16), dtype=np.float32)
        for j, ni in enumerate(sk["joints"]):
            ibms[j] = np.linalg.inv(v_worlds[ni]).T.reshape(-1).astype(np.float32)
        sk["inverseBindMatrices"] = append_array(ibms, 5126, "MAT4", calc_minmax=False)
    print(f"Added {len(skirt_node_map)} cel_skirt_* + {len(whale_node_map)} cel_whale_tail_* nodes under Hips[{hips_node}]; skin[0] joints={len(v_doc['skins'][0]['joints'])}")

    # ------------------------------------------------------------------
    # 2. Append 6 Capsule Colliders + DeepSeek_MiniSkirt_Legs_Pelvis Group
    #    + 8 Soft Lively Skirt Springs + 1 DeepSeek Whale Tail Spring!
    # ------------------------------------------------------------------
    existing_springs_n = len(sb_ext.get("springs", []))
    existing_colliders_n = len(sb_ext.get("colliders", []))

    # 2a. Gently push back lower Spine collider inside DeepSeek_Back_Hair by -0.012 m in Z_vrm (+12 mm backward)
    back_hair_col_adjusted = None
    for cg in sb_ext.get("colliderGroups", []):
        if cg.get("name") == "DeepSeek_Back_Hair":
            for ci in cg.get("colliders", []):
                col = sb_ext["colliders"][ci]
                if col.get("node") == spine_node and "capsule" in col.get("shape", {}):
                    cap = col["shape"]["capsule"]
                    old_z0 = float(cap["offset"][2])
                    cap["offset"][2] = float(cap["offset"][2] + BACK_HAIR_SPINE_DZ_VRM)
                    cap["tail"][2] = float(cap["tail"][2] + BACK_HAIR_SPINE_DZ_VRM)
                    back_hair_col_adjusted = {
                        "collider_index": ci,
                        "node": spine_node,
                        "old_z_vrm": round(old_z0, 5),
                        "new_z_vrm": round(float(cap["offset"][2]), 5),
                        "delta_z_vrm": BACK_HAIR_SPINE_DZ_VRM,
                    }
                    print(f"Adjusted DeepSeek_Back_Hair Spine collider[{ci}] Z_vrm: {old_z0:.5f} -> {cap['offset'][2]:.5f}")
                    break

    # 2b. Append the 6 new capsule colliders from skirt_design_spec.json
    bone_to_vrm_node = {
        "Hips": hips_node,
        "UpperLeg_L": uleg_l_node,
        "UpperLeg_R": uleg_r_node,
    }
    skirt_col_indices = []
    for c_spec in sb_spec["colliders"]:
        c_node = bone_to_vrm_node[c_spec["bone"]]
        shape_copy = json.loads(json.dumps(c_spec["vrm_shape"]))
        sb_ext["colliders"].append({"node": c_node, "shape": shape_copy})
        skirt_col_indices.append(len(sb_ext["colliders"]) - 1)

    sb_ext["colliderGroups"].append({
        "name": sb_spec["collider_group_name"],
        "colliders": skirt_col_indices,
    })
    skirt_cg_idx = len(sb_ext["colliderGroups"]) - 1

    # 2c. Append the 8 lively soft cel_skirt_* spring chains (airy fluttering anime cloth!)
    for ch in chains_spec:
        is_front_apron = ch["name"] in FRONT_APRON_CHAIN_NAMES
        joints_out = []
        for js in ch["joints"]:
            lvl = js["name"].split("_")[-1]
            tune = SKIRT_SOFT_TUNING.get(lvl, {})
            stiff = float(tune.get("stiffness", js["stiffness"])) + (0.08 if is_front_apron else 0.0)
            drag = float(tune.get("dragForce", js["dragForce"]))
            grav = float(tune.get("gravityPower", js["gravityPower"]))
            joints_out.append({
                "node": skirt_node_map[js["name"]],
                "hitRadius": float(js["hitRadius"]),
                "stiffness": round(stiff, 3),
                "gravityPower": round(grav, 3),
                "gravityDir": [float(x) for x in js["gravityDir"]],
                "dragForce": round(drag, 3),
            })
        sb_ext["springs"].append({
            "name": ch["name"],
            "joints": joints_out,
            "colliderGroups": [skirt_cg_idx],
        })

    # 2d. Append DeepSeek Whale Tail SpringBone chain (cel_whale_tail -> 5 nodes / 4 lively segments!)
    if whale_spec_data is not None and len(whale_node_map) > 0:
        w_joints_out = []
        for js in whale_spec_data["joints"]:
            w_joints_out.append({
                "node": whale_node_map[js["name"]],
                "hitRadius": float(js["hitRadius"]),
                "stiffness": float(js["stiffness"]),
                "gravityPower": float(js["gravityPower"]),
                "gravityDir": [float(x) for x in js["gravityDir"]],
                "dragForce": float(js["dragForce"]),
            })
        sb_ext["springs"].append({
            "name": whale_spec_data["spring_name"],
            "joints": w_joints_out,
            "colliderGroups": [skirt_cg_idx],
        })

    print(f"VRMC_springBone updated: springs {existing_springs_n} -> {len(sb_ext['springs'])}, colliders {existing_colliders_n} -> {len(sb_ext['colliders'])}, groups={len(sb_ext['colliderGroups'])}")

    # ------------------------------------------------------------------
    # 3. Mask ONLY Strictly Covered Upper-Hip/Pelvis Skin Triangles on Body12_v3_Pro
    #    (Z_unlifted in [0.850, 1.000], keeping 100% of bare upper-thighs below Z = 0.850 intact!)
    # ------------------------------------------------------------------
    body_pr = v_doc["meshes"][0]["primitives"][0]
    pos_body = read_accessor_np(v_doc, v_buf, body_pr["attributes"]["POSITION"]).astype(np.float64)
    body_ix_acc = body_pr["indices"]
    body_ix = read_accessor_np(v_doc, v_buf, body_ix_acc).reshape(-1, 3)

    bx_b = pos_body[:, 0]
    bz_b = pos_body[:, 1] - lift_y  # unlifted Blender Z
    vert_covered_hip = (bz_b >= HIP_MASK_Z_MIN) & (bz_b <= HIP_MASK_Z_MAX) & (np.abs(bx_b) <= HIP_MASK_X_MAX)
    # Remove triangle ONLY when ALL 3 vertices lie strictly inside [0.850, 1.000]!
    tri_covered = vert_covered_hip[body_ix].all(axis=1)
    keep_tri = ~tri_covered
    kept_ix = body_ix[keep_tri].reshape(-1)
    ct_ix = v_doc["accessors"][body_ix_acc]["componentType"]
    body_pr["indices"] = append_array(
        kept_ix.astype(np.uint16 if ct_ix == 5123 else np.uint32),
        ct_ix, "SCALAR", calc_minmax=False, target=34963,
    )
    masked_hip_tris = int(tri_covered.sum())
    print(f"Body12 masked upper-hip/pelvis skin (Z in [{HIP_MASK_Z_MIN:.3f}, {HIP_MASK_Z_MAX:.3f}]): removed {masked_hip_tris} tris, kept {int(keep_tri.sum())}/{len(keep_tri)} tris")

    # ------------------------------------------------------------------
    # 4. Copy ONLY Step 3 New Materials & Deduplicated 2K PNG Images -> Crisp MToon 1.0!
    #    (Skip copying Maid_MaryJane_Heels material/image since it reuses its existing Step 1 VRM material!)
    # ------------------------------------------------------------------
    o_nodes = o_doc["nodes"]
    used_new_mat_indices = set()
    for o_n in o_nodes:
        if "mesh" not in o_n:
            continue
        nm = o_n.get("name", "")
        if nm in STEP3_NEW_MESH_NAMES:
            for pr in o_doc["meshes"][o_n["mesh"]]["primitives"]:
                if "material" in pr:
                    used_new_mat_indices.add(pr["material"])

    img_sha_map, tex_map, mat_map = {}, {}, {}

    def copy_o_tex(o_ti: int) -> int:
        if o_ti in tex_map:
            return tex_map[o_ti]
        ot = o_doc["textures"][o_ti]
        nt = {}
        if "source" in ot:
            o_ii = ot["source"]
            oi = o_doc["images"][o_ii]
            obv = o_doc["bufferViews"][oi["bufferView"]]
            raw_img = bytes(o_buf[obv.get("byteOffset", 0) : obv.get("byteOffset", 0) + obv["byteLength"]])
            sha_img = hashlib.sha256(raw_img).hexdigest()
            if sha_img not in img_sha_map:
                nbv = append_bytes(raw_img)
                v_doc["images"].append({
                    "bufferView": nbv,
                    "mimeType": oi.get("mimeType", "image/png"),
                    "name": oi.get("name", f"s3_img_{o_ii}"),
                })
                img_sha_map[sha_img] = len(v_doc["images"]) - 1
            nt["source"] = img_sha_map[sha_img]
        if len(v_doc.get("samplers", [])) > 0:
            nt["sampler"] = 0
        v_doc["textures"].append(nt)
        tex_map[o_ti] = len(v_doc["textures"]) - 1
        return tex_map[o_ti]

    for mi in sorted(used_new_mat_indices):
        om = o_doc["materials"][mi]
        mname = om.get("name", f"Step3_Mat_{mi}")
        pbr = om.get("pbrMetallicRoughness", {})
        new_pbr = {"baseColorFactor": [1.0, 1.0, 1.0, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.9}
        shade_tex = None
        if "baseColorTexture" in pbr:
            ti = copy_o_tex(pbr["baseColorTexture"]["index"])
            new_pbr["baseColorTexture"] = {"index": ti}
            shade_tex = {"index": ti}

        mtoon_ext = make_step3_mtoon_ext(mname, shade_tex)
        v_doc["materials"].append({
            "name": f"MToon_{mname}",
            "pbrMetallicRoughness": new_pbr,
            "doubleSided": True,
            "extensions": {"VRMC_materials_mtoon": mtoon_ext},
        })
        mat_map[mi] = len(v_doc["materials"]) - 1

    # ------------------------------------------------------------------
    # 5. Remap Step 3 Meshes (+ Smoothed Maid_MaryJane_Heels In-Place) onto 86-Bone Skin 0 & Lift +lift_y!
    # ------------------------------------------------------------------
    body_skin_joints = v_doc["skins"][0]["joints"]
    b_name_to_skin_j = {v_doc["nodes"][ni].get("name"): j for j, ni in enumerate(body_skin_joints)}
    hips_skin_j = b_name_to_skin_j[v_doc["nodes"][hips_node].get("name")]
    forbidden_leg_skin_js = {
        b_name_to_skin_j[bn]
        for bn in ("UpperLeg_L", "UpperLeg_R", "LowerLeg_L", "LowerLeg_R", "Foot_L", "Foot_R")
        if bn in b_name_to_skin_j
    }

    existing_v_mesh_by_name = {m.get("name"): idx for idx, m in enumerate(v_doc["meshes"])}

    added = []
    updated_inplace = []
    missing_bones = set()
    leg_weight_leak_verts = {}

    for o_ni, o_n in enumerate(o_nodes):
        if "mesh" not in o_n:
            continue
        nm = o_n.get("name", f"Step3_{o_ni}")
        is_new = nm in STEP3_NEW_MESH_NAMES
        is_inplace = nm in STEP3_INPLACE_UPDATE_NAMES and nm in existing_v_mesh_by_name
        if not is_new and not is_inplace:
            continue

        om = o_doc["meshes"][o_n["mesh"]]
        o_skin = o_doc["skins"][o_n["skin"]]
        lut_list = []
        for j in o_skin["joints"]:
            bname = o_nodes[j].get("name", "")
            sj = b_name_to_skin_j.get(bname)
            if sj is None:
                missing_bones.add(bname)
                lut_list.append(hips_skin_j)
            else:
                lut_list.append(sj)
        lut = np.array(lut_list, dtype=np.uint16)

        # Preserve existing material index when updating Maid_MaryJane_Heels in-place
        existing_mat_indices = None
        if is_inplace:
            em = v_doc["meshes"][existing_v_mesh_by_name[nm]]
            existing_mat_indices = [p["material"] for p in em["primitives"]]

        new_prims = []
        mesh_leg_leaks = 0
        for pi, pr in enumerate(om["primitives"]):
            new_attrs = {}
            remapped_joints = None
            norm_weights = None
            for attr, acc_i in pr["attributes"].items():
                arr = read_accessor_np(o_doc, o_buf, acc_i)
                am = o_doc["accessors"][acc_i]
                ct, at = am["componentType"], am["type"]
                if attr == "POSITION":
                    arr = arr.astype(np.float64)
                    arr[:, 1] += lift_y  # Lift ONLY newly imported Step 3 / updated Heels vertices!
                    new_attrs[attr] = append_array(arr.astype(np.float32), 5126, "VEC3", calc_minmax=True, target=34962)
                elif attr == "JOINTS_0":
                    remapped_joints = lut[arr].astype(np.uint16)
                    new_attrs[attr] = append_array(remapped_joints, 5123, "VEC4", calc_minmax=False, target=34962)
                elif attr == "WEIGHTS_0":
                    w = arr.astype(np.float32)
                    s = w.sum(axis=1, keepdims=True)
                    w = np.where(s > 1e-6, w / np.maximum(s, 1e-6), np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32))
                    norm_weights = w
                    new_attrs[attr] = append_array(w, 5126, "VEC4", calc_minmax=False, target=34962)
                else:
                    new_attrs[attr] = append_array(arr, ct, at, calc_minmax=False, target=34962)

            if is_new and remapped_joints is not None and norm_weights is not None:
                is_leg_slot = np.isin(remapped_joints, list(forbidden_leg_skin_js)) & (norm_weights > 1e-5)
                mesh_leg_leaks += int(is_leg_slot.any(axis=1).sum())

            mat_idx = existing_mat_indices[min(pi, len(existing_mat_indices) - 1)] if is_inplace else mat_map[pr["material"]]
            npr = {"attributes": new_attrs, "material": mat_idx, "mode": pr.get("mode", 4)}
            if "indices" in pr:
                ix = read_accessor_np(o_doc, o_buf, pr["indices"]).reshape(-1)
                ct = o_doc["accessors"][pr["indices"]]["componentType"]
                npr["indices"] = append_array(ix, ct, "SCALAR", calc_minmax=False, target=34963)
            new_prims.append(npr)

        if is_inplace:
            v_doc["meshes"][existing_v_mesh_by_name[nm]]["primitives"] = new_prims
            updated_inplace.append(nm)
        else:
            v_doc["meshes"].append({"name": nm, "primitives": new_prims})
            new_mi = len(v_doc["meshes"]) - 1
            v_doc["nodes"].append({"name": nm, "mesh": new_mi, "skin": 0})
            v_doc["scenes"][0]["nodes"].append(len(v_doc["nodes"]) - 1)
            added.append(nm)
            leg_weight_leak_verts[nm] = mesh_leg_leaks

    assert len(missing_bones) == 0, f"Missing bones during Step 3 VRM remap: {sorted(missing_bones)}"
    assert all(v == 0 for v in leg_weight_leak_verts.values()), f"Forbidden UpperLeg/LowerLeg weights detected: {leg_weight_leak_verts}"

    # ------------------------------------------------------------------
    # 6. Update VRM Meta Name, Write Final VRM 1.0 & Complete Audit JSON
    # ------------------------------------------------------------------
    v_doc["extensions"]["VRMC_vrm"]["meta"]["name"] = "Couture_v3pro_Final"
    v_doc["buffers"][0]["byteLength"] = len(v_buf)
    result = pack_glb(v_doc, bytes(v_buf))
    OUT_VRM.write_bytes(result)
    sha = hashlib.sha256(result).hexdigest()

    vrm_ext = v_doc["extensions"]["VRMC_vrm"]
    n_constraints = sum(1 for n in v_doc["nodes"] if "VRMC_node_constraint" in n.get("extensions", {}))

    audit = {
        "vrm_path": str(OUT_VRM),
        "bytes": len(result),
        "sha256": sha,
        "ground_lift_m_applied_to_step3_only": lift_y,
        "added_skirt_bones_count": len(skirt_node_map),
        "added_whale_tail_bones_count": len(whale_node_map),
        "head_uniform_scale": HEAD_SCALE,
        "head_scaled_morph_targets": scaled_morph_targets,
        "body_wuwa_skin_texture_applied": body_skin_applied,
        "max_skirt_bone_world_pos_err_mm": round(max_bone_pos_err_mm, 5),
        "skin0_total_joints": len(v_doc["skins"][0]["joints"]),
        "body12_hip_mask_z_unlifted_range": [HIP_MASK_Z_MIN, HIP_MASK_Z_MAX],
        "body12_masked_hip_tris": masked_hip_tris,
        "body12_remaining_tris": int(keep_tri.sum()),
        "added_meshes": added,
        "updated_inplace_meshes": updated_inplace,
        "missing_bone_fallbacks": sorted(missing_bones),
        "forbidden_leg_weight_leak_verts": leg_weight_leak_verts,
        "unique_step3_images_embedded": len(img_sha_map),
        "total_meshes": len(v_doc["meshes"]),
        "total_materials": len(v_doc["materials"]),
        "preserved_preset_expressions": len(vrm_ext.get("expressions", {}).get("preset", {})),
        "preserved_custom_expressions": len(vrm_ext.get("expressions", {}).get("custom", {})),
        "preserved_node_constraints": n_constraints,
        "total_spring_bones": len(sb_ext.get("springs", [])),
        "total_spring_colliders": len(sb_ext.get("colliders", [])),
        "total_spring_collider_groups": len(sb_ext.get("colliderGroups", [])),
        "back_hair_spine_collider_adjustment": back_hair_col_adjusted,
    }
    OUT_AUDIT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
