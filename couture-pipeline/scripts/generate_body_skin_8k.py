"""Generate UV-exact 8K-supersampled (8192x8192 banded -> Lanczos 2048x2048)
Wuthering Waves / Cantarella / Simulsys anime body skin texture for
DeepSeek 娘赛璐璐 (Body12_v3_pro short-skirt maid edition).

Outputs (strict write domain):
  1. $COUTURE_WS/step3_skirt_final/textures/body_skin_wuwa_2k.png
  2. $COUTURE_WS/step3_skirt_final/textures/body_skin_meta.json

Pipeline:
  1. Parses `step3_couture_final.vrm` directly:
     - Extracts `Head` face material (`MToon · Face skin lighting`) MToon 1.0 parameters
       and samples clean lit cheek/jaw skin pixels from its embedded 4K `head_basecolor`.
     - Extracts `Body12_v3_Pro` mesh (`POSITION`, `NORMAL`, `TEXCOORD_0`, `indices`)
       with canonical unlifted Y (`y_unlifted = y_vrm - ground_lift_m`, `ground_lift_m = 0.0705`).
     - Optionally loads masked full-body triangle indices from `vendor/Body12_v3_pro.vrm`
       (identical 9,774 vertices and identical UVs, max diff = 0.0) as an under-pass so
       100% of Body12 UV islands (including knees/calves/waist/hips) have seamless skin,
       with Step 3 active triangles rasterized ON TOP as the authoritative layer.
  2. Banded 8K (`8192x8192`, 8 bands of `1024x8192`) exact barycentric rasterization:
     - Interpolates exact 3D `(x, y_unlifted, z_fwd)` and normalized surface normal `(nx, ny, nz)`
       per UV pixel using glTF UV convention `(col = u * W, row = v * H)`.
     - Shades refined Wuthering Waves porcelain-peach anime skin directly from 3D anatomy:
       * Base skin matched 1:1 to Head's clean lit cheek/jaw sRGB (`RGB(250, 214, 211)`).
       * Upper neck (`y > 1.385`) locked 100% pure matched jaw-skin for an invisible seam.
       * Delicate collarbone hollows & silky ivory clavicle ridge highlight.
       * Upper bust porcelain-ivory glow & whisper-soft coral-rose cleavage valley warmth.
       * Bare shoulder deltoid blush, upper-back scapulae & spine softness.
       * Bone-aligned elbow, wrist, knuckle & classic coral-pink fingertip/thumb-tip blush.
       * Bare upper-thigh vertical ivory highlight & snug rose-peach OTK lace-cuff blush.
       * Knee blush & highlight on full-body masked leg islands.
  3. Exact Euclidean Voronoi UV seam dilation at 8K (`>= 96 px` at 8K -> `>= 24 px` at 2K)
     via `cv2.distanceTransformWithLabels` on island boundaries, smoothly feathering outer
     background into pure matched base skin so mipmapping never produces dark/white seam lines.
  4. Crisp Lanczos 4x supersampled downsample (`8192x8192` -> `2048x2048`) to PNG + audit JSON.
"""
import os
import gc
import hashlib
import io
import json
import struct
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

WS = Path(os.environ.get("COUTURE_WS", ".")).resolve()
STEP1_AUDIT = WS / "step1_legs_heels" / "step1-build-audit.json"
STEP3_VRM = Path(os.environ["SOURCE_VRM"]).resolve() if os.environ.get("SOURCE_VRM") else next(
    (p for p in [
        WS / "step3_skirt_final" / "step3_couture_final.vrm",
        WS / "step2_bodice_sleeves" / "step2_bodice_sleeves.vrm",
        WS / "output" / "master_nude_head.vrm",
    ] if p.exists()),
    WS / "step2_bodice_sleeves" / "step2_bodice_sleeves.vrm",
)
VENDOR_VRM = WS / "vendor" / "Body12_v3_pro.vrm"

TEX_DIR = WS / "step3_skirt_final" / "textures"
OUT_PNG = TEX_DIR / "body_skin_wuwa_2k.png"
OUT_META = TEX_DIR / "body_skin_meta.json"

RES_8K = 8192
RES_2K = 2048
BAND_H = 1024
DILATION_PX_2K = 24
DILATION_PX_8K = DILATION_PX_2K * (RES_8K // RES_2K)  # 96 px at 8K
FEATHER_PX_8K = 48  # smooth 12 px at 2K fade into neutral matched base skin beyond dilation


# ---------------------------------------------------------------------------
# Color & Math Utilities
# ---------------------------------------------------------------------------
def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * (c ** (1.0 / 2.4)) - 0.055)


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def gauss(x: np.ndarray, center: float, sigma: float) -> np.ndarray:
    d = (x - center) / sigma
    return np.exp(-0.5 * d * d, dtype=np.float32)


# ---------------------------------------------------------------------------
# Minimal glTF / VRM Binary Parser
# ---------------------------------------------------------------------------
def parse_vrm(path: Path):
    raw = path.read_bytes()
    magic, ver, total = struct.unpack_from("<III", raw, 0)
    assert magic == 0x46546C67 and ver == 2 and total == len(raw), f"Invalid GLB/VRM: {path}"
    jl, _ = struct.unpack_from("<II", raw, 12)
    doc = json.loads(raw[20 : 20 + jl].decode("utf-8"))
    bl, _ = struct.unpack_from("<II", raw, 20 + jl)
    buf = raw[28 + jl : 28 + jl + bl]
    return doc, buf


def read_accessor(doc: dict, buf: bytes, idx: int) -> np.ndarray:
    acc = doc["accessors"][idx]
    bv = doc["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    ctype = {
        5120: np.int8,
        5121: np.uint8,
        5122: np.int16,
        5123: np.uint16,
        5125: np.uint32,
        5126: np.float32,
    }[acc["componentType"]]
    k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[acc["type"]]
    stride = bv.get("byteStride", 0)
    itemsize = np.dtype(ctype).itemsize * k
    if stride and stride != itemsize:
        raw = np.frombuffer(buf, dtype=np.uint8, count=acc["count"] * stride, offset=off)
        arr = np.lib.stride_tricks.as_strided(raw, shape=(acc["count"], itemsize), strides=(stride, 1))
        arr = np.ascontiguousarray(arr).view(ctype).reshape(acc["count"], k)
    else:
        arr = np.frombuffer(buf, dtype=ctype, count=acc["count"] * k, offset=off).reshape(acc["count"], k)
    return arr.copy() if k > 1 else arr.ravel().copy()


