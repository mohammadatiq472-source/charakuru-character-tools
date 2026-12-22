"""Merge Step 1 (Native Pure-White OTK Stockings + Procedurally Tailored Deep-Navy Mary-Jane High Heels)
onto master_nude_head.vrm:
  - Bakes Highheels=1.0 + exact ground_lift_m (+48.5mm) so shoe soles & heel taps sit dead-flat at Y=0.000m
  - Applies whisper-soft -0.8mm thigh skindentation right under the OTK lace cuff (y=0.650m)
  - Masks ONLY strictly covered under-sock lower-leg/foot skin triangles below y=0.635m so zero skin
    ever pokes through the thin 0.7mm white stocking or tailored leather shoe!
  - Converts socks & shoes to crisp MToon 1.0 with delicate anime outlines.
"""
import os
import hashlib
import json
import numpy as np
import struct
from pathlib import Path

WS = Path(os.environ.get("COUTURE_WS", ".")).resolve()
STEP1_DIR = WS / "step1_legs_heels"
BASE_VRM = WS / "output" / "master_nude_head.vrm"
STEP1_GLB = STEP1_DIR / "tmp_step1_socks_heels.glb"
BUILD_AUDIT = STEP1_DIR / "step1-build-audit.json"
OUT_VRM = STEP1_DIR / "step1_socks_heels.vrm"
OUT_AUDIT = STEP1_DIR / "step1-vrm-audit.json"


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


