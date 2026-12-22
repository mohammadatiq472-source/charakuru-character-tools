"""Merge Step 2 (White Blouse/Choker/Wing-Frills + Midnight-Navy Underbust Corset +
Narrow-Shoulder Short Puff Sleeves + Royal-Sapphire Chest Bow) onto Step 1 VRM:

  - Reads ground_lift_m (+0.0705 m) dynamically from step1_legs_heels/step1-build-audit.json.
  - Lifts ONLY the newly imported Step 2 mesh positions by +ground_lift_m (does NOT double-lift
    Body12_v3_Pro, Head, Hair, Step 1 socks/heels, Hips, or existing IBMs!).
  - Masks ONLY strictly covered torso/bust/underbust skin triangles on Body12_v3_Pro that lie
    well inside the blouse/corset boundary (preserving 100% of bare neck, bare collarbone/décolletage
    above the rounded blouse neckline, bare shoulders/arms/hands, and bare hips/thighs below Z=1.02!).
  - Deduplicates the shared 2K atlas image (embedded ONCE) and converts all 4 Step 2 materials to
    crisp MToon 1.0 with delicate dark-navy/lavender outlines (outlineWidthFactor = 0.00038).
  - Preserves ALL 31/31+ expressions, 6 Twist node constraints, 9 SpringBones, and 10 colliders.
"""
import os
import hashlib
import json
import math
import numpy as np
import struct
from pathlib import Path

WS = Path(os.environ.get("COUTURE_WS", ".")).resolve()
STEP1_DIR = WS / "step1_legs_heels"
STEP2_DIR = WS / "step2_bodice_sleeves"

STEP1_VRM = STEP1_DIR / "step1_socks_heels.vrm"
STEP1_AUDIT = STEP1_DIR / "step1-build-audit.json"
STEP2_GLB = STEP2_DIR / "tmp_step2_bodice.glb"

OUT_VRM = STEP2_DIR / "step2_bodice_sleeves.vrm"
OUT_AUDIT = STEP2_DIR / "step2-vrm-audit.json"

# Smooth upper-neck tuck & retraction (glTF/VRM Y-up, +Z front, unlifted height y_u = y_vrm - lift_y):
# Matches build_step2_bodice_blend.py: dY_vrm = -0.017, dZ_vrm = -0.008, radial neck slim -4%.
NECK_TUCK_Y0 = 1.355
NECK_TUCK_Y1 = 1.459
NECK_TUCK_DY_VRM = -0.017
NECK_TUCK_DZ_VRM = -0.008
NECK_TUCK_RADIAL = -0.04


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