def read_texture_rgb(doc: dict, buf: bytes, tex_idx: int) -> np.ndarray:
    src_idx = doc["textures"][tex_idx]["source"]
    img_info = doc["images"][src_idx]
    bv = doc["bufferViews"][img_info["bufferView"]]
    off = bv.get("byteOffset", 0)
    raw = buf[off : off + bv["byteLength"]]
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    return np.array(im, dtype=np.float64)


# ---------------------------------------------------------------------------
# STEP 1 — Exact Head Skin Tone & MToon Inspection
# ---------------------------------------------------------------------------
def inspect_head_skin(doc: dict, buf: bytes, lift_y: float) -> dict:
    head_mesh = next(m for m in doc["meshes"] if m.get("name") == "Head")
    face_prim = None
    face_mat = None
    face_mat_idx = None
    for pr in head_mesh["primitives"]:
        mi = pr.get("material")
        if mi is not None and "Face skin" in doc["materials"][mi].get("name", ""):
            face_prim = pr
            face_mat_idx = mi
            face_mat = doc["materials"][mi]
            break
    assert face_prim is not None, "Could not locate Head 'Face skin' primitive!"

    pbr = face_mat["pbrMetallicRoughness"]
    mtoon = face_mat["extensions"]["VRMC_materials_mtoon"]
    tex_idx = pbr["baseColorTexture"]["index"]
    face_tex = read_texture_rgb(doc, buf, tex_idx)
    fh, fw, _ = face_tex.shape

    fpos = read_accessor(doc, buf, face_prim["attributes"]["POSITION"]).astype(np.float64)
    fpos[:, 1] -= lift_y
    fnrm = read_accessor(doc, buf, face_prim["attributes"]["NORMAL"]).astype(np.float64)
    fuv = read_accessor(doc, buf, face_prim["attributes"]["TEXCOORD_0"]).astype(np.float64)

    u_px = np.round(np.clip(fuv[:, 0], 0.0, 1.0) * (fw - 1)).astype(int)
    v_px = np.round(np.clip(fuv[:, 1], 0.0, 1.0) * (fh - 1)).astype(int)
    vcol = face_tex[v_px, u_px]

    # Sample clean lit front cheek / jaw / mid-face skin (excluding under-chin baked shadow & dark hair/eye ink)
    clean_lit = (
        (fnrm[:, 2] > 0.45)
        & (fpos[:, 1] > 1.43)
        & (fpos[:, 1] < 1.58)
        & (vcol[:, 0] > 240.0)
        & (vcol[:, 1] > 195.0)
    )
    pure_mask = clean_lit & (vcol[:, 1] >= 205.0)
    blush_mask = clean_lit & (vcol[:, 1] < 205.0) & (vcol[:, 1] >= 180.0)

    # 5x5 patch median around every pure lit face vertex suppresses JPEG block noise
    patches = []
    for ui, vi in zip(u_px[pure_mask], v_px[pure_mask]):
        patch = face_tex[max(0, vi - 2) : min(fh, vi + 3), max(0, ui - 2) : min(fw, ui + 3)].reshape(-1, 3)
        patches.append(patch)
    all_patch = np.concatenate(patches, axis=0)
    all_patch = all_patch[(all_patch[:, 0] > 240.0) & (all_patch[:, 1] > 205.0)]

    clean_srgb_255 = np.median(all_patch, axis=0)
    clean_mean_255 = all_patch.mean(axis=0)
    blush_srgb_255 = np.median(vcol[blush_mask], axis=0) if blush_mask.any() else np.array([247.5, 200.5, 200.0])

    # Specific jaw/lower-cheek sample for audit transparency
    lower_cheek_m = (
        (fpos[:, 1] >= 1.435)
        & (fpos[:, 1] <= 1.460)
        & (np.abs(fpos[:, 0]) >= 0.020)
        & (np.abs(fpos[:, 0]) <= 0.050)
        & (fpos[:, 2] > 0.040)
    )
    lower_cheek_med = np.median(vcol[lower_cheek_m], axis=0)

    bcf = np.array(pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0]), dtype=np.float64)
    scf = np.array(mtoon.get("shadeColorFactor", [1.0, 1.0, 1.0]), dtype=np.float64)

    eff_lit_lin = srgb_to_linear(clean_srgb_255 / 255.0) * bcf[:3]
    eff_lit_srgb_255 = linear_to_srgb(eff_lit_lin) * 255.0
    eff_shd_lin = srgb_to_linear(clean_srgb_255 / 255.0) * scf
    eff_shd_srgb_255 = linear_to_srgb(eff_shd_lin) * 255.0

    return {
        "material_index": face_mat_idx,
        "material_name": face_mat["name"],
        "texture_size": [int(fw), int(fh)],
        "sampled_clean_cheek_jaw_srgb_255": [round(float(x), 2) for x in clean_srgb_255],
        "sampled_clean_cheek_jaw_mean_srgb_255": [round(float(x), 2) for x in clean_mean_255],
        "sampled_clean_cheek_jaw_hex": "#{:02X}{:02X}{:02X}".format(
            int(round(clean_srgb_255[0])), int(round(clean_srgb_255[1])), int(round(clean_srgb_255[2]))
        ),
        "sampled_lower_cheek_srgb_255": [round(float(x), 2) for x in lower_cheek_med],
        "sampled_face_blush_srgb_255": [round(float(x), 2) for x in blush_srgb_255],
        "sampled_pure_pixel_count": int(len(all_patch)),
        "effective_lit_linear": [round(float(x), 5) for x in eff_lit_lin],
        "effective_lit_srgb_255": [round(float(x), 2) for x in eff_lit_srgb_255],
        "effective_shade_linear": [round(float(x), 5) for x in eff_shd_lin],
        "effective_shade_srgb_255": [round(float(x), 2) for x in eff_shd_srgb_255],
        "head_pbr": {
            "baseColorFactor": [round(float(x), 6) for x in bcf],
        },
        "head_mtoon": {
            "shadeColorFactor": [round(float(x), 6) for x in scf],
            "shadingShiftFactor": round(float(mtoon.get("shadingShiftFactor", 0.0)), 6),
            "shadingToonyFactor": round(float(mtoon.get("shadingToonyFactor", 0.9)), 6),
            "giEqualizationFactor": round(float(mtoon.get("giEqualizationFactor", 0.9)), 6),
            "parametricRimColorFactor": [round(float(x), 6) for x in mtoon.get("parametricRimColorFactor", [0, 0, 0])],
            "parametricRimFresnelPowerFactor": round(float(mtoon.get("parametricRimFresnelPowerFactor", 1.0)), 6),
            "parametricRimLiftFactor": round(float(mtoon.get("parametricRimLiftFactor", 1.0)), 6),
            "rimLightingMixFactor": round(float(mtoon.get("rimLightingMixFactor", 0.0)), 6),
            "outlineWidthMode": mtoon.get("outlineWidthMode", "worldCoordinates"),
            "outlineWidthFactor": round(float(mtoon.get("outlineWidthFactor", 0.00036)), 6),
            "outlineColorFactor": [round(float(x), 6) for x in mtoon.get("outlineColorFactor", [0.19, 0.06, 0.07])],
            "outlineLightingMixFactor": round(float(mtoon.get("outlineLightingMixFactor", 0.12)), 6),
            "shadeMultiplyTexture_same_as_baseColorTexture": (
                mtoon.get("shadeMultiplyTexture", {}).get("index") == tex_idx
            ),
        },
    }