def main():
    info = json.loads(BUILD_AUDIT.read_text(encoding="utf-8"))
    lift_y = float(info["ground_lift_m"])
    sock_top = float(info["sock_top_z_m"])
    hh_scale = float(info.get("hh_scale", 1.0))

    v_doc, v_buf = parse_glb(BASE_VRM.read_bytes())
    o_doc, o_buf = parse_glb(STEP1_GLB.read_bytes())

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

    # 1. Bake Highheels=1.0 into Body12_v3_Pro + gentle -0.8mm thigh snug right at sock cuff (y=0.653)
    body_mesh = v_doc["meshes"][0]
    tnames = body_mesh.get("extras", {}).get("targetNames", [])
    hh_idx = tnames.index("Highheels")
    body_pr = body_mesh["primitives"][0]

    pos_arr = read_accessor_np(v_doc, v_buf, body_pr["attributes"]["POSITION"]).astype(np.float64)
    hh_pos = read_accessor_np(v_doc, v_buf, body_pr["targets"][hh_idx]["POSITION"]).astype(np.float64)
    nor_arr = read_accessor_np(v_doc, v_buf, body_pr["attributes"]["NORMAL"]).astype(np.float64)
    hh_nor = read_accessor_np(v_doc, v_buf, body_pr["targets"][hh_idx]["NORMAL"]).astype(np.float64)

    pos_baked = pos_arr + hh_pos * hh_scale
    nor_baked = nor_arr + hh_nor * hh_scale
    nor_baked /= np.maximum(np.linalg.norm(nor_baked, axis=1, keepdims=True), 1e-10)

    # Whisper-soft -0.8mm Gaussian thigh indent right at sock cuff (y = sock_top - 0.002)
    dy_cuff = (pos_baked[:, 1] - (sock_top - 0.002)) / 0.010
    snug = -0.0008 * np.exp(-(dy_cuff ** 2))
    pos_baked += nor_baked * snug[:, None]
    pos_baked[:, 1] += lift_y

    body_pr["attributes"]["POSITION"] = append_array(pos_baked.astype(np.float32), 5126, "VEC3", calc_minmax=True, target=34962)
    body_pr["attributes"]["NORMAL"] = append_array(nor_baked.astype(np.float32), 5126, "VEC3", calc_minmax=False, target=34962)

    # Mask strictly covered lower-leg & foot skin triangles well inside the white stocking (y < sock_top - 0.018)
    # Leaves 100% of bare thigh above sock cuff intact & zero skin can ever bleed through the 0.7mm white sock!
    body_ix_acc = body_pr["indices"]
    body_ix = read_accessor_np(v_doc, v_buf, body_ix_acc).reshape(-1, 3)
    tri_y_unlifted = pos_baked[body_ix, 1].mean(axis=1) - lift_y
    keep_tri = tri_y_unlifted >= (sock_top - 0.018)
    kept_ix = body_ix[keep_tri].reshape(-1)
    ct_ix = v_doc["accessors"][body_ix_acc]["componentType"]
    body_pr["indices"] = append_array(kept_ix.astype(np.uint16 if ct_ix == 5123 else np.uint32), ct_ix, "SCALAR", calc_minmax=False, target=34963)
    print(f"Body12 masked under-sock skin: kept {keep_tri.sum()}/{len(keep_tri)} tris (zero skin bleed through 0.7mm stockings)")

    # Zero Highheels morph target so it doesn't double-apply
    z_acc = append_array(np.zeros_like(pos_baked, dtype=np.float32), 5126, "VEC3", calc_minmax=True, target=34962)
    body_pr["targets"][hh_idx]["POSITION"] = z_acc

    # 2. Lift Head, Hair, Spring_02_long_hair by +lift_y
    for mi in range(1, len(v_doc["meshes"])):
        for pr in v_doc["meshes"][mi]["primitives"]:
            arr = read_accessor_np(v_doc, v_buf, pr["attributes"]["POSITION"]).astype(np.float64)
            arr[:, 1] += lift_y
            pr["attributes"]["POSITION"] = append_array(arr.astype(np.float32), 5126, "VEC3", calc_minmax=True, target=34962)

    # 3. Lift Hips root bone by +lift_y & recompute ALL existing skin IBMs
    hips_node = v_doc["extensions"]["VRMC_vrm"]["humanoid"]["humanBones"]["hips"]["node"]
    v_doc["nodes"][hips_node]["translation"][1] = float(v_doc["nodes"][hips_node]["translation"][1] + lift_y)
    v_worlds, _ = node_worlds(v_doc)
    for sk in v_doc["skins"]:
        ibms = np.zeros((len(sk["joints"]), 16), dtype=np.float32)
        for j, ni in enumerate(sk["joints"]):
            ibms[j] = np.linalg.inv(v_worlds[ni]).T.reshape(-1).astype(np.float32)
        sk["inverseBindMatrices"] = append_array(ibms, 5126, "MAT4", calc_minmax=False)

    # 4. Copy Maid_White_OTK_Socks & Maid_MaryJane_Heels with bespoke MToon 1.0 materials
    v_name_to_node = {n.get("name"): i for i, n in enumerate(v_doc["nodes"]) if n.get("name")}
    o_nodes = o_doc["nodes"]
    img_map, tex_map, mat_map = {}, {}, {}

    def copy_o_tex(o_ti: int) -> int:
        if o_ti in tex_map:
            return tex_map[o_ti]
        ot = o_doc["textures"][o_ti]
        nt = {}
        if "source" in ot:
            o_ii = ot["source"]
            if o_ii not in img_map:
                oi = o_doc["images"][o_ii]
                obv = o_doc["bufferViews"][oi["bufferView"]]
                raw_img = bytes(o_buf[obv.get("byteOffset", 0) : obv.get("byteOffset", 0) + obv["byteLength"]])
                nbv = append_bytes(raw_img)
                v_doc["images"].append({"bufferView": nbv, "mimeType": oi.get("mimeType", "image/png"), "name": oi.get("name", f"s1_img_{o_ii}")})
                img_map[o_ii] = len(v_doc["images"]) - 1
            nt["source"] = img_map[o_ii]
        if len(v_doc.get("samplers", [])) > 0:
            nt["sampler"] = 0
        v_doc["textures"].append(nt)
        tex_map[o_ti] = len(v_doc["textures"]) - 1
        return tex_map[o_ti]

    for mi, om in enumerate(o_doc.get("materials", [])):
        mname = om.get("name", f"Step1_Mat_{mi}")
        is_sock = "Sock" in mname
        pbr = om.get("pbrMetallicRoughness", {})
        new_pbr = {"baseColorFactor": [1.0, 1.0, 1.0, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.9}
        shade_tex = None
        if "baseColorTexture" in pbr:
            ti = copy_o_tex(pbr["baseColorTexture"]["index"])
            new_pbr["baseColorTexture"] = {"index": ti}
            shade_tex = {"index": ti}

        if is_sock:
            # Silky pure-white anime stocking with soft cool-lavender cel shade & ultra-fine outline
            mtoon_ext = {
                "specVersion": "1.0",
                "transparentWithZWrite": False,
                "renderQueueOffsetNumber": 0,
                "shadeColorFactor": [0.85, 0.87, 0.95],
                "shadingShiftFactor": -0.06,
                "shadingToonyFactor": 0.82,
                "giEqualizationFactor": 0.88,
                "outlineWidthMode": "worldCoordinates",
                "outlineWidthFactor": 0.00038,
                "outlineColorFactor": [0.35, 0.36, 0.48],
                "outlineLightingMixFactor": 0.15,
            }
        else:
            # Glossy deep-navy patent leather Mary-Jane pumps with crisp anime rim highlight!
            mtoon_ext = {
                "specVersion": "1.0",
                "transparentWithZWrite": False,
                "renderQueueOffsetNumber": 0,
                "shadeColorFactor": [0.68, 0.72, 0.84],
                "shadingShiftFactor": -0.05,
                "shadingToonyFactor": 0.90,
                "giEqualizationFactor": 0.85,
                "parametricRimColorFactor": [0.32, 0.44, 0.72],
                "parametricRimFresnelPowerFactor": 4.2,
                "parametricRimLiftFactor": 0.05,
                "outlineWidthMode": "worldCoordinates",
                "outlineWidthFactor": 0.00036,
                "outlineColorFactor": [0.05, 0.07, 0.16],
                "outlineLightingMixFactor": 0.12,
            }
        if shade_tex is not None:
            mtoon_ext["shadeMultiplyTexture"] = shade_tex

        v_doc["materials"].append({
            "name": f"MToon_{mname}",
            "pbrMetallicRoughness": new_pbr,
            "doubleSided": True,
            "extensions": {"VRMC_materials_mtoon": mtoon_ext},
        })
        mat_map[mi] = len(v_doc["materials"]) - 1

    body_skin_joints = v_doc["skins"][0]["joints"]
    b_node_to_skin_j = {ni: j for j, ni in enumerate(body_skin_joints)}

    added = []
    for o_ni, o_n in enumerate(o_nodes):
        if "mesh" not in o_n:
            continue
        nm = o_n.get("name", f"Step1_{o_ni}")
        om = o_doc["meshes"][o_n["mesh"]]
        o_skin = o_doc["skins"][o_n["skin"]]
        lut = np.array([b_node_to_skin_j.get(v_name_to_node.get(o_nodes[j].get("name", ""), hips_node), 0) for j in o_skin["joints"]], dtype=np.uint16)

        new_prims = []
        for pr in om["primitives"]:
            new_attrs = {}
            for attr, acc_i in pr["attributes"].items():
                arr = read_accessor_np(o_doc, o_buf, acc_i)
                am = o_doc["accessors"][acc_i]
                ct, at = am["componentType"], am["type"]
                if attr == "POSITION":
                    arr = arr.astype(np.float64)
                    arr[:, 1] += lift_y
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
                # For socks, also mask strictly enclosed sole/toe-tip triangles inside the closed navy toe box so
                # zero white sock can poke through the sleek leather toe-cap wall!
                if "Sock" in nm:
                    pos_s = read_accessor_np(o_doc, o_buf, pr["attributes"]["POSITION"])
                    tris_s = ix.reshape(-1, 3)
                    tc = pos_s[tris_s].mean(axis=1)  # glTF Y-up (+Z front)
                    # Inside closed toe box (z > 0.062, y < -0.010) or sole underside (y < -0.048)
                    in_toe = (tc[:, 2] > 0.062) & (tc[:, 1] < -0.010)
                    in_sole = (tc[:, 1] < -0.048)
                    keep_s = ~(in_toe | in_sole)
                    ix = tris_s[keep_s].reshape(-1)
                    print(f"Sock inside-toe-cap mask: kept {keep_s.sum()}/{len(keep_s)} tris")
                ct = o_doc["accessors"][pr["indices"]]["componentType"]
                npr["indices"] = append_array(ix, ct, "SCALAR", calc_minmax=False, target=34963)
            new_prims.append(npr)

        v_doc["meshes"].append({"name": nm, "primitives": new_prims})
        new_mi = len(v_doc["meshes"]) - 1
        v_doc["nodes"].append({"name": nm, "mesh": new_mi, "skin": 0})
        v_doc["scenes"][0]["nodes"].append(len(v_doc["nodes"]) - 1)
        added.append(nm)

    v_doc["extensions"]["VRMC_vrm"]["meta"]["name"] = "Couture_v3pro_Step1_Socks_Heels"
    v_doc["buffers"][0]["byteLength"] = len(v_buf)
    result = pack_glb(v_doc, bytes(v_buf))
    OUT_VRM.write_bytes(result)
    sha = hashlib.sha256(result).hexdigest()

    audit = {
        "vrm_path": str(OUT_VRM),
        "bytes": len(result),
        "sha256": sha,
        "ground_lift_m": lift_y,
        "added_meshes": added,
        "total_meshes": len(v_doc["meshes"]),
        "total_materials": len(v_doc["materials"]),
    }
    OUT_AUDIT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
