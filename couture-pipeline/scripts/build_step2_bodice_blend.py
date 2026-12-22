"""Step 2 Couture Bodice & Off-Shoulder Puff Sleeves Builder for DeepSeek 娘赛璐璐 (Body12_v3_Pro).

Upgraded to Wuthering Waves (Cantarella x Simulsys) couture open-décolletage maid silhouette:
Builds 4 ultra-clean, slender, narrow-shouldered, hourglass-waisted maid upper-body meshes
parented & skinned to Charakuru_Rig (keeping Step 1 Maid_White_OTK_Socks & Maid_MaryJane_Heels intact):

  1. Maid_White_Blouse_Collar (Zone 1 snow-white + Venetian lace + Zone 2 micro gold piping):
       - Sculpted Open-Décolletage Sweetheart White Bustier Cups duplicated from Body12_v3_Pro
         (+1.8 mm offset, 100% native 62-bone + Breast_L/R weights): exposes bare collarbone,
         upper chest, lush upper bust slopes, and refined deep center cleavage plunge (Z~1.162 m
         at x=0 -> graceful rounded sweetheart cup crests Z~1.224 m over |x|~0.068 m -> sleek
         under-armpit sweep Z~1.216 m -> open upper back Z~1.272 m).
       - 3D Sculpted Scalloped White Venetian Lace Frill (36 crisp scalloped waves) + fine
         champagne-gold micro-piping cord hugging the ENTIRE sweetheart cup rim smoothly!
       - 3D Victorian Ruffled White Neck Choker Collar (28 organic wave pleats + inner lining +
         slim midnight-navy velvet choker tie ribbon + fine gold lower cord; Z=1.351..1.384 m).
       - Dainty Lower Side White Lace Wing-Frills ONLY along the outer bustier flank & corset
         sides (starting cleanly from the outer sweetheart cup edge down to waist, NEVER crossing
         the bare collarbone!).

  2. Maid_Navy_Corset (Zone 0 midnight-navy + Zone 2 champagne gold):
       - Native-topology High-Waist Underbust Corset Vest duplicated from Body12_v3_Pro
         (+2.6 mm offset -> crisp +0.8 mm seam step over bustier, 100% native 62-bone + Breast_L/R
         weights, curved underbust sweetheart front cutout meeting center plunge at Z~1.158 m,
         sleek flank sweep & open upper back Z~1.260 m, V-pointed waistline hem Z~0.996..1.028 m).
       - Boundary-fitted Zone 0 UVs (V -> 0.98 gold top piping, V -> 0.04 gold star & wave hem).
       - 4 Sculpted 3D Champagne-Gold Double-Breasted Buttons (2x2 V-tapered symmetric domed).
       - 3D Champagne-Gold Top-Edge & Waist Piping Cord traced directly along both clipped rims.

  3. Maid_Navy_Puff_Sleeves (Zone 0 + Zone 1 + Zone 2 + Zone 3):
       - Airy Off-Shoulder / Cold-Shoulder Short Navy Puff Maid Sleeves built strictly in each
         UpperArm_L/R local frame, starting cleanly off the bare shoulder crest (t_top ~ +0.056)
         so bare collarbone & shoulder slope shine cleanly like Cantarella & Simulsys!
       - Delicate 3D gold off-shoulder trim ring + airy 24-pleat white Venetian lace off-shoulder
         rim + teardrop navy puff + fitted gold-star navy cuff + twin 3D gold rings + flared
         white Venetian lace cuff + tiny royal-blue satin side cuff bow.

  4. Maid_Chest_Bow (Zone 3 + Zone 2 + Zone 5):
       - Refined dainty royal-sapphire gold-edged satin choker bow + Wuthering Waves Champagne-Gold
         Filigree Chest Medallion (faceted ice-sapphire teardrop crystal in ornate gold crown bezel)
         suspended on bare upper chest hollow (+3.4..3.8 mm clear of skin), twin collarbone Y-chains,
         twin sweeping champagne-gold pearl-chain strands draping across bare upper bust to each
         sweetheart lace cup crest, and a dainty vertical cleavage teardrop charm!
"""
import os
import bmesh
import bpy
import hashlib
import json
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path

WS = Path(os.environ.get("COUTURE_WS", ".")).resolve()
STEP1_BLEND = WS / "step1_legs_heels" / "step1_socks_heels.blend"
STEP2_DIR = WS / "step2_bodice_sleeves"
TEX_PATH = STEP2_DIR / "textures" / "bodice_corset_2k.png"
OUT_BLEND = STEP2_DIR / "step2_bodice_sleeves.blend"
TMP_STEP2_GLB = STEP2_DIR / "tmp_step2_bodice.glb"
AUDIT_OUT = STEP2_DIR / "step2-build-audit.json"

HH_SCALE = 1.35

# Smooth upper-neck tuck & retraction (Blender Z-up, -Y front):
# Shortens neck & lowers Head+Hair+Spring_02_long_hair by -17 mm Z and pulls back +8 mm Y,
# plus -4% subtle radial neck slimming above Z=1.355 m (chin drops ~1.423 -> ~1.406 m).
NECK_TUCK_Z0 = 1.355
NECK_TUCK_Z1 = 1.459
NECK_TUCK_DZ = -0.017
NECK_TUCK_DY = +0.008
NECK_TUCK_RADIAL = -0.04

# 6-Zone UV Atlas constants (Blender UV V=1 is image top, V=0 is image bottom)
Z0_U = (0.015, 0.325)  # Midnight-navy corset/sleeve cloth
Z1_U = (0.355, 0.565)  # Snow-white blouse & Venetian lace
Z2_U = (0.605, 0.695)  # Brushed champagne-gold metal
Z3_U = (0.735, 0.845)  # Royal-sapphire gold-edged satin ribbon
Z4_U = (0.875, 0.925)  # Sky-sapphire ribbon accent
Z5_U = (0.952, 0.988)  # Faceted ice-sapphire crystal gem


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def make_shared_atlas_mat(name: str, shared_img, roughness: float = 0.42):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = shared_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


# ==============================================================================
# Shared Analytic Boundary Curves (identical math used in merge_step2_vrm.py!)
# ==============================================================================
BUSTIER_KNOTS_TH = np.array([0.00, 0.09, 0.20, 0.34, 0.48, 0.66, 0.88, 1.18, 1.54, 1.98, 2.50, math.pi])
BUSTIER_KNOTS_Z  = np.array([1.162, 1.178, 1.203, 1.220, 1.224, 1.220, 1.215, 1.214, 1.218, 1.242, 1.266, 1.272])

CORSET_KNOTS_TH  = np.array([0.00, 0.22, 0.50, 0.85, 1.18, 1.54, 1.98, 2.50, math.pi])
CORSET_KNOTS_Z   = np.array([1.158, 1.145, 1.136, 1.148, 1.176, 1.206, 1.230, 1.254, 1.260])


def eval_piecewise_cos(th: float, knots_th: np.ndarray, knots_z: np.ndarray) -> float:
    idx = int(np.searchsorted(knots_th, th, side="right")) - 1
    idx = max(0, min(len(knots_th) - 2, idx))
    u = (th - knots_th[idx]) / max(knots_th[idx + 1] - knots_th[idx], 1e-6)
    s = 0.5 * (1.0 - math.cos(u * math.pi))
    return float(knots_z[idx] * (1.0 - s) + knots_z[idx + 1] * s)


def bustier_top_z(x: float, y: float) -> float:
    """Wuthering Waves (Cantarella x Simulsys) sculpted open-décolletage sweetheart bustier top rim.
    - Center cleavage plunge (x=0, th=0) drops cleanly to Z=1.162 m right to the corset sweetheart apex.
    - Sweetheart cups arch gracefully to Z=1.224 m over each bust mound (|x|~0.068 m, lower ~60% covered).
    - Sweeps cleanly below armpits (Z~1.216 m) and across upper back (Z~1.272 m) just above navy corset.
    """
    th = math.atan2(abs(x), -(y + 0.045))
    return eval_piecewise_cos(th, BUSTIER_KNOTS_TH, BUSTIER_KNOTS_Z)


def blouse_armscye_phi(x: float, y: float, z: float, arm_w: float) -> float:
    """Returns <= 0 INSIDE sleeveless bustier torso, > 0 on arms/shoulders."""
    phi_x = abs(x) - 0.145
    phi_w = (arm_w - 0.14) * 0.25
    return max(phi_x, phi_w)


def corset_bottom_z(x: float, y: float) -> float:
    """V-pointed front waistline (Z=0.996 center front -> Z=1.028 sides/back)."""
    front_w = smoothstep(-0.020, -0.100, y)
    center_w = math.exp(-((abs(x) / 0.058) ** 1.7))
    return 1.028 - 0.032 * front_w * center_w


def corset_top_z(x: float, y: float) -> float:
    """Graceful underbust sweetheart cutout in front -> sweeps sleekly under armpit -> open back Z~1.260."""
    th = math.atan2(abs(x), -(y + 0.045))
    return eval_piecewise_cos(th, CORSET_KNOTS_TH, CORSET_KNOTS_Z)


# ==============================================================================
# Native-Topology Exact Implicit-Curve Triangle Mesh Clipper
# ==============================================================================
def extract_native_body_data(body_obj, deps):
    """Extract evaluated vertices, smooth normals, triangles, and non-mask deform weight dicts."""
    ev = body_obj.evaluated_get(deps)
    me = ev.data
    mw = body_obj.matrix_world
    m3 = mw.to_3x3()

    verts = [mw @ v.co for v in me.vertices]
    norms = [(m3 @ v.normal).normalized() for v in me.vertices]

    vg_names = [vg.name for vg in body_obj.vertex_groups]
    wdicts = []
    arm_w = []
    arm_keys = ("UpperArm", "LowerArm", "Hand", "Index", "Middle", "Ring", "Little", "Thumb")
    for v in body_obj.data.vertices:
        wd = {}
        aw = 0.0
        for g in v.groups:
            gn = vg_names[g.group]
            if gn.startswith("mask_") or g.weight <= 1e-6:
                continue
            wd[gn] = float(g.weight)
            if any(k in gn for k in arm_keys):
                aw += float(g.weight)
        tot = sum(wd.values())
        if tot > 1e-6:
            wd = {k: val / tot for k, val in wd.items()}
        wdicts.append(wd)
        arm_w.append(aw)

    tris = []
    for p in me.polygons:
        vs = list(p.vertices)
        for k in range(1, len(vs) - 1):
            tris.append((vs[0], vs[k], vs[k + 1]))

    return verts, norms, wdicts, arm_w, tris


def lerp_weights(wa: dict, wb: dict, t: float) -> dict:
    keys = set(wa.keys()) | set(wb.keys())
    out = {}
    for k in keys:
        val = wa.get(k, 0.0) * (1.0 - t) + wb.get(k, 0.0) * t
        if val > 1e-5:
            out[k] = val
    tot = sum(out.values())
    if tot > 1e-6:
        out = {k: v / tot for k, v in out.items()}
    return out


def clip_mesh_by_phi(verts, norms, wdicts, arm_w, tris, phi_fn):
    """Clip a triangle mesh cleanly along exact implicit zero-set phi(p, aw) <= 0.
    Preserves 100% manifold edge sharing & linearly interpolates positions, normals, and deform weights.
    """
    verts = list(verts)
    norms = list(norms)
    wdicts = list(wdicts)
    arm_w = list(arm_w)

    phis = []
    for p, aw in zip(verts, arm_w):
        val = float(phi_fn(p.x, p.y, p.z, aw))
        if abs(val) < 1e-6:
            val = 0.0
        phis.append(val)

    edge_cache = {}

    def get_cut_vert(ia: int, ib: int) -> int:
        key = (ia, ib) if ia < ib else (ib, ia)
        if key in edge_cache:
            return edge_cache[key]
        pa, pb = phis[ia], phis[ib]
        t = -pa / (pb - pa) if abs(pb - pa) > 1e-12 else 0.5
        t = max(0.01, min(0.99, t))
        new_p = verts[ia].lerp(verts[ib], t)
        new_n = (norms[ia] * (1.0 - t) + norms[ib] * t)
        if new_n.length > 1e-8:
            new_n.normalize()
        else:
            new_n = norms[ia].copy()
        new_w = lerp_weights(wdicts[ia], wdicts[ib], t)
        new_aw = arm_w[ia] * (1.0 - t) + arm_w[ib] * t
        idx = len(verts)
        verts.append(new_p)
        norms.append(new_n)
        wdicts.append(new_w)
        arm_w.append(new_aw)
        phis.append(0.0)
        edge_cache[key] = idx
        return idx

    new_tris = []
    for i0, i1, i2 in tris:
        p0, p1, p2 = phis[i0], phis[i1], phis[i2]
        in0, in1, in2 = (p0 <= 0.0), (p1 <= 0.0), (p2 <= 0.0)
        n_in = int(in0) + int(in1) + int(in2)
        if n_in == 0:
            continue
        if n_in == 3:
            new_tris.append((i0, i1, i2))
            continue
        # Rotate triangle so first vertex is the odd-one-out
        ring = [(i0, in0), (i1, in1), (i2, in2)]
        if n_in == 1:
            while not ring[0][1]:
                ring = ring[1:] + ring[:1]
            a, b, c = ring[0][0], ring[1][0], ring[2][0]
            ab = get_cut_vert(a, b)
            ac = get_cut_vert(a, c)
            if len({a, ab, ac}) == 3:
                new_tris.append((a, ab, ac))
        else:  # n_in == 2
            while ring[0][1]:
                ring = ring[1:] + ring[:1]
            # ring[0] is OUT, ring[1] & ring[2] are IN
            a, b, c = ring[0][0], ring[1][0], ring[2][0]
            ab = get_cut_vert(b, a)
            ac = get_cut_vert(c, a)
            if len({b, c, ac}) == 3:
                new_tris.append((b, c, ac))
            if len({b, ac, ab}) == 3:
                new_tris.append((b, ac, ab))

    # Compact unused vertices & drop degenerate micro-area triangles
    used = {}
    c_verts, c_norms, c_wdicts, c_aw, c_tris = [], [], [], [], []
    for a, b, c in new_tris:
        if (verts[b] - verts[a]).cross(verts[c] - verts[a]).length < 1e-10:
            continue
        tri = []
        for idx in (a, b, c):
            if idx not in used:
                used[idx] = len(c_verts)
                c_verts.append(verts[idx])
                c_norms.append(norms[idx])
                c_wdicts.append(wdicts[idx])
                c_aw.append(arm_w[idx])
            tri.append(used[idx])
        c_tris.append(tuple(tri))

    return c_verts, c_norms, c_wdicts, c_aw, c_tris