def smoothstep_np(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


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


BUSTIER_KNOTS_TH = np.array([0.00, 0.09, 0.20, 0.34, 0.48, 0.66, 0.88, 1.18, 1.54, 1.98, 2.50, math.pi])
BUSTIER_KNOTS_Z  = np.array([1.162, 1.178, 1.203, 1.220, 1.224, 1.220, 1.215, 1.214, 1.218, 1.242, 1.266, 1.272])


def eval_piecewise_cos_np(th: np.ndarray, knots_th: np.ndarray, knots_z: np.ndarray) -> np.ndarray:
    idx = np.searchsorted(knots_th, th, side="right") - 1
    idx = np.clip(idx, 0, len(knots_th) - 2)
    t0 = knots_th[idx]
    t1 = knots_th[idx + 1]
    u = (th - t0) / np.maximum(t1 - t0, 1e-6)
    s = 0.5 * (1.0 - np.cos(u * math.pi))
    return knots_z[idx] * (1.0 - s) + knots_z[idx + 1] * s


def compute_strictly_covered_torso_mask(pos_vrm: np.ndarray, lift_y: float) -> np.ndarray:
    """Return boolean mask of vertices STRICTLY inside the sweetheart bustier/corset shell
    with a generous 10-14 mm safety inset below the sweetheart cup rim & cleavage plunge!
    Input pos_vrm is glTF Y-up (+Z front, +X left, already lifted by +lift_y).
    Converts back to unlifted Blender Z-up (bx=X, by=-Z, bz=Y-lift_y) to match build_step2_bodice_blend.py!

    100% PRESERVES (ZERO holes or gaps possible!):
      - Bare neck, collarbone, upper chest, and ENTIRE exposed upper bust slopes above sweetheart rim
      - Center cleavage valley plunge (extra 10 mm cleavage dip guard around |bx| < 0.024 m!)
      - Bare shoulders, armpits, arms, hands, and open upper back above Z=1.258 m
      - Bare hips & thighs below Z = 1.038 m
    """
    bx = pos_vrm[:, 0]
    by = -pos_vrm[:, 2]
    bz = pos_vrm[:, 1] - lift_y

    # 1. Strict lower floor >= 1.038 m (well above corset bottom 0.996..1.028 AND strictly above Z=1.02!)
    front_w = smoothstep_np(-0.020, -0.100, by)
    center_w = np.exp(-((np.abs(bx) / 0.058) ** 1.7))
    z_corset_bot = 1.028 - 0.032 * front_w * center_w
    above_floor = bz >= np.maximum(1.038, z_corset_bot + 0.012)

    # 2. Strict upper ceiling strictly 12-14 mm BELOW the sweetheart bustier top rim + extra cleavage guard!
    th = np.arctan2(np.abs(bx), -(by + 0.045))
    z_bustier_top = eval_piecewise_cos_np(th, BUSTIER_KNOTS_TH, BUSTIER_KNOTS_Z)
    cleavage_guard = 0.010 * np.exp(-((bx / 0.024) ** 2)) * smoothstep_np(-0.020, -0.090, by)
    back_extra = 0.002 * smoothstep_np(1.60, 2.40, th)
    below_sweetheart_safe = bz <= (z_bustier_top - 0.012 - back_extra - cleavage_guard)

    # 3. Strict lateral margin well inside sleeveless bustier/corset flanks (100% preserves bare shoulders/armpits/arms!)
    w_up = smoothstep_np(1.190, 1.240, bz)
    x_safe_lim = 0.122 * (1.0 - w_up) + 0.098 * w_up
    inside_torso_x = np.abs(bx) <= x_safe_lim

    return above_floor & below_sweetheart_safe & inside_torso_x


def make_mtoon_ext(mname: str, shade_tex):
    """Tailored MToon 1.0 anime cel parameters per Step 2 garment piece."""
    if "Blouse" in mname or "Collar" in mname:
        # Crisp snow-white cotton & Venetian lace with soft cool-lavender cel shade & delicate outline
        ext = {
            "specVersion": "1.0",
            "transparentWithZWrite": False,
            "renderQueueOffsetNumber": 0,
            "shadeColorFactor": [0.85, 0.87, 0.95],
            "shadingShiftFactor": -0.06,
            "shadingToonyFactor": 0.84,
            "giEqualizationFactor": 0.88,
            "outlineWidthMode": "worldCoordinates",
            "outlineWidthFactor": 0.00038,
            "outlineColorFactor": [0.34, 0.37, 0.50],
            "outlineLightingMixFactor": 0.15,
        }
    elif "Bow" in mname:
        # Royal-sapphire gold-edged satin bow + delicate champagne-gold filigree chest pendant & draping chains
        # Ultra-fine outlineWidthFactor (0.00022) keeps 0.7..0.85 mm gold chains sparkling & razor-crisp!
        ext = {
            "specVersion": "1.0",
            "transparentWithZWrite": False,
            "renderQueueOffsetNumber": 0,
            "shadeColorFactor": [0.76, 0.80, 0.90],
            "shadingShiftFactor": -0.05,
            "shadingToonyFactor": 0.86,
            "giEqualizationFactor": 0.88,
            "parametricRimColorFactor": [0.34, 0.48, 0.82],
            "parametricRimFresnelPowerFactor": 4.0,
            "parametricRimLiftFactor": 0.05,
            "outlineWidthMode": "worldCoordinates",
            "outlineWidthFactor": 0.00022,
            "outlineColorFactor": [0.10, 0.13, 0.24],
            "outlineLightingMixFactor": 0.18,
        }
    elif "Sleeve" in mname:
        # Midnight-navy puff sleeve + white lace trim + gold star cuff
        ext = {
            "specVersion": "1.0",
            "transparentWithZWrite": False,
            "renderQueueOffsetNumber": 0,
            "shadeColorFactor": [0.77, 0.80, 0.91],
            "shadingShiftFactor": -0.05,
            "shadingToonyFactor": 0.86,
            "giEqualizationFactor": 0.87,
            "parametricRimColorFactor": [0.18, 0.26, 0.50],
            "parametricRimFresnelPowerFactor": 4.5,
            "parametricRimLiftFactor": 0.04,
            "outlineWidthMode": "worldCoordinates",
            "outlineWidthFactor": 0.00038,
            "outlineColorFactor": [0.08, 0.11, 0.24],
            "outlineLightingMixFactor": 0.14,
        }
    else:
        # Midnight-navy underbust corset + champagne-gold buttons & piping
        ext = {
            "specVersion": "1.0",
            "transparentWithZWrite": False,
            "renderQueueOffsetNumber": 0,
            "shadeColorFactor": [0.73, 0.77, 0.89],
            "shadingShiftFactor": -0.05,
            "shadingToonyFactor": 0.88,
            "giEqualizationFactor": 0.86,
            "parametricRimColorFactor": [0.20, 0.30, 0.56],
            "parametricRimFresnelPowerFactor": 4.4,
            "parametricRimLiftFactor": 0.04,
            "outlineWidthMode": "worldCoordinates",
            "outlineWidthFactor": 0.00038,
            "outlineColorFactor": [0.06, 0.09, 0.20],
            "outlineLightingMixFactor": 0.12,
        }
    if shade_tex is not None:
        ext["shadeMultiplyTexture"] = shade_tex
    return ext


def main():
    s1_info = json.loads(STEP1_AUDIT.read_text(encoding="utf-8"))
    lift_y = float(s1_info["ground_lift_m"])

    v_doc, v_buf = parse_glb(STEP1_VRM.read_bytes())
    o_doc, o_buf = parse_glb(STEP2_GLB.read_bytes())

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

    # 1. Apply smooth upper-neck tuck (-17 mm Y_vrm, -8 mm Z_vrm, -4% radial slim above unlifted Y=1.355)
    #    on Body12_v3_Pro + matching (-17 mm Y, -8 mm Z) shift on Head, Hair, Spring_02_long_hair & Head bone
    #    (child hair bones + eye.L/R + Head collider move automatically via node[Head] hierarchy!).
    #    Do NOT double-lift Body/Head/Hair/Step1/Hips by ground_lift_m (Step 1 ALREADY lifted them!).
    body_pr = v_doc["meshes"][0]["primitives"][0]
    pos_body = read_accessor_np(v_doc, v_buf, body_pr["attributes"]["POSITION"]).astype(np.float64)

    y_unlifted = pos_body[:, 1] - lift_y
    neck_mask = y_unlifted > NECK_TUCK_Y0
    if neck_mask.any():
        t_n = np.clip((y_unlifted[neck_mask] - NECK_TUCK_Y0) / (NECK_TUCK_Y1 - NECK_TUCK_Y0), 0.0, 1.0)
        s_n = t_n * t_n * (3.0 - 2.0 * t_n)
        # Neck centerline Z_vrm (= -Y_blend) tracks from -0.002 at Y=1.355 to +0.0175 at Y=1.459
        cz_n = -0.002 + 0.0195 * t_n
        rad_sc = 1.0 + NECK_TUCK_RADIAL * s_n
        pos_body[neck_mask, 0] *= rad_sc
        pos_body[neck_mask, 2] = cz_n + (pos_body[neck_mask, 2] - cz_n) * rad_sc + NECK_TUCK_DZ_VRM * s_n
        pos_body[neck_mask, 1] += NECK_TUCK_DY_VRM * s_n
        body_pr["attributes"]["POSITION"] = append_array(
            pos_body.astype(np.float32), 5126, "VEC3", calc_minmax=True, target=34962
        )
        print(f"Body12 upper-neck tuck applied to {int(neck_mask.sum())} verts (dY={NECK_TUCK_DY_VRM:+.3f}, dZ={NECK_TUCK_DZ_VRM:+.3f}, radial={NECK_TUCK_RADIAL:+.2f})")

    # Shift Head, Hair, Spring_02_long_hair mesh positions by exact matching (0, -0.017, -0.008)
    shifted_head_meshes = []
    for mi, m in enumerate(v_doc["meshes"]):
        if m.get("name") in ("Head", "Hair", "Spring_02_long_hair"):
            for pr in m["primitives"]:
                arr = read_accessor_np(v_doc, v_buf, pr["attributes"]["POSITION"]).astype(np.float64)
                arr[:, 1] += NECK_TUCK_DY_VRM
                arr[:, 2] += NECK_TUCK_DZ_VRM
                pr["attributes"]["POSITION"] = append_array(
                    arr.astype(np.float32), 5126, "VEC3", calc_minmax=True, target=34962
                )
            shifted_head_meshes.append(m.get("name"))

    # Shift Head bone node by exact (0, -0.017, -0.008) -> moves ALL child hair bones, eyes & Head collider cleanly!
    head_node = v_doc["extensions"]["VRMC_vrm"]["humanoid"]["humanBones"]["head"]["node"]
    h_trans = list(v_doc["nodes"][head_node].get("translation", [0.0, 0.0, 0.0]))
    h_trans[1] = float(h_trans[1] + NECK_TUCK_DY_VRM)
    h_trans[2] = float(h_trans[2] + NECK_TUCK_DZ_VRM)
    v_doc["nodes"][head_node]["translation"] = h_trans

    # Recompute IBMs for ALL existing skins so skin[0] (Body12/clothes) & skin[1] (Head/Hair) match shifted Head bone!
    v_worlds, _ = node_worlds(v_doc)
    for sk in v_doc["skins"]:
        ibms = np.zeros((len(sk["joints"]), 16), dtype=np.float32)
        for j, ni in enumerate(sk["joints"]):
            ibms[j] = np.linalg.inv(v_worlds[ni]).T.reshape(-1).astype(np.float32)
        sk["inverseBindMatrices"] = append_array(ibms, 5126, "MAT4", calc_minmax=False)
    print(f"Shifted Head node[{head_node}] & meshes {shifted_head_meshes} by dY={NECK_TUCK_DY_VRM:+.3f}, dZ={NECK_TUCK_DZ_VRM:+.3f} and rebuilt {len(v_doc['skins'])} skin IBMs")

    # 1b. Mask ONLY strictly covered torso/bust/underbust skin triangles on Body12_v3_Pro
    body_ix_acc = body_pr["indices"]
    body_ix = read_accessor_np(v_doc, v_buf, body_ix_acc).reshape(-1, 3)

    vert_covered = compute_strictly_covered_torso_mask(pos_body, lift_y)
    # Remove triangle ONLY when ALL 3 of its vertices are strictly inside the covered garment interior!
    tri_covered = vert_covered[body_ix].all(axis=1)
    keep_tri = ~tri_covered
    kept_ix = body_ix[keep_tri].reshape(-1)
    ct_ix = v_doc["accessors"][body_ix_acc]["componentType"]
    body_pr["indices"] = append_array(
        kept_ix.astype(np.uint16 if ct_ix == 5123 else np.uint32),
        ct_ix, "SCALAR", calc_minmax=False, target=34963
    )
    masked_tris = int(tri_covered.sum())
    print(f"Body12 masked under-bodice torso skin: removed {masked_tris} covered tris, kept {int(keep_tri.sum())}/{len(keep_tri)} tris")

    # 2. Copy shared 2K texture (deduplicated by SHA256 so PNG is embedded ONLY ONCE!) & convert Step 2 mats to MToon 1.0
    v_name_to_node = {n.get("name"): i for i, n in enumerate(v_doc["nodes"]) if n.get("name")}
    hips_node = v_doc["extensions"]["VRMC_vrm"]["humanoid"]["humanBones"]["hips"]["node"]
    o_nodes = o_doc["nodes"]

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
                    "name": oi.get("name", f"s2_img_{o_ii}"),
                })
                img_sha_map[sha_img] = len(v_doc["images"]) - 1
            nt["source"] = img_sha_map[sha_img]
        if len(v_doc.get("samplers", [])) > 0:
            nt["sampler"] = 0
        v_doc["textures"].append(nt)
        tex_map[o_ti] = len(v_doc["textures"]) - 1
        return tex_map[o_ti]

    for mi, om in enumerate(o_doc.get("materials", [])):
        mname = om.get("name", f"Step2_Mat_{mi}")
        pbr = om.get("pbrMetallicRoughness", {})
        new_pbr = {"baseColorFactor": [1.0, 1.0, 1.0, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.9}
        shade_tex = None
        if "baseColorTexture" in pbr:
            ti = copy_o_tex(pbr["baseColorTexture"]["index"])
            new_pbr["baseColorTexture"] = {"index": ti}
            shade_tex = {"index": ti}

        mtoon_ext = make_mtoon_ext(mname, shade_tex)
        v_doc["materials"].append({
            "name": f"MToon_{mname}",
            "pbrMetallicRoughness": new_pbr,
            "doubleSided": True,
            "extensions": {"VRMC_materials_mtoon": mtoon_ext},
        })
        mat_map[mi] = len(v_doc["materials"]) - 1

    # 3. Remap Step 2 meshes onto Step 1 skin 0 (62-bone Body12_v3_Pro skeleton) & lift ONLY Step 2 vertices by +lift_y!
    #    Map directly from body_skin_joints by bone name so mesh nodes sharing names (e.g. Head) NEVER collide!
    body_skin_joints = v_doc["skins"][0]["joints"]
    b_name_to_skin_j = {v_doc["nodes"][ni].get("name"): j for j, ni in enumerate(body_skin_joints)}
    hips_skin_j = b_name_to_skin_j[v_doc["nodes"][hips_node].get("name")]

    added = []
    missing_bones = set()
    for o_ni, o_n in enumerate(o_nodes):
        if "mesh" not in o_n:
            continue
        nm = o_n.get("name", f"Step2_{o_ni}")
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

        new_prims = []
        for pr in om["primitives"]:
            new_attrs = {}
            for attr, acc_i in pr["attributes"].items():
                arr = read_accessor_np(o_doc, o_buf, acc_i)
                am = o_doc["accessors"][acc_i]
                ct, at = am["componentType"], am["type"]
                if attr == "POSITION":
                    arr = arr.astype(np.float64)
                    arr[:, 1] += lift_y  # Lift ONLY newly added Step 2 meshes to match Step 1 ground_lift_m!
                    new_attrs[attr] = append_array(arr.astype(np.float32), 5126, "VEC3", calc_minmax=True, target=34962)
                elif attr == "JOINTS_0":
                    new_attrs[attr] = append_array(lut[arr].astype(np.uint16), 5123, "VEC4", calc_minmax=False, target=34962)
                elif attr == "WEIGHTS_0":
                    w = arr.astype(np.float32)
                    s = w.sum(axis=1, keepdims=True)
                    w = np.where(s > 1e-6, w / np.maximum(s, 1e-6), np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32))
                    new_attrs[attr] = append_array(w, 5126, "VEC4", calc_minmax=False, target=34962)
                else:
                    new_attrs[attr] = append_array(arr, ct, at, calc_minmax=False, target=34962)

            npr = {"attributes": new_attrs, "material": mat_map[pr["material"]], "mode": pr.get("mode", 4)}
            if "indices" in pr:
                ix = read_accessor_np(o_doc, o_buf, pr["indices"]).reshape(-1)
                ct = o_doc["accessors"][pr["indices"]]["componentType"]
                npr["indices"] = append_array(ix, ct, "SCALAR", calc_minmax=False, target=34963)
            new_prims.append(npr)

        v_doc["meshes"].append({"name": nm, "primitives": new_prims})
        new_mi = len(v_doc["meshes"]) - 1
        v_doc["nodes"].append({"name": nm, "mesh": new_mi, "skin": 0})
        v_doc["scenes"][0]["nodes"].append(len(v_doc["nodes"]) - 1)
        added.append(nm)

    # 4. Update VRM meta name & write VRM 1.0 + verification audit
    v_doc["extensions"]["VRMC_vrm"]["meta"]["name"] = "Couture_v3pro_Step2_Bodice_Sleeves"
    v_doc["buffers"][0]["byteLength"] = len(v_buf)
    result = pack_glb(v_doc, bytes(v_buf))
    OUT_VRM.write_bytes(result)
    sha = hashlib.sha256(result).hexdigest()

    vrm_ext = v_doc["extensions"]["VRMC_vrm"]
    sb_ext = v_doc["extensions"].get("VRMC_springBone", {})
    n_constraints = sum(1 for n in v_doc["nodes"] if "VRMC_node_constraint" in n.get("extensions", {}))

    audit = {
        "vrm_path": str(OUT_VRM),
        "bytes": len(result),
        "sha256": sha,
        "ground_lift_m_applied_to_step2_only": lift_y,
        "neck_tuck_applied": {
            "y_unlifted_range": [NECK_TUCK_Y0, NECK_TUCK_Y1],
            "dy_vrm": NECK_TUCK_DY_VRM,
            "dz_vrm": NECK_TUCK_DZ_VRM,
            "radial": NECK_TUCK_RADIAL,
            "body12_neck_verts_tucked": int(neck_mask.sum()),
            "shifted_head_meshes": shifted_head_meshes,
        },
        "body12_masked_torso_tris": masked_tris,
        "body12_remaining_tris": int(keep_tri.sum()),
        "added_meshes": added,
        "missing_bone_fallbacks": sorted(missing_bones),
        "unique_step2_images_embedded": len(img_sha_map),
        "total_meshes": len(v_doc["meshes"]),
        "total_materials": len(v_doc["materials"]),
        "preserved_preset_expressions": len(vrm_ext.get("expressions", {}).get("preset", {})),
        "preserved_custom_expressions": len(vrm_ext.get("expressions", {}).get("custom", {})),
        "preserved_node_constraints": n_constraints,
        "preserved_spring_bones": len(sb_ext.get("springs", [])),
        "preserved_spring_colliders": len(sb_ext.get("colliders", [])),
    }
    OUT_AUDIT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