# ---------------------------------------------------------------------------
# UV Overlap & Symmetry Audit
# ---------------------------------------------------------------------------
def audit_body_uv(uv: np.ndarray, pos: np.ndarray, active_ix: np.ndarray) -> dict:
    S = 1024
    cnt = np.zeros((S, S), dtype=np.int32)
    xpos_m = np.zeros((S, S), dtype=np.uint8)
    xneg_m = np.zeros((S, S), dtype=np.uint8)
    u = uv[:, 0] * S
    v = uv[:, 1] * S
    for i0, i1, i2 in active_ix:
        x0, y0 = u[i0], v[i0]
        x1, y1 = u[i1], v[i1]
        x2, y2 = u[i2], v[i2]
        minx = max(0, int(np.floor(min(x0, x1, x2))))
        maxx = min(S - 1, int(np.ceil(max(x0, x1, x2))))
        miny = max(0, int(np.floor(min(y0, y1, y2))))
        maxy = min(S - 1, int(np.ceil(max(y0, y1, y2))))
        if maxx < minx or maxy < miny:
            continue
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-9:
            continue
        xs = np.arange(minx, maxx + 1, dtype=np.float64) + 0.5
        ys = np.arange(miny, maxy + 1, dtype=np.float64) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / denom
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / denom
        w2 = 1.0 - w0 - w1
        inside = (w0 >= 0.0) & (w1 >= 0.0) & (w2 >= 0.0)
        cnt[miny : maxy + 1, minx : maxx + 1][inside] += 1
        cx = (pos[i0, 0] + pos[i1, 0] + pos[i2, 0]) / 3.0
        if cx > 0.005:
            xpos_m[miny : maxy + 1, minx : maxx + 1][inside] = 1
        elif cx < -0.005:
            xneg_m[miny : maxy + 1, minx : maxx + 1][inside] = 1

    return {
        "audit_grid": S,
        "active_tris": int(len(active_ix)),
        "uv_min": [round(float(uv[:, 0].min()), 5), round(float(uv[:, 1].min()), 5)],
        "uv_max": [round(float(uv[:, 0].max()), 5), round(float(uv[:, 1].max()), 5)],
        "covered_px_1024": int((cnt > 0).sum()),
        "covered_ratio_active": round(float((cnt > 0).mean()), 4),
        "overlapping_px_1024": int((cnt > 1).sum()),
        "mirrored_lr_overlap_px_1024": int(((xpos_m > 0) & (xneg_m > 0)).sum()),
        "has_mirrored_or_overlapping_islands": bool((cnt > 1).sum() > 0 or ((xpos_m > 0) & (xneg_m > 0)).sum() > 0),
    }