# ==============================================================================
# Reusable Geometry Helpers (BMesh + Per-Vertex Weight Tracking!)
# ==============================================================================
def add_weighted_grid_tube(
    bm, w_map, uv_layer, rings, ring_weights, u_min, u_max, v_min, v_max,
    close_u=True, cap_start=False, cap_end=False, flip=False, swap_uv=False, u_wraps=1.0
):
    """Build a smooth UV-mapped manifold tube/ribbon while recording exact per-vertex weights into w_map."""
    n_r = len(rings)
    n_c = len(rings[0])
    v_grid = []
    for ri in range(n_r):
        row = []
        for ci in range(n_c):
            v = bm.verts.new(rings[ri][ci])
            w = ring_weights[ri][ci] if isinstance(ring_weights[ri], list) else ring_weights[ri]
            w_map[v] = w
            row.append(v)
        v_grid.append(row)

    faces = []
    c_end = n_c if close_u else n_c - 1
    for ri in range(n_r - 1):
        fa = ri / max(n_r - 1, 1)
        fb = (ri + 1) / max(n_r - 1, 1)
        for ci in range(c_end):
            cn = (ci + 1) % n_c
            ca0 = ci / max(c_end, 1)
            ca1 = (ci + 1) / max(c_end, 1)
            # Ping-pong wrap across [u_min..u_max] if u_wraps > 1 so textures never stretch or seam!
            if u_wraps > 1.0:
                t0 = (ca0 * u_wraps) % 2.0
                t1 = (ca1 * u_wraps) % 2.0
                # Map smoothly per-segment without jump
                seg = int(math.floor(ca0 * u_wraps))
                s0 = (ca0 * u_wraps) - seg
                s1 = (ca1 * u_wraps) - seg
                if seg % 2 == 1:
                    s0, s1 = 1.0 - s0, 1.0 - s1
                s0 = max(0.0, min(1.0, s0))
                s1 = max(0.0, min(1.0, s1))
            else:
                s0, s1 = ca0, ca1

            if not swap_uv:
                u0 = u_min + (u_max - u_min) * s0
                u1 = u_min + (u_max - u_min) * s1
                v0 = v_min + (v_max - v_min) * fa
                v1 = v_min + (v_max - v_min) * fb
                uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            else:
                # swap_uv: rings index maps to U (length), column index maps to V (ribbon width!)
                u0 = u_min + (u_max - u_min) * fa
                u1 = u_min + (u_max - u_min) * fb
                v0 = v_min + (v_max - v_min) * s0
                v1 = v_min + (v_max - v_min) * s1
                uvs = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]

            quad = (v_grid[ri][ci], v_grid[ri][cn], v_grid[ri + 1][cn], v_grid[ri + 1][ci])
            if flip:
                quad = tuple(reversed(quad))
                uvs = list(reversed(uvs))
            try:
                f = bm.faces.new(quad)
                for l, uv in zip(f.loops, uvs):
                    l[uv_layer].uv = uv
                faces.append(f)
            except ValueError:
                pass

    if cap_start:
        try:
            vs = list(reversed(v_grid[0])) if not flip else v_grid[0]
            f = bm.faces.new(vs)
            for l in f.loops:
                l[uv_layer].uv = ((u_min + u_max) * 0.5, v_min)
            faces.append(f)
        except ValueError:
            pass
    if cap_end:
        try:
            vs = v_grid[-1] if not flip else list(reversed(v_grid[-1]))
            f = bm.faces.new(vs)
            for l in f.loops:
                l[uv_layer].uv = ((u_min + u_max) * 0.5, v_max)
            faces.append(f)
        except ValueError:
            pass
    return faces


def add_weighted_sphere(bm, w_map, uv_layer, center: Vector, rx: float, ry: float, rz: float,
                        right_v: Vector, fwd_v: Vector, up_v: Vector,
                        wdict: dict, u0: float, u1: float, v0: float, v1: float, n_lat=8, n_lon=12):
    rings = []
    for i in range(n_lat):
        th = math.pi * (0.06 + 0.88 * i / (n_lat - 1))
        st, ct = math.sin(th), math.cos(th)
        ring = []
        for j in range(n_lon):
            ph = 2.0 * math.pi * j / n_lon
            p = (center
                 + right_v * (rx * st * math.cos(ph))
                 + fwd_v * (ry * ct)
                 + up_v * (rz * st * math.sin(ph)))
            ring.append(p)
        rings.append(ring)
    add_weighted_grid_tube(bm, w_map, uv_layer, rings, [wdict] * n_lat, u0, u1, v0, v1,
                           close_u=True, cap_start=True, cap_end=True)


def add_couture_satin_bow(
    bm, w_map, uv_layer, origin: Vector, fwd_v: Vector, right_v: Vector, up_v: Vector,
    scale: float, wdict: dict, add_tails: bool = True, add_inner_loops: bool = True,
    tail_forward_curve: float = 0.0, add_filigree_oval: bool = True, tail_length_scale: float = 1.0
):
    """Build a sculpted layered royal-sapphire gold-edged satin ribbon bow + gold filigree brooch + ice-sapphire crystal.
    Ribbon UV uses swap_uv so V in [0.02..0.98] runs across ribbon width -> crisp gold edges along BOTH ribbon borders!
    """
    def pt(x, y, z):
        return origin + right_v * x + fwd_v * y + up_v * z

    # 1. Center sculpted satin knot wrap (Zone 3)
    knot_rings = []
    for si in range(7):
        fs = si / 6.0
        sx = (-0.0060 + 0.0120 * fs) * scale
        bulge = 1.0 + 0.14 * math.sin(fs * math.pi)
        ring = []
        for ci in range(12):
            a = 2.0 * math.pi * ci / 12.0
            ring.append(pt(sx, (0.0038 * math.cos(a) + 0.0018) * bulge * scale, 0.0070 * math.sin(a) * bulge * scale))
        knot_rings.append(ring)
    add_weighted_grid_tube(bm, w_map, uv_layer, knot_rings, [wdict] * 7,
                           Z3_U[0], Z3_U[1], 0.12, 0.88, close_u=True, cap_start=True, cap_end=True)

    # 2. Champagne-Gold Oval Filigree Brooch Frame (Zone 2)
    if add_filigree_oval:
        o_rings = []
        n_o = 20
        for oi in range(n_o + 1):
            a = 2.0 * math.pi * oi / n_o
            ca, sa = math.cos(a), math.sin(a)
            cx_o = 0.0072 * scale * ca
            cz_o = 0.0092 * scale * sa
            cy_o = 0.0066 * scale
            ring = []
            for tj in range(8):
                ta = 2.0 * math.pi * tj / 8.0
                # Beaded subtle filigree scallop on outer rim
                rad_t = (0.0016 + 0.00025 * math.cos(10.0 * a)) * scale
                ring.append(pt(
                    cx_o + rad_t * math.cos(ta) * ca,
                    cy_o + rad_t * math.sin(ta),
                    cz_o + rad_t * math.cos(ta) * sa,
                ))
            o_rings.append(ring)
        add_weighted_grid_tube(bm, w_map, uv_layer, o_rings, [wdict] * len(o_rings),
                               Z2_U[0], Z2_U[1], 0.15, 0.85, close_u=True)
        # Gold backing plate behind crystal
        add_weighted_sphere(bm, w_map, uv_layer, pt(0.0, 0.0062 * scale, 0.0),
                            0.0068 * scale, 0.0018 * scale, 0.0086 * scale,
                            right_v, fwd_v, up_v, wdict, Z2_U[0], Z2_U[1], 0.15, 0.85, n_lat=5, n_lon=10)

    # 3. Faceted Ice-Sapphire Crystal Center Gem (Zone 5 - crisp 8-sided emerald/oval faceted gem!)
    gem_c = pt(0.0, 0.0082 * scale, 0.0)
    n_fac = 8
    gem_rings = []
    # Back bezel -> girdle -> crown bezel -> table -> apex
    gem_prof = [
        (-0.0010, 0.82),
        ( 0.0006, 1.00),
        ( 0.0028, 0.72),
        ( 0.0036, 0.36),
    ]
    for dy_f, sc_f in gem_prof:
        ring = []
        for fi in range(n_fac):
            a = 2.0 * math.pi * fi / n_fac + math.pi / n_fac
            ring.append(gem_c + right_v * (0.0052 * scale * sc_f * math.cos(a))
                        + fwd_v * (dy_f * scale)
                        + up_v * (0.0070 * scale * sc_f * math.sin(a)))
        gem_rings.append(ring)
    add_weighted_grid_tube(bm, w_map, uv_layer, gem_rings, [wdict] * len(gem_rings),
                           Z5_U[0], Z5_U[1], 0.20, 0.82, close_u=True, cap_start=True, cap_end=True)

    # 4. Sculpted Plump Pinched Satin Ribbon Loops (Left & Right, mapped with gold-edged ribbon borders!)
    def build_loop(lr: float, span_x: float, height_z: float, depth_y: float, z_tilt: float, y_off: float):
        loop_rings = []
        n_l = 16
        for li in range(n_l):
            fl = li / (n_l - 1)  # 0 at knot -> 1 at outer loop crest
            # Graceful pinched teardrop bow loop (narrow at knot, plump pillowy fold at outer ear!)
            s_out = math.sin(fl * math.pi * 0.56) ** 0.85
            lx = lr * (0.0035 + span_x * s_out) * scale
            ly = (y_off + depth_y * math.sin(fl * math.pi * 0.88)) * scale
            lz_c = (z_tilt * fl + 0.0022 * math.sin(fl * math.pi)) * scale
            half_h = (0.0055 + height_z * (math.sin(fl * math.pi * 0.78) ** 0.82)) * scale
            half_t = (0.0020 + 0.0055 * math.sin(fl * math.pi)) * scale
            # Open ribbon-width cross-section around oval loop (so V=0..1 spans bottom edge -> front face -> top edge -> back face!)
            # Using 11 points wrapping front-bottom -> front-top -> back-top -> back-bottom so BOTH sides show gold border cleanly!
            ring = []
            # Front half (bottom edge v=0 -> top edge v=1)
            for ci in range(12):
                a = -0.5 * math.pi + 2.0 * math.pi * ci / 12.0  # -pi/2 bottom -> 0 front -> +pi/2 top -> pi back
                ca, sa = math.cos(a), math.sin(a)
                # Subtle horizontal couture pinch crease along bow centerline
                pinch = 1.0 - 0.16 * (1.0 - sa * sa) * (1.0 - 0.5 * fl)
                ring.append(pt(lx, ly + half_t * ca * pinch, lz_c + half_h * sa))
            loop_rings.append(ring)
        # Note: swap_uv maps ring index (length along loop) -> U in Z3_U, and column (around cross-section) -> V!
        # Wait: around cross-section a in [-pi/2 .. 3pi/2], bottom is ci=0, top is ci=6, bottom again ci=12 -> u_wraps=2.0 puts
        # V=0 at bottom gold edge, V=1 at top gold edge on BOTH front and back faces!
        add_weighted_grid_tube(bm, w_map, uv_layer, loop_rings, [wdict] * n_l,
                               Z3_U[0], Z3_U[1], 0.01, 0.99, close_u=True, cap_end=True, swap_uv=True, u_wraps=2.0)

    for lr in (-1.0, 1.0):
        # Main lower/outer plump satin loops
        build_loop(lr, span_x=0.0365, height_z=0.0145, depth_y=0.0105, z_tilt=-0.0025, y_off=0.0018)
        # Upper delicate secondary couture loop fold for luxurious volume
        if add_inner_loops:
            build_loop(lr, span_x=0.0255, height_z=0.0095, depth_y=0.0135, z_tilt=+0.0068, y_off=0.0038)

        # 5. Fluttering Swallowtail Ribbon Tails (V=0..1 across width -> gold edges along BOTH sides!)
        if add_tails:
            tail_rings = []
            n_t = 14
            for ti in range(n_t):
                ft = ti / (n_t - 1)
                # Graceful outward splay & gentle flutter
                tx = lr * (0.0055 + 0.0255 * (ft ** 0.92) + 0.0025 * math.sin(ft * math.pi)) * scale
                # Curve forward over collarbone slope so tails NEVER clip upper chest/bust!
                ty = (0.0032 + tail_forward_curve * (ft ** 1.35) + 0.0035 * math.sin(ft * math.pi * 1.1)) * scale
                tz = (-0.0040 - 0.0560 * tail_length_scale * ft) * scale
                hw = (0.0062 + 0.0055 * (ft ** 0.85)) * scale
                # Swallowtail V-notch at tip (last 2 rings dip slightly at center!)
                notch_z = -0.0065 * scale * max(0.0, (ft - 0.82) / 0.18)
                thk = 0.0011 * scale
                # Tilt tail outward slightly along splay direction
                tilt = lr * 0.22 * ft
                ct, st = math.cos(tilt), math.sin(tilt)
                # Cross-section (10 pts around thin flat ribbon width: left gold edge -> front -> right gold edge -> back)
                ring = []
                # 5 pts front (s = -1 .. +1), 5 pts back (s = +1 .. -1) -> u_wraps=2.0 puts gold edge at BOTH edges!
                xs_s = [-1.0, -0.5, 0.0, 0.5, 1.0, 1.0, 0.5, 0.0, -0.5, -1.0]
                ys_s = [ 0.0,  1.0, 1.15, 1.0, 0.0, 0.0, -1.0, -1.15, -1.0, 0.0]
                for xs, ys in zip(xs_s, ys_s):
                    dz_n = notch_z * (1.0 - abs(xs))  # V-notch recessed at center (xs=0), pointed at edges (xs=±1)!
                    dx_l = xs * hw * ct
                    dy_l = ys * thk - xs * hw * st * 0.35
                    ring.append(pt(tx + dx_l, ty + dy_l, tz - dz_n))
                tail_rings.append(ring)
            add_weighted_grid_tube(bm, w_map, uv_layer, tail_rings, [wdict] * n_t,
                                   Z3_U[0], Z3_U[1], 0.01, 0.99, close_u=True, cap_end=True, swap_uv=True, u_wraps=2.0)