# ---------------------------------------------------------------------------
# STEP 2 — Wuthering Waves Porcelain-Peach Anime Skin Shader (from 3D Anatomy)
# ---------------------------------------------------------------------------
def shade_wuwa_anime_skin(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    nx: np.ndarray,
    ny: np.ndarray,
    nz: np.ndarray,
    base_srgb: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Evaluate smooth, luminous Cantarella/Simulsys Wuthering Waves anime skin in sRGB [0..1]
    from exact barycentric-interpolated 3D `(x, y_unlifted, z_fwd)` & unit normal `(nx, ny, nz)`.

    All blush & recess transitions are soft Gaussians of 3%–9% warm coral-rose tint
    anchored to Head's exact cheek blush hue, with 100% pure matched jaw-skin on
    upper neck (`y >= 1.385`) so Head and Neck fuse invisibly.
    """
    ax = np.abs(x)
    # Normalize interpolated normal safely
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    nlen = np.maximum(nlen, 1e-6)
    nx = nx / nlen
    ny = ny / nlen
    nz = nz / nlen

    # Global upper-neck lock: 0.0 for y >= 1.385 (100% pure jaw-matched skin!), smoothly ramps to 1.0 by y <= 1.352
    neck_gate = smoothstep(1.385, 1.352, y)

    # Accumulators:
    #   blush  -> luminous translucent coral-rose subsurface warmth (matches Head cheek blush chromaticity!)
    #   recess -> delicate warm rose-peach anatomical hollow warmth (never brown or grey!)
    #   hi     -> silky porcelain-ivory anime highlight glow
    blush = np.zeros_like(x, dtype=np.float32)
    recess = np.zeros_like(x, dtype=np.float32)
    hi = np.zeros_like(x, dtype=np.float32)

    # ------------------------------------------------------------------
    # 1. Collarbone Hollows & Clavicle Highlight (y ~ 1.31..1.365, front)
    # ------------------------------------------------------------------
    front_chest = smoothstep(0.008, 0.030, z) * smoothstep(0.10, 0.48, nz)
    y_clav = 1.331 + 0.013 * smoothstep(0.015, 0.105, ax)
    lat_clav = smoothstep(0.016, 0.035, ax) * smoothstep(0.118, 0.088, ax)

    # Silky ivory highlight along the clavicle ridge
    clav_hi = (
        0.025
        * gauss(y, y_clav, 0.0058)
        * lat_clav
        * front_chest
        * smoothstep(0.05, 0.58, ny)
    )
    hi += clav_hi

    # Subtle warm rose-peach recess ABOVE clavicle (supraclavicular hollow) & BELOW clavicle
    supra_hollow = (
        0.044
        * gauss(y, y_clav + 0.0115, 0.0085)
        * smoothstep(0.026, 0.045, ax)
        * smoothstep(0.108, 0.082, ax)
        * front_chest
    )
    infra_hollow = (
        0.034
        * gauss(y, y_clav - 0.0115, 0.0095)
        * smoothstep(0.022, 0.040, ax)
        * smoothstep(0.110, 0.084, ax)
        * front_chest
    )
    # Tiny delicate suprasternal throat pit at center chest
    throat_pit = (
        0.036
        * gauss(ax, 0.0, 0.015)
        * gauss(y, 1.336, 0.0085)
        * front_chest
    )
    recess += supra_hollow + infra_hollow + throat_pit

    # ------------------------------------------------------------------
    # 2. Upper Bust Luminous Glow & Delicate Cleavage Warmth (y ~ 1.14..1.30)
    # ------------------------------------------------------------------
    # Silky pearl-ivory crest glow on upper bust domes (|x| ~ 0.045..0.095, y ~ 1.22..1.285, z > 0.07)
    bust_up_nrm = smoothstep(0.22, 0.74, ny * 0.65 + nz * 0.65)
    bust_crest_hi = (
        0.028
        * gauss(ax, 0.066, 0.031)
        * gauss(y, 1.254, 0.030)
        * smoothstep(0.065, 0.118, z)
        * smoothstep(0.016, 0.038, ax)
        * bust_up_nrm
    )
    hi += bust_crest_hi

    # Delicate warm rose-peach warmth tucked gently in the narrow center cleavage valley
    inward_slope = np.clip(-np.sign(x) * nx, 0.0, 1.0)
    cleavage_env = (
        gauss(ax, 0.0, 0.019)
        * gauss(y, 1.198, 0.046)
        * smoothstep(0.075, 0.128, z)
        * (0.68 + 0.32 * inward_slope)
    )
    recess += 0.048 * cleavage_env
    blush += 0.020 * cleavage_env

    # Whisper-soft lower/outer bust volume peach warmth (keeps cel shading plush at all angles)
    under_bust = (
        0.026
        * gauss(ax, 0.064, 0.038)
        * gauss(y, 1.162, 0.028)
        * smoothstep(0.085, 0.140, z)
        * smoothstep(0.15, -0.35, ny)
    )
    blush += under_bust

    # ------------------------------------------------------------------
    # 3. Bare Shoulder Deltoid Tips & Upper Back Shoulder Blades
    # ------------------------------------------------------------------
    deltoid_blush = (
        0.052
        * gauss(ax, 0.158, 0.032)
        * gauss(y, 1.308, 0.030)
        * smoothstep(0.110, 0.142, ax)
        * smoothstep(0.225, 0.175, ax)
    )
    blush += deltoid_blush

    # Subtle luminous top-shoulder sheen
    shoulder_hi = (
        0.018
        * gauss(ax, 0.132, 0.030)
        * gauss(y, 1.335, 0.018)
        * smoothstep(0.50, 0.85, ny)
    )
    hi += shoulder_hi

    # Upper back shoulder blades (scapulae) blush & soft spine trough warmth
    back_gate = smoothstep(-0.008, -0.026, z) * smoothstep(-0.15, -0.50, nz)
    scapula_blush = (
        0.036
        * gauss(ax, 0.068, 0.034)
        * gauss(y, 1.265, 0.042)
        * back_gate
    )
    spine_hollow = (
        0.028
        * gauss(ax, 0.0, 0.015)
        * smoothstep(1.04, 1.10, y)
        * smoothstep(1.33, 1.28, y)
        * back_gate
    )
    blush += scapula_blush
    recess += spine_hollow

    # ------------------------------------------------------------------
    # 4. Elbows, Forearms, Wrists, Knuckles & Fingertips (bone-aligned!)
    #    Elbow bone |x|=0.369, Wrist |x|=0.617, Knuckles |x|=0.690, Tips |x|=0.757..0.782
    # ------------------------------------------------------------------
    on_arm = smoothstep(0.16, 0.21, ax) * smoothstep(1.18, 1.23, y) * smoothstep(1.38, 1.34, y)

    # Classic soft warm coral-peach elbow blush (slightly stronger on outer-back elbow tip & inner crease)
    elbow_back = 0.65 + 0.35 * smoothstep(0.30, -0.35, nz)
    elbow_blush = 0.056 * gauss(ax, 0.369, 0.033) * elbow_back * on_arm
    blush += elbow_blush

    # Subtle wrist & knuckle peach warmth
    wrist_blush = 0.028 * gauss(ax, 0.617, 0.024) * on_arm
    knuckle_blush = 0.042 * gauss(ax, 0.688, 0.026) * on_arm
    blush += wrist_blush + knuckle_blush

    # Classic anime warm coral-pink fingertip + thumb-tip blush!
    finger_tips = smoothstep(0.706, 0.770, ax) * on_arm
    thumb_tips = (
        gauss(ax, 0.698, 0.022)
        * gauss(z, 0.055, 0.018)
        * smoothstep(0.028, 0.046, z)
        * on_arm
    )
    all_tips = np.maximum(finger_tips, thumb_tips)
    blush += 0.082 * all_tips

    # Gentle silky highlight along upper-front arm ridge
    arm_hi = (
        0.016
        * on_arm
        * smoothstep(0.60, 0.30, ax)
        * smoothstep(0.35, 0.80, ny * 0.75 + nz * 0.45)
    )
    hi += arm_hi

    # ------------------------------------------------------------------
    # 5. Bare Upper Thighs ("绝对领域"), OTK Lace-Cuff Blush & Knees
    #    OTK white lace cuff top = y 0.6549; mini-skirt hem = y 0.7354; Knee bone = y 0.5041
    # ------------------------------------------------------------------
    # Front-center thigh silky vertical pearl-ivory highlight (y ~ 0.65..0.82, z > 0.04)
    x_thigh_crest = 0.095 - 0.015 * smoothstep(0.65, 0.82, y)
    thigh_crest_shape = (
        gauss(ax, x_thigh_crest, 0.032)
        * smoothstep(0.635, 0.668, y)
        * smoothstep(0.855, 0.785, y)
        * smoothstep(0.040, 0.085, z)
        * smoothstep(0.30, 0.80, nz)
    )
    hi += 0.026 * thigh_crest_shape

    # Whisper-soft warm rose-peach snug blush right above the white OTK lace cuff (y ~ 0.653..0.678)
    # Extends gently down to ~0.635 under the cuff so leg bending never exposes an abrupt cutoff!
    otk_cuff_blush = (
        0.062
        * gauss(y, 0.660, 0.0155)
        * smoothstep(0.625, 0.648, y)
        * (1.0 - 0.25 * thigh_crest_shape)
    )
    blush += otk_cuff_blush

    # Subtle inner-thigh warm softness (tasteful volume, never dark)
    inner_thigh = (
        0.036
        * smoothstep(0.046, 0.008, ax)
        * smoothstep(0.630, 0.670, y)
        * smoothstep(0.870, 0.820, y)
    )
    blush += inner_thigh

    # Knees, shins & ankles/toes (for full-body masked triangles -> 100% seamless body texture)
    knee_blush = (
        0.060
        * gauss(y, 0.506, 0.036)
        * gauss(ax, 0.076, 0.045)
        * smoothstep(-0.01, 0.035, z)
    )
    knee_hi = (
        0.020
        * gauss(y, 0.514, 0.020)
        * gauss(ax, 0.076, 0.024)
        * smoothstep(0.55, 0.90, nz)
    )
    ankle_toe_blush = 0.052 * smoothstep(0.11, 0.03, y)
    blush += knee_blush + ankle_toe_blush
    hi += knee_hi

    # ------------------------------------------------------------------
    # Combine Layers Safely & Enforce Neck Protection + Tasteful Caps
    # ------------------------------------------------------------------
    blush = np.clip(blush, 0.0, 0.105) * neck_gate
    recess = np.clip(recess, 0.0, 0.065) * neck_gate
    hi = np.clip(hi, 0.0, 0.034) * neck_gate

    # Apply subtle coral-rose blush, warm rose-peach recess, & luminous porcelain-ivory highlight
    # Chromatic ratios match Head's own cheek blush (ΔR:ΔG:ΔB ≈ -0.14 : -0.95 : -0.78)!
    r = base_srgb[0] - 0.14 * blush - 0.34 * recess + 0.55 * hi
    g = base_srgb[1] - 0.95 * blush - 1.04 * recess + 1.15 * hi
    b = base_srgb[2] - 0.78 * blush - 0.86 * recess + 1.10 * hi

    return np.clip(r, 0.0, 1.0), np.clip(g, 0.0, 1.0), np.clip(b, 0.0, 1.0)


# ---------------------------------------------------------------------------
# Banded 8K Exact Barycentric Triangle Rasterizer
# ---------------------------------------------------------------------------
def rasterize_triangles_into_band(
    band_y0: int,
    band_y1: int,
    W: int,
    H: int,
    uv: np.ndarray,
    pos: np.ndarray,
    nrm: np.ndarray,
    tris: np.ndarray,
    px_map: np.ndarray,
    py_map: np.ndarray,
    pz_map: np.ndarray,
    nx_map: np.ndarray,
    ny_map: np.ndarray,
    nz_map: np.ndarray,
    cov_mask: np.ndarray,
):
    """Exact per-pixel barycentric rasterization of triangles intersecting [band_y0, band_y1)."""
    u = uv[:, 0] * W
    v = uv[:, 1] * H  # glTF standard: v=0 top row, v=1 bottom row

    # Pre-filter triangles touching this horizontal band
    t_v = v[tris]
    t_miny = np.floor(t_v.min(axis=1)).astype(np.int32)
    t_maxy = np.ceil(t_v.max(axis=1)).astype(np.int32)
    cand = np.where((t_maxy >= band_y0) & (t_miny < band_y1))[0]

    eps = -1.5e-4  # tiny overlap tolerance prevents 1-px cracks between adjacent UV triangles
    for ti in cand:
        i0, i1, i2 = int(tris[ti, 0]), int(tris[ti, 1]), int(tris[ti, 2])
        x0, y0 = u[i0], v[i0]
        x1, y1 = u[i1], v[i1]
        x2, y2 = u[i2], v[i2]

        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-8:
            continue
        inv_d = 1.0 / denom

        minx = max(0, int(np.floor(min(x0, x1, x2))))
        maxx = min(W - 1, int(np.ceil(max(x0, x1, x2))))
        miny = max(band_y0, int(np.floor(min(y0, y1, y2))))
        maxy = min(band_y1 - 1, int(np.ceil(max(y0, y1, y2))))
        if maxx < minx or maxy < miny:
            continue

        xs = np.arange(minx, maxx + 1, dtype=np.float32) + 0.5
        ys = np.arange(miny, maxy + 1, dtype=np.float32) + 0.5

        # Separable barycentric evaluation (fast & low memory)
        a0 = np.float32((y1 - y2) * inv_d)
        b0 = np.float32((x2 - x1) * inv_d)
        a1 = np.float32((y2 - y0) * inv_d)
        b1 = np.float32((x0 - x2) * inv_d)

        dx = xs[None, :] - np.float32(x2)
        dy = ys[:, None] - np.float32(y2)

        w0 = a0 * dx + b0 * dy
        w1 = a1 * dx + b1 * dy
        w2 = np.float32(1.0) - w0 - w1

        inside = (w0 >= eps) & (w1 >= eps) & (w2 >= eps)
        if not inside.any():
            continue

        r0, r1 = miny - band_y0, maxy - band_y0 + 1
        c0, c1 = minx, maxx + 1

        w0i = w0[inside]
        w1i = w1[inside]
        w2i = w2[inside]

        p0, p1, p2 = pos[i0], pos[i1], pos[i2]
        n0, n1, n2 = nrm[i0], nrm[i1], nrm[i2]

        px_map[r0:r1, c0:c1][inside] = w0i * p0[0] + w1i * p1[0] + w2i * p2[0]
        py_map[r0:r1, c0:c1][inside] = w0i * p0[1] + w1i * p1[1] + w2i * p2[1]
        pz_map[r0:r1, c0:c1][inside] = w0i * p0[2] + w1i * p1[2] + w2i * p2[2]

        nx_map[r0:r1, c0:c1][inside] = w0i * n0[0] + w1i * n1[0] + w2i * n2[0]
        ny_map[r0:r1, c0:c1][inside] = w0i * n0[1] + w1i * n1[1] + w2i * n2[1]
        nz_map[r0:r1, c0:c1][inside] = w0i * n0[2] + w1i * n1[2] + w2i * n2[2]

        cov_mask[r0:r1, c0:c1][inside] = 255


# ---------------------------------------------------------------------------
# Exact Euclidean Voronoi UV Seam Dilation at 8K
# ---------------------------------------------------------------------------
def dilate_uv_seams_voronoi(
    img_u8: np.ndarray,
    cov_u8: np.ndarray,
    base_rgb_u8: np.ndarray,
    dilation_px: int,
    feather_px: int,
) -> np.ndarray:
    """Pad UV island borders outward by exact nearest-border-pixel Voronoi fill (`dilation_px`),
    then smoothly feather outer background over `feather_px` into pure matched `base_rgb_u8`.
    Eliminates dark/white mipmap seam artifacts at every resolution while never bleeding across
    neighboring UV islands!
    """
    # Only the 1-px outer boundary of covered UV islands can be the nearest pixel to background
    kernel = np.ones((3, 3), dtype=np.uint8)
    eroded = cv2.erode(cov_u8, kernel, iterations=1)
    border = (cov_u8 > 0) & (eroded == 0)

    # Seed image for OpenCV distanceTransformWithLabels: 0 at border pixels, 255 elsewhere
    seed_inv = np.where(border, 0, 255).astype(np.uint8)
    dist, labels = cv2.distanceTransformWithLabels(
        seed_inv, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
    )

    # OpenCV assigns labels 1..N in row-major raster order of zero pixels in seed_inv
    border_ys, border_xs = np.where(border)
    n_border = len(border_ys)
    assert n_border > 0, "Empty UV border mask!"

    # Build 1-indexed RGB lookup table directly from the exact border pixels
    lut = np.empty((n_border + 1, 3), dtype=np.uint8)
    lut[0] = base_rgb_u8
    lut[1:] = img_u8[border_ys, border_xs]

    # Verify label index range matches OpenCV's row-major assignment
    max_lbl = int(labels.max())
    assert max_lbl == n_border, f"Voronoi label mismatch: max_lbl={max_lbl}, n_border={n_border}"

    # Apply Voronoi fill strictly to background pixels (cov_u8 == 0) in horizontal strips to stay low-RAM
    H = img_u8.shape[0]
    strip = 1024
    base_f = base_rgb_u8.astype(np.float32)
    for y0 in range(0, H, strip):
        y1 = min(H, y0 + strip)
        bg = cov_u8[y0:y1] == 0
        if not bg.any():
            continue
        lbl_s = labels[y0:y1][bg]
        d_s = dist[y0:y1][bg]
        nearest_rgb = lut[lbl_s].astype(np.float32)

        # Within [0 .. dilation_px]: 100% pure Voronoi seam bleed!
        # Beyond dilation_px .. dilation_px + feather_px: smooth cubic fade into pure base skin!
        t = np.clip((d_s - float(dilation_px)) / max(1.0, float(feather_px)), 0.0, 1.0)
        fade = t * t * (3.0 - 2.0 * t)
        blended = nearest_rgb * (1.0 - fade[:, None]) + base_f[None, :] * fade[:, None]
        img_u8[y0:y1][bg] = np.clip(np.round(blended), 0, 255).astype(np.uint8)

    del eroded, border, seed_inv, dist, labels, lut
    gc.collect()
    return img_u8


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    t0 = time.perf_counter()
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    # Read canonical ground_lift_m (+0.0705 m)
    lift_y = 0.0705
    if STEP1_AUDIT.exists():
        lift_y = float(json.loads(STEP1_AUDIT.read_text(encoding="utf-8")).get("ground_lift_m", 0.0705))

    print(f"[1/4] Parsing VRM & inspecting Head skin tone (ground_lift_m={lift_y:.5f})...")
    doc, buf = parse_vrm(STEP3_VRM)
    head_info = inspect_head_skin(doc, buf, lift_y)

    # Lock body base skin tone 1:1 to Head's sampled clean lit cheek/jaw sRGB!
    base_srgb_255 = np.array(head_info["sampled_clean_cheek_jaw_srgb_255"], dtype=np.float64)
    base_srgb_f32 = (base_srgb_255 / 255.0).astype(np.float32)
    base_rgb_u8 = np.clip(np.round(base_srgb_255), 0, 255).astype(np.uint8)
    print(
        f"  Head clean lit cheek/jaw sRGB: {head_info['sampled_clean_cheek_jaw_srgb_255']} "
        f"({head_info['sampled_clean_cheek_jaw_hex']}), face blush: {head_info['sampled_face_blush_srgb_255']}"
    )

    # Extract Body12_v3_Pro geometry
    body_mesh = next(m for m in doc["meshes"] if m.get("name") == "Body12_v3_Pro")
    body_prim = body_mesh["primitives"][0]
    bpos = read_accessor(doc, buf, body_prim["attributes"]["POSITION"]).astype(np.float32)
    bpos[:, 1] -= np.float32(lift_y)
    bnrm = read_accessor(doc, buf, body_prim["attributes"]["NORMAL"]).astype(np.float32)
    buv = read_accessor(doc, buf, body_prim["attributes"]["TEXCOORD_0"]).astype(np.float32)
    active_ix = read_accessor(doc, buf, body_prim["indices"]).reshape(-1, 3).astype(np.int32)

    uv_audit = audit_body_uv(buv, bpos, active_ix)
    print(
        f"  Body12_v3_Pro active tris={len(active_ix)}, overlap_px={uv_audit['overlapping_px_1024']}, "
        f"mirrored_lr_px={uv_audit['mirrored_lr_overlap_px_1024']}"
    )

    # Also load masked full-body triangles from vendor/Body12_v3_pro.vrm if present & UV-identical
    masked_ix = np.zeros((0, 3), dtype=np.int32)
    if VENDOR_VRM.exists():
        vdoc, vbuf = parse_vrm(VENDOR_VRM)
        vprim = vdoc["meshes"][0]["primitives"][0]
        vuv = read_accessor(vdoc, vbuf, vprim["attributes"]["TEXCOORD_0"]).astype(np.float32)
        if len(vuv) == len(buv) and float(np.max(np.abs(vuv - buv))) < 1e-6:
            vix = read_accessor(vdoc, vbuf, vprim["indices"]).reshape(-1, 3).astype(np.int32)
            active_set = {tuple(sorted((int(a), int(b), int(c)))) for a, b, c in active_ix}
            masked_list = [t for t in vix if tuple(sorted((int(t[0]), int(t[1]), int(t[2])))) not in active_set]
            if masked_list:
                masked_ix = np.array(masked_list, dtype=np.int32)
            print(f"  Loaded {len(masked_ix)} masked full-body triangles from vendor/Body12_v3_pro.vrm (UV diff = 0.0)")
        del vdoc, vbuf

    # ------------------------------------------------------------------
    # [2/4] Banded 8192x8192 Exact Barycentric Rasterization & Skin Shading
    # ------------------------------------------------------------------
    print(f"[2/4] Rasterizing & shading 8K ({RES_8K}x{RES_8K}) in {RES_8K // BAND_H} bands...")
    img_8k = np.empty((RES_8K, RES_8K, 3), dtype=np.uint8)
    img_8k[:, :] = base_rgb_u8
    cov_8k = np.zeros((RES_8K, RES_8K), dtype=np.uint8)

    # Pre-allocate reusable per-band geometry buffers (~210 MiB total)
    px_map = np.zeros((BAND_H, RES_8K), dtype=np.float32)
    py_map = np.zeros((BAND_H, RES_8K), dtype=np.float32)
    pz_map = np.zeros((BAND_H, RES_8K), dtype=np.float32)
    nx_map = np.zeros((BAND_H, RES_8K), dtype=np.float32)
    ny_map = np.zeros((BAND_H, RES_8K), dtype=np.float32)
    nz_map = np.zeros((BAND_H, RES_8K), dtype=np.float32)
    cov_band = np.zeros((BAND_H, RES_8K), dtype=np.uint8)

    # Deterministic sub-LSB triangular dither seed so 8K->2K Lanczos has zero 8-bit gradient banding
    rng = np.random.default_rng(20261222)

    for b_idx, y0 in enumerate(range(0, RES_8K, BAND_H)):
        y1 = y0 + BAND_H
        cov_band.fill(0)

        # Pass 1: masked full-body triangles (under-pass for 100% seamless future-proof coverage)
        if len(masked_ix) > 0:
            rasterize_triangles_into_band(
                y0, y1, RES_8K, RES_8K, buv, bpos, bnrm, masked_ix,
                px_map, py_map, pz_map, nx_map, ny_map, nz_map, cov_band,
            )
        # Pass 2: Step 3 active triangles ON TOP (authoritative!)
        rasterize_triangles_into_band(
            y0, y1, RES_8K, RES_8K, buv, bpos, bnrm, active_ix,
            px_map, py_map, pz_map, nx_map, ny_map, nz_map, cov_band,
        )

        m = cov_band > 0
        if m.any():
            r, g, b = shade_wuwa_anime_skin(
                px_map[m], py_map[m], pz_map[m],
                nx_map[m], ny_map[m], nz_map[m],
                base_srgb_f32,
            )
            # Sub-LSB triangular dither (±0.35/255) -> ultra-smooth 2K Lanczos gradients
            n_px = r.size
            dith = (rng.random(n_px, dtype=np.float32) - rng.random(n_px, dtype=np.float32)) * np.float32(0.35)
            band_rgb = img_8k[y0:y1]
            band_rgb[m, 0] = np.clip(np.round(r * np.float32(255.0) + dith), 0, 255).astype(np.uint8)
            band_rgb[m, 1] = np.clip(np.round(g * np.float32(255.0) + dith), 0, 255).astype(np.uint8)
            band_rgb[m, 2] = np.clip(np.round(b * np.float32(255.0) + dith), 0, 255).astype(np.uint8)
            cov_8k[y0:y1] = cov_band

        print(f"  Band {b_idx + 1}/{RES_8K // BAND_H} (rows {y0}..{y1}): covered={100.0 * m.mean():.1f}%")

    del px_map, py_map, pz_map, nx_map, ny_map, nz_map, cov_band
    gc.collect()

    # ------------------------------------------------------------------
    # [3/4] Exact Voronoi UV Seam Dilation at 8K (>= 96 px -> >= 24 px at 2K)
    # ------------------------------------------------------------------
    print(f"[3/4] Running exact Voronoi UV seam dilation ({DILATION_PX_8K} px @ 8K = {DILATION_PX_2K} px @ 2K)...")
    img_8k = dilate_uv_seams_voronoi(img_8k, cov_8k, base_rgb_u8, DILATION_PX_8K, FEATHER_PX_8K)
    total_cov_ratio = float((cov_8k > 0).mean())
    del cov_8k
    gc.collect()

    # ------------------------------------------------------------------
    # [4/4] Lanczos 8K -> 2K Supersampled Downsample & Regional Audit
    # ------------------------------------------------------------------
    print(f"[4/4] Lanczos downsampling {RES_8K}x{RES_8K} -> {RES_2K}x{RES_2K} and saving outputs...")
    im_2k = Image.fromarray(img_8k, mode="RGB").resize((RES_2K, RES_2K), Image.Resampling.LANCZOS)
    del img_8k
    gc.collect()

    im_2k.save(OUT_PNG, optimize=True)
    png_bytes = OUT_PNG.stat().st_size
    png_sha256 = hashlib.sha256(OUT_PNG.read_bytes()).hexdigest()

    # Measure final 2K texture values at key 3D body regions via UV lookup for audit!
    arr_2k = np.array(im_2k, dtype=np.float64)
    u2 = np.clip(np.round(buv[:, 0] * (RES_2K - 1)).astype(int), 0, RES_2K - 1)
    v2 = np.clip(np.round(buv[:, 1] * (RES_2K - 1)).astype(int), 0, RES_2K - 1)
    v2_col = arr_2k[v2, u2]

    def region_stats(mask):
        if not mask.any():
            return None
        c = v2_col[mask]
        return {
            "verts": int(mask.sum()),
            "median_srgb_255": [round(float(x), 1) for x in np.median(c, axis=0)],
            "mean_srgb_255": [round(float(x), 1) for x in c.mean(axis=0)],
            "min_srgb_255": [int(x) for x in c.min(axis=0)],
            "max_srgb_255": [int(x) for x in c.max(axis=0)],
        }

    ax = np.abs(bpos[:, 0])
    y = bpos[:, 1]
    z = bpos[:, 2]
    region_audit = {
        "upper_neck_seam (y > 1.385)": region_stats(y > 1.385),
        "clavicle_zone (y 1.32..1.35, z > 0.02)": region_stats((y >= 1.32) & (y <= 1.35) & (ax >= 0.025) & (ax <= 0.10) & (z > 0.02)),
        "upper_bust_crest (y 1.22..1.28, |x| 0.045..0.095, z > 0.07)": region_stats((y >= 1.22) & (y <= 1.28) & (ax >= 0.045) & (ax <= 0.095) & (z > 0.07)),
        "cleavage_valley (y 1.15..1.24, |x| < 0.022, z > 0.08)": region_stats((y >= 1.15) & (y <= 1.24) & (ax < 0.022) & (z > 0.08)),
        "shoulder_deltoid (|x| 0.14..0.18, y 1.27..1.34)": region_stats((ax >= 0.14) & (ax <= 0.18) & (y >= 1.27) & (y <= 1.34)),
        "elbow (|x| 0.35..0.39, y 1.26..1.34)": region_stats((ax >= 0.35) & (ax <= 0.39) & (y >= 1.26) & (y <= 1.34)),
        "fingertips (|x| > 0.755)": region_stats(ax > 0.755),
        "front_upper_thigh (y 0.68..0.76, z > 0.07)": region_stats((y >= 0.68) & (y <= 0.76) & (z > 0.07)),
        "otk_cuff_blush (y 0.653..0.675)": region_stats((y >= 0.653) & (y <= 0.675)),
    }

    hm = head_info["head_mtoon"]
    hp = head_info["head_pbr"]

    # Build authoritative body_skin_meta.json matching Head MToon 1.0 1:1
    meta = {
        "asset": "Couture_Body12_v3_Pro_Anime_Skin",
        "texture_path": str(OUT_PNG),
        "texture_size": [RES_2K, RES_2K],
        "supersample_source_size": [RES_8K, RES_8K],
        "downsample_filter": "LANCZOS",
        "seam_dilation_px_2k": DILATION_PX_2K,
        "seam_dilation_px_8k": DILATION_PX_8K,
        "seam_dilation_method": "exact_euclidean_voronoi_nearest_border_with_base_skin_feather",
        "png_bytes": png_bytes,
        "png_sha256": png_sha256,
        "source_vrm": str(STEP3_VRM),
        "ground_lift_m": lift_y,
        "uv_convention": "glTF_2.0_standard (u=col/W, v=row/H, origin=top-left)",
        "head_reference": head_info,
        "body_base_skin": {
            "srgb_255": [int(base_rgb_u8[0]), int(base_rgb_u8[1]), int(base_rgb_u8[2])],
            "srgb_norm": [round(float(x), 5) for x in base_srgb_f32],
            "hex": "#{:02X}{:02X}{:02X}".format(int(base_rgb_u8[0]), int(base_rgb_u8[1]), int(base_rgb_u8[2])),
            "linear_pre_factor": [round(float(x), 5) for x in srgb_to_linear(base_rgb_u8 / 255.0)],
            "delta_vs_head_clean_srgb_255": [
                round(float(base_rgb_u8[i] - head_info["sampled_clean_cheek_jaw_srgb_255"][i]), 3) for i in range(3)
            ],
        },
        "recommended_body_material_mtoon": {
            "material_name": "Body12_v3_Pro_Skin_MToon",
            "match_strategy": (
                "Exact 1:1 parity with Head 'MToon · Face skin lighting': bind body_skin_wuwa_2k.png "
                "to BOTH pbrMetallicRoughness.baseColorTexture AND VRMC_materials_mtoon.shadeMultiplyTexture "
                "(replacing old Skin_BaseColor_1k and Skin_ShadeColor_512), and apply the exact Head "
                "baseColorFactor, shadeColorFactor, shadingShiftFactor, shadingToonyFactor, "
                "giEqualizationFactor, rim, and outline parameters below so Head and Neck/Chest "
                "evaluate the identical MToon 1.0 shader equation with zero seam."
            ),
            "pbrMetallicRoughness": {
                "baseColorFactor": hp["baseColorFactor"],
                "metallicFactor": 0.0,
                "roughnessFactor": 0.9,
                "baseColorTexture_file": OUT_PNG.name,
            },
            "VRMC_materials_mtoon": {
                "specVersion": "1.0",
                "transparentWithZWrite": False,
                "renderQueueOffsetNumber": 0,
                "shadeColorFactor": hm["shadeColorFactor"],
                "shadeMultiplyTexture_file": OUT_PNG.name,
                "shadingShiftFactor": hm["shadingShiftFactor"],
                "shadingToonyFactor": hm["shadingToonyFactor"],
                "giEqualizationFactor": hm["giEqualizationFactor"],
                "parametricRimColorFactor": hm["parametricRimColorFactor"],
                "parametricRimFresnelPowerFactor": hm["parametricRimFresnelPowerFactor"],
                "parametricRimLiftFactor": hm["parametricRimLiftFactor"],
                "rimLightingMixFactor": hm["rimLightingMixFactor"],
                "outlineWidthMode": hm["outlineWidthMode"],
                "outlineWidthFactor": hm["outlineWidthFactor"],
                "outlineColorFactor": hm["outlineColorFactor"],
                "outlineLightingMixFactor": hm["outlineLightingMixFactor"],
            },
            "outline_multiply_note": (
                "Remove old Skin_ORM_Mask_1k from outlineWidthMultiplyTexture so neck/chest outline "
                "matches Head's 0.00036 1:1; OR if keeping Skin_ORM_Mask_1k to thin finger outlines "
                "(green~0.42 on hands, ~0.78 on chest/neck), set outlineWidthFactor to 0.00046 so "
                "chest/neck effective width = 0.00046 * 0.78 = 0.00036."
            ),
        },
        "uv_layout_audit": {
            **uv_audit,
            "masked_fullbody_tris_painted": int(len(masked_ix)),
            "total_tris_rasterized": int(len(active_ix) + len(masked_ix)),
            "total_uv_coverage_8k": round(total_cov_ratio, 4),
        },
        "painted_region_audit_2k": region_audit,
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }

    OUT_META.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"DONE in {meta['elapsed_seconds']:.2f}s!")
    print(f"  PNG : {OUT_PNG} ({png_bytes:,} B, sha256={png_sha256[:16]}...)")
    print(f"  META: {OUT_META}")
    print("  Regional 2K sRGB medians:")
    for k, v in region_audit.items():
        if v is not None:
            print(f"    {k:58s}: med={v['median_srgb_255']} (min={v['min_srgb_255']}, max={v['max_srgb_255']})")


if __name__ == "__main__":
    main()