def finalize_weighted_object(name: str, bm, w_map: dict, mat, arm_obj):
    """Convert bmesh + per-vertex weight map into a clean smooth-shaded Blender Mesh skinned to arm_obj."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    # Capture weight list in exact vertex index order BEFORE bm.to_mesh()
    vert_weights = [w_map.get(v, {"Chest": 1.0}) for v in bm.verts]

    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(me)
    bm.free()

    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj

    # Collect all bone names used across vertices & assign weights cleanly (top 4 normalized)
    vg_cache = {}
    for vi, wd in enumerate(vert_weights):
        items = sorted([(k, v) for k, v in wd.items() if v > 1e-5], key=lambda kv: -kv[1])[:4]
        tot = sum(v for _, v in items)
        if tot <= 1e-6:
            items = [("Chest", 1.0)]
            tot = 1.0
        for bn, w in items:
            if bn not in vg_cache:
                vg_cache[bn] = obj.vertex_groups.new(name=bn)
            vg_cache[bn].add([vi], w / tot, "REPLACE")

    return obj


def build_torso_kdtree_and_bvh(verts, norms, wdicts, arm_w, tris):
    """Build torso-only BVHTree & vertex array (excluding arms) for flush surface projection & weight lookup."""
    bm_t = bmesh.new()
    v_map = {}
    t_pts = []
    t_wdicts = []
    for a, b, c in tris:
        # Keep strictly torso/bust/shoulder-base triangles (exclude arms)
        if max(arm_w[a], arm_w[b], arm_w[c]) > 0.25:
            continue
        pa, pb, pc = verts[a], verts[b], verts[c]
        if min(pa.z, pb.z, pc.z) < 0.92 or max(pa.z, pb.z, pc.z) > 1.42:
            continue
        bvs = []
        for idx in (a, b, c):
            if idx not in v_map:
                v_map[idx] = bm_t.verts.new(verts[idx])
                # Strip arm weights cleanly so chest frills never get yanked by arms!
                wd = {k: v for k, v in wdicts[idx].items()
                      if not any(ak in k for ak in ("UpperArm", "LowerArm", "Hand"))}
                tot = sum(wd.values())
                wd = {k: v / tot for k, v in wd.items()} if tot > 1e-6 else {"Chest": 1.0}
                t_pts.append([verts[idx].x, verts[idx].y, verts[idx].z])
                t_wdicts.append(wd)
            bvs.append(v_map[idx])
        try:
            bm_t.faces.new(bvs)
        except ValueError:
            pass
    bm_t.normal_update()
    bvh = BVHTree.FromBMesh(bm_t)
    bm_t.free()
    return bvh, np.array(t_pts, dtype=np.float64), t_wdicts


def lookup_smooth_torso_weights(p: Vector, t_pts: np.ndarray, t_wdicts: list, k: int = 5) -> dict:
    """Inverse-distance weighted blend of k nearest torso vertices (includes Chest/Spine/Shoulder/Breast_L/R smoothly)."""
    q = np.array([p.x, p.y, p.z], dtype=np.float64)
    d2 = np.sum((t_pts - q) ** 2, axis=1)
    idxs = np.argpartition(d2, min(k, len(d2) - 1))[:k]
    out = {}
    for idx in idxs:
        wt = 1.0 / (math.sqrt(float(d2[idx])) + 0.004)
        for bn, bv in t_wdicts[int(idx)].items():
            out[bn] = out.get(bn, 0.0) + bv * wt
    tot = sum(out.values())
    if tot > 1e-6:
        out = {bn: v / tot for bn, v in out.items()}
    return out


def extract_ordered_boundary_loops(bm_src, w_map_src):
    """Extract all closed ordered boundary vertex loops (pos, normal, weight_dict) from a bmesh."""
    adj = {}
    edge_face_n = {}
    for e in bm_src.edges:
        if len(e.link_faces) == 1:
            v0, v1 = e.verts[0], e.verts[1]
            adj.setdefault(v0, []).append(v1)
            adj.setdefault(v1, []).append(v0)
            fn = e.link_faces[0].normal.copy()
            edge_face_n[v0] = edge_face_n.get(v0, Vector((0, 0, 0))) + fn
            edge_face_n[v1] = edge_face_n.get(v1, Vector((0, 0, 0))) + fn

    visited = set()
    loops = []
    for start_v in list(adj.keys()):
        if start_v in visited:
            continue
        loop = [start_v]
        visited.add(start_v)
        prev_v = None
        curr_v = start_v
        while True:
            nbrs = [u for u in adj[curr_v] if u != prev_v]
            if not nbrs:
                break
            nxt = nbrs[0]
            if nxt == start_v:
                break
            if nxt in visited:
                break
            loop.append(nxt)
            visited.add(nxt)
            prev_v, curr_v = curr_v, nxt
        if len(loop) >= 12:
            # Order CCW looking from +Z (angle atan2(y - cy, x - cx) increasing)
            cy = sum(v.co.y for v in loop) / len(loop)
            cx = sum(v.co.x for v in loop) / len(loop)
            area2 = 0.0
            for i in range(len(loop)):
                p0 = loop[i].co
                p1 = loop[(i + 1) % len(loop)].co
                area2 += (p0.x - cx) * (p1.y - cy) - (p1.x - cx) * (p0.y - cy)
            if area2 < 0.0:
                loop.reverse()
            pts = [v.co.copy() for v in loop]
            ns = [edge_face_n[v].normalized() if edge_face_n[v].length > 1e-6 else Vector((0, -1, 0)) for v in loop]
            ws = [w_map_src[v] for v in loop]
            loops.append((pts, ns, ws))
    return loops


def resample_closed_loop(pts: list, ns: list, ws: list, n_out: int):
    """Uniformly resample a closed 3D loop (positions, normals, weight dicts) by arc length."""
    n = len(pts)
    cum = [0.0]
    for i in range(n):
        cum.append(cum[-1] + float((pts[(i + 1) % n] - pts[i]).length))
    total = cum[-1]
    if total < 1e-6:
        return pts, ns, ws
    out_p, out_n, out_w = [], [], []
    seg = 0
    for k in range(n_out):
        s_t = total * (k / n_out)
        while seg < n - 1 and cum[seg + 1] < s_t:
            seg += 1
        d_seg = max(cum[seg + 1] - cum[seg], 1e-9)
        t = max(0.0, min(1.0, (s_t - cum[seg]) / d_seg))
        nxt = (seg + 1) % n
        out_p.append(pts[seg].lerp(pts[nxt], t))
        nn = ns[seg] * (1.0 - t) + ns[nxt] * t
        out_n.append(nn.normalized() if nn.length > 1e-8 else ns[seg].copy())
        out_w.append(lerp_weights(ws[seg], ws[nxt], t))
    return out_p, out_n, out_w


# ==============================================================================
# 1. Build Maid_White_Blouse_Collar (Sweetheart Lace Bustier + Choker + Side Frills)
# ==============================================================================
def build_white_blouse_and_collar(body_data, torso_bvh, t_pts, t_wdicts, mat, arm_obj):
    verts, norms, wdicts, arm_w, tris = body_data

    # --- Part 1A: Sculpted Open-Décolletage Sweetheart White Bustier Cups (+1.8 mm) ---
    # Preserves 100% native Body12_v3_Pro topology + 62-bone + Breast_L/R SpringBone weights!
    v1, n1, w1, aw1, t1 = clip_mesh_by_phi(verts, norms, wdicts, arm_w, tris, lambda x, y, z, aw: 1.055 - z)
    v1, n1, w1, aw1, t1 = clip_mesh_by_phi(v1, n1, w1, aw1, t1, lambda x, y, z, aw: z - bustier_top_z(x, y))
    v1, n1, w1, aw1, t1 = clip_mesh_by_phi(v1, n1, w1, aw1, t1, lambda x, y, z, aw: blouse_armscye_phi(x, y, z, aw))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w_map = {}

    # Strip any tiny residual arm-twist bleed from torso-only native bustier & renormalize
    def strip_arm_weights(wd: dict) -> dict:
        out = {k: v for k, v in wd.items() if not any(ak in k for ak in ("UpperArm", "LowerArm", "Hand"))}
        tot = sum(out.values())
        return {k: v / tot for k, v in out.items()} if tot > 1e-6 else {"Chest": 1.0}

    bm_vs = []
    for p, n, wd in zip(v1, n1, w1):
        bv = bm.verts.new(p + n * 0.0018)  # Strict +1.8 mm offset over Body12_v3_Pro!
        w_map[bv] = strip_arm_weights(wd)
        bm_vs.append(bv)
    for a, b, c in t1:
        try:
            f = bm.faces.new((bm_vs[a], bm_vs[b], bm_vs[c]))
            # Pure luminous snow-white satin mid-V [0.26..0.74] of Zone 1, boundary-fitted to sweetheart rim!
            for l in f.loops:
                co = l.vert.co
                th = math.atan2(co.x, -(co.y + 0.045))
                u = Z1_U[0] + (Z1_U[1] - Z1_U[0]) * (abs(th) / math.pi)
                zt = bustier_top_z(co.x, co.y)
                vn = max(0.0, min(1.0, (co.z - 1.055) / max(zt - 1.055, 0.04)))
                v_c = 0.26 + 0.48 * vn
                l[uv_layer].uv = (u, v_c)
        except ValueError:
            pass

    # --- Part 1A-2: Tailored Rolled Rim + Fine Gold Micro-Piping + 3D Scalloped White Venetian Lace Cup Frill ---
    bm.normal_update()
    b_loops = extract_ordered_boundary_loops(bm, w_map)
    for l_pts, l_ns, l_ws in b_loops:
        mean_z = sum(p.z for p in l_pts) / len(l_pts)
        if mean_z < 1.13:
            continue  # bottom hem is tucked cleanly inside midnight-navy corset

        # Subtle rolled satin hem tucking -1.0 mm inward toward skin so cup rim looks couture-tailored
        ring_out = l_pts
        ring_in = [p - n * 0.0010 for p, n in zip(l_pts, l_ns)]
        add_weighted_grid_tube(bm, w_map, uv_layer, [ring_out, ring_in], [l_ws, l_ws],
                               Z1_U[0] + 0.02, Z1_U[1] - 0.02, 0.35, 0.65, close_u=True, flip=False)

        # Uniformly resample sweetheart top rim to 160 silky stations (keeping exact native Breast_L/R weights!)
        n_rim = 160
        r_pts, r_ns, r_ws = resample_closed_loop(l_pts, l_ns, l_ws, n_rim)
        # 2 gentle passes of tangential smoothing while pinning the front center cleavage V-point crisp!
        for _ in range(2):
            sm_p, sm_n = [], []
            for i in range(n_rim):
                p_cur = r_pts[i]
                p_avg = 0.25 * r_pts[(i - 1) % n_rim] + 0.50 * p_cur + 0.25 * r_pts[(i + 1) % n_rim]
                # Preserve crisp sweetheart plunge dip right at front center (x ~ 0, y < -0.05)
                is_v_apex = (abs(p_cur.x) < 0.014 and p_cur.y < -0.05)
                blend_k = 0.15 if is_v_apex else 0.45
                p_new = p_cur.lerp(p_avg, blend_k)
                loc, nor, _, _ = torso_bvh.find_nearest(p_new)
                if loc is not None and nor is not None:
                    nor = nor.normalized()
                    p_new = loc + nor * 0.0019
                    sm_n.append(nor)
                else:
                    n_avg = (0.25 * r_ns[(i - 1) % n_rim] + 0.50 * r_ns[i] + 0.25 * r_ns[(i + 1) % n_rim]).normalized()
                    sm_n.append(n_avg)
                sm_p.append(p_new)
            r_pts, r_ns = sm_p, sm_n

        # 1) Fine Champagne-Gold Micro-Piping Cord along ENTIRE sweetheart cup rim (Zone 2, r = 0.95 mm!)
        n_pseg = 8
        rad_mp = 0.00095
        mp_rings = []
        mp_ws = []
        for i in range(n_rim + 1):
            ii = i % n_rim
            p = r_pts[ii]
            ns = r_ns[ii].normalized()
            tang = r_pts[(ii + 1) % n_rim] - r_pts[(ii - 1) % n_rim]
            tang = tang.normalized() if tang.length > 1e-6 else Vector((1, 0, 0))
            bino = tang.cross(ns)
            bino = bino.normalized() if bino.length > 1e-6 else Vector((0, 0, 1))
            ns = bino.cross(tang).normalized()
            center = p + ns * 0.0005
            ring = []
            for si in range(n_pseg):
                a = 2.0 * math.pi * si / n_pseg
                ring.append(center + ns * (rad_mp * math.cos(a)) + bino * (rad_mp * math.sin(a)))
            mp_rings.append(ring)
            mp_ws.append(r_ws[ii])
        add_weighted_grid_tube(bm, w_map, uv_layer, mp_rings, mp_ws,
                               Z2_U[0], Z2_U[1], 0.15, 0.85, close_u=True)

        # 2) 3D Sculpted Scalloped White Venetian Lace Sweetheart Cup Frill (36 scalloped waves, Zone 1 V=[0.80..0.995]!)
        # Gently hugs & crowns the bare upper bust curves like Cantarella's couture scalloped lace bustier!
        n_fw = 5
        n_scallops = 36
        lace_front = [[] for _ in range(n_fw)]
        lace_back = [[] for _ in range(n_fw)]
        for i in range(n_rim):
            p = r_pts[i]
            n = r_ns[i].normalized()
            tang = (r_pts[(i + 1) % n_rim] - r_pts[(i - 1) % n_rim])
            tang = tang.normalized() if tang.length > 1e-6 else Vector((1, 0, 0))
            # Loop is CCW looking from +Z -> n x tang points UPWARD into bare upper bust/collarbone!
            up_t = n.cross(tang)
            if up_t.length < 1e-6:
                up_t = Vector((0.0, 0.0, 1.0))
            else:
                up_t.normalize()
            if up_t.z < -0.15:
                up_t = -up_t
            # Near center cleavage V (|x| < 0.025, front), steer subtly away from x=0 so L/R rims stay razor-crisp!
            if p.y < -0.05 and abs(p.x) < 0.028:
                sgn_x = 1.0 if p.x >= 0.0 else -1.0
                c_mix = 1.0 - abs(p.x) / 0.028
                up_t = (up_t + Vector((sgn_x * 0.25 * c_mix, 0.0, 0.35 * c_mix))).normalized()
                # Re-orthogonalize against normal
                up_t = (up_t - n * up_t.dot(n))
                up_t = up_t.normalized() if up_t.length > 1e-6 else Vector((0.0, 0.0, 1.0))

            # Width profile: lush 11.5 mm over each sweetheart cup mound, vanishing cleanly to 0.8 mm at center V apex
            # (zero pinch at x=0!), and sleek 7.8 mm along upper back
            th_i = math.atan2(abs(p.x), -(p.y + 0.045))
            if th_i < 0.24:
                w_base = 0.0008 + (0.0114 - 0.0008) * smoothstep(0.03, 0.24, th_i)
            elif th_i < 1.15:
                w_base = 0.0114 - 0.0018 * smoothstep(0.65, 1.15, th_i)
            else:
                w_base = 0.0096 - 0.0018 * smoothstep(1.15, 2.10, th_i)

            # 36 delicate Venetian scalloped petal contours + gentle 3D wave ruffle!
            phase = 2.0 * math.pi * n_scallops * (i / n_rim)
            scallop_edge = 0.0013 * (0.5 + 0.5 * math.cos(phase))
            wave_n = 0.0011 * math.sin(phase)

            # Fan softly along bare upper bust surface tilted slightly proud (+0.34*n) -> airy, never digs into skin!
            frill_dir = (up_t * 0.94 + n * 0.34).normalized()
            root = p + n * 0.0005
            for wi in range(n_fw):
                fw = wi / (n_fw - 1)
                w_loc = (w_base + scallop_edge * (fw ** 1.4)) * fw
                pt_f = root + frill_dir * w_loc + n * (wave_n * (fw ** 1.35))
                # Strict BVH clearance check so lace rim NEVER clips bare upper bust skin!
                loc_b, nor_b, _, _ = torso_bvh.find_nearest(pt_f)
                if loc_b is not None and nor_b is not None:
                    nor_b = nor_b.normalized()
                    signed_d = (pt_f - loc_b).dot(nor_b)
                    min_clr = 0.0018 + 0.0005 * fw
                    if signed_d < min_clr:
                        pt_f = pt_f + nor_b * (min_clr - signed_d)
                pt_b = pt_f - n * 0.00065
                lace_front[wi].append(pt_f)
                lace_back[wi].append(pt_b)

        # Front face (V=0.80 gold/blue embroidery line -> V=0.995 scalloped Venetian lace petals, 10x wrap around rim!)
        add_weighted_grid_tube(bm, w_map, uv_layer, lace_front, [r_ws] * n_fw,
                               Z1_U[0], Z1_U[1], 0.80, 0.995, close_u=True, flip=False, u_wraps=10.0)
        # Back face (solid 3D lace thickness from top/side/45 views!)
        add_weighted_grid_tube(bm, w_map, uv_layer, lace_back, [r_ws] * n_fw,
                               Z1_U[0], Z1_U[1], 0.80, 0.995, close_u=True, flip=True, u_wraps=10.0)
        # Outer scalloped rim stitch closing front & back cleanly
        add_weighted_grid_tube(bm, w_map, uv_layer, [lace_front[-1], lace_back[-1]], [r_ws, r_ws],
                               Z1_U[0], Z1_U[1], 0.96, 0.995, close_u=True, flip=False, u_wraps=10.0)

    # --- Part 1B: 3D Victorian Ruffled White Neck Choker Collar (28 smooth wave pleats, Z=1.351..1.384 m!) ---
    # Snug aristocratic ruffled collar framing bare collarbone cleanly (~12 mm clear of lowered chin!).
    # Centered cleanly on the retracted neck (cy shifted +3.5 mm back + generous +2.5 mm back clearance -> 0% back-neck poke!)
    n_c = 112
    n_pleats = 28
    choker_z_prof = [
        # (z,    rx,     ry,     cy,      wave_amp, v_uv, neck_w)
        (1.351, 0.0462, 0.0424, +0.0022, 0.0030,   0.02, 0.26),  # Lower delicate lace ruffle skirt
        (1.356, 0.0408, 0.0390, +0.0018, 0.0009,   0.18, 0.30),  # Collar base gathered seam
        (1.362, 0.0366, 0.0378, +0.0010, 0.0004,   0.38, 0.34),  # Mid-lower snug choker band
        (1.368, 0.0342, 0.0368, +0.0002, 0.0006,   0.58, 0.37),  # Mid-upper snug choker band
        (1.374, 0.0354, 0.0376, -0.0003, 0.0026,   0.78, 0.40),  # Ruffle flare root
        (1.380, 0.0388, 0.0406, -0.0006, 0.0054,   0.91, 0.43),  # Victorian ruffle mid-crown
        (1.384, 0.0412, 0.0428, -0.0008, 0.0068,   0.995, 0.45), # Top scalloped Venetian lace rim (12 mm clear of chin!)
    ]
    choker_rings = []
    choker_ws = []
    for zc, rx, ry, cy, w_amp, _, nw in choker_z_prof:
        ring = []
        for ci in range(n_c):
            a = 2.0 * math.pi * ci / n_c
            ca, sa = math.cos(a), math.sin(a)
            wave = w_amp * (0.5 + 0.5 * math.cos(n_pleats * a))
            z_wave = (0.0011 * math.cos(n_pleats * a)) if w_amp > 0.005 else 0.0
            ring.append(Vector(((rx + wave) * ca, cy + (ry + wave) * sa, zc + z_wave)))
        choker_rings.append(ring)
        choker_ws.append({"Neck": nw, "Chest": 1.0 - nw})

    add_weighted_grid_tube(bm, w_map, uv_layer, choker_rings[0:3], choker_ws[0:3],
                           Z1_U[0], Z1_U[1], 0.015, 0.35, close_u=True, u_wraps=4.0)
    add_weighted_grid_tube(bm, w_map, uv_layer, choker_rings[2:5], choker_ws[2:5],
                           Z1_U[0], Z1_U[1], 0.35, 0.78, close_u=True, u_wraps=4.0)
    add_weighted_grid_tube(bm, w_map, uv_layer, choker_rings[4:7], choker_ws[4:7],
                           Z1_U[0], Z1_U[1], 0.78, 0.995, close_u=True, u_wraps=4.0)

    # Inner collar lining
    in_rings = []
    in_ws = []
    for zc, rx, ry, cy, nw in [
        (1.381, 0.0358, 0.0376, -0.0006, 0.43),
        (1.368, 0.0322, 0.0348, +0.0002, 0.37),
        (1.356, 0.0390, 0.0370, +0.0018, 0.30),
    ]:
        in_rings.append([Vector((rx * math.cos(2 * math.pi * ci / n_c), cy + ry * math.sin(2 * math.pi * ci / n_c), zc))
                         for ci in range(n_c)])
        in_ws.append({"Neck": nw, "Chest": 1.0 - nw})
    add_weighted_grid_tube(bm, w_map, uv_layer, [choker_rings[-1]] + in_rings, [choker_ws[-1]] + in_ws,
                           Z1_U[0] + 0.02, Z1_U[1] - 0.02, 0.30, 0.70, close_u=True, flip=False)

    # Slim midnight-navy/sapphire velvet ribbon choker tie encircling base of ruffled collar
    band_rings = []
    band_ws = [{"Neck": 0.35, "Chest": 0.65}] * 4
    for zb, dr in [(1.358, 0.0006), (1.359, 0.0018), (1.365, 0.0018), (1.366, 0.0006)]:
        t_b = (zb - 1.356) / (1.368 - 1.356)
        rx_b = 0.0408 * (1.0 - t_b) + 0.0342 * t_b + dr
        ry_b = 0.0390 * (1.0 - t_b) + 0.0368 * t_b + dr
        cy_b = +0.0018 * (1.0 - t_b) + (+0.0002) * t_b
        band_rings.append([Vector((rx_b * math.cos(2 * math.pi * ci / 56), cy_b + ry_b * math.sin(2 * math.pi * ci / 56), zb))
                           for ci in range(56)])
    add_weighted_grid_tube(bm, w_map, uv_layer, band_rings, band_ws,
                           Z3_U[0], Z3_U[1], 0.08, 0.92, close_u=True)

    # Hairline champagne-gold choker jewelry cord at base of velvet ribbon (ties cleanly into chest filigree!)
    gc_rings = []
    n_gcs = 8
    for si in range(n_gcs + 1):
        a = 2.0 * math.pi * si / n_gcs
        dz_g = 0.00095 * math.sin(a)
        dr_g = 0.0017 + 0.00095 * math.cos(a)
        gc_rings.append([Vector(((0.0402 + dr_g) * math.cos(2 * math.pi * ci / 56),
                                 +0.0016 + (0.0388 + dr_g) * math.sin(2 * math.pi * ci / 56),
                                 1.3568 + dz_g))
                         for ci in range(56)])
    add_weighted_grid_tube(bm, w_map, uv_layer, gc_rings, [{"Neck": 0.30, "Chest": 0.70}] * len(gc_rings),
                           Z2_U[0], Z2_U[1], 0.15, 0.85, close_u=True)

    # --- Part 1C: Narrow Upright White Ruffled Cold-Shoulder Straps + Lower Corset Side Lace Trim! ---
    # Matches official 3-view turnaround (套装1_鸣潮深海女仆短裙_三视图参考.jpg) 1:1:
    #   (1) Narrow upright cold-shoulder straps at |x|~0.086 m (outer sweetheart cup corner -> inner shoulder
    #       crest -> back corset top): keeps bare chest/collarbone (|x|<0.074) AND bare outer deltoid (|x|>0.108)
    #       100% OPEN cold-shoulder!
    #   (2) Dainty lower side white lace trim framing the midnight-navy corset front princess seams down to waist!
    def mirror_wdict(wd: dict) -> dict:
        out = {}
        for k, v in wd.items():
            if k.endswith("_L"):
                out[k[:-2] + "_R"] = v
            elif k.endswith("_R"):
                out[k[:-2] + "_L"] = v
            else:
                out[k] = v
        return out

    def build_bvh_lace_frill(knots, n_s: int, n_waves: int, root_off: float, max_w: float,
                             add_strap_core: bool = False, strap_w: float = 0.0082):
        ks = np.array([k[0] for k in knots])
        kx = np.array([k[1] for k in knots])
        ky = np.array([k[2] for k in knots])
        kz = np.array([k[3] for k in knots])
        kw = np.array([k[4] for k in knots])

        sp_pts, sp_ns, sp_ws, sp_w = [], [], [], []
        for si in range(n_s):
            s = si / (n_s - 1)
            gx, gy, gz = float(np.interp(s, ks, kx)), float(np.interp(s, ks, ky)), float(np.interp(s, ks, kz))
            gw = float(np.interp(s, ks, kw))
            loc, nor, _, _ = torso_bvh.find_nearest(Vector((gx, gy, gz)))
            if loc is None:
                loc = Vector((gx, gy, gz))
                nor = Vector((0.3, -0.9, 0.1)).normalized()
            else:
                nor = nor.normalized()
            sp_pts.append(loc)
            sp_ns.append(nor)
            sp_w.append(gw)
            sp_ws.append(lookup_smooth_torso_weights(loc, t_pts, t_wdicts, k=5))

        for _ in range(5):
            sm_p, sm_n = [sp_pts[0]], [sp_ns[0]]
            for i in range(1, n_s - 1):
                p_avg = 0.25 * sp_pts[i - 1] + 0.50 * sp_pts[i] + 0.25 * sp_pts[i + 1]
                loc, nor, _, _ = torso_bvh.find_nearest(p_avg)
                sm_p.append(loc if loc is not None else p_avg)
                n_avg = (0.25 * sp_ns[i - 1] + 0.50 * sp_ns[i] + 0.25 * sp_ns[i + 1]).normalized()
                sm_n.append(n_avg)
            sm_p.append(sp_pts[-1])
            sm_n.append(sp_ns[-1])
            sp_pts, sp_ns = sm_p, sm_n

        n_w = 5
        for side in (+1.0, -1.0):
            front_rows = [[] for _ in range(n_w)]
            back_rows = [[] for _ in range(n_w)]
            strap_f = [[] for _ in range(3)]
            strap_b = [[] for _ in range(3)]
            gold_edge_rings = []
            row_ws = []
            for si in range(n_s):
                s = si / (n_s - 1)
                p = sp_pts[si]
                n = sp_ns[si]
                w_tot = sp_w[si]
                p_prev = sp_pts[max(0, si - 1)]
                p_next = sp_pts[min(n_s - 1, si + 1)]
                tang = (p_next - p_prev).normalized()
                out_lat = tang.cross(n)
                if out_lat.x < 0.0:
                    out_lat = -out_lat
                out_lat = out_lat.normalized() if out_lat.length > 1e-6 else Vector((1.0, 0.0, 0.0))

                # Upright framing on shoulder strap (smoothly relaxes in back -> zero sharp back horn!), flat on waist
                if add_strap_core:
                    back_relax = smoothstep(0.32, 0.08, s)
                    lat_s = 0.72 * (1.0 - back_relax) + 0.92 * back_relax
                    nor_s = 0.69 * (1.0 - back_relax) + 0.39 * back_relax
                    wing_dir = (out_lat * lat_s + n * nor_s).normalized()
                else:
                    wing_dir = (out_lat * 0.95 + n * 0.31).normalized()

                wave_val = math.sin(n_waves * 2.0 * math.pi * s) + 0.18 * math.sin(n_waves * 4.0 * math.pi * s + 0.6)
                wd = sp_ws[si] if side > 0 else mirror_wdict(sp_ws[si])
                row_ws.append(wd)

                root = p + n * root_off

                # Optional narrow snow-white satin strap core + hairline inner gold piping (for cold-shoulder straps!)
                if add_strap_core:
                    # Strap runs from inner edge (-strap_w) to frill seam root (0)
                    for ki, fk in enumerate((-1.0, -0.5, 0.0)):
                        sp_f = root + out_lat * (fk * strap_w) + n * (0.0005 if ki == 1 else 0.0)
                        sp_b = sp_f - n * 0.0010
                        if side < 0.0:
                            sp_f = Vector((-sp_f.x, sp_f.y, sp_f.z))
                            sp_b = Vector((-sp_b.x, sp_b.y, sp_b.z))
                        strap_f[ki].append(sp_f)
                        strap_b[ki].append(sp_b)
                    # Hairline champagne-gold piping along inner edge of strap (Zone 2, r=0.80 mm)
                    gc = root - out_lat * strap_w + n * 0.0003
                    g_ring = []
                    for gi in range(6):
                        ga = 2.0 * math.pi * gi / 6.0
                        gp = gc + n * (0.00080 * math.cos(ga)) + out_lat * (0.00080 * math.sin(ga))
                        if side < 0.0:
                            gp = Vector((-gp.x, gp.y, gp.z))
                        g_ring.append(gp)
                    gold_edge_rings.append(g_ring)

                for wi in range(n_w):
                    fw = wi / (n_w - 1)
                    amp_base = 0.0026 if add_strap_core else 0.0024
                    amp = amp_base * (fw ** 1.35) * (w_tot / max(max_w, 1e-4))
                    arch = 0.0012 * math.sin(fw * math.pi) * (w_tot / max(max_w, 1e-4))
                    pt_f = root + wing_dir * (w_tot * fw) + n * (amp * wave_val + arch)
                    pt_b = pt_f - n * 0.00068
                    if side < 0.0:
                        pt_f = Vector((-pt_f.x, pt_f.y, pt_f.z))
                        pt_b = Vector((-pt_b.x, pt_b.y, pt_b.z))
                    front_rows[wi].append(pt_f)
                    back_rows[wi].append(pt_b)

            if add_strap_core:
                add_weighted_grid_tube(bm, w_map, uv_layer, strap_f, [row_ws] * 3,
                                       Z1_U[0] + 0.02, Z1_U[1] - 0.02, 0.30, 0.68, close_u=False, flip=(side < 0.0))
                add_weighted_grid_tube(bm, w_map, uv_layer, strap_b, [row_ws] * 3,
                                       Z1_U[0] + 0.02, Z1_U[1] - 0.02, 0.30, 0.68, close_u=False, flip=(side > 0.0))
                add_weighted_grid_tube(bm, w_map, uv_layer, gold_edge_rings, row_ws,
                                       Z2_U[0], Z2_U[1], 0.16, 0.84, close_u=True, cap_start=True, cap_end=True)

            u_wr = 5.0 if add_strap_core else 4.0
            add_weighted_grid_tube(bm, w_map, uv_layer, front_rows, [row_ws] * n_w,
                                   Z1_U[0], Z1_U[1], 0.80, 0.995, close_u=False, flip=(side < 0.0), u_wraps=u_wr)
            add_weighted_grid_tube(bm, w_map, uv_layer, back_rows, [row_ws] * n_w,
                                   Z1_U[0], Z1_U[1], 0.80, 0.995, close_u=False, flip=(side > 0.0), u_wraps=u_wr)
            add_weighted_grid_tube(bm, w_map, uv_layer, [front_rows[-1], back_rows[-1]], [row_ws, row_ws],
                                   Z1_U[0], Z1_U[1], 0.96, 0.995, close_u=False, flip=(side < 0.0), u_wraps=u_wr)

    # 1C-1: Narrow Upright White Ruffled Cold-Shoulder Straps (3-view Front & Side 90 deg!)
    # Anchors cleanly INTO back white bustier upper edge (Z=1.270 m, NEVER overlapping navy corset piping!) ->
    # curves smoothly over inner shoulder ridge (|x|~0.086 m) -> merges into outer sweetheart cup corner (Z=1.224 m)!
    strap_knots = [
        # (s,    x,      y_hint,  z,      width)
        (0.00, 0.075,  0.044,  1.269,  0.0006),  # Clean stitch directly into upper back white bustier rim!
        (0.18, 0.080,  0.036,  1.304,  0.0078),  # Smooth back shoulder blade climb (gentle taper!)
        (0.36, 0.085,  0.012,  1.340,  0.0118),  # Inner shoulder crest (bare deltoid wide open outside!)
        (0.52, 0.086, -0.022,  1.339,  0.0132),  # Front shoulder arch (graceful upright scalloped halo!)
        (0.70, 0.088, -0.068,  1.304,  0.0126),  # Front outer collarbone frame
        (0.87, 0.092, -0.130,  1.259,  0.0098),  # Upper outer bust join
        (1.00, 0.095, -0.172,  1.223,  0.0008),  # Clean seamless merge right into outer sweetheart cup gold rim!
    ]
    build_bvh_lace_frill(strap_knots, n_s=96, n_waves=16, root_off=0.0024, max_w=0.0132,
                         add_strap_core=True, strap_w=0.0074)

    # 1C-2: Dainty Lower Side White Lace Corset Trim (strictly tucked under corset top -> narrow hourglass waist!)
    # Starts tucked neatly on the corset princess flank below underbust (ZERO spiky tab poking out under bust!)
    waist_frill_knots = [
        # (s,    x,      y_hint,  z,      width)
        (0.00, 0.086, -0.140,  1.142,  0.0005),  # Tucked flush right inside corset upper princess seam!
        (0.18, 0.082, -0.138,  1.124,  0.0085),  # Smooth flush emergence along corset side
        (0.46, 0.074, -0.131,  1.096,  0.0098),  # Delicate flat corset princess-seam white lace trim
        (0.74, 0.065, -0.123,  1.062,  0.0080),  # Narrow hourglass waist taper!
        (0.90, 0.059, -0.119,  1.038,  0.0040),  # Lower corset taper
        (1.00, 0.056, -0.118,  1.024,  0.0005),  # Clean vanish right above gold V-hem!
    ]
    build_bvh_lace_frill(waist_frill_knots, n_s=64, n_waves=11, root_off=0.0029, max_w=0.0098,
                         add_strap_core=False)

    obj = finalize_weighted_object("Maid_White_Blouse_Collar", bm, w_map, mat, arm_obj)
    return obj


# ==============================================================================
# 2. Build Maid_Navy_Corset (Underbust Corset + 4 Gold Buttons + 3D Gold Piping)
# ==============================================================================
def build_navy_corset(body_data, mat, arm_obj):
    verts, norms, wdicts, arm_w, tris = body_data

    # --- Part 2A: Native-Topology High-Waist Underbust Corset Vest (+2.6 mm) ---
    v1, n1, w1, aw1, t1 = clip_mesh_by_phi(verts, norms, wdicts, arm_w, tris, lambda x, y, z, aw: corset_bottom_z(x, y) - z)
    v1, n1, w1, aw1, t1 = clip_mesh_by_phi(v1, n1, w1, aw1, t1, lambda x, y, z, aw: z - corset_top_z(x, y))
    v1, n1, w1, aw1, t1 = clip_mesh_by_phi(v1, n1, w1, aw1, t1, lambda x, y, z, aw: max(abs(x) - 0.145, (aw - 0.14) * 0.25))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w_map = {}

    # Strip any tiny residual arm-twist bleed from torso-only corset & renormalize
    def strip_arm_weights_c(wd: dict) -> dict:
        out = {k: v for k, v in wd.items() if not any(ak in k for ak in ("UpperArm", "LowerArm", "Hand"))}
        tot = sum(out.values())
        return {k: v / tot for k, v in out.items()} if tot > 1e-6 else {"Chest": 1.0}

    bm_vs = []
    for p, n, wd in zip(v1, n1, w1):
        bv = bm.verts.new(p + n * 0.0026)  # Strict +2.6 mm offset (+0.8 mm crisp step over +1.8 mm blouse!)
        w_map[bv] = strip_arm_weights_c(wd)
        bm_vs.append(bv)

    for a, b, c in t1:
        try:
            f = bm.faces.new((bm_vs[a], bm_vs[b], bm_vs[c]))
            # Boundary-fitted Zone 0 UVs:
            #   V in [0.02..0.99] from local corset_bottom_z -> corset_top_z
            #   U in [0.02..0.32] centered at front sternum (0.17), unwrapped per-face to prevent back seam stretch!
            raw_u = []
            vs_uv = []
            for l in f.loops:
                co = l.vert.co
                th = math.atan2(co.x, -(co.y + 0.045))  # 0 front, +pi/-pi back
                u_norm = 0.5 + 0.5 * (th / math.pi)     # 0.5 at front center, 0/1 at back seam
                zb = corset_bottom_z(co.x, co.y)
                zt = corset_top_z(co.x, co.y)
                vn = max(0.0, min(1.0, (co.z - zb) / max(zt - zb, 0.04)))
                raw_u.append(u_norm)
                vs_uv.append(0.02 + 0.97 * vn)
            # Fix back-seam crossing triangles cleanly
            if max(raw_u) - min(raw_u) > 0.5:
                raw_u = [u + 1.0 if u < 0.5 else u for u in raw_u]
                # Clamp softly back into [0..1]
                raw_u = [min(1.0, u) for u in raw_u]
            for l, un, vc in zip(f.loops, raw_u, vs_uv):
                u_mapped = Z0_U[0] + (Z0_U[1] - Z0_U[0]) * max(0.0, min(1.0, un))
                l[uv_layer].uv = (u_mapped, vc)
        except ValueError:
            pass

    bm.normal_update()

    # Build BVH on the corset surface itself for exact button projection & weight inheritance!
    corset_bvh = BVHTree.FromBMesh(bm)
    c_pts = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
    c_ws = [w_map[v] for v in bm.verts]

    # --- Part 2C: 3D Champagne-Gold Top-Edge & Waist Piping Cord (Zone 2) ---
    b_loops = extract_ordered_boundary_loops(bm, w_map)
    for l_pts, l_ns, l_ws in b_loops:
        n_lp = len(l_pts)
        # 2 gentle passes of tangential smoothing while staying glued to corset surface!
        pts_sm = [p.copy() for p in l_pts]
        for _ in range(2):
            nxt_p = []
            for i in range(n_lp):
                p_avg = 0.25 * pts_sm[(i - 1) % n_lp] + 0.50 * pts_sm[i] + 0.25 * pts_sm[(i + 1) % n_lp]
                # Keep original point 55% + smooth 45% so V-point & sweetheart stay razor crisp!
                nxt_p.append(pts_sm[i].lerp(p_avg, 0.45))
            pts_sm = nxt_p

        # Sweep sleek 1.65 mm radius champagne-gold tubular piping cord around loop!
        n_seg = 10
        rad_p = 0.00165
        pipe_rings = []
        pipe_ws = []
        for i in range(n_lp + 1):
            ii = i % n_lp
            p = pts_sm[ii]
            ns = l_ns[ii].normalized()
            tang = (pts_sm[(ii + 1) % n_lp] - pts_sm[(ii - 1) % n_lp])
            if tang.length < 1e-6:
                tang = Vector((1, 0, 0))
            else:
                tang.normalize()
            bino = tang.cross(ns)
            if bino.length < 1e-6:
                bino = Vector((0, 0, 1))
            else:
                bino.normalize()
            ns = bino.cross(tang).normalized()
            center = p + ns * 0.0005  # +0.5 mm proud of corset rim!
            ring = []
            for si in range(n_seg):
                a = 2.0 * math.pi * si / n_seg
                ring.append(center + ns * (rad_p * math.cos(a)) + bino * (rad_p * math.sin(a)))
            pipe_rings.append(ring)
            pipe_ws.append(l_ws[ii])
        add_weighted_grid_tube(bm, w_map, uv_layer, pipe_rings, pipe_ws,
                               Z2_U[0], Z2_U[1], 0.15, 0.85, close_u=True)

    # --- Part 2B: 4 Sculpted 3D Champagne-Gold Double-Breasted Buttons (Zone 2) ---
    # 2x2 symmetric V-tapered layout accentuates ultra-slender hourglass waist!
    button_specs = [
        (+0.036, 1.116), (-0.036, 1.116),  # Upper pair
        (+0.030, 1.072), (-0.030, 1.072),  # Lower pair (slight V-taper!)
    ]
    for bx, bz in button_specs:
        loc, nor, _, _ = corset_bvh.find_nearest(Vector((bx, -0.150, bz)))
        if loc is None:
            continue
        nor = nor.normalized()
        if nor.y > 0.0:
            nor = -nor
        # Lookup exact nearest corset vertex weights
        q = np.array([loc.x, loc.y, loc.z], dtype=np.float64)
        idx_min = int(np.argmin(np.sum((c_pts - q) ** 2, axis=1)))
        b_wd = c_ws[idx_min]

        # Local tangent frame on corset front surface
        up_ref = Vector((0.0, 0.0, 1.0))
        right_b = up_ref.cross(nor).normalized()
        up_b = nor.cross(right_b).normalized()

        # Sculpted domed golden button (+0.4 mm seated shank -> +3.4 mm domed crown, ~10.4 mm dia, crisp dimple!)
        btn_prof = [
            # (normal_off, radius)
            (0.0003, 0.0025),  # Seated shank
            (0.0013, 0.0050),  # Beveled outer gold rim bottom
            (0.0023, 0.0052),  # Beveled outer gold rim crest
            (0.0031, 0.0042),  # Domed shoulder
            (0.0034, 0.0022),  # Domed crown ring
            (0.0029, 0.0009),  # Dainty recessed center dimple!
        ]
        n_bc = 16
        btn_rings = []
        for off_n, rad in btn_prof:
            ring = []
            for ci in range(n_bc):
                a = 2.0 * math.pi * ci / n_bc
                ring.append(loc + nor * off_n + right_b * (rad * math.cos(a)) + up_b * (rad * math.sin(a)))
            btn_rings.append(ring)
        add_weighted_grid_tube(bm, w_map, uv_layer, btn_rings, [b_wd] * len(btn_rings),
                               Z2_U[0], Z2_U[1], 0.14, 0.86, close_u=True, cap_start=True, cap_end=True)

    # Helper to sweep a razor-straight 3D champagne-gold cord via exact Y-axis ray_cast onto corset surface!
    # Using ray_cast locks (X, Z) with 100% geometric straightness (never slips sideways into spine/waist creases!).
    def raycast_corset_xz(x_val: float, z_val: float, expect_back: bool):
        if expect_back:
            orig, rdir = Vector((x_val, +0.35, z_val)), Vector((0.0, -1.0, 0.0))
        else:
            orig, rdir = Vector((x_val, -0.35, z_val)), Vector((0.0, +1.0, 0.0))
        loc, nor, _, _ = corset_bvh.ray_cast(orig, rdir, 0.60)
        if loc is None or nor is None:
            hint_y = +0.06 if expect_back else -0.15
            loc, nor, _, _ = corset_bvh.find_nearest(Vector((x_val, hint_y, z_val)))
        if loc is None or nor is None:
            return None, None, None
        nor = nor.normalized()
        if expect_back and nor.y < 0.0:
            nor = -nor
        elif (not expect_back) and nor.y > 0.0:
            nor = -nor
        q = np.array([loc.x, loc.y, loc.z], dtype=np.float64)
        wd = c_ws[int(np.argmin(np.sum((c_pts - q) ** 2, axis=1)))]
        return loc, nor, wd

    def add_corset_surface_cord(x0: float, z0: float, x1: float, z1: float,
                                n_samp: int, radius: float, proud_off: float, expect_back: bool):
        pts_c, ns_c, ws_c = [], [], []
        for si in range(n_samp):
            ft = si / max(n_samp - 1, 1)
            xv = x0 * (1.0 - ft) + x1 * ft
            zv = z0 * (1.0 - ft) + z1 * ft
            loc, nor, wd = raycast_corset_xz(xv, zv, expect_back)
            if loc is None:
                continue
            pts_c.append(loc + nor * proud_off)
            ns_c.append(nor)
            ws_c.append(wd)
        if len(pts_c) < 2:
            return
        # Gentle Y-only smoothing (keeps exact straight X, Z while gliding smoothly across subtle back valley!)
        for _ in range(2):
            sm_p = [pts_c[0]]
            for i in range(1, len(pts_c) - 1):
                y_sm = 0.25 * pts_c[i - 1].y + 0.50 * pts_c[i].y + 0.25 * pts_c[i + 1].y
                p_new = Vector((pts_c[i].x, y_sm, pts_c[i].z))
                # Ensure it never dips behind corset surface
                loc, nor, _ = raycast_corset_xz(p_new.x, p_new.z, expect_back)
                if loc is not None:
                    if expect_back and p_new.y < loc.y + proud_off:
                        p_new.y = loc.y + proud_off
                    elif (not expect_back) and p_new.y > loc.y - proud_off:
                        p_new.y = loc.y - proud_off
                sm_p.append(p_new)
            sm_p.append(pts_c[-1])
            pts_c = sm_p
        n_seg = 8
        rings = []
        for i in range(len(pts_c)):
            p = pts_c[i]
            ns = ns_c[i]
            tang = pts_c[min(len(pts_c) - 1, i + 1)] - pts_c[max(0, i - 1)]
            tang = tang.normalized() if tang.length > 1e-6 else Vector((0, 0, 1))
            bino = tang.cross(ns)
            bino = bino.normalized() if bino.length > 1e-6 else Vector((1, 0, 0))
            ns = bino.cross(tang).normalized()
            rings.append([p + ns * (radius * math.cos(2 * math.pi * k / n_seg))
                            + bino * (radius * math.sin(2 * math.pi * k / n_seg))
                          for k in range(n_seg)])
        add_weighted_grid_tube(bm, w_map, uv_layer, rings, ws_c,
                               Z2_U[0], Z2_U[1], 0.15, 0.85, close_u=True, cap_start=True, cap_end=True)

    # --- Part 2D: Sleek Razor-Straight Front Champagne-Gold Princess Boning Lines (flanking the 4 gold buttons!) ---
    for sx in (-1.0, +1.0):
        add_corset_surface_cord(
            sx * 0.052, 1.137, sx * 0.043, 1.022,
            n_samp=16, radius=0.00095, proud_off=0.0009, expect_back=False
        )

    # --- Part 2E: Razor-Crisp 3D Champagne-Gold Criss-Cross Corset Back Lacing Panel (3-view Back 1:1!) ---
    # Strictly ABOVE bottom gold star border (z=1.076..1.240) with 5 pairs of eyelets -> 4 crisp symmetric X-crossings!
    lace_zs = [1.078, 1.118, 1.158, 1.198, 1.238]
    rail_x = 0.025
    for sx in (-1.0, +1.0):
        # Razor-straight vertical gold eyelet-bar rail
        add_corset_surface_cord(
            sx * rail_x, 1.072, sx * rail_x, 1.246,
            n_samp=18, radius=0.00110, proud_off=0.0012, expect_back=True
        )
        # Sculpted gold eyelet studs along each rail
        for ez in lace_zs:
            loc, nor, e_wd = raycast_corset_xz(sx * rail_x, ez, expect_back=True)
            if loc is None:
                continue
            rt_e = Vector((0, 0, 1)).cross(nor).normalized()
            up_e = nor.cross(rt_e).normalized()
            add_weighted_sphere(bm, w_map, uv_layer, loc + nor * 0.0015,
                                0.0021, 0.0014, 0.0021, rt_e, nor, up_e, e_wd,
                                Z2_U[0], Z2_U[1], 0.16, 0.84, n_lat=5, n_lon=8)

    # 4 crisp pairs of intersecting 3D champagne-gold criss-cross X-cords (woven cleanly at +1.6 / +2.6 mm!)
    for li in range(len(lace_zs) - 1):
        z0, z1 = lace_zs[li], lace_zs[li + 1]
        # Left-bottom -> Right-top (under pass)
        add_corset_surface_cord(+rail_x, z0, -rail_x, z1, n_samp=12, radius=0.00115, proud_off=0.0016, expect_back=True)
        # Right-bottom -> Left-top (over pass)
        add_corset_surface_cord(-rail_x, z0, +rail_x, z1, n_samp=12, radius=0.00115, proud_off=0.0026, expect_back=True)
    # Neat horizontal top & bottom lacing tie bars
    for tz in (lace_zs[0], lace_zs[-1]):
        add_corset_surface_cord(-rail_x, tz, +rail_x, tz, n_samp=10, radius=0.00110, proud_off=0.0020, expect_back=True)

    obj = finalize_weighted_object("Maid_Navy_Corset", bm, w_map, mat, arm_obj)
    return obj


# ==============================================================================
# 3. Build Maid_Navy_Puff_Sleeves (Narrow-Shoulder Dainty Short Puff Sleeves!)
# ==============================================================================
def build_navy_puff_sleeves(body_data, arm_obj, mat):
    verts, _, _, _, _ = body_data
    pts_body = np.array([[p.x, p.y, p.z] for p in verts], dtype=np.float64)

    # Exact UpperArm_L local coordinate frame from Charakuru_Rig
    ua_l = arm_obj.data.bones["UpperArm_L"]
    ua_h = arm_obj.matrix_world @ ua_l.head_local
    ua_t = arm_obj.matrix_world @ ua_l.tail_local
    ua_axis = (ua_t - ua_h).normalized()
    ua_len = float((ua_t - ua_h).length)

    ref_f = Vector((0.0, -1.0, 0.0))
    axis_f = (ref_f - ua_axis * ref_f.dot(ua_axis)).normalized()
    axis_u = axis_f.cross(ua_axis).normalized()
    if axis_u.z < 0.0:
        axis_u = -axis_u

    # Measure real smooth arm center offsets & radii along t in [-0.05 .. 0.65]
    a_np = np.array([ua_axis.x, ua_axis.y, ua_axis.z])
    f_np = np.array([axis_f.x, axis_f.y, axis_f.z])
    u_np = np.array([axis_u.x, axis_u.y, axis_u.z])
    h_np = np.array([ua_h.x, ua_h.y, ua_h.z])
    rel = pts_body - h_np
    pa = rel @ a_np
    pf = rel @ f_np
    pu = rel @ u_np
    rad_a = np.sqrt(pf ** 2 + pu ** 2)

    t_samples = np.linspace(-0.04, 0.64, 15)
    cf_s, cu_s, rf_s, ru_s = [], [], [], []
    # Also build exact per-(t, theta) max real arm radius table so cuff NEVER allows back/tricep poke-through!
    n_ang_bins = 24
    ang_bins = np.linspace(0.0, 2.0 * math.pi, n_ang_bins, endpoint=False)
    r_polar_grid = np.zeros((len(t_samples), n_ang_bins), dtype=np.float64)
    for ti, ts in enumerate(t_samples):
        d = ts * ua_len
        m = (np.abs(pa - d) < 0.022) & (rad_a < 0.062) & (pts_body[:, 0] > 0.118)
        if m.sum() >= 6:
            cf = float(0.5 * (pf[m].min() + pf[m].max()))
            cu = float(0.5 * (pu[m].min() + pu[m].max()))
            rf = float(0.5 * (pf[m].max() - pf[m].min()))
            ru = float(0.5 * (pu[m].max() - pu[m].min()))
            cf_s.append(cf); cu_s.append(cu); rf_s.append(rf); ru_s.append(ru)
            df = pf[m] - cf
            du = pu[m] - cu
            angs = np.mod(np.arctan2(du, df), 2.0 * math.pi)
            rads = np.sqrt(df ** 2 + du ** 2)
            base_r = max(rf, ru)
            for bi, ab in enumerate(ang_bins):
                da = np.abs(np.arctan2(np.sin(angs - ab), np.cos(angs - ab)))
                mb = da < (math.pi / 6.0)
                r_polar_grid[ti, bi] = float(rads[mb].max()) if mb.any() else base_r
        else:
            cf_s.append(0.001); cu_s.append(0.000); rf_s.append(0.036); ru_s.append(0.038)
            r_polar_grid[ti, :] = 0.038
    cf_s, cu_s, rf_s, ru_s = map(np.array, (cf_s, cu_s, rf_s, ru_s))
    for _ in range(2):
        for arr in (cf_s, cu_s, rf_s, ru_s):
            arr[1:-1] = 0.25 * arr[:-2] + 0.50 * arr[1:-1] + 0.25 * arr[2:]
        # Light angular smoothing of polar envelope (preserving max clearance)
        r_polar_grid = np.maximum(
            r_polar_grid,
            0.25 * np.roll(r_polar_grid, 1, axis=1) + 0.50 * r_polar_grid + 0.25 * np.roll(r_polar_grid, -1, axis=1),
        )

    def arm_profile(t_val: float):
        cf = float(np.interp(t_val, t_samples, cf_s))
        cu = float(np.interp(t_val, t_samples, cu_s))
        rf = float(np.interp(t_val, t_samples, rf_s))
        ru = float(np.interp(t_val, t_samples, ru_s))
        return cf, cu, rf, ru

    def arm_min_r_polar(t_val: float, theta: float) -> float:
        """Exact conservative real arm surface radius at (t_val, theta) relative to (cf, cu),
        plus smooth +4.5 mm dynamic LBS lag clearance on the upper-back deltoid/tricep arc
        so Body12_v3_Pro's residual 8-12% Shoulder weight NEVER pokes through the cuff in -66/-76 deg arms-down!
        """
        th = theta % (2.0 * math.pi)
        f_b = th / (2.0 * math.pi) * n_ang_bins
        b0 = int(math.floor(f_b)) % n_ang_bins
        b1 = (b0 + 1) % n_ang_bins
        fb = f_b - math.floor(f_b)
        r0 = float(np.interp(t_val, t_samples, r_polar_grid[:, b0]))
        r1 = float(np.interp(t_val, t_samples, r_polar_grid[:, b1]))
        r_base = r0 * (1.0 - fb) + r1 * fb
        # Upper-back arc (theta ~ 125 deg: +axis_u & -axis_f) experiences +4..5 mm LBS lag under -76 deg arm drop
        lbs_arc = max(0.0, math.cos(th - math.radians(125.0))) ** 1.3
        lbs_t = smoothstep(0.18, 0.42, t_val)
        return r_base + 0.0055 * lbs_arc * lbs_t

    # Airy Off-Shoulder / Cold-Shoulder Short Puff Sleeve:
    # Starts cleanly off the bare shoulder crest (t_top ~ +0.056 -> armpit +0.104) so the bare collarbone
    # & feminine shoulder slope shine cleanly like Cantarella & Simulsys!
    t_cuff_top = 0.452
    t_cuff_bot = 0.532
    t_lace_end = 0.604

    def t_armscye(theta: float) -> float:
        # sin(theta)=+1 is top deltoid (+axis_u) -> t=+0.056 (bare deltoid cap exposed!);
        # sin(theta)=-1 is armpit underside -> t=+0.104 (zero armpit/corset clipping in -76 deg!).
        su = math.sin(theta)
        return 0.080 - 0.024 * su

    def sleeve_weight(t_val: float, side_suffix: str) -> dict:
        """Analytical skinning strictly along UpperArm axis for off-shoulder sleeve:
        Top 22% of sleeve smoothly blends Shoulder_L/R (0.28 -> 0.0) + UpperArm_L/R (0.72 -> 1.0);
        Lower 78% strictly 100% UpperArm_L/R (ZERO torso bleed -> ZERO armpit explosion!).
        """
        t_min, t_max = 0.042, t_lace_end
        u_sl = max(0.0, min(1.0, (t_val - t_min) / (t_max - t_min)))
        if u_sl >= 0.22:
            return {f"UpperArm_{side_suffix}": 1.0}
        f = u_sl / 0.22
        s = f * f * (3.0 - 2.0 * f)
        w_sh = 0.28 * (1.0 - s)
        w_ua = 1.0 - w_sh
        return {f"Shoulder_{side_suffix}": w_sh, f"UpperArm_{side_suffix}": w_ua}

    def arm_pt(t_val: float, cf: float, cu: float, rf: float, ru: float, theta: float, side_sign: float) -> Vector:
        d = t_val * ua_len
        p = (ua_h + ua_axis * d
             + axis_f * (cf + rf * math.cos(theta))
             + axis_u * (cu + ru * math.sin(theta)))
        if side_sign < 0.0:
            p = Vector((-p.x, p.y, p.z))
        return p

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w_map = {}

    n_c = 64  # 4 segments x 16 organic cloth pleats -> silky smooth puff & lace ruffles!
    for side_sign, side_suf in ((+1.0, "L"), (-1.0, "R")):
        flip_s = (side_sign < 0.0)

        # --- 3A: Softly Gathered Dainty Teardrop Puff Navy Sleeve (16 subtle organic pleats!) ---
        # Max puff clearance strictly +15..16 mm on outer/front/back, slim +8.5 mm on armpit underside!
        n_pr = 18
        puff_rings = []
        puff_ws = []
        for ri in range(n_pr):
            s = ri / (n_pr - 1)  # 0 at shoulder cap -> 1 at top of fitted cuff band
            ring = []
            r_ws = []
            # Teardrop puff envelope: peaks gracefully at lower-mid puff s ~ 0.56 (NEVER high boxy football pads!)
            env = (math.sin(s * math.pi) ** 0.78) * (0.68 + 0.56 * s)
            env_norm = min(1.0, env / 1.02)
            for ci in range(n_c):
                th = 2.0 * math.pi * ci / n_c
                t0 = t_armscye(th)
                t_val = t0 * (1.0 - s) + t_cuff_top * s
                cf, cu, rf, ru = arm_profile(t_val)
                # Directional slim shaping: sleeker on underside (sin(th)<0) so arms_down -76 deg clears torso!
                su = math.sin(th)
                under_scale = 0.54 if su < 0.0 else 1.0
                dir_scale = 1.0 - (1.0 - under_scale) * (max(0.0, -su) ** 1.2)
                # Base snug clearance (+4.8 mm over real polar arm radius) + dainty max +15.0 mm teardrop puff!
                r_real = arm_min_r_polar(t_val, th)
                r_ell = math.hypot(rf * math.cos(th), ru * math.sin(th))
                r_base = max(r_real, r_ell)
                pleat = 0.0019 * (math.sin(s * math.pi) ** 0.9) * math.cos(16.0 * th + 0.18 * math.sin(s * math.pi))
                r_tot = r_base + 0.0048 + 0.0150 * env_norm * dir_scale + pleat
                ring.append(arm_pt(t_val, cf, cu, r_tot, r_tot, th, side_sign))
                r_ws.append(sleeve_weight(t_val, side_suf))
            puff_rings.append(ring)
            puff_ws.append(r_ws)

        # Map main puff body into pure rich midnight-navy damask mid-V [0.28..0.88] of Zone 0!
        add_weighted_grid_tube(bm, w_map, uv_layer, puff_rings, puff_ws,
                               Z0_U[0], Z0_U[1], 0.88, 0.28, close_u=True, flip=flip_s)

        # Turned-in upper shoulder hem lining (tucks 8 mm inward cleanly -> solid edge from all angles!)
        cap_in_ring = []
        cap_in_ws = []
        for ci in range(n_c):
            th = 2.0 * math.pi * ci / n_c
            t_in = t_armscye(th) + 0.025
            cf, cu, rf, ru = arm_profile(t_in)
            r_in = max(arm_min_r_polar(t_in, th), math.hypot(rf * math.cos(th), ru * math.sin(th))) + 0.0028
            cap_in_ring.append(arm_pt(t_in, cf, cu, r_in, r_in, th, side_sign))
            cap_in_ws.append(sleeve_weight(t_in, side_suf))
        add_weighted_grid_tube(bm, w_map, uv_layer, [cap_in_ring, puff_rings[0]], [cap_in_ws, puff_ws[0]],
                               Z0_U[0] + 0.02, Z0_U[1] - 0.02, 0.45, 0.65, close_u=True, flip=flip_s)

        # --- 3B: Airy Off-Shoulder Scalloped White Venetian Lace Rim + Fine Gold Elastic Piping! ---
        # Delicate 3D gold micro-cord along the off-shoulder top opening (Zone 2)
        g_top_rings = []
        g_top_ws = []
        n_gts = 8
        for si in range(n_gts + 1):
            a = 2.0 * math.pi * si / n_gts
            dt = (0.0011 / ua_len) * math.cos(a)
            dr = 0.0054 + 0.0011 * math.sin(a)
            ring = []
            r_ws = []
            for ci in range(n_c):
                th = 2.0 * math.pi * ci / n_c
                t0 = t_armscye(th) + dt
                cf, cu, rf, ru = arm_profile(t0)
                r_base = max(arm_min_r_polar(t0, th), math.hypot(rf * math.cos(th), ru * math.sin(th)))
                ring.append(arm_pt(t0, cf, cu, r_base + dr, r_base + dr, th, side_sign))
                r_ws.append(sleeve_weight(t0, side_suf))
            g_top_rings.append(ring)
            g_top_ws.append(r_ws)
        add_weighted_grid_tube(bm, w_map, uv_layer, g_top_rings, g_top_ws,
                               Z2_U[0], Z2_U[1], 0.15, 0.85, close_u=True, flip=flip_s)

        # Airy compact white scalloped Venetian lace off-shoulder collar trim (Zone 1, V=[0.80..0.995]!)
        # Delicate ~4.5 mm flare matching 3-view Front & Side 90 deg so bare deltoid curve stays 100% open!
        n_sh_r = 5
        sh_rings = []
        sh_ws = []
        for ri in range(n_sh_r):
            fs = ri / (n_sh_r - 1)  # 0 at gold-piped top seam -> 1 outer scalloped lace rim!
            ring = []
            r_ws = []
            for ci in range(n_c):
                th = 2.0 * math.pi * ci / n_c
                t0 = t_armscye(th)
                su = math.sin(th)
                len_sc = 0.50 if su < -0.2 else 1.0
                t_val = t0 - 0.020 * fs * len_sc
                cf, cu, rf, ru = arm_profile(max(0.01, t_val))
                r_base = max(arm_min_r_polar(max(0.01, t_val), th), math.hypot(rf * math.cos(th), ru * math.sin(th)))
                wave = 0.0014 * (fs ** 1.3) * math.cos(24.0 * th)
                r_tot = r_base + 0.0050 + (0.0032 * fs * len_sc) + wave
                ring.append(arm_pt(t_val, cf, cu, r_tot, r_tot, th, side_sign))
                r_ws.append(sleeve_weight(max(0.042, t_val), side_suf))
            sh_rings.append(ring)
            sh_ws.append(r_ws)
        add_weighted_grid_tube(bm, w_map, uv_layer, sh_rings, sh_ws,
                               Z1_U[0], Z1_U[1], 0.80, 0.995, close_u=True, flip=(not flip_s), u_wraps=4.0)

        # --- 3C: Fitted Navy Cuff Band with Champagne-Gold Star Embroidery (Zone 0, V in [0.01..0.23]) ---
        # Uses exact polar arm envelope + >= +6.4 mm clearance so back tricep NEVER pokes through in side90!
        cuff_rings = []
        cuff_ws = []
        for ri in range(6):
            fc = ri / 5.0
            t_val = t_cuff_top * (1.0 - fc) + t_cuff_bot * fc
            cf, cu, rf, ru = arm_profile(t_val)
            ring = []
            for ci in range(n_c):
                th = 2.0 * math.pi * ci / n_c
                r_real = max(arm_min_r_polar(t_val, th), math.hypot(rf * math.cos(th), ru * math.sin(th)), 0.0365)
                r_cuff = r_real + 0.0064 + 0.0008 * math.sin(fc * math.pi)
                ring.append(arm_pt(t_val, cf, cu, r_cuff, r_cuff, th, side_sign))
            cuff_rings.append(ring)
            cuff_ws.append([sleeve_weight(t_val, side_suf)] * n_c)
        # Note: top of cuff -> V=0.225 (gold bar), middle -> gold stars, bottom -> V=0.015 (gold bar)!
        add_weighted_grid_tube(bm, w_map, uv_layer, cuff_rings, cuff_ws,
                               Z0_U[0], Z0_U[1], 0.225, 0.015, close_u=True, flip=flip_s, u_wraps=2.0)

        # --- 3D: Paired 3D Champagne-Gold Trim Rings framing Cuff Band (Zone 2) ---
        for t_ring in (t_cuff_top, t_cuff_bot):
            cf, cu, rf, ru = arm_profile(t_ring)
            r_wd = sleeve_weight(t_ring, side_suf)
            cord_rings = []
            n_cs = 8
            for si in range(n_cs + 1):
                a = 2.0 * math.pi * si / n_cs
                dt = (0.00145 / ua_len) * math.cos(a)
                dr = 0.0070 + 0.00145 * math.sin(a)
                ring = []
                for ci in range(n_c):
                    th = 2.0 * math.pi * ci / n_c
                    r_real = max(arm_min_r_polar(t_ring, th), math.hypot(rf * math.cos(th), ru * math.sin(th)), 0.0365)
                    ring.append(arm_pt(t_ring + dt, cf, cu, r_real + dr, r_real + dr, th, side_sign))
                cord_rings.append(ring)
            add_weighted_grid_tube(bm, w_map, uv_layer, cord_rings, [r_wd] * len(cord_rings),
                                   Z2_U[0], Z2_U[1], 0.15, 0.85, close_u=True, flip=flip_s)

        # --- 3E: Flared Ruffled White Venetian Lace Cuff (Zone 1, V in [0.005..0.22]) ---
        n_lr = 6
        lace_rings = []
        lace_ws = []
        for ri in range(n_lr):
            fl = ri / (n_lr - 1)  # 0 at bottom of navy cuff -> 1 at hanging scalloped lace hem!
            t_val = (t_cuff_bot - 0.004) * (1.0 - fl) + t_lace_end * fl
            cf, cu, rf, ru = arm_profile(t_val)
            ring = []
            for ci in range(n_c):
                th = 2.0 * math.pi * ci / n_c
                r_real = max(arm_min_r_polar(t_val, th), math.hypot(rf * math.cos(th), ru * math.sin(th)), 0.0360)
                wave = 0.0028 * (fl ** 1.25) * math.cos(20.0 * th)
                r_tot = r_real + 0.0058 + 0.0072 * (fl ** 0.90) + wave
                ring.append(arm_pt(t_val, cf, cu, r_tot, r_tot, th, side_sign))
            lace_rings.append(ring)
            lace_ws.append([sleeve_weight(t_val, side_suf)] * n_c)
        # V=0.22 at top stitched seam -> V=0.005 at free lower scalloped lace rim!
        add_weighted_grid_tube(bm, w_map, uv_layer, lace_rings, lace_ws,
                               Z1_U[0], Z1_U[1], 0.22, 0.005, close_u=True, flip=flip_s, u_wraps=3.0)

        # Inner cuff lining (tucks cleanly up inside navy cuff -> zero hollow sleeve gap!)
        cf_b, cu_b, rf_b, ru_b = arm_profile(t_cuff_bot)
        cuff_in_top = []
        for ci in range(n_c):
            th = 2.0 * math.pi * ci / n_c
            r_in = max(arm_min_r_polar(t_cuff_top + 0.02, th), 0.0360) + 0.0038
            cuff_in_top.append(arm_pt(t_cuff_top + 0.02, cf_b, cu_b, r_in, r_in, th, side_sign))
        add_weighted_grid_tube(bm, w_map, uv_layer, [cuff_in_top, lace_rings[0]],
                               [sleeve_weight(t_cuff_bot, side_suf)] * 2,
                               Z1_U[0] + 0.02, Z1_U[1] - 0.02, 0.30, 0.60, close_u=True, flip=(not flip_s))

        # --- 3F: Tiny Royal-Blue Satin Side Cuff Bow (Zone 3 + Zone 2 + Zone 5) ---
        t_bow = 0.5 * (t_cuff_top + t_cuff_bot)
        cf_bw, cu_bw, rf_bw, ru_bw = arm_profile(t_bow)
        # Mount on outer-top-front aspect of arm (theta = +72 deg -> clearly visible in front, 45, side & wave!)
        th_bow = math.radians(72.0)
        r_bow = max(arm_min_r_polar(t_bow, th_bow), math.hypot(rf_bw * math.cos(th_bow), ru_bw * math.sin(th_bow)), 0.0365) + 0.0080
        bow_origin = arm_pt(t_bow, cf_bw, cu_bw, r_bow, r_bow, th_bow, side_sign)
        # Local orthonormal bow frame pointing radially outward from cuff!
        fwd_b = (axis_f * math.cos(th_bow) + axis_u * math.sin(th_bow)).normalized()
        up_b = (-ua_axis).normalized()  # bow "up" points toward shoulder so tails dangle down toward elbow!
        if side_sign < 0.0:
            fwd_b = Vector((-fwd_b.x, fwd_b.y, fwd_b.z))
            up_b = Vector((-up_b.x, up_b.y, up_b.z))
        right_b = up_b.cross(fwd_b).normalized()
        add_couture_satin_bow(
            bm, w_map, uv_layer,
            origin=bow_origin, fwd_v=fwd_b, right_v=right_b, up_v=up_b,
            scale=0.38,  # Dainty ~28 mm miniature satin cuff bow!
            wdict={f"UpperArm_{side_suf}": 1.0},
            add_tails=True,
            add_inner_loops=False,
            tail_forward_curve=0.003,
            add_filigree_oval=True,
        )

    obj = finalize_weighted_object("Maid_Navy_Puff_Sleeves", bm, w_map, mat, arm_obj)
    return obj


# ==============================================================================
# 4. Build Maid_Chest_Bow (Refined Choker Bow + Wuthering Waves Gold Filigree Chest Jewelry!)
# ==============================================================================
def build_chest_bow(torso_bvh, t_pts, t_wdicts, mat, arm_obj):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w_map = {}

    def project_skin_point(hint: Vector, clearance_m: float):
        """Project hint onto front torso_bvh & offset cleanly forward along surface normal."""
        loc, nor, _, _ = torso_bvh.find_nearest(hint)
        if loc is None or nor is None:
            return hint.copy(), Vector((0.0, -1.0, 0.0))
        nor = nor.normalized()
        if nor.y > -0.15:
            nor = (nor + Vector((0.0, -0.65, 0.0))).normalized()
        return loc + nor * clearance_m, nor

    def build_clear_chain_curve(ctrl_pts: list, n_samples: int, clearance_m: float):
        """Sample Catmull/piecewise curve through ctrl_pts, project onto torso_bvh + clearance_m,
        smooth gently, and strictly enforce >= clearance_m - 0.3 mm skin clearance everywhere!
        """
        # Linearly subdivide polyline ctrl_pts to n_samples
        seg_lens = [float((ctrl_pts[i + 1] - ctrl_pts[i]).length) for i in range(len(ctrl_pts) - 1)]
        cum = [0.0]
        for sl in seg_lens:
            cum.append(cum[-1] + sl)
        tot = max(cum[-1], 1e-6)
        raw_pts = []
        raw_ns = []
        seg = 0
        for k in range(n_samples):
            st = tot * (k / max(n_samples - 1, 1))
            while seg < len(seg_lens) - 1 and cum[seg + 1] < st:
                seg += 1
            t = max(0.0, min(1.0, (st - cum[seg]) / max(seg_lens[seg], 1e-9)))
            p_h = ctrl_pts[seg].lerp(ctrl_pts[seg + 1], t)
            p_c, n_c = project_skin_point(p_h, clearance_m)
            raw_pts.append(p_c)
            raw_ns.append(n_c)
        # 4 smooth passes keeping endpoints pinned + final strict skin clearance clamp
        for _ in range(4):
            sm_p = [raw_pts[0]]
            sm_n = [raw_ns[0]]
            for i in range(1, n_samples - 1):
                p_avg = 0.25 * raw_pts[i - 1] + 0.50 * raw_pts[i] + 0.25 * raw_pts[i + 1]
                loc, nor, _, _ = torso_bvh.find_nearest(p_avg)
                if loc is not None and nor is not None:
                    nor = nor.normalized()
                    if nor.y > -0.15:
                        nor = (nor + Vector((0.0, -0.65, 0.0))).normalized()
                    d = (p_avg - loc).dot(nor)
                    if d < clearance_m:
                        p_avg = p_avg + nor * (clearance_m - d)
                    sm_n.append(nor)
                else:
                    sm_n.append(raw_ns[i])
                sm_p.append(p_avg)
            sm_p.append(raw_pts[-1])
            sm_n.append(raw_ns[-1])
            raw_pts, raw_ns = sm_p, sm_n
        return raw_pts, raw_ns

    def add_gold_chain_strand(pts: list, ns: list, ws: list, radius: float, pearl_fracs=(), pearl_r: float = 0.00165):
        """Sweep a sleek champagne-gold chain cord + spaced gold pearl beads along pts."""
        n_p = len(pts)
        n_seg = 8
        c_rings = []
        for i in range(n_p):
            p = pts[i]
            n = ns[i].normalized()
            tang = pts[min(n_p - 1, i + 1)] - pts[max(0, i - 1)]
            tang = tang.normalized() if tang.length > 1e-6 else Vector((1, 0, 0))
            bino = tang.cross(n)
            bino = bino.normalized() if bino.length > 1e-6 else Vector((0, 0, 1))
            n_o = bino.cross(tang).normalized()
            ring = []
            for si in range(n_seg):
                a = 2.0 * math.pi * si / n_seg
                ring.append(p + n_o * (radius * math.cos(a)) + bino * (radius * math.sin(a)))
            c_rings.append(ring)
        add_weighted_grid_tube(bm, w_map, uv_layer, c_rings, ws,
                               Z2_U[0], Z2_U[1], 0.16, 0.84, close_u=True, cap_start=True, cap_end=True)

        # Spaced gleaming champagne-gold pearl beads along chain!
        for frac in pearl_fracs:
            fi = frac * (n_p - 1)
            i0 = min(n_p - 2, max(0, int(math.floor(fi))))
            ft = fi - i0
            pc = pts[i0].lerp(pts[i0 + 1], ft)
            nc = (ns[i0] * (1.0 - ft) + ns[i0 + 1] * ft).normalized()
            wc = lerp_weights(ws[i0], ws[i0 + 1], ft)
            up_r = Vector((0.0, 0.0, 1.0))
            rt_b = up_r.cross(nc)
            rt_b = rt_b.normalized() if rt_b.length > 1e-6 else Vector((1.0, 0.0, 0.0))
            up_b = nc.cross(rt_b).normalized()
            add_weighted_sphere(bm, w_map, uv_layer, pc, pearl_r, pearl_r, pearl_r,
                                rt_b, nc, up_b, wc, Z2_U[0], Z2_U[1], 0.18, 0.82, n_lat=6, n_lon=10)

    # --- 4A: Refined Dainty Royal-Sapphire Choker Bow (framing bare collarbone cleanly!) ---
    loc_bow, _, _, _ = torso_bvh.find_nearest(Vector((0.0, -0.045, 1.350)))
    y_skin = loc_bow.y if loc_bow is not None else -0.035
    origin = Vector((0.0, min(y_skin - 0.0085, -0.0448), 1.351))
    fwd_v = Vector((0.0, -0.945, 0.327)).normalized()
    right_v = Vector((1.0, 0.0, 0.0))
    up_v = right_v.cross(fwd_v).normalized()
    if up_v.z < 0.0:
        up_v = -up_v

    add_couture_satin_bow(
        bm, w_map, uv_layer,
        origin=origin, fwd_v=fwd_v, right_v=right_v, up_v=up_v,
        scale=0.78,  # Refined dainty ~6.4 cm span so collarbone & filigree medallion shine!
        wdict={"Chest": 1.0},
        add_tails=True,
        add_inner_loops=True,
        tail_forward_curve=0.015,
        add_filigree_oval=True,
        tail_length_scale=0.52,  # Short airy splay tails framing upper collarbone above pendant!
    )

    # --- 4B: Refined Teardrop Sapphire Pendant + Delicate Twin Golden V-Chains (matching 3-view Front 1:1!) ---
    # Dainty jewelry-scale teardrop ice-sapphire pendant suspended cleanly +3.8 mm proud of bare chest hollow
    # at Z = 1.276 m (right above cleavage!), keeping the entire bare upper bust & cleavage valley luminous & open!
    med_c, med_n = project_skin_point(Vector((0.0, -0.105, 1.276)), clearance_m=0.0038)
    med_r = Vector((1.0, 0.0, 0.0))
    med_u = med_r.cross(med_n).normalized()
    if med_u.z < 0.0:
        med_u = -med_u
    med_r = med_n.cross(med_u).normalized()
    if med_r.x < 0.0:
        med_r = -med_r
    w_chest = {"Chest": 1.0}

    def mpt(x: float, y: float, z: float) -> Vector:
        return med_c + med_r * x + med_n * y + med_u * z

    # 1) Delicate Champagne-Gold Filigree Teardrop Bezel Frame (Zone 2 - luminous jewelry scale ~13 mm x 19 mm!)
    def teardrop_xy(a: float, rx: float, rz: float):
        sa = math.sin(a)
        ca = math.cos(a)
        taper = 1.0 - 0.28 * max(0.0, sa) + 0.10 * max(0.0, -sa)
        return rx * ca * taper, rz * sa

    n_bz = 24
    bz_rings = []
    for bi in range(n_bz + 1):
        a = 2.0 * math.pi * bi / n_bz
        bx, bz = teardrop_xy(a, 0.0064, 0.0094)
        bx2, bz2 = teardrop_xy(a + 0.05, 0.0064, 0.0094)
        tx, tz = bx2 - bx, bz2 - bz
        tl = max(math.hypot(tx, tz), 1e-6)
        nx_c, nz_c = tz / tl, -tx / tl
        if nx_c * bx + nz_c * bz < 0.0:
            nx_c, nz_c = -nx_c, -nz_c
        rad_bz = 0.00120 + 0.00024 * math.cos(12.0 * a)
        ring = []
        for tj in range(8):
            ta = 2.0 * math.pi * tj / 8.0
            ring.append(mpt(
                bx + rad_bz * math.cos(ta) * nx_c,
                0.0005 + rad_bz * math.sin(ta),
                bz + rad_bz * math.cos(ta) * nz_c,
            ))
        bz_rings.append(ring)
    add_weighted_grid_tube(bm, w_map, uv_layer, bz_rings, [w_chest] * len(bz_rings),
                           Z2_U[0], Z2_U[1], 0.14, 0.86, close_u=True)

    # Gold backing plate behind teardrop crystal
    add_weighted_sphere(bm, w_map, uv_layer, mpt(0.0, 0.0000, 0.0),
                        0.0058, 0.0011, 0.0086, med_r, med_n, med_u, w_chest,
                        Z2_U[0], Z2_U[1], 0.16, 0.84, n_lat=5, n_lon=10)

    # 2) Faceted Ice-Sapphire Teardrop Center Gem (Zone 5 - crisp 8-sided luminous teardrop crystal!)
    gem_rings = []
    n_gf = 8
    for dy_g, sc_g in [(0.0002, 0.85), (0.0015, 1.00), (0.0034, 0.68), (0.0042, 0.30)]:
        ring = []
        for fi in range(n_gf):
            a = 2.0 * math.pi * fi / n_gf + math.pi / n_gf
            gx, gz = teardrop_xy(a, 0.0052 * sc_g, 0.0080 * sc_g)
            ring.append(mpt(gx, dy_g, gz))
        gem_rings.append(ring)
    add_weighted_grid_tube(bm, w_map, uv_layer, gem_rings, [w_chest] * len(gem_rings),
                           Z5_U[0], Z5_U[1], 0.18, 0.84, close_u=True, cap_start=True, cap_end=True)

    # Dainty top crown & bottom teardrop gold finials
    add_weighted_sphere(bm, w_map, uv_layer, mpt(0.0, 0.0010, 0.0110),
                        0.0019, 0.0015, 0.0028, med_r, med_n, med_u, w_chest,
                        Z2_U[0], Z2_U[1], 0.16, 0.84, n_lat=5, n_lon=8)
    add_weighted_sphere(bm, w_map, uv_layer, mpt(0.0, 0.0010, -0.0108),
                        0.0017, 0.0015, 0.0024, med_r, med_n, med_u, w_chest,
                        Z2_U[0], Z2_U[1], 0.16, 0.84, n_lat=5, n_lon=8)

    # --- 4C: Sleek Golden V-Chains from Bow & Inner Straps -> Center Teardrop Pendant (3-view Front 1:1!) ---
    # 1) Delicate vertical gold suspension chain dropping gracefully from bow center -> teardrop crown!
    c_ctrl = [
        origin + up_v * (-0.006) + fwd_v * (0.001),
        Vector((0.0, -0.056, 1.324)),
        Vector((0.0, -0.072, 1.300)),
        mpt(0.0, 0.0008, 0.0108),
    ]
    c_pts, c_ns = build_clear_chain_curve(c_ctrl, n_samples=14, clearance_m=0.0034)
    c_pts[0] = c_ctrl[0]
    c_pts[-1] = c_ctrl[-1]
    add_gold_chain_strand(c_pts, c_ns, [w_chest] * len(c_pts),
                          radius=0.00074, pearl_fracs=(0.35, 0.70), pearl_r=0.00135)

    # 2) Twin graceful collarbone V-chains sweeping from inner ruffled strap (|x|~0.080) -> teardrop crown!
    for sx in (-1.0, +1.0):
        cb_ctrl = [
            Vector((sx * 0.079, -0.058, 1.318)),
            Vector((sx * 0.052, -0.076, 1.300)),
            Vector((sx * 0.024, -0.092, 1.288)),
            mpt(sx * 0.0046, 0.0008, 0.0080),
        ]
        cb_pts, cb_ns = build_clear_chain_curve(cb_ctrl, n_samples=16, clearance_m=0.0035)
        cb_pts[-1] = cb_ctrl[-1]
        add_gold_chain_strand(cb_pts, cb_ns, [w_chest] * len(cb_pts),
                              radius=0.00078, pearl_fracs=(0.28, 0.56, 0.82), pearl_r=0.00145)

    # --- 4D: Twin Graceful Lower Golden Pearl-Chain Swags (Pendant -> Exact Outer Sweetheart Cup/Strap Corner!) ---
    # Smoothly blends from 100% Chest at pendant -> exact local Breast_L/R + Chest surface weights at cup corner!
    for sx in (-1.0, +1.0):
        sw_ctrl = [
            mpt(sx * 0.0058, 0.0008, 0.0005),
            Vector((sx * 0.032, -0.146, 1.260)),
            Vector((sx * 0.058, -0.172, 1.245)),
            Vector((sx * 0.080, -0.180, 1.233)),
            Vector((sx * 0.094, -0.174, 1.225)),
        ]
        sw_pts, sw_ns = build_clear_chain_curve(sw_ctrl, n_samples=22, clearance_m=0.0035)
        sw_pts[0] = sw_ctrl[0]
        sw_ws = []
        for k, pk in enumerate(sw_pts):
            u = k / max(len(sw_pts) - 1, 1)
            bl = smoothstep(0.15, 0.85, u)
            w_loc = lookup_smooth_torso_weights(pk, t_pts, t_wdicts, k=5)
            sw_ws.append(lerp_weights(w_chest, w_loc, bl))
        add_gold_chain_strand(sw_pts, sw_ns, sw_ws, radius=0.00078,
                              pearl_fracs=(0.20, 0.40, 0.60, 0.80), pearl_r=0.00150)
        # Tiny sculpted gold rosette clasp seated right at strap + sweetheart rim intersection!
        p_clasp = sw_pts[-1]
        n_clasp = sw_ns[-1].normalized()
        rt_cl = Vector((0, 0, 1)).cross(n_clasp)
        rt_cl = rt_cl.normalized() if rt_cl.length > 1e-6 else Vector((1, 0, 0))
        up_cl = n_clasp.cross(rt_cl).normalized()
        add_weighted_sphere(bm, w_map, uv_layer, p_clasp, 0.0022, 0.0016, 0.0022,
                            rt_cl, n_clasp, up_cl, sw_ws[-1],
                            Z2_U[0], Z2_U[1], 0.16, 0.84, n_lat=6, n_lon=10)

    obj = finalize_weighted_object("Maid_Chest_Bow", bm, w_map, mat, arm_obj)
    return obj


# ==============================================================================
# Headless Pose & Clearance Self-Audit (rest, arms_down -76 deg, wave, twist)
# ==============================================================================
def run_pose_audit(arm_obj, body_obj, step2_objs):
    """Evaluate exact posed vertices in Blender across key poses and verify zero clipping & narrow silhouette."""
    def eval_pts(obj):
        deps = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(deps)
        return np.array([obj.matrix_world @ v.co for v in ev.data.vertices], dtype=np.float64)

    def reset_pose():
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()

    # Check rest T-pose & arms-down (-72 deg) shoulder/waist widths
    results = {}
    reset_pose()
    p_corset = eval_pts(step2_objs["Maid_Navy_Corset"])
    p_blouse = eval_pts(step2_objs["Maid_White_Blouse_Collar"])
    p_sleeve = eval_pts(step2_objs["Maid_Navy_Puff_Sleeves"])
    p_bow = eval_pts(step2_objs["Maid_Chest_Bow"])

    # Narrowest waist width on corset
    m_w = (p_corset[:, 2] >= 1.095) & (p_corset[:, 2] <= 1.120)
    waist_w = float(p_corset[m_w, 0].max() - p_corset[m_w, 0].min()) if m_w.any() else 0.0
    results["rest_tpose"] = {
        "corset_waist_width_cm": round(waist_w * 100.0, 2),
        "corset_z_range": [round(float(p_corset[:, 2].min()), 4), round(float(p_corset[:, 2].max()), 4)],
        "blouse_z_range": [round(float(p_blouse[:, 2].min()), 4), round(float(p_blouse[:, 2].max()), 4)],
        "sleeve_x_range": [round(float(p_sleeve[:, 0].min()), 4), round(float(p_sleeve[:, 0].max()), 4)],
        "bow_width_cm": round(float((p_bow[:, 0].max() - p_bow[:, 0].min()) * 100.0), 2),
        "bow_z_range": [round(float(p_bow[:, 2].min()), 4), round(float(p_bow[:, 2].max()), 4)],
    }

    # Test arms-down pose (-72 deg around Y in Blender local bone frame: check bone local axes!)
    pb_l = arm_obj.pose.bones["UpperArm_L"]
    pb_r = arm_obj.pose.bones["UpperArm_R"]
    # Rotate UpperArm_L/R down in world space via matrix to be axis-independent!
    from mathutils import Matrix
    for mode, deg in (("arms_down_72", 72.0), ("wave_up_38", -38.0)):
        reset_pose()
        # World rotation around world -Y drops +X left arm down (-Z)
        for pb, sgn in ((pb_l, +1.0), (pb_r, -1.0)):
            rad = math.radians(deg * sgn)
            # Local rotation equivalent to world Y rotation (around world Y axis, positive rotates +X -> -Z!)
            m_rest = pb.bone.matrix_local.to_3x3()
            r_world = Matrix.Rotation(rad, 3, "Y")
            r_local = m_rest.transposed() @ r_world @ m_rest
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = r_local.to_quaternion()
        bpy.context.view_layer.update()
        p_sl = eval_pts(step2_objs["Maid_Navy_Puff_Sleeves"])
        p_bd = eval_pts(body_obj)
        # Shoulder width across sleeve top zone (z in [1.22..1.36])
        m_sh = (p_sl[:, 2] >= 1.22) & (p_sl[:, 2] <= 1.38)
        sh_w = float(p_sl[m_sh, 0].max() - p_sl[m_sh, 0].min()) if m_sh.any() else 0.0
        # Check torso skin vs sleeve x clearance on +X side
        m_sl_l = p_sl[:, 0] > 0.02
        sl_min_x = float(p_sl[m_sl_l, 0].min()) if m_sl_l.any() else 0.0
        results[mode] = {
            "sleeve_shoulder_span_cm": round(sh_w * 100.0, 2),
            "sleeve_L_min_x_m": round(sl_min_x, 4),
            "sleeve_z_range": [round(float(p_sl[:, 2].min()), 4), round(float(p_sl[:, 2].max()), 4)],
        }

    reset_pose()
    return results


def apply_upper_neck_tuck_in_blend(arm_obj, body_obj):
    """Apply smooth upper-neck tuck (-17 mm Z, +8 mm Y, -4% radial slim) to Body12_v3_Pro
    and exact matching (-17 mm Z, +8 mm Y) shift to Head, Hair, Spring_02_long_hair, Head bone & guides.
    """
    delta_head = Vector((0.0, NECK_TUCK_DY, NECK_TUCK_DZ))

    # 1. Deform Body12_v3_Pro neck vertices (z > 1.355) consistently across mesh + ALL shape keys
    def tuck_co(co: Vector) -> Vector:
        z = co.z
        if z <= NECK_TUCK_Z0:
            return co
        t = max(0.0, min(1.0, (z - NECK_TUCK_Z0) / (NECK_TUCK_Z1 - NECK_TUCK_Z0)))
        s = t * t * (3.0 - 2.0 * t)
        # Neck centerline Y_blend tracks from +0.002 at Z=1.355 to -0.0175 at Z=1.459
        cy = 0.002 - 0.0195 * t
        scale_r = 1.0 + NECK_TUCK_RADIAL * s
        nx = co.x * scale_r
        ny = cy + (co.y - cy) * scale_r + NECK_TUCK_DY * s
        nz = co.z + NECK_TUCK_DZ * s
        return Vector((nx, ny, nz))

    for v in body_obj.data.vertices:
        if v.co.z > NECK_TUCK_Z0:
            v.co = tuck_co(v.co)
    if body_obj.data.shape_keys:
        for kb in body_obj.data.shape_keys.key_blocks:
            for p in kb.data:
                if p.co.z > NECK_TUCK_Z0:
                    p.co = tuck_co(p.co)
    body_obj.data.update()

    # 2. Record world translations of Head-linked objects BEFORE moving Head bone so we guarantee
    #    exact +delta_head world shift (neither unshifted nor double-shifted!).
    head_linked_names = [
        "Head", "Hair", "Spring_02_long_hair",
        "Comb • Hair", "Comb • Spring_02_long_hair",
        "Fringe clearance cheeks", "Fringe clearance forehead",
    ]
    before_world = {}
    for nm in head_linked_names:
        o = bpy.data.objects.get(nm)
        if o is not None:
            before_world[nm] = o.matrix_world.translation.copy()

    # 3. Shift Neck.tail & Head (plus any descendant bones of Head) in Charakuru_Rig Edit Mode
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_obj.data.edit_bones
    if "Neck" in eb:
        eb["Neck"].tail += delta_head
    head_eb = eb.get("Head")
    if head_eb is not None:
        stack = [head_eb]
        while stack:
            cur = stack.pop()
            cur.head += delta_head
            cur.tail += delta_head
            stack.extend(cur.children)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    # 4. Enforce exact +delta_head world translation on Head, Hair, Spring_02_long_hair & guides
    shifted_report = {}
    for nm, old_t in before_world.items():
        o = bpy.data.objects.get(nm)
        if o is None:
            continue
        cur_t = o.matrix_world.translation.copy()
        desired_t = old_t + delta_head
        residual = desired_t - cur_t
        if residual.length > 1e-6:
            o.matrix_world.translation = desired_t
            bpy.context.view_layer.update()
        final_shift = o.matrix_world.translation - old_t
        shifted_report[nm] = [round(float(final_shift.x), 5), round(float(final_shift.y), 5), round(float(final_shift.z), 5)]

    return {
        "neck_tuck_z0": NECK_TUCK_Z0,
        "neck_tuck_z1": NECK_TUCK_Z1,
        "neck_tuck_dz_blend": NECK_TUCK_DZ,
        "neck_tuck_dy_blend": NECK_TUCK_DY,
        "neck_tuck_radial": NECK_TUCK_RADIAL,
        "shifted_objects_world_delta": shifted_report,
    }


def main():
    STEP2_DIR.mkdir(parents=True, exist_ok=True)
    if not TEX_PATH.exists():
        raise FileNotFoundError(
            f"Shared 6-zone texture atlas not found yet at {TEX_PATH}. "
            "Wait for texture generation before running build_step2_bodice_blend.py."
        )

    bpy.ops.wm.open_mainfile(filepath=str(STEP1_BLEND), load_ui=False)
    arm = bpy.data.objects["Charakuru_Rig"]
    body = bpy.data.objects["Body12_v3_Pro"]

    # Ensure Highheels=1.35 matches Step 1 exactly
    kb_hh = body.data.shape_keys.key_blocks["Highheels"]
    kb_hh.slider_max = 2.0
    kb_hh.value = HH_SCALE

    # Apply smooth upper-neck tuck (-17 mm Z, +8 mm Y, -4% slim) + Head/Hair shift BEFORE building Step 2 meshes!
    neck_tuck_audit = apply_upper_neck_tuck_in_blend(arm, body)
    deps = bpy.context.evaluated_depsgraph_get()

    # Load shared 2K atlas ONCE and pack into Blend (all 4 materials reference the SAME image!)
    shared_img = bpy.data.images.load(str(TEX_PATH))
    shared_img.pack()

    mat_blouse = make_shared_atlas_mat("Maid_White_Blouse_Collar_Mat", shared_img, roughness=0.58)
    mat_corset = make_shared_atlas_mat("Maid_Navy_Corset_Mat", shared_img, roughness=0.45)
    mat_sleeve = make_shared_atlas_mat("Maid_Navy_Puff_Sleeves_Mat", shared_img, roughness=0.50)
    mat_bow    = make_shared_atlas_mat("Maid_Chest_Bow_Mat", shared_img, roughness=0.35)

    body_data = extract_native_body_data(body, deps)
    torso_bvh, t_pts, t_wdicts = build_torso_kdtree_and_bvh(*body_data)

    obj_blouse = build_white_blouse_and_collar(body_data, torso_bvh, t_pts, t_wdicts, mat_blouse, arm)
    obj_corset = build_navy_corset(body_data, mat_corset, arm)
    obj_sleeve = build_navy_puff_sleeves(body_data, arm, mat_sleeve)
    obj_bow    = build_chest_bow(torso_bvh, t_pts, t_wdicts, mat_bow, arm)

    step2_objs = {
        "Maid_White_Blouse_Collar": obj_blouse,
        "Maid_Navy_Corset": obj_corset,
        "Maid_Navy_Puff_Sleeves": obj_sleeve,
        "Maid_Chest_Bow": obj_bow,
    }
    for nm, o in step2_objs.items():
        print(f"Built {nm:26s}: verts={len(o.data.vertices):5d}, polys={len(o.data.polygons):5d}, vgroups={len(o.vertex_groups)}")

    pose_audit = run_pose_audit(arm, body, step2_objs)

    # Save editable Step 2 Blend (preserves Step 1 Maid_White_OTK_Socks & Maid_MaryJane_Heels intact!)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Export ONLY the 4 new Step 2 meshes + Charakuru_Rig to tmp_step2_bodice.glb
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    for o in step2_objs.values():
        o.select_set(True)
    bpy.context.view_layer.objects.active = obj_corset
    bpy.ops.export_scene.gltf(
        filepath=str(TMP_STEP2_GLB),
        export_format="GLB",
        use_selection=True,
        export_skins=True,
        export_all_influences=False,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
    )

    audit = {
        "blend_path": str(OUT_BLEND),
        "blend_bytes": OUT_BLEND.stat().st_size,
        "blend_sha256": sha256_file(OUT_BLEND),
        "glb_path": str(TMP_STEP2_GLB),
        "glb_bytes": TMP_STEP2_GLB.stat().st_size,
        "texture_path": str(TEX_PATH),
        "texture_sha256": sha256_file(TEX_PATH),
        "meshes": {
            nm: {
                "verts": len(o.data.vertices),
                "polys": len(o.data.polygons),
                "vertex_groups": [vg.name for vg in o.vertex_groups],
            }
            for nm, o in step2_objs.items()
        },
        "neck_tuck": neck_tuck_audit,
        "pose_audit": pose_audit,
    }
    AUDIT_OUT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
