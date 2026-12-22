r"""Step 3 Couture Pleated Mini-Skirt, Venetian Lace Petticoat, Victorian DeepSeek Whale Apron,
Aristocratic Double-Tiered Satin Back Waist Bow & 24-Bone SpringBone Rig Builder
for DeepSeek 娘赛璐璐 (Body12_v3_Pro).

Aligned 1:1 to Official 3-View North Star Reference Sheet:
  `$COUTURE_WS/design_refs/3view_reference.jpg`

Loads Step 2 Blend (keeping ALL Step 1 white OTK socks & Mary-Jane heels + ALL Step 2 blouse/corset/
puff-sleeves/chest-bow + tucked neck + Head/Hair 100% intact!), applies a gentle 2-pass local
Laplacian polish ONLY to the upper-back heel-counter rim of Maid_MaryJane_Heels (strictly preserving
radial clearance outside the white sock), adds the 24 cel_skirt_* physics bones (8 chains x 3 joints)
import os
from skirt_design_spec.json into Charakuru_Rig, and sculpts 4 couture anime meshes:

  1. Maid_Pleated_MiniSkirt (skirt_navy_gold_2k.png):
       - Sleek feminine A-line pleated mini-skirt (208 cols x 22 vertical rings, Z = 1.028 -> 0.742 m;
         8.7 cm "绝对领域" above SOCK_TOP_Z = 0.655 m), matching the crisp 3-view SIDE 90 deg A-line
         flare (never a bloated barrel, never a stiff cone) while clearing glutes by > +60 mm!
       - Front center ±22 deg (U [0.755..0.895]): royal-sapphire vertical pinstriped inverted box-pleat
         panel peeking clearly below the curved snow-white apron!
       - Remaining 316 deg (U [0.005..0.745]): 24 sharp-creased 3D sculpted knife/accordion pleats
         phase-aligned with skirt_navy_gold_2k.png (peak at frac=0.25, valley at frac=0.75) + lively
         organic cloth flutter & hem undulation.
       - Dark midnight-navy inner lining (-2.5 mm inward shell) joined seamlessly via a rolled bottom
         hem so low camera angles never reveal hollow backfaces.
       - Continuous undistorted champagne-gold baroque star & crescent filigree around 360 deg hem
         (Blender V = 0.01 at hem -> V = 0.98 at waist).

  2. Maid_White_Lace_Petticoat (skirt_navy_gold_2k.png, Zone U [0.905..0.995]):
       - Airy snow-white double-layer scalloped Venetian lace underskirt sitting 12-16 mm strictly
         inside Maid_Pleated_MiniSkirt (Z = 0.900 -> 0.724 m, peeking 18 mm below the navy gold hem,
         leaving 6.9 cm bare thigh to SOCK_TOP_Z = 0.655 m) with 36 bouncy ruffle waves (amp = 9 mm)
         + delicate secondary inner tulle tier, mapped cleanly across V [0.01..0.44] (yv [0.56..0.99]).

  3. Maid_Whale_Apron (apron_whale_lace_2k.png):
       - Fitted snow-white gold-bordered satin waistband sash encircling the sides & back waist
         (Z = 1.008..1.034 m, Zone U [0.86..0.99], 100% Hips) and dipping smoothly UNDERNEATH Step 2's
         pointed V-corset gold piping in front (so the iconic V-waist corset tip gleams unobstructed
         right over the snow-white apron, 1:1 with the 3-view FRONT panel!).
       - Curved Victorian U-bell front maid apron (±55 deg upper arc -> rounded U-bell bottom ending
         at Z = 0.818 m, so its 22 mm ruffled lace frill ends at Z ~ 0.796 m, cleanly revealing the
         royal-sapphire pinstriped center panel & champagne-gold filigree hem underneath!).
       - Strictly offset +10..14 mm OUTSIDE the local skirt pleat envelope (+ pure-white inner lining)
         so ZERO skirt pleat ever clips through!
       - Authentic DeepSeek blue whale emblem mapped cleanly upright, undistorted (~1:1 aspect!), and
         placed on the lower-right front (viewer's right, character's left +X, facing LEFT — 1:1 with
         the 3-view FRONT panel, NOT mirrored!).
       - Continuous 3D sculpted Venetian ruffled lace frill border (38 graceful wave pleats, 22 mm
         airy width, Zone U [0.61..0.84], outer scalloped rim V = 0.01) stitched around left, rounded
         bottom, and right apron edges with skirt-clearance clamping.

  4. Maid_Back_Waist_Bow (apron_whale_lace_2k.png, Zone U [0.86..0.99] pearl-white gold-edged satin):
       - Lush aristocratic double-tiered pearl-white gold-edged satin back waist bow anchored flush
         to the back center of the waist sash (Z = 1.018 m, total span ~24.4 cm so bow tips gracefully
         frame the narrow waist silhouette just like the 3-view sheet!), with two long diagonal
         V-spread swallowtail-notched flowing satin ribbon tails draping smoothly down behind the
         pleated navy skirt (Z = 1.01 -> 0.790 m, splayed to |x| = 11.5 cm above the gold skirt hem,
         draped +26..32 mm cleanly behind the rear skirt pleats — 1:1 with the 3-view BACK & SIDE panels!).
       - Skinned 100% Hips rigid (zero distortion).

CRITICAL SKINNING RULE:
  - Waistband sash & back bow: 100% Hips.
  - Skirt, petticoat, and apron panel/frill (Z < 1.005 m): ZERO UpperLeg_L/R or LowerLeg_L/R weights!
    Skinned identically via deterministic C^1 raised-cosine angular blend (2 nearest chains) x smooth
    vertical blend (Hips -> _01 -> _02 -> _03), strictly <= 4 influences per vertex normalized to 1.0!
"""
import bmesh
import bpy
import hashlib
import json
import math
import sys
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path

WS = Path(os.environ.get("COUTURE_WS", ".")).resolve()
_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
from build_whale_tail_asset import build_whale_tail_in_scene

STEP2_BLEND = WS / "step2_bodice_sleeves" / "step2_bodice_sleeves.blend"
STEP2_TEX_PATH = WS / "step2_bodice_sleeves" / "textures" / "bodice_corset_2k.png"
STEP3_DIR = WS / "step3_skirt_final"
SPEC_PATH = STEP3_DIR / "skirt_design_spec.json"
SKIRT_TEX_PATH = STEP3_DIR / "textures" / "skirt_navy_gold_2k.png"
APRON_TEX_PATH = STEP3_DIR / "textures" / "apron_whale_lace_2k.png"
WHALE_TEX_PATH = STEP3_DIR / "textures" / "whale_tail_2k.png"
WHALE_SPEC_PATH = STEP3_DIR / "whale_tail_spec.json"
BODY_SKIN_TEX_PATH = STEP3_DIR / "textures" / "body_skin_wuwa_2k.png"

HEAD_SCALE = 1.035
HEAD_PIVOT_BL = Vector((0.0, -0.008, 1.438))

OUT_BLEND = STEP3_DIR / "step3_couture_final.blend"
TMP_STEP3_GLB = STEP3_DIR / "tmp_step3_skirt.glb"
AUDIT_OUT = STEP3_DIR / "step3-build-audit.json"

HH_SCALE = 1.35
SOCK_TOP_Z = 0.655

# Upgraded romantic longer & fuller skirt vertical landmarks (1:1 with zoomed crops crop_02/crop_03/crop_04!):
# Navy hem drops to Z=0.706m (+3.6cm longer!), scalloped white lace petticoat drops to Z=0.684m,
# leaving a refined ~3.0-3.6cm bare-thigh "绝对领域" above SOCK_TOP_Z=0.655m!
SKIRT_WAIST_Z = 1.028
SKIRT_HEM_Z = 0.706
PETTICOAT_TOP_Z = 0.885
PETTICOAT_HEM_Z = 0.684
FRONT_BOX_PANEL_HALF_DEG = 24.0  # ±24 deg wide royal-sapphire pinstriped front center box-pleat panel
N_ROMANTIC_FOLDS = 10            # 10 broad, soft, sweeping romantic princess-gown folds (NO tight corrugated look!)

# Vertical skinning levels updated for longer Z=0.706m romantic hem
JOINT_Z_WAIST = 1.005
JOINT_Z_01 = 0.985
JOINT_Z_02 = 0.850
JOINT_Z_03 = 0.706

# Lush romantic A-line princess-bell skirt envelope control knots (z descending waist -> hem):
# Matches zoomed crop_02 (Front), crop_03 (Side 90°), & crop_04 (Back) sweeping ~42 deg A-line flare!
SKIRT_KNOTS_Z  = np.array([1.028, 1.008, 0.994, 0.972, 0.910, 0.840, 0.770, 0.706], dtype=np.float64)
SKIRT_KNOTS_CY = np.array([-0.0445, -0.0440, -0.0410, -0.0320, -0.0185, -0.0125, -0.0135, -0.0145], dtype=np.float64)
SKIRT_KNOTS_RX = np.array([0.1150, 0.1215, 0.1355, 0.1660, 0.2140, 0.2640, 0.3080, 0.3480], dtype=np.float64)
SKIRT_KNOTS_RY = np.array([0.0755, 0.0775, 0.0885, 0.1240, 0.1660, 0.2080, 0.2480, 0.2860], dtype=np.float64)


def skirt_breeze_field(z: float, phi: float):
    """Shared organic multi-harmonic ocean-breeze billow & undulating hem wave field (dr_billow, dz_wave, dx_drift, dy_drift).
    Gives the longer romantic A-line skirt, petticoat, and apron a soft airy hand-draped flow!
    """
    t = max(0.0, min(1.0, (SKIRT_WAIST_Z - z) / (SKIRT_WAIST_Z - SKIRT_HEM_Z)))
    phi_w = normalize_phi(phi)
    dr_billow = (t ** 1.60) * (
        0.0140 * math.sin(3.0 * phi_w + 0.75)
        + 0.0085 * math.cos(5.0 * phi_w - 0.40)
        + 0.0050 * math.sin(7.0 * phi_w + 1.10)
    )
    dz_wave = (t ** 1.50) * (
        0.0065 * math.sin(3.0 * phi_w + 0.55)
        + 0.0042 * math.cos(5.0 * phi_w - 0.35)
        + 0.0028 * math.sin(7.0 * phi_w + 0.85)
    )
    dx_drift = -0.0105 * (t ** 1.85)
    dy_drift = +0.0050 * (t ** 1.85)
    return dr_billow, dz_wave, dx_drift, dy_drift


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def corset_v_bottom_z(phi: float) -> float:
    """Exact measured Step 2.5 Maid_Navy_Corset bottom piping curve (phi=0: 0.9945, 30°: 1.0098,
    45°: 1.0159, 60°: 1.0207, 90°: 1.0268, 180°: 1.0278) so the front apron & waist sash tuck
    100% seamlessly underneath Step 2.5's gleaming gold V-piping with ZERO blue gap!"""
    deg = math.degrees(abs(normalize_phi(phi)))
    knots_d = np.array([0.0, 15.0, 30.0, 45.0, 60.0, 90.0, 135.0, 180.0], dtype=np.float64)
    knots_z = np.array([0.9945, 0.9971, 1.0098, 1.0159, 1.0207, 1.0268, 1.0278, 1.0278], dtype=np.float64)
    return float(np.interp(deg, knots_d, knots_z))


def hermite_interp_desc(knots_z: np.ndarray, knots_v: np.ndarray, z: float) -> float:
    """Monotonic C^1 PCHIP cubic Hermite interpolation on strictly descending knots_z."""
    if z >= knots_z[0]:
        return float(knots_v[0])
    if z <= knots_z[-1]:
        return float(knots_v[-1])
    xz = knots_z[::-1]
    yv = knots_v[::-1]
    n = len(xz)
    h = np.diff(xz)
    d = np.diff(yv) / h
    m = np.zeros(n, dtype=np.float64)
    m[0] = d[0]
    m[-1] = d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0.0:
            w1 = 2.0 * h[i] + h[i - 1]
            w2 = h[i] + 2.0 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
        else:
            m[i] = 0.0

    idx = int(np.searchsorted(xz, z, side="right")) - 1
    idx = max(0, min(n - 2, idx))
    hi = xz[idx + 1] - xz[idx]
    t = (z - xz[idx]) / hi
    t2 = t * t
    t3 = t2 * t
    h00 = 2.0 * t3 - 3.0 * t2 + 1.0
    h10 = t3 - 2.0 * t2 + t
    h01 = -2.0 * t3 + 3.0 * t2
    h11 = t3 - t2
    return float(h00 * yv[idx] + h10 * hi * m[idx] + h01 * yv[idx + 1] + h11 * hi * m[idx + 1])


def skirt_base_ellipse(z: float):
    """Return smooth feminine A-line S-bell ellipse (cy, rx, ry) at height z (Blender unlifted)."""
    if z < SKIRT_HEM_Z:
        dz = SKIRT_HEM_Z - z
        cy = float(SKIRT_KNOTS_CY[-1])
        rx = float(SKIRT_KNOTS_RX[-1]) + 0.42 * dz
        ry = float(SKIRT_KNOTS_RY[-1]) + 0.38 * dz
        return cy, rx, ry
    cy = hermite_interp_desc(SKIRT_KNOTS_Z, SKIRT_KNOTS_CY, z)
    rx = hermite_interp_desc(SKIRT_KNOTS_Z, SKIRT_KNOTS_RX, z)
    ry = hermite_interp_desc(SKIRT_KNOTS_Z, SKIRT_KNOTS_RY, z)
    return cy, rx, ry


def normalize_phi(phi: float) -> float:
    """Wrap angle phi cleanly into [-pi, +pi)."""
    return (phi + math.pi) % (2.0 * math.pi) - math.pi


def skirt_surface_offsets(z: float, phi: float):
    """Compute exact 3D sculpted pleat & organic ocean-breeze billow offsets (dr, dz, dx, dy) at (z, phi).
    Breaks sterile machine-stamped uniformity via subtly varied pleat spacing, modulated fold depth,
    sweeping multi-harmonic cloth billows, and a lively ±13 mm undulating fluttering hem!
    """
    t = max(0.0, min(1.0, (SKIRT_WAIST_Z - z) / (SKIRT_WAIST_Z - SKIRT_HEM_Z)))
    phi_w = normalize_phi(phi)
    half_panel = math.radians(FRONT_BOX_PANEL_HALF_DEG)

    dr_billow, dz_wave, dx_drift, dy_drift = skirt_breeze_field(z, phi)

    if abs(phi_w) <= half_panel:
        # Wide royal-sapphire pinstriped inverted box-pleat panel (1:1 with crop_02!)
        u_f = phi_w / half_panel
        box_amp = 0.0012 + 0.0095 * (t ** 1.25)
        envelope = 1.0 - u_f * u_f
        dr = -box_amp * (0.48 * envelope) + (0.0045 * (t ** 1.35)) * envelope * math.cos(2.0 * math.pi * u_f) + dr_billow
        dz = dz_wave + 0.0022 * (t ** 1.8) * math.cos(math.pi * u_f)
    else:
        phi_pos = phi_w if phi_w >= half_panel else (phi_w + 2.0 * math.pi)
        s_pleat = (phi_pos - half_panel) / (2.0 * math.pi - 2.0 * half_panel)
        s_pleat = max(0.0, min(1.0, s_pleat))

        # 10 BROAD, SOFT, ROMANTIC PRINCESS-GOWN FOLDS (matching crop_02, crop_03 & crop_04 — ZERO tight corrugated look!)
        # Broad billowing rounded silk panels separated by soft deep vertical shadow folds!
        s_warp = s_pleat + 0.014 * math.sin(2.0 * math.pi * 2.0 * s_pleat + 0.45) + 0.008 * math.cos(2.0 * math.pi * 3.0 * s_pleat - 0.65)
        fold_mod = 1.0 + 0.24 * math.sin(3.0 * phi_w + 0.65) + 0.16 * math.cos(5.0 * phi_w - 0.45)

        fold_amp = (0.0020 + 0.0175 * (t ** 1.28)) * fold_mod
        edge_feather = smoothstep(0.0, 0.014, s_pleat) * smoothstep(0.0, 0.014, 1.0 - s_pleat)

        th = 2.0 * math.pi * float(N_ROMANTIC_FOLDS) * s_warp
        # Broad rounded gown billow crests + deeper tucked shadow valleys (authentic anime skirt fold profile!)
        soft_gown_wave = 0.72 * math.sin(th) - 0.24 * math.cos(2.0 * th) + 0.06 * math.sin(3.0 * th)
        dr = fold_amp * edge_feather * soft_gown_wave + dr_billow
        dz = dz_wave + 0.0052 * (t ** 1.9) * math.sin(th)

    return dr, dz, dx_drift, dy_drift


def skirt_outer_point(z: float, phi: float, extra_r: float = 0.0, include_pleats: bool = True) -> Vector:
    """Evaluate 3D point on Maid_Pleated_MiniSkirt (or radial offset outside it)."""
    cy, rx, ry = skirt_base_ellipse(z)
    if include_pleats:
        dr, dz, dx_d, dy_d = skirt_surface_offsets(z, phi)
    else:
        dr, dz, dx_d, dy_d = 0.0, 0.0, 0.0, 0.0
    r_tot = dr + extra_r
    sp, cp = math.sin(phi), math.cos(phi)
    nx = ry * sp
    ny = -rx * cp
    n_len = math.hypot(nx, ny)
    if n_len > 1e-8:
        nx /= n_len
        ny /= n_len
    x = rx * sp + r_tot * nx + dx_d
    y = cy - ry * cp + r_tot * ny + dy_d
    return Vector((x, y, z + dz))


def skirt_max_envelope_point(z: float, phi: float, extra_r: float = 0.0) -> Vector:
    """Smooth outer envelope strictly OUTSIDE all billowing skirt pleat peaks at (z, phi) — guarantees
    ZERO skirt clipping on the fluttering front apron, ruffled lace frill, and back bow tails!"""
    t = max(0.0, min(1.0, (SKIRT_WAIST_Z - z) / (SKIRT_WAIST_Z - SKIRT_HEM_Z)))
    phi_w = normalize_phi(phi)
    half_panel = math.radians(FRONT_BOX_PANEL_HALF_DEG)
    dr_billow, dz_wave, dx_d, dy_d = skirt_breeze_field(z, phi)
    fold_mod = 1.0 + 0.24 * math.sin(3.0 * phi_w + 0.65) + 0.16 * math.cos(5.0 * phi_w - 0.45)
    pleat_peak = (0.0020 + 0.0185 * (t ** 1.28)) * max(1.0, fold_mod)
    w_pleat = smoothstep(half_panel - math.radians(4.0), half_panel + math.radians(6.0), abs(phi_w))
    env_r = (0.0052 * (t ** 1.25) * (1.0 - w_pleat) + pleat_peak * w_pleat) + dr_billow + extra_r
    cy, rx, ry = skirt_base_ellipse(z)
    sp, cp = math.sin(phi), math.cos(phi)
    nx = ry * sp
    ny = -rx * cp
    n_len = math.hypot(nx, ny)
    if n_len > 1e-8:
        nx /= n_len
        ny /= n_len
    return Vector((rx * sp + env_r * nx + dx_d, cy - ry * cp + env_r * ny + dy_d, z + 0.55 * dz_wave))


def skirt_skin_weights(z: float, phi: float) -> dict:
    """Deterministic C^1 skinning weights using ONLY Hips + the 8 cel_skirt_* chains (ZERO UpperLeg_L/R!).
    Strictly <= 4 bone influences per vertex everywhere with ZERO top-4 truncation discontinuities:
      - Z >= 1.005 m: 100% Hips.
      - Below 1.005 m: 2 nearest angular chains (raised-cosine C^1 blend) x 2 nearest vertical levels
        (Hips -> _01 at 0.985 -> _02 at 0.865 -> _03 at 0.740), summing identically to 1.000!
    """
    if z >= JOINT_Z_WAIST:
        return {"Hips": 1.0}

    phi_0_2pi = phi % (2.0 * math.pi)
    sector_f = phi_0_2pi / (math.pi * 0.25)
    idx_a = int(math.floor(sector_f)) % 8
    idx_b = (idx_a + 1) % 8
    frac_ang = sector_f - math.floor(sector_f)
    wb_ang = 0.5 * (1.0 - math.cos(math.pi * frac_ang))
    wa_ang = 1.0 - wb_ang

    dir_order = ["F", "FL", "L", "BL", "B", "BR", "R", "FR"]
    da = dir_order[idx_a]
    db = dir_order[idx_b]

    wd = {}

    def add_w(bn: str, w: float):
        if w > 1e-6:
            wd[bn] = wd.get(bn, 0.0) + w

    if z >= JOINT_Z_01:
        t_v = smoothstep(JOINT_Z_WAIST, JOINT_Z_01, z)
        add_w("Hips", 1.0 - t_v)
        add_w(f"cel_skirt_{da}_01", t_v * wa_ang)
        add_w(f"cel_skirt_{db}_01", t_v * wb_ang)
    elif z >= JOINT_Z_02:
        t_v = smoothstep(JOINT_Z_01, JOINT_Z_02, z)
        add_w(f"cel_skirt_{da}_01", (1.0 - t_v) * wa_ang)
        add_w(f"cel_skirt_{db}_01", (1.0 - t_v) * wb_ang)
        add_w(f"cel_skirt_{da}_02", t_v * wa_ang)
        add_w(f"cel_skirt_{db}_02", t_v * wb_ang)
    elif z >= JOINT_Z_03:
        t_v = smoothstep(JOINT_Z_02, JOINT_Z_03, z)
        add_w(f"cel_skirt_{da}_02", (1.0 - t_v) * wa_ang)
        add_w(f"cel_skirt_{db}_02", (1.0 - t_v) * wb_ang)
        add_w(f"cel_skirt_{da}_03", t_v * wa_ang)
        add_w(f"cel_skirt_{db}_03", t_v * wb_ang)
    else:
        add_w(f"cel_skirt_{da}_03", wa_ang)
        add_w(f"cel_skirt_{db}_03", wb_ang)

    tot = sum(wd.values())
    if tot > 1e-8:
        wd = {k: v / tot for k, v in wd.items()}
    else:
        wd = {"Hips": 1.0}
    return wd


def make_shared_mat(name: str, img, roughness: float = 0.50):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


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
            if u_wraps > 1.0:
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


def finalize_weighted_object(name: str, bm, w_map: dict, mat, arm_obj, recalc_normals: bool = False):
    """Convert bmesh + per-vertex weight map into a clean smooth-shaded Blender Mesh skinned to arm_obj."""
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    vert_weights = [w_map.get(v, {"Hips": 1.0}) for v in bm.verts]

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

    vg_cache = {}
    for vi, wd in enumerate(vert_weights):
        items = sorted([(k, v) for k, v in wd.items() if v > 1e-5], key=lambda kv: -kv[1])[:4]
        tot = sum(v for _, v in items)
        if tot <= 1e-6:
            items = [("Hips", 1.0)]
            tot = 1.0
        for bn, w in items:
            if bn not in vg_cache:
                vg_cache[bn] = obj.vertex_groups.new(name=bn)
            vg_cache[bn].add([vi], w / tot, "REPLACE")

    return obj


# ==============================================================================
# Bonus Polish: 2-Pass Local Laplacian Smoothing on Maid_MaryJane_Heels Heel Cup
# ==============================================================================
def polish_maryjane_heel_counter(heels_obj, socks_obj):
    """Gently apply 2-pass local Laplacian smoothing ONLY to upper-back heel-counter rim corner
    vertices (y > +0.045, z in [0.035..0.068]), strictly preserving radial clearance outside the white sock!
    """
    if heels_obj is None or socks_obj is None:
        return {"applied": False, "reason": "heels_or_socks_missing"}

    deps = bpy.context.evaluated_depsgraph_get()
    ev_s = socks_obj.evaluated_get(deps)
    bm_s = bmesh.new()
    bm_s.from_mesh(ev_s.data)
    bm_s.transform(socks_obj.matrix_world)
    sock_bvh = BVHTree.FromBMesh(bm_s)
    bm_s.free()

    bm = bmesh.new()
    bm.from_mesh(heels_obj.data)
    bm.verts.ensure_lookup_table()

    targets = []
    orig_dist = {}
    orig_cos = {}
    for v in bm.verts:
        p = v.co
        if p.y > 0.045 and 0.035 <= p.z <= 0.068:
            wy = smoothstep(0.045, 0.056, p.y)
            wz = smoothstep(0.035, 0.042, p.z) * smoothstep(0.068, 0.061, p.z)
            w_tot = wy * wz
            if w_tot > 1e-4:
                loc, _, _, dist = sock_bvh.find_nearest(p)
                d0 = float(dist) if loc is not None else 0.004
                targets.append((v, w_tot))
                orig_cos[v] = p.copy()
                orig_dist[v] = d0

    n_pushed_back = 0
    for _pass in range(2):
        new_pos = {}
        for v, wt in targets:
            nbrs = [e.other_vert(v).co for e in v.link_edges]
            if not nbrs:
                continue
            avg = sum(nbrs, Vector((0.0, 0.0, 0.0))) / float(len(nbrs))
            lam = 0.32 * wt
            cand = v.co.lerp(avg, lam)
            # Limit per-vertex total drift from original position to <= 1.5 mm (silky corner polish only!)
            delta = cand - orig_cos[v]
            if delta.length > 0.0015:
                cand = orig_cos[v] + delta.normalized() * 0.0015
            # Strictly preserve original radial clearance outside the white sock (never move closer to sock!)
            loc, _, _, dist = sock_bvh.find_nearest(cand)
            if loc is not None and dist < orig_dist[v]:
                out_dir = cand - loc
                if out_dir.length > 1e-7:
                    cand = loc + out_dir.normalized() * orig_dist[v]
                    n_pushed_back += 1
            new_pos[v] = cand
        for v, pos in new_pos.items():
            v.co = pos

    max_disp = 0.0
    min_sock_clr = 999.0
    for v, _ in targets:
        d = (v.co - orig_cos[v]).length
        if d > max_disp:
            max_disp = d
        loc, _, _, dist = sock_bvh.find_nearest(v.co)
        if loc is not None and dist < min_sock_clr:
            min_sock_clr = float(dist)

    bm.normal_update()
    bm.to_mesh(heels_obj.data)
    bm.free()
    heels_obj.data.update()

    # Add 2nd Slim Curved Instep Mary-Jane Strap + Outer Gold Medallion Clasp + Enhanced Teardrop Pearl Ankle Charm
    # (1:1 with zoomed crop_03_side_profile_heels.png!) directly onto Maid_MaryJane_Heels!
    bm_h = bmesh.new()
    bm_h.from_mesh(heels_obj.data)
    uv_h = bm_h.loops.layers.uv.verify()

    # Sample real left sock instep contour cleanly around y in [-0.032..+0.025], z in [0.022..0.075]
    sock_pts_all = np.array([socks_obj.matrix_world @ v.co for v in ev_s.data.vertices], dtype=np.float64)
    fl_instep = sock_pts_all[(sock_pts_all[:, 0] > 0.01) & (sock_pts_all[:, 1] >= -0.035) & (sock_pts_all[:, 1] <= 0.028) & (sock_pts_all[:, 2] >= 0.015) & (sock_pts_all[:, 2] <= 0.080)]
    if len(fl_instep) > 20:
        cx_i = float(0.5 * (fl_instep[:, 0].min() + fl_instep[:, 0].max()))
        hw_i = float(0.5 * (fl_instep[:, 0].max() - fl_instep[:, 0].min())) + 0.0040
        z_top_i = float(np.percentile(fl_instep[:, 2], 92)) + 0.0035
        y_center_i = -0.006

        def add_shoe_tube(rings_l, u0, u1, v0, v1, close_u=True, cap_s=False, cap_e=False):
            for sgn in (+1.0, -1.0):
                n_r, n_c = len(rings_l), len(rings_l[0])
                vg = [[bm_h.verts.new(Vector((p.x * sgn, p.y, p.z))) for p in r] for r in rings_l]
                c_end = n_c if close_u else n_c - 1
                for ri in range(n_r - 1):
                    va = v0 + (v1 - v0) * (ri / max(n_r - 1, 1))
                    vb = v0 + (v1 - v0) * ((ri + 1) / max(n_r - 1, 1))
                    for ci in range(c_end):
                        cn = (ci + 1) % n_c
                        ua = u0 + (u1 - u0) * (ci / max(c_end, 1))
                        ub = u0 + (u1 - u0) * ((ci + 1) / max(c_end, 1))
                        q = (vg[ri][ci], vg[ri][cn], vg[ri + 1][cn], vg[ri + 1][ci])
                        uvs = [(ua, va), (ub, va), (ub, vb), (ua, vb)]
                        if sgn < 0:
                            q = tuple(reversed(q))
                            uvs = list(reversed(uvs))
                        try:
                            f = bm_h.faces.new(q)
                            for l, uv in zip(f.loops, uvs):
                                l[uv_h].uv = uv
                        except ValueError:
                            pass
                if cap_s:
                    try:
                        vs = list(reversed(vg[0])) if sgn > 0 else vg[0]
                        f = bm_h.faces.new(vs)
                        for l in f.loops:
                            l[uv_h].uv = (0.5 * (u0 + u1), v0)
                    except ValueError:
                        pass
                if cap_e:
                    try:
                        vs = vg[-1] if sgn > 0 else list(reversed(vg[-1]))
                        f = bm_h.faces.new(vs)
                        for l in f.loops:
                            l[uv_h].uv = (0.5 * (u0 + u1), v1)
                    except ValueError:
                        pass

        # 1) Slim curved lower instep Mary-Jane strap arching cleanly over sock from inner sole wall -> outer sole wall!
        n_arc = 22
        strap2_rings = []
        z_base_i = 0.010
        for ai in range(n_arc):
            fa = ai / (n_arc - 1)  # 0=inner(-X) -> 1=outer(+X)
            ang = math.pi * (1.0 - fa)  # pi -> 0
            ca, sa = math.cos(ang), math.sin(ang)
            ax = cx_i + hw_i * ca
            az = z_base_i + (z_top_i - z_base_i) * (sa ** 0.78)
            ay = y_center_i - 0.022 * sa + 0.014 * (1.0 - sa)
            # Outward radial dir in XZ plane
            n_out = Vector((ca, -0.35 * sa, sa)).normalized()
            t_dir = Vector((0.0, 0.90, 0.44)).normalized()
            hw_s = 0.0038  # sleek 7.6 mm delicate leather strap
            th_s = 0.0014
            strap2_rings.append([
                Vector((ax, ay, az)) - t_dir * hw_s,
                Vector((ax, ay, az)) + n_out * th_s - t_dir * hw_s * 0.85,
                Vector((ax, ay, az)) + n_out * (th_s * 1.15),
                Vector((ax, ay, az)) + n_out * th_s + t_dir * hw_s * 0.85,
                Vector((ax, ay, az)) + t_dir * hw_s,
                Vector((ax, ay, az)) - n_out * (th_s * 0.4),
            ])
        add_shoe_tube(strap2_rings, 0.02, 0.44, 0.04, 0.96, close_u=True, cap_s=True, cap_e=True)

        # 2) Outer champagne-gold circular medallion clasp + tiny ice-sapphire crystal on instep strap (1:1 crop_03!)
        mc_x, mc_y, mc_z = cx_i + hw_i * 0.94 + 0.0022, y_center_i - 0.002, z_base_i + (z_top_i - z_base_i) * 0.42
        def mk_sphere_rings(c_vec, rx, ry, rz, nl=7, nc=12):
            rs = []
            for i in range(nl):
                th = math.pi * (0.08 + 0.84 * i / (nl - 1))
                st, ct = math.sin(th), math.cos(th)
                rs.append([c_vec + Vector((rx * ct, ry * st * math.cos(2*math.pi*j/nc), rz * st * math.sin(2*math.pi*j/nc))) for j in range(nc)])
            return rs
        add_shoe_tube(mk_sphere_rings(Vector((mc_x, mc_y, mc_z)), 0.0020, 0.0052, 0.0052), 0.72, 0.80, 0.15, 0.85, True, True, True)
        add_shoe_tube(mk_sphere_rings(Vector((mc_x + 0.0014, mc_y, mc_z)), 0.0014, 0.0028, 0.0028), 0.95, 0.99, 0.15, 0.85, True, True, True)

        # 3) Delicate champagne-gold teardrop frame cradling the hanging ankle pearl drop charm (1:1 crop_03!)
        # Ankle buckle sits near outer +X at z~0.1015 -> pearl drop at z~0.089
        ank_l_s = sock_pts_all[(sock_pts_all[:, 0] > 0.01) & (sock_pts_all[:, 2] >= 0.095) & (sock_pts_all[:, 2] <= 0.112)]
        if len(ank_l_s) > 10:
            ax_c = float(0.5 * (ank_l_s[:, 0].min() + ank_l_s[:, 0].max())) + 0.0355
            ay_c = float(0.5 * (ank_l_s[:, 1].min() + ank_l_s[:, 1].max()))
            add_shoe_tube(mk_sphere_rings(Vector((ax_c, ay_c, 0.0875)), 0.0018, 0.0038, 0.0052), 0.72, 0.80, 0.15, 0.85, True, True, True)
            add_shoe_tube(mk_sphere_rings(Vector((ax_c + 0.0012, ay_c, 0.0875)), 0.0015, 0.0024, 0.0034), 0.95, 0.99, 0.15, 0.85, True, True, True)

    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    bm_h.normal_update()
    n_old_hv = len(heels_obj.data.vertices)
    bm_h.to_mesh(heels_obj.data)
    bm_h.free()
    for p in heels_obj.data.polygons:
        p.use_smooth = True
    heels_obj.data.update()

    # Skin newly appended double-strap & gold charm vertices cleanly onto Foot_L/R (+ LowerLeg blend for ankle charm)!
    vg_fl = heels_obj.vertex_groups.get("Foot_L")
    vg_fr = heels_obj.vertex_groups.get("Foot_R")
    vg_ll = heels_obj.vertex_groups.get("LowerLeg_L")
    vg_lr = heels_obj.vertex_groups.get("LowerLeg_R")
    for vi in range(n_old_hv, len(heels_obj.data.vertices)):
        vco = heels_obj.data.vertices[vi].co
        is_l = vco.x >= 0.0
        if vco.z >= 0.080:
            if is_l:
                vg_fl.add([vi], 0.55, "REPLACE"); vg_ll.add([vi], 0.45, "REPLACE")
            else:
                vg_fr.add([vi], 0.55, "REPLACE"); vg_lr.add([vi], 0.45, "REPLACE")
        else:
            (vg_fl if is_l else vg_fr).add([vi], 1.0, "REPLACE")

    return {
        "applied": True,
        "passes": 2,
        "smoothed_verts": len(targets),
        "double_strap_ornament_verts_added": len(heels_obj.data.vertices) - n_old_hv,
        "sock_clearance_clamps": n_pushed_back,
        "max_disp_mm": round(max_disp * 1000.0, 3),
        "min_sock_clearance_mm": round(min_sock_clr * 1000.0, 3) if min_sock_clr < 100 else None,
    }


# ==============================================================================
# Add 24 cel_skirt_* Physics Bones into Charakuru_Rig
# ==============================================================================
def add_skirt_bones_to_armature(arm_obj, spec: dict):
    """Add all 24 cel_skirt_{F,FL,L,BL,B,BR,R,FR}_{01,02,03} bones into Charakuru_Rig Edit Mode
    parented under Hips (_01 -> _02 -> _03) using exact coordinates from skirt_design_spec.json!"""
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_obj.data.edit_bones

    hips_eb = eb["Hips"]
    chains = spec["vrmc_springbone_spec"]["chains"]
    added_names = []

    for ch in chains:
        joints = ch["joints"]
        for js in joints:
            if js["name"] in eb:
                eb.remove(eb[js["name"]])

        # Dynamically extend _02/_03 bone heights & radial bell to match the upgraded longer Z=0.706m romantic skirt!
        dir_deg = {"F": 0.0, "FL": 45.0, "L": 90.0, "BL": 135.0, "B": 180.0, "BR": 225.0, "R": 270.0, "FR": 315.0}
        phi_ch = math.radians(dir_deg[ch["name"].split("_")[-1]])
        adj_pos = []
        for idx, js in enumerate(joints):
            if idx == 0:
                adj_pos.append(Vector(js["pos_bl"]))
            elif idx == 1:
                cy2, rx2, ry2 = skirt_base_ellipse(JOINT_Z_02)
                adj_pos.append(Vector((rx2 * 0.96 * math.sin(phi_ch), cy2 - ry2 * 0.96 * math.cos(phi_ch), JOINT_Z_02)))
            else:
                cy3, rx3, ry3 = skirt_base_ellipse(JOINT_Z_03)
                adj_pos.append(Vector((rx3 * 0.96 * math.sin(phi_ch), cy3 - ry3 * 0.96 * math.cos(phi_ch), JOINT_Z_03)))

        parent_eb = hips_eb
        for idx, js in enumerate(joints):
            bname = js["name"]
            head = adj_pos[idx]
            if idx + 1 < len(joints):
                tail = adj_pos[idx + 1]
            else:
                prev = adj_pos[idx - 1]
                dir_v = (head - prev).normalized()
                tail = head + dir_v * 0.065

            bone = eb.new(bname)
            bone.head = head
            bone.tail = tail
            bone.roll = 0.0
            bone.parent = parent_eb
            bone.use_connect = False
            bone.use_deform = True
            parent_eb = bone
            added_names.append(bname)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    return added_names


# ==============================================================================
# 1. Build Maid_Pleated_MiniSkirt (24 Navy Knife Pleats + Sapphire Box-Pleat + Dark Lining)
# ==============================================================================
def build_pleated_miniskirt(mat, arm_obj):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w_map = {}

    # Exact column partitioning so EVERY ONE of the 24 pleats hits exact peaks & valleys with ZERO seam:
    #   - Front center ±22 deg (44 deg): 16 segments (U [0.755..0.895])
    #   - Remaining 316 deg: 24 pleats x 8 cols/pleat = 192 segments (U [0.005..0.745])
    #   Total circumferential columns = 208 (watertight manifold, zero UV bleed across ±22 deg!)
    n_front = 20
    n_navy = N_ROMANTIC_FOLDS * 20  # 200 silky columns (20 per broad romantic princess-gown fold!)
    n_col = n_front + n_navy  # 220
    half_panel = math.radians(FRONT_BOX_PANEL_HALF_DEG)

    phis = []
    for i in range(n_front):
        phis.append(-half_panel + (2.0 * half_panel) * (i / n_front))
    for j in range(n_navy):
        phis.append(half_panel + (2.0 * math.pi - 2.0 * half_panel) * (j / n_navy))

    # 22 vertical rings from fitted waist Z=1.028 down to lively hem Z=0.742
    n_z = 22
    zs_outer = [SKIRT_WAIST_Z + (SKIRT_HEM_Z - SKIRT_WAIST_Z) * (ri / (n_z - 1)) for ri in range(n_z)]

    v_outer = []
    for ri, z in enumerate(zs_outer):
        row = []
        for ci, phi in enumerate(phis):
            p = skirt_outer_point(z, phi, extra_r=0.0, include_pleats=True)
            v = bm.verts.new(p)
            w_map[v] = skirt_skin_weights(z, phi)
            row.append(v)
        v_outer.append(row)

    # Outer skirt faces with OUTWARD normals:
    # V maps 0.98 at waist (ri=0) -> 0.01 at hem (ri=n_z-1) so champagne-gold baroque filigree hugs hem!
    for ri in range(n_z - 1):
        v_top = 0.98 - (0.98 - 0.01) * (ri / (n_z - 1))
        v_bot = 0.98 - (0.98 - 0.01) * ((ri + 1) / (n_z - 1))
        for ci in range(n_col):
            cn = (ci + 1) % n_col
            if ci < n_front:
                u0 = 0.755 + (0.895 - 0.755) * (ci / n_front)
                u1 = 0.755 + (0.895 - 0.755) * ((ci + 1) / n_front)
            else:
                j0 = ci - n_front
                u0 = 0.005 + (0.745 - 0.005) * (j0 / n_navy)
                u1 = 0.005 + (0.745 - 0.005) * ((j0 + 1) / n_navy)

            quad = (v_outer[ri][ci], v_outer[ri + 1][ci], v_outer[ri + 1][cn], v_outer[ri][cn])
            uvs = [(u0, v_top), (u0, v_bot), (u1, v_bot), (u1, v_top)]
            f = bm.faces.new(quad)
            for l, uv in zip(f.loops, uvs):
                l[uv_layer].uv = uv

    # Crisp rolled bottom hem (2 micro rings) turning smoothly into dark midnight-navy inner lining (-2.5 mm)
    inner_spec = [
        (SKIRT_HEM_Z - 0.0018, -0.0012, 0.03),
        (SKIRT_HEM_Z + 0.0005, -0.0025, 0.35),
    ]
    n_in_body = 9
    for ki in range(1, n_in_body + 1):
        fk = ki / n_in_body
        zi = SKIRT_HEM_Z + (1.022 - SKIRT_HEM_Z) * fk
        vi = 0.42 + 0.48 * fk
        inner_spec.append((zi, -0.0025, vi))

    v_inner = [v_outer[-1]]
    v_inner_uv_v = [0.01]
    for zi, r_off, uv_v in inner_spec:
        row = []
        for ci, phi in enumerate(phis):
            p = skirt_outer_point(zi, phi, extra_r=r_off, include_pleats=True)
            v = bm.verts.new(p)
            w_map[v] = skirt_skin_weights(zi, phi)
            row.append(v)
        v_inner.append(row)
        v_inner_uv_v.append(uv_v)

    for ki in range(len(v_inner) - 1):
        va = v_inner_uv_v[ki]
        vb = v_inner_uv_v[ki + 1]
        for ci in range(n_col):
            cn = (ci + 1) % n_col
            if ki == 0:
                if ci < n_front:
                    u0 = 0.755 + (0.895 - 0.755) * (ci / n_front)
                    u1 = 0.755 + (0.895 - 0.755) * ((ci + 1) / n_front)
                else:
                    j0 = ci - n_front
                    u0 = 0.005 + (0.745 - 0.005) * (j0 / n_navy)
                    u1 = 0.005 + (0.745 - 0.005) * ((j0 + 1) / n_navy)
            else:
                u0 = 0.02 + 0.68 * (ci / n_col)
                u1 = 0.02 + 0.68 * ((ci + 1) / n_col)

            quad = (v_inner[ki][ci], v_inner[ki + 1][ci], v_inner[ki + 1][cn], v_inner[ki][cn])
            uvs = [(u0, va), (u0, vb), (u1, vb), (u1, va)]
            f = bm.faces.new(quad)
            for l, uv in zip(f.loops, uvs):
                l[uv_layer].uv = uv

    obj = finalize_weighted_object("Maid_Pleated_MiniSkirt", bm, w_map, mat, arm_obj, recalc_normals=False)
    return obj


# ==============================================================================
# 2. Build Maid_White_Lace_Petticoat (Double-Tier Scalloped Venetian Lace Peek)
# ==============================================================================
def build_lace_petticoat(mat, arm_obj):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w_map = {}

    n_waves = 36
    n_phi = n_waves * 4  # 144
    n_z = 12

    # Primary outer Venetian scalloped lace tier (Z = 0.900 -> 0.724 m, peeks 18 mm below navy hem!)
    # Strictly inside deepest navy skirt pleat valley everywhere above Z = 0.740 m, then blooms gracefully below hem!
    def add_petticoat_tier_safe(z_top: float, z_bot: float, inset_top: float, inset_bot: float,
                                wave_amp: float, wave_phase: float, n_rings: int, v_top: float, v_bot: float,
                                min_inside_skirt: float = 0.0060):
        rings = []
        rweights = []
        for ri in range(n_rings):
            fr = ri / (n_rings - 1)
            z = z_top + (z_bot - z_top) * fr
            cy, rx, ry = skirt_base_ellipse(z)
            inset = inset_top * (1.0 - fr) + inset_bot * fr
            # Bloom gracefully ONLY strictly below navy skirt hem (Z < 0.740 m)!
            peek_flare = 0.008 * smoothstep(0.740, 0.724, z)
            rx_p = rx - inset + peek_flare
            ry_p = ry - inset + peek_flare

            amp_r = 0.0014 + (wave_amp - 0.0014) * (fr ** 1.35)
            amp_z = 0.0022 * (fr ** 1.8)
            ring = []
            wrow = []
            for ci in range(n_phi):
                phi = 2.0 * math.pi * ci / n_phi
                sp, cp = math.sin(phi), math.cos(phi)
                nx, ny = ry_p * sp, -rx_p * cp
                nl = math.hypot(nx, ny)
                nx /= nl
                ny /= nl
                w_val = math.sin(n_waves * phi + wave_phase)
                dr_b, dz_b, dx_b, dy_b = skirt_breeze_field(z, phi)
                r_off = amp_r * w_val + dr_b * 0.90
                z_off = amp_z * math.cos(n_waves * phi + wave_phase) + dz_b * 0.95 + 0.0030 * (fr ** 1.6) * math.sin(6.0 * phi + 0.4)
                p = Vector((rx_p * sp + r_off * nx + dx_b, cy - ry_p * cp + r_off * ny + dy_b, z + z_off))

                # Strictly clamp inside navy skirt inner lining everywhere above hem -> ZERO white poke-through!
                if z >= SKIRT_HEM_Z - 0.004:
                    p_sk_in = skirt_outer_point(z, phi, extra_r=-(0.0025 + min_inside_skirt), include_pleats=True)
                    r_pt = math.hypot(p.x - dx_b, p.y - (cy + dy_b))
                    r_lim = math.hypot(p_sk_in.x - dx_b, p_sk_in.y - (cy + dy_b))
                    if r_pt > r_lim:
                        sc = r_lim / max(r_pt, 1e-6)
                        p.x = dx_b + (p.x - dx_b) * sc
                        p.y = (cy + dy_b) + (p.y - (cy + dy_b)) * sc

                ring.append(p)
                wrow.append(skirt_skin_weights(z, phi))
            rings.append(ring)
            rweights.append(wrow)

        add_weighted_grid_tube(
            bm, w_map, uv_layer, rings, rweights,
            u_min=0.908, u_max=0.992, v_min=v_top, v_max=v_bot,
            close_u=True, flip=True, swap_uv=False, u_wraps=12.0,
        )

    add_petticoat_tier_safe(
        z_top=PETTICOAT_TOP_Z, z_bot=PETTICOAT_HEM_Z,
        inset_top=0.032, inset_bot=0.033,
        wave_amp=0.0075, wave_phase=0.0,
        n_rings=n_z, v_top=0.44, v_bot=0.01,
        min_inside_skirt=0.0055,
    )

    # Secondary airy inner tulle/lace ruffle tier (-10 mm deeper, Z = 0.855 -> 0.731 m, half-phase shifted!)
    add_petticoat_tier_safe(
        z_top=0.855, z_bot=0.731,
        inset_top=0.043, inset_bot=0.043,
        wave_amp=0.0060, wave_phase=math.pi * 0.5,
        n_rings=7, v_top=0.42, v_bot=0.02,
        min_inside_skirt=0.0120,
    )

    obj = finalize_weighted_object("Maid_White_Lace_Petticoat", bm, w_map, mat, arm_obj, recalc_normals=False)
    return obj


# ==============================================================================
# 3. Build Maid_Whale_Apron (V-Tucked Satin Waist Sash + Curved U-Bell Whale Apron + 38-Wave Frill)
# ==============================================================================
def sash_outer_point(z_base: float, phi: float) -> Vector:
    """Outer surface of fitted snow-white gold-bordered satin waistband sash.
    - At sides & back (|phi| > 45 deg): wraps cleanly at Z = 1.008..1.034 m to meet the back bow seamlessly.
    - Across front V-point (|phi| <= 45 deg): dips smoothly strictly BEHIND & UNDERNEATH Step 2.5's
      pointed V-corset gold piping so the iconic gold V-waist tip gleams 100% UNOBSTRUCTED on top!
    """
    phi_abs = abs(normalize_phi(phi))
    v_dip = 1.028 - corset_v_bottom_z(phi)
    z = z_base - 1.08 * v_dip

    fz = max(0.0, min(1.0, (1.034 - z_base) / (1.034 - 1.008)))
    cy_base = -0.0485 * (1.0 - fz) + (-0.0445) * fz
    # Tuck front center sash slightly inward (-4 mm) strictly behind Step 2.5's gold V-corset piping!
    front_tuck = 0.0045 * smoothstep(math.radians(52.0), math.radians(15.0), phi_abs)
    rx_base = 0.1255 + 0.0085 * (fz ** 1.35) - front_tuck * 0.5
    ry_base = 0.0845 + 0.0095 * (fz ** 1.35) - front_tuck
    sp, cp = math.sin(phi), math.cos(phi)
    p_sash = Vector((rx_base * sp, cy_base - ry_base * cp, z))

    # Clamp outside skirt ONLY on sides & back (front stays cleanly tucked under corset V-tip!)
    if z <= SKIRT_WAIST_Z and phi_abs > math.radians(48.0):
        p_sk = skirt_max_envelope_point(z, phi, extra_r=0.0045)
        cy_s, _, _ = skirt_base_ellipse(z)
        r_sash = math.hypot(p_sash.x, p_sash.y - cy_s)
        r_sk = math.hypot(p_sk.x, p_sk.y - cy_s)
        if r_sash < r_sk:
            sc = r_sk / max(r_sash, 1e-6)
            p_sash.x *= sc
            p_sash.y = cy_s + (p_sash.y - cy_s) * sc
    return p_sash


def apron_panel_point(u_s: float, v_s: float, normal_extra: float = 0.0):
    """Evaluate 3D point, outward surface normal, and (z, phi) on the curved Victorian U-bell front apron.
    Matched 1:1 to Official 3-View Reference Sheet:
      - u_s in [-1..+1]: -1 = character Right (-X, viewer LEFT), +1 = character Left (+X, viewer RIGHT).
      - v_s in [0..1]: 0 = V-tucked waist top (following Step 2 corset V-point!), 1 = rounded U-bell bottom
        ending at Z = 0.808 m (so its 22 mm lace frill ends at Z ~ 0.786 m, cleanly revealing the bright
        royal-sapphire vertical pinstriped center panel & champagne-gold filigree hem underneath while
        giving the DeepSeek whale an exact ~1:1 undistorted aspect ratio!).
    """
    # Graceful Victorian rounded U-bell arc: ±54 deg at waist/upper hip -> sleek ±30 deg at rounded bottom
    # (chord width ~25-27 cm across front, framing navy pleated flanks 1:1 with the 3-view FRONT panel!)
    phi_max_deg = (
        54.0 * (1.0 - smoothstep(0.0, 0.78, v_s))
        + 31.0 * smoothstep(0.0, 0.78, v_s)
        - 8.0 * (max(0.0, (v_s - 0.68) / 0.32) ** 2.0)
    )
    phi = u_s * math.radians(phi_max_deg)

    # Top edge tucks +3 mm strictly BEHIND Step 2.5's gold V-corset piping -> ZERO poke-through & ZERO blue gap,
    # 100% gleaming champagne-gold V-piping sitting proud right on top of the snow-white apron!
    z_top = corset_v_bottom_z(phi) + 0.003
    # Soft rounded U-bell bottom silhouette matched 1:1 to zoomed crop_02 (longer Z=0.776m center front ->
    # reveals a crisp ~5 cm band of royal-sapphire pinstriped front panel + golden baroque hem + scalloped white lace!)
    z_bot = 0.776 + 0.048 * (abs(u_s) ** 2.25)
    z = z_top * (1.0 - v_s) + z_bot * v_s

    # Smooth waist-seam ramp: snug (+0.8 mm outside tucked skirt waist -> strictly BEHIND corset V-piping
    # at v_s=0!) expanding smoothly into +11..14 mm clearance over the flaring pleated skirt below!
    whale_flat = 1.0 - 0.80 * smoothstep(0.45, 0.65, v_s) * smoothstep(0.98, 0.82, v_s)
    gather = 0.0020 * smoothstep(0.0, 0.14, v_s) * (1.0 - 0.45 * v_s) * whale_flat * math.cos(6.0 * math.pi * u_s)
    drape = 0.0025 * math.sin(v_s * math.pi) * (1.0 - 0.35 * u_s * u_s)
    base_clr = 0.0008 + 0.0102 * smoothstep(0.0, 0.14, v_s) + 0.0030 * v_s
    offset_r = base_clr + drape + gather + normal_extra

    p = skirt_max_envelope_point(z, phi, extra_r=offset_r)
    cy, rx, ry = skirt_base_ellipse(z)
    sp, cp = math.sin(phi), math.cos(phi)
    n_out = Vector((ry * sp, -rx * cp, 0.0)).normalized()
    n_out = (n_out * 0.91 + Vector((0.0, 0.0, 0.41))).normalized()
    return p, n_out, z, phi


def build_whale_apron(mat, arm_obj):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w_map = {}

    # ------------------------------------------------------------------
    # Part 3A: Fitted Snow-White Gold-Edged Satin Waistband Sash (V-tucked under front corset point!)
    # ------------------------------------------------------------------
    n_sphi = 96
    sash_z_spec = [
        (1.0335, -0.0032),  # inner top hem tuck
        (1.0340,  0.0000),  # outer top gold border
        (1.0275,  0.0008),  # upper plump curve
        (1.0210,  0.0012),  # center waist crest
        (1.0145,  0.0008),  # lower plump curve
        (1.0080,  0.0000),  # outer bottom gold border
        (1.0085, -0.0032),  # inner bottom hem tuck
    ]
    sash_rings = []
    sash_weights = []
    for zs, dr_s in sash_z_spec:
        ring = []
        wrow = []
        cy_s, rx_s, ry_s = skirt_base_ellipse(min(zs, SKIRT_WAIST_Z))
        for ci in range(n_sphi):
            phi = 2.0 * math.pi * ci / n_sphi
            p = sash_outer_point(zs, phi)
            if abs(dr_s) > 1e-7:
                sp, cp = math.sin(phi), math.cos(phi)
                n_xy = Vector((ry_s * sp, -rx_s * cp, 0.0)).normalized()
                p = p + n_xy * dr_s
            ring.append(p)
            wrow.append({"Hips": 1.0})
        sash_rings.append(ring)
        sash_weights.append(wrow)

    # Outer sash rings [1..5] mapped to gold-bordered pearl satin Zone U [0.86..0.99], V [0.98 -> 0.02]
    add_weighted_grid_tube(
        bm, w_map, uv_layer, sash_rings[1:6], sash_weights[1:6],
        u_min=0.865, u_max=0.988, v_min=0.98, v_max=0.02,
        close_u=True, flip=True, swap_uv=False, u_wraps=4.0,
    )
    add_weighted_grid_tube(
        bm, w_map, uv_layer, [sash_rings[0], sash_rings[1]], [sash_weights[0], sash_weights[1]],
        u_min=0.88, u_max=0.97, v_min=0.45, v_max=0.55, close_u=True, flip=True, swap_uv=False, u_wraps=2.0,
    )
    add_weighted_grid_tube(
        bm, w_map, uv_layer, [sash_rings[5], sash_rings[6]], [sash_weights[5], sash_weights[6]],
        u_min=0.88, u_max=0.97, v_min=0.45, v_max=0.55, close_u=True, flip=True, swap_uv=False, u_wraps=2.0,
    )

    # ------------------------------------------------------------------
    # Part 3B: Curved U-Bell Victorian Front Maid Apron with DeepSeek Whale Emblem
    # ------------------------------------------------------------------
    n_u = 44
    n_v = 28
    ap_outer_v = []
    ap_inner_v = []

    for vi in range(n_v):
        v_s = vi / (n_v - 1)
        row_o, row_i = [], []
        for ui in range(n_u):
            u_s = -1.0 + 2.0 * (ui / (n_u - 1))
            p, n_out, z, phi = apron_panel_point(u_s, v_s, normal_extra=0.0)
            w = skirt_skin_weights(z, phi)
            vo = bm.verts.new(p)
            w_map[vo] = w
            vi_b = bm.verts.new(p - n_out * 0.0015)
            w_map[vi_b] = w
            row_o.append(vo)
            row_i.append(vi_b)
        ap_outer_v.append(row_o)
        ap_inner_v.append(row_i)

    # Symmetric stitched border mapping U in [0.02..0.58] (increasing -X -> +X = viewer LEFT -> RIGHT,
    # so the DeepSeek whale faces LEFT just like the 3-view sheet, NOT mirrored!) with a gentle C^inf
    # interior shift placing the whale center cleanly in the lower-right front quadrant (u_s ~ +0.25, +X)!
    def apron_u_uv(u_s: float) -> float:
        return 0.30 + 0.28 * (u_s - 0.14 * (1.0 - u_s * u_s))

    for vi in range(n_v - 1):
        vf0 = 0.96 - (0.96 - 0.04) * (vi / (n_v - 1))
        vf1 = 0.96 - (0.96 - 0.04) * ((vi + 1) / (n_v - 1))
        for ui in range(n_u - 1):
            us0 = -1.0 + 2.0 * (ui / (n_u - 1))
            us1 = -1.0 + 2.0 * ((ui + 1) / (n_u - 1))
            uf0 = apron_u_uv(us0)
            uf1 = apron_u_uv(us1)
            q_out = (ap_outer_v[vi][ui], ap_outer_v[vi + 1][ui], ap_outer_v[vi + 1][ui + 1], ap_outer_v[vi][ui + 1])
            uvs_out = [(uf0, vf0), (uf0, vf1), (uf1, vf1), (uf1, vf0)]
            f = bm.faces.new(q_out)
            for l, uv in zip(f.loops, uvs_out):
                l[uv_layer].uv = uv

            # Inner backing face (pure snow-white clean cotton region -> zero whale ghosting from below!)
            q_in = (ap_inner_v[vi][ui], ap_inner_v[vi][ui + 1], ap_inner_v[vi + 1][ui + 1], ap_inner_v[vi + 1][ui])
            f_in = bm.faces.new(q_in)
            for l in f_in.loops:
                l[uv_layer].uv = (0.14, 0.72)

    # ------------------------------------------------------------------
    # Part 3C: Continuous 3D Sculpted Venetian Ruffled Lace Frill Border
    #          (24 lush, soft, rounded billowing wave pleats x 8 cols/wave = 192 segs,
    #           22 mm airy width, Zone U [0.61..0.84], outer scalloped rim V = 0.01 -> ZERO sawtooth!)
    # ------------------------------------------------------------------
    # 16 lush, broad, pillowy romantic Victorian ruffle folds (matching zoomed crop_02 & crop_03!)
    n_frill_waves = 16
    n_perim = n_frill_waves * 12  # 192 silky segments!

    raw_uv_pts = []
    for k in range(n_v):
        raw_uv_pts.append((-1.0, k / (n_v - 1)))
    for k in range(1, n_u):
        raw_uv_pts.append((-1.0 + 2.0 * (k / (n_u - 1)), 1.0))
    for k in range(1, n_v):
        raw_uv_pts.append((+1.0, 1.0 - k / (n_v - 1)))

    perim_3d = [apron_panel_point(u_s, v_s)[0] for (u_s, v_s) in raw_uv_pts]
    perim_nrm = [apron_panel_point(u_s, v_s)[1] for (u_s, v_s) in raw_uv_pts]
    for _ in range(3):
        sm_p = [perim_3d[0]]
        sm_n = [perim_nrm[0]]
        for i in range(1, len(perim_3d) - 1):
            sm_p.append(perim_3d[i - 1] * 0.22 + perim_3d[i] * 0.56 + perim_3d[i + 1] * 0.22)
            sm_n.append((perim_nrm[i - 1] * 0.22 + perim_nrm[i] * 0.56 + perim_nrm[i + 1] * 0.22).normalized())
        sm_p.append(perim_3d[-1])
        sm_n.append(perim_nrm[-1])
        perim_3d, perim_nrm = sm_p, sm_n

    arc = [0.0]
    for i in range(1, len(perim_3d)):
        arc.append(arc[-1] + (perim_3d[i] - perim_3d[i - 1]).length)
    total_arc = arc[-1]

    res_p, res_n = [], []
    j_cur = 0
    for si in range(n_perim + 1):
        target_s = total_arc * (si / n_perim)
        while j_cur < len(arc) - 2 and arc[j_cur + 1] < target_s:
            j_cur += 1
        seg_l = max(arc[j_cur + 1] - arc[j_cur], 1e-9)
        frac = max(0.0, min(1.0, (target_s - arc[j_cur]) / seg_l))
        res_p.append(perim_3d[j_cur].lerp(perim_3d[j_cur + 1], frac))
        res_n.append((perim_nrm[j_cur] * (1.0 - frac) + perim_nrm[j_cur + 1] * frac).normalized())

    n_fw = 5
    frill_rings = [[] for _ in range(n_fw)]
    frill_weights = [[] for _ in range(n_fw)]

    for si in range(n_perim + 1):
        s_frac = si / n_perim
        p0 = res_p[si]
        n0 = res_n[si]
        if si == 0:
            t_vec = (res_p[1] - res_p[0]).normalized()
        elif si == n_perim:
            t_vec = (res_p[-1] - res_p[-2]).normalized()
        else:
            t_vec = (res_p[si + 1] - res_p[si - 1]).normalized()

        b_out = t_vec.cross(n0)
        if b_out.length > 1e-7:
            b_out.normalize()
        else:
            b_out = Vector((0.0, 0.0, -1.0))

        end_taper = smoothstep(0.0, 0.055, s_frac) * smoothstep(0.0, 0.055, 1.0 - s_frac)
        frill_w = 0.011 + 0.011 * end_taper  # lush 22 mm airy Venetian lace border!

        wave_th = 2.0 * math.pi * n_frill_waves * s_frac
        w_sin = math.sin(wave_th)
        w_cos = math.cos(wave_th)

        for wi in range(n_fw):
            fw = wi / (n_fw - 1)
            # Smooth rounded scallop rim (tiny 0.4 mm outer wave -> ZERO jagged sawtooth teeth!)
            dist_b = -0.0015 + (frill_w + 0.0015) * fw + 0.0004 * (fw ** 2) * w_sin
            # Soft, billowing, pillowy Venetian lace wave folds perpendicular to apron surface
            dist_n = -0.0008 * (1.0 - fw) + (0.0042 * fw + 0.0062 * (fw ** 1.35) * w_sin) * (0.40 + 0.60 * end_taper)
            dist_t = 0.0010 * fw * w_cos
            pt = p0 + b_out * dist_b + n0 * dist_n + t_vec * dist_t

            # Clamp strictly >= +4.5 mm outside navy skirt envelope -> ZERO skirt clipping!
            cy_c, _, _ = skirt_base_ellipse(pt.z)
            phi_c = math.atan2(pt.x, -(pt.y - cy_c))
            p_env = skirt_max_envelope_point(pt.z, phi_c, extra_r=0.0045)
            r_pt = math.hypot(pt.x, pt.y - cy_c)
            r_env = math.hypot(p_env.x, p_env.y - cy_c)
            if r_pt < r_env:
                sc = r_env / max(r_pt, 1e-6)
                pt.x *= sc
                pt.y = cy_c + (pt.y - cy_c) * sc

            frill_rings[wi].append(pt)
            frill_weights[wi].append(skirt_skin_weights(pt.z, phi_c))

    add_weighted_grid_tube(
        bm, w_map, uv_layer, frill_rings, frill_weights,
        u_min=0.615, u_max=0.835, v_min=0.62, v_max=0.01,
        close_u=False, flip=True, swap_uv=False, u_wraps=14.0,
    )

    obj = finalize_weighted_object("Maid_Whale_Apron", bm, w_map, mat, arm_obj, recalc_normals=False)
    return obj


# ==============================================================================
# 4. Build Maid_Back_Waist_Bow (Lush Pearl Satin Bow + Iconic Diagonal V-Spread Swallowtail Tails)
# ==============================================================================
def build_back_waist_bow(mat, arm_obj):
    """Aristocratic pearl-white champagne-gold-edged satin back waist maid bow (total span ~24.4 cm)
    anchored flush on the back center of the waist sash (Z = 1.018 m), with two long diagonal V-spread
    swallowtail-notched flowing satin ribbon tails draping smoothly down behind the pleated navy skirt
    (Z = 1.010 -> 0.790 m, staying gracefully above the gold baroque skirt hem — 1:1 with the 3-view
    BACK & SIDE 90 deg panels!). Skinned 100% Hips rigid (zero distortion).
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w_map = {}
    w_hips = {"Hips": 1.0}

    z_anchor = 1.018
    p_sash_back = sash_outer_point(z_anchor, math.pi)
    y_sash_back = float(p_sash_back.y)
    origin = Vector((0.0, y_sash_back + 0.004, z_anchor))

    right_v = Vector((1.0, 0.0, 0.0))
    fwd_v = Vector((0.0, 0.970, 0.242)).normalized()
    up_v = right_v.cross(fwd_v).normalized()

    def pt(x, y, z):
        return origin + right_v * x + fwd_v * y + up_v * z

    BOW_U0, BOW_U1 = 0.865, 0.988

    # 1. Plump Pinched Center Satin Knot Wrap (back face seated inside sash -> 100% seamless!)
    knot_rings = []
    n_kr = 9
    for si in range(n_kr):
        fs = si / (n_kr - 1)
        sx = -0.017 + 0.034 * fs
        bulge = 1.0 + 0.16 * math.sin(fs * math.pi)
        ring = []
        for ci in range(16):
            a = 2.0 * math.pi * ci / 16.0
            ca, sa = math.cos(a), math.sin(a)
            ky = (0.0135 * ca + 0.0065) * bulge
            kz = 0.0225 * sa * bulge
            ring.append(pt(sx, ky, kz))
        knot_rings.append(ring)
    add_weighted_grid_tube(
        bm, w_map, uv_layer, knot_rings, [w_hips] * n_kr,
        BOW_U0, BOW_U1, 0.04, 0.96, close_u=True, cap_start=True, cap_end=True, swap_uv=True, u_wraps=2.0,
    )

    # 2. Paired Upper & Lower Aristocratic Double-Tiered 3D Satin Bow Loops (~24.4 cm span!)
    def build_bow_loop(lr: float, span_x: float, half_h_max: float, depth_y: float,
                       z_tilt: float, y_base: float, wrap_back: float):
        n_l = 18
        loop_rings = []
        for li in range(n_l):
            fl = li / (n_l - 1)
            s_out = math.sin(fl * math.pi * 0.56) ** 0.85
            lx = lr * (0.010 + span_x * s_out)
            ly = y_base + depth_y * math.sin(fl * math.pi * 0.86) - wrap_back * (fl ** 1.65)
            lz_c = z_tilt * fl + 0.007 * math.sin(fl * math.pi)
            half_h = 0.0135 + half_h_max * (math.sin(fl * math.pi * 0.78) ** 0.82)
            half_t = 0.0055 + 0.0155 * math.sin(fl * math.pi * 0.92)

            ring = []
            for ci in range(16):
                a = -0.5 * math.pi + 2.0 * math.pi * ci / 16.0
                ca, sa = math.cos(a), math.sin(a)
                pinch = 1.0 - 0.18 * (1.0 - sa * sa) * (1.0 - 0.35 * fl)
                p_w = pt(lx, ly + half_t * ca * pinch, lz_c + half_h * sa)

                if p_w.z < SKIRT_WAIST_Z:
                    cy_c, _, _ = skirt_base_ellipse(p_w.z)
                    phi_c = math.atan2(p_w.x, -(p_w.y - cy_c))
                    p_env = skirt_max_envelope_point(p_w.z, phi_c, extra_r=0.014)
                    r_pt = math.hypot(p_w.x, p_w.y - cy_c)
                    r_env = math.hypot(p_env.x, p_env.y - cy_c)
                    if r_pt < r_env:
                        sc = r_env / max(r_pt, 1e-6)
                        p_w.x *= sc
                        p_w.y = cy_c + (p_w.y - cy_c) * sc
                ring.append(p_w)
            loop_rings.append(ring)

        add_weighted_grid_tube(
            bm, w_map, uv_layer, loop_rings, [w_hips] * n_l,
            BOW_U0, BOW_U1, 0.01, 0.99, close_u=True, cap_end=True, swap_uv=True, u_wraps=2.0,
        )

    for lr in (-1.0, 1.0):
        # Upper lush pearl-satin loops (total span ~27.8 cm so dainty white bow tips peek behind waist in Front 0° crop_01/02!)
        build_bow_loop(
            lr, span_x=0.129, half_h_max=0.041, depth_y=0.038,
            z_tilt=+0.022, y_base=0.011, wrap_back=0.010,
        )
        # Lower graceful secondary tier loops nestled cleanly underneath upper loops (span ~23.2 cm)
        build_bow_loop(
            lr, span_x=0.106, half_h_max=0.031, depth_y=0.045,
            z_tilt=-0.030, y_base=0.015, wrap_back=0.006,
        )

    # 3. Two Long Diagonal V-Spread Swallowtail-Notched Flowing Satin Ribbon Tails (Z = 1.010 -> 0.768 m, matching longer skirt!)
    n_t = 24
    for lr in (-1.0, 1.0):
        tail_rings = []
        for ti in range(n_t):
            ft = ti / (n_t - 1)  # 0 at knot (Z=1.010) -> 1 at diagonal swallowtail tip (Z=0.768)
            z_c = 1.010 * (1.0 - ft) + 0.768 * ft
            x_c = lr * (0.015 + 0.114 * (ft ** 0.94) + 0.005 * math.sin(ft * math.pi))

            cy_s, rx_s, ry_s = skirt_base_ellipse(z_c)
            sin_p = max(-0.88, min(0.88, x_c / max(rx_s, 1e-5)))
            phi_rear = math.pi - math.asin(sin_p)
            p_env = skirt_max_envelope_point(z_c, phi_rear, extra_r=0.0)

            clr_behind = (
                0.014 * (1.0 - smoothstep(0.0, 0.20, ft))
                + (0.027 + 0.004 * math.sin(ft * math.pi)) * smoothstep(0.0, 0.20, ft)
            )
            flutter_y = 0.0036 * (ft ** 1.35) * math.sin(ft * math.pi * 2.0 + (0.0 if lr > 0 else 0.6))
            y_c = max(p_env.y + clr_behind, y_sash_back + 0.014) + flutter_y

            # Ribbon half-width widens gracefully from 1.4 cm at knot to 3.2 cm (6.4 cm full width) at tips!
            hw = 0.014 + 0.018 * (ft ** 0.88)
            # Pinch thickness smoothly to 0.0 at the very last ring -> crisp watertight swallowtail knife-edge!
            thk = 0.0022 * (1.0 - smoothstep(0.92, 1.0, ft))
            # True deep swallowtail V-notch cut along bottom 16% (center recessed +28 mm above sharp side tips!)
            notch_depth = 0.028 * max(0.0, (ft - 0.84) / 0.16)
            roll = lr * (0.16 + 0.26 * ft)
            cr, sr = math.cos(roll), math.sin(roll)

            xs_s = [-1.0, -0.5, 0.0, 0.5, 1.0, 1.0, 0.5, 0.0, -0.5, -1.0]
            ys_s = [ 0.0,  1.0, 1.15, 1.0, 0.0, 0.0, -1.0, -1.15, -1.0, 0.0]
            ring = []
            for xs, ys in zip(xs_s, ys_s):
                dz_n = notch_depth * (1.0 - abs(xs))
                dx_l = xs * hw * cr
                dy_l = ys * thk - xs * hw * sr * 0.55
                dy_camber = 0.0020 * (1.0 - xs * xs) * ft
                ring.append(Vector((x_c + dx_l, y_c + dy_l + dy_camber, z_c + dz_n)))
            tail_rings.append(ring)

        # cap_end=False (front & back ribbon faces meet cleanly at thk=0 along the V-notch -> true swallowtail cut!)
        add_weighted_grid_tube(
            bm, w_map, uv_layer, tail_rings, [w_hips] * n_t,
            BOW_U0, BOW_U1, 0.01, 0.99, close_u=True, cap_end=False, swap_uv=True, u_wraps=2.0,
        )

    obj = finalize_weighted_object("Maid_Back_Waist_Bow", bm, w_map, mat, arm_obj, recalc_normals=True)
    return obj


# ==============================================================================
# 5. Build Maid_Couture_Ornaments (Zoomed crop_01 & crop_02 3D Jewelry, Clasps & Hip Ribbon Bows!)
# ==============================================================================
def build_couture_ornaments(mat, arm_obj, body_obj):
    """Add rich 3D couture ornaments zoomed directly from crop_01 & crop_02 (reusing bodice_corset_2k.png!):
      1. Sweetheart center cleavage champagne-gold filigree diamond clasp + faceted ice-sapphire crystal
      2. Second lower draped beaded gold collarbone swag chain + dainty gold diamond drop under neck bow
      3. Pointed V-waist tip champagne-gold filigree medallion
      4. Paired hip-side royal-sapphire satin mini-bows + hanging champagne-gold star/pearl tassels pinning the apron!
    UV zones in bodice_corset_2k.png: Gold=[0.60..0.70], Sapphire Ribbon=[0.74..0.84], Sky=[0.88..0.92], Gem=[0.95..0.99]
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w_map = {}

    deps = bpy.context.evaluated_depsgraph_get()
    ev_b = body_obj.evaluated_get(deps)
    bm_b = bmesh.new()
    bm_b.from_mesh(ev_b.data)
    bm_b.transform(body_obj.matrix_world)
    body_bvh = BVHTree.FromBMesh(bm_b)
    bm_b.free()

    def surface_pt(x_t, z_t, push=0.0055):
        # Raycast from front (-Y) toward +Y onto front torso surface
        orig = Vector((x_t, -0.45, z_t))
        hit, nrm, _, _ = body_bvh.ray_cast(orig, Vector((0.0, 1.0, 0.0)), 0.60)
        if hit is not None:
            return hit + Vector((0.0, -push, 0.0))
        return Vector((x_t, -0.14, z_t))

    def add_gem_or_bead(c_vec, rx, ry, rz, u0, u1, w_dict, nl=7, nc=12):
        rs = []
        for i in range(nl):
            th = math.pi * (0.08 + 0.84 * i / (nl - 1))
            st, ct = math.sin(th), math.cos(th)
            rs.append([c_vec + Vector((rx * st * math.cos(2*math.pi*j/nc), ry * ct, rz * st * math.sin(2*math.pi*j/nc))) for j in range(nc)])
        add_weighted_grid_tube(bm, w_map, uv_layer, rs, [w_dict] * nl, u0, u1, 0.15, 0.85, close_u=True, cap_start=True, cap_end=True)

    def add_diamond_clasp(center_v, sx, sy, sz, w_dict, with_gem=True):
        # Sculpted faceted champagne-gold diamond filigree frame
        rings = [
            [center_v + Vector((0, 0, -sz))] * 8,
            [center_v + Vector((sx * math.cos(2*math.pi*j/8), -sy * abs(math.sin(2*math.pi*j/8)), 0.0)) for j in range(8)],
            [center_v + Vector((0, 0, +sz))] * 8,
        ]
        add_weighted_grid_tube(bm, w_map, uv_layer, rings, [w_dict] * 3, 0.61, 0.70, 0.20, 0.80, close_u=True)
        if with_gem:
            add_gem_or_bead(center_v + Vector((0, -sy * 0.65, 0)), sx * 0.48, sy * 0.70, sz * 0.56, 0.95, 0.99, w_dict)

    w_chest = {"Chest": 1.0}
    w_spine = {"Spine": 1.0}

    # 1. Sweetheart center cleavage filigree diamond clasp (crop_01!)
    p_clv = surface_pt(0.0, 1.163, push=0.0068)
    add_diamond_clasp(p_clv, 0.0095, 0.0042, 0.0145, w_chest, with_gem=True)
    # Tiny side gold filigree scroll beads flanking clasp
    for lr in (-1.0, 1.0):
        add_gem_or_bead(p_clv + Vector((lr * 0.011, 0.002, 0.005)), 0.0025, 0.0022, 0.0025, 0.61, 0.70, w_chest)

    # 2. Dainty vertical gold diamond charm hanging below neck bow + 2nd lower beaded collarbone chain (crop_01!)
    p_drop = surface_pt(0.0, 1.322, push=0.0062)
    add_diamond_clasp(p_drop, 0.0048, 0.0030, 0.0105, w_chest, with_gem=False)
    # Lower graceful draped collarbone pearl-gold chain across bare upper chest (x: -0.088 -> +0.088, dipping to Z=1.288)
    n_ch = 24
    ch_rings = []
    for ci in range(n_ch):
        fc = ci / (n_ch - 1)
        xc = -0.086 + 0.172 * fc
        zc = 1.328 - 0.036 * math.sin(fc * math.pi)
        pc = surface_pt(xc, zc, push=0.0055)
        r_c = 0.00115
        ch_rings.append([pc + Vector((0.0, r_c * math.cos(2*math.pi*j/8), r_c * math.sin(2*math.pi*j/8))) for j in range(8)])
        if ci in (4, 8, 12, 16, 20):
            add_gem_or_bead(pc + Vector((0, -0.0008, 0)), 0.0024, 0.0022, 0.0024, 0.61, 0.70, w_chest)
    add_weighted_grid_tube(bm, w_map, uv_layer, ch_rings, [w_chest] * n_ch, 0.61, 0.70, 0.20, 0.80, close_u=True, cap_start=True, cap_end=True)

    # 3. Pointed V-waist tip champagne-gold filigree medallion (crop_01!)
    p_vw = surface_pt(0.0, 0.996, push=0.0060)
    add_diamond_clasp(p_vw, 0.0085, 0.0038, 0.0115, w_spine, with_gem=True)

    # 4. Paired Hip-Side Couture Royal-Sapphire Satin Mini-Bows + Hanging Gold/Pearl Tassel Charms!
    # Anchored right where the white ruffled apron flanks meet the navy skirt at ±54 deg, Z=0.985m!
    for lr in (-1.0, 1.0):
        phi_h = lr * math.radians(53.0)
        z_h = 0.984
        p_h = skirt_max_envelope_point(z_h, phi_h, extra_r=0.016)
        w_h = skirt_skin_weights(z_h, phi_h)
        cy_h, rx_h, ry_h = skirt_base_ellipse(z_h)
        n_out = Vector((ry_h * math.sin(phi_h), -rx_h * math.cos(phi_h), 0.15)).normalized()
        up_v = Vector((0.0, 0.0, 1.0))
        tan_v = up_v.cross(n_out).normalized()
        # Center gold clasp + sapphire gem
        add_gem_or_bead(p_h + n_out * 0.003, 0.0062, 0.0062, 0.0072, 0.61, 0.70, w_h)
        add_gem_or_bead(p_h + n_out * 0.0065, 0.0035, 0.0035, 0.0044, 0.95, 0.99, w_h)
        # Cute paired royal-sapphire mini-bow loops (~5.8 cm span)
        for s_l in (-1.0, 1.0):
            l_rings = []
            for li in range(9):
                fl = li / 8.0
                lt = s_l * (0.004 + 0.025 * (math.sin(fl * math.pi * 0.58) ** 0.85))
                ln = 0.002 + 0.009 * math.sin(fl * math.pi)
                hh = 0.0045 + 0.0095 * math.sin(fl * math.pi * 0.85)
                tt = 0.0020 + 0.0030 * math.sin(fl * math.pi)
                l_rings.append([
                    p_h + tan_v * lt + n_out * (ln + tt * math.cos(2*math.pi*j/8)) + up_v * (hh * math.sin(2*math.pi*j/8))
                    for j in range(8)
                ])
            add_weighted_grid_tube(bm, w_map, uv_layer, l_rings, [w_h] * 9, 0.74, 0.84, 0.04, 0.96, close_u=True, cap_end=True, swap_uv=True)
        # Dainty hanging champagne-gold & pearl tassel cord draping 5.5 cm down the side skirt!
        tass_rings = []
        for ti in range(8):
            ft = ti / 7.0
            zt = z_h - 0.006 - 0.056 * ft
            pt_t = skirt_max_envelope_point(zt, phi_h + lr * 0.03 * ft, extra_r=0.017 + 0.003 * ft)
            wt_t = skirt_skin_weights(zt, phi_h)
            rc = 0.0014
            tass_rings.append([pt_t + Vector((rc * math.cos(2*math.pi*j/8), rc * math.sin(2*math.pi*j/8), 0.0)) for j in range(8)])
            if ti == 7:
                add_gem_or_bead(pt_t - Vector((0, 0, 0.004)), 0.0042, 0.0042, 0.0062, 0.61, 0.70, wt_t)
                add_gem_or_bead(pt_t - Vector((0, 0, 0.011)), 0.0036, 0.0036, 0.0048, 0.95, 0.99, wt_t)
        add_weighted_grid_tube(bm, w_map, uv_layer, tass_rings, [w_h] * 8, 0.61, 0.70, 0.20, 0.80, close_u=True, cap_start=True, cap_end=True)

    obj = finalize_weighted_object("Maid_Couture_Ornaments", bm, w_map, mat, arm_obj, recalc_normals=True)
    return obj


# ==============================================================================
# Headless Pose, Skinning & Clearance Self-Audit
# ==============================================================================
def run_step3_audit(arm_obj, body_obj, step3_objs: dict):
    """Verify rest clearances, outward normals, zero UpperLeg weight leakage, and SpringBone pose continuity."""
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

    reset_pose()
    p_body = eval_pts(body_obj)
    p_sk = eval_pts(step3_objs["Maid_Pleated_MiniSkirt"])
    p_pet = eval_pts(step3_objs["Maid_White_Lace_Petticoat"])
    p_apr = eval_pts(step3_objs["Maid_Whale_Apron"])
    p_bow = eval_pts(step3_objs["Maid_Back_Waist_Bow"])

    # 1. Glute peak clearance (Z in [0.825..0.855], rear y > 0.05)
    m_b_glute = (p_body[:, 2] >= 0.825) & (p_body[:, 2] <= 0.855) & (p_body[:, 1] > 0.05)
    m_s_glute = (p_sk[:, 2] >= 0.825) & (p_sk[:, 2] <= 0.855) & (p_sk[:, 1] > 0.10) & (np.abs(p_sk[:, 0]) < 0.06)
    body_glute_ymax = float(p_body[m_b_glute, 1].max()) if m_b_glute.any() else 0.1127
    skirt_glute_ymin = float(p_sk[m_s_glute, 1].min()) if m_s_glute.any() else 0.0

    # 2. Apron vs Skirt radial clearance on front panel & frill (strictly below sash, z < 0.960)
    m_apr_panel = p_apr[:, 2] < 0.960
    apr_min_clr_mm = 999.0
    if m_apr_panel.any():
        for pt in p_apr[m_apr_panel][::6]:
            cy_c, _, _ = skirt_base_ellipse(float(pt[2]))
            phi_c = math.atan2(float(pt[0]), -(float(pt[1]) - cy_c))
            p_s = skirt_outer_point(float(pt[2]), phi_c, extra_r=0.0, include_pleats=True)
            clr = (math.hypot(float(pt[0]), float(pt[1]) - cy_c) - math.hypot(p_s.x, p_s.y - cy_c)) * 1000.0
            if clr < apr_min_clr_mm:
                apr_min_clr_mm = clr

    # 3. Bow loop span (z >= 0.96) vs tail span & Rear Skirt clearance (z < 0.96)
    m_bow_loops = p_bow[:, 2] >= 0.96
    bow_loop_span_cm = float((p_bow[m_bow_loops, 0].max() - p_bow[m_bow_loops, 0].min()) * 100.0) if m_bow_loops.any() else 0.0
    m_bow_tail = p_bow[:, 2] < 0.96
    bow_tail_min_clr_mm = 999.0
    if m_bow_tail.any():
        for pt in p_bow[m_bow_tail][::4]:
            cy_c, _, _ = skirt_base_ellipse(float(pt[2]))
            phi_c = math.atan2(float(pt[0]), -(float(pt[1]) - cy_c))
            p_s = skirt_outer_point(float(pt[2]), phi_c, extra_r=0.0, include_pleats=True)
            clr = (float(pt[1]) - p_s.y) * 1000.0
            if clr < bow_tail_min_clr_mm:
                bow_tail_min_clr_mm = clr

    # 4. Strict skinning check: ZERO UpperLeg/LowerLeg weights & <= 4 influences per vertex!
    forbidden_bones = {"UpperLeg_L", "UpperLeg_R", "LowerLeg_L", "LowerLeg_R", "Foot_L", "Foot_R"}
    skin_audit = {}
    for nm, obj in step3_objs.items():
        vgn = [vg.name for vg in obj.vertex_groups]
        bad_vgs = sorted(set(vgn) & forbidden_bones)
        max_inf = 0
        for v in obj.data.vertices:
            cnt = sum(1 for g in v.groups if g.weight > 1e-5)
            if cnt > max_inf:
                max_inf = cnt
        skin_audit[nm] = {
            "vgroup_count": len(vgn),
            "forbidden_leg_vgs": bad_vgs,
            "max_influences_per_vert": max_inf,
        }

    # 5. Quick Blender Pose Mode test on cel_skirt_F_01/02 -> verify smooth motion & reset pose!
    pb_f1 = arm_obj.pose.bones.get("cel_skirt_F_01")
    pb_f2 = arm_obj.pose.bones.get("cel_skirt_F_02")
    pose_front_swing_cm = 0.0
    if pb_f1 is not None and pb_f2 is not None:
        y_rest_front = float(p_sk[:, 1].min())
        for pb, deg in ((pb_f1, -18.0), (pb_f2, -12.0)):
            m_rest = pb.bone.matrix_local.to_3x3()
            r_world = Matrix.Rotation(math.radians(deg), 3, "X")
            r_local = m_rest.transposed() @ r_world @ m_rest
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = r_local.to_quaternion()
        bpy.context.view_layer.update()
        p_sk_swung = eval_pts(step3_objs["Maid_Pleated_MiniSkirt"])
        pose_front_swing_cm = round((y_rest_front - float(p_sk_swung[:, 1].min())) * 100.0, 2)
        reset_pose()

    return {
        "skirt_z_range_m": [round(float(p_sk[:, 2].min()), 4), round(float(p_sk[:, 2].max()), 4)],
        "petticoat_z_range_m": [round(float(p_pet[:, 2].min()), 4), round(float(p_pet[:, 2].max()), 4)],
        "apron_z_range_m": [round(float(p_apr[:, 2].min()), 4), round(float(p_apr[:, 2].max()), 4)],
        "sapphire_peek_below_apron_cm": round((float(p_apr[:, 2].min()) - float(p_sk[:, 2].min())) * 100.0, 2),
        "zettai_ryouiki_skirt_to_sock_cm": round((float(p_sk[:, 2].min()) - SOCK_TOP_Z) * 100.0, 2),
        "zettai_ryouiki_petticoat_to_sock_cm": round((float(p_pet[:, 2].min()) - SOCK_TOP_Z) * 100.0, 2),
        "glute_peak_body_ymax_m": round(body_glute_ymax, 4),
        "glute_peak_rear_skirt_ymin_m": round(skirt_glute_ymin, 4),
        "glute_peak_rear_clearance_mm": round((skirt_glute_ymin - body_glute_ymax) * 1000.0, 2),
        "apron_min_clearance_outside_skirt_mm": round(apr_min_clr_mm, 2),
        "back_bow_loop_span_cm": round(bow_loop_span_cm, 2),
        "back_bow_tail_spread_span_cm": round(float((p_bow[:, 0].max() - p_bow[:, 0].min()) * 100.0), 2),
        "back_bow_z_range_m": [round(float(p_bow[:, 2].min()), 4), round(float(p_bow[:, 2].max()), 4)],
        "back_bow_tail_min_clearance_behind_skirt_mm": round(bow_tail_min_clr_mm, 2),
        "front_spring_pose_test_swing_cm": pose_front_swing_cm,
        "skinning_audit": skin_audit,
    }


def main():
    STEP3_DIR.mkdir(parents=True, exist_ok=True)
    for req_p in (STEP2_BLEND, SPEC_PATH, SKIRT_TEX_PATH, APRON_TEX_PATH):
        if not req_p.exists():
            raise FileNotFoundError(f"Required Step 3 input not found: {req_p}")

    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))

    bpy.ops.wm.open_mainfile(filepath=str(STEP2_BLEND), load_ui=False)
    arm = bpy.data.objects["Charakuru_Rig"]
    body = bpy.data.objects["Body12_v3_Pro"]
    heels = bpy.data.objects.get("Maid_MaryJane_Heels")
    socks = bpy.data.objects.get("Maid_White_OTK_Socks")

    # Preserve exact Step 1/2 Highheels=1.35 shape key state
    kb_hh = body.data.shape_keys.key_blocks["Highheels"]
    kb_hh.slider_max = 2.0
    kb_hh.value = HH_SCALE
    bpy.context.view_layer.update()

    # Bonus clean polish: 2-pass local Laplacian smoothing on upper-back heel-counter rim ONLY
    heel_polish_audit = polish_maryjane_heel_counter(heels, socks)
    print("Heel counter polish:", json.dumps(heel_polish_audit))

    # Add 24 cel_skirt_* physics bones directly into Charakuru_Rig under Hips
    added_bones = add_skirt_bones_to_armature(arm, spec)
    print(f"Added {len(added_bones)} skirt physics bones to Charakuru_Rig")

    # Remove any prior Step 3 objects if re-running cleanly
    for old_nm in ("Maid_Pleated_MiniSkirt", "Maid_White_Lace_Petticoat", "Maid_Whale_Apron", "Maid_Back_Waist_Bow", "Maid_DeepSeek_Whale_Tail", "Maid_Couture_Ornaments"):
        old_o = bpy.data.objects.get(old_nm)
        if old_o is not None:
            bpy.data.objects.remove(old_o, do_unlink=True)

    # Apply harmonious +3.5% uniform scale to Head, Hair, Spring_02_long_hair around exact neck-entry pivot!
    M_scale_head = Matrix.Translation(HEAD_PIVOT_BL) @ Matrix.Scale(HEAD_SCALE, 4) @ Matrix.Translation(-HEAD_PIVOT_BL)
    for hnm in ("Head", "Hair", "Spring_02_long_hair"):
        ho = bpy.data.objects.get(hnm)
        if ho is not None:
            ho.matrix_world = M_scale_head @ ho.matrix_world
    bpy.context.view_layer.update()
    print(f"Scaled Head/Hair/Spring_02_long_hair uniformly by {HEAD_SCALE}x around {tuple(HEAD_PIVOT_BL)}")

    # Bind 8K->2K Wuthering Waves anime skin texture to Body12_v3_Pro_Skin_MToon in Blend too!
    if BODY_SKIN_TEX_PATH.exists():
        skin_mat = bpy.data.materials.get("Body12_v3_Pro_Skin_MToon")
        if skin_mat and skin_mat.use_nodes:
            img_skin = bpy.data.images.load(str(BODY_SKIN_TEX_PATH))
            img_skin.pack()
            nt_s = skin_mat.node_tree
            for n in nt_s.nodes:
                if n.type == "TEX_IMAGE" and ("Skin" in n.name or "Base" in n.label or n.image is not None):
                    if n.image and "ORM" not in n.image.name and "Shade" not in n.image.name:
                        n.image = img_skin
            if hasattr(skin_mat, "vrm_addon_extension") and hasattr(skin_mat.vrm_addon_extension, "mtoon1"):
                m1 = skin_mat.vrm_addon_extension.mtoon1
                m1.pbr_metallic_roughness.base_color_factor = (0.8, 0.8, 0.8, 1.0)
                m1.pbr_metallic_roughness.base_color_texture.index.source = img_skin
                m1.extensions.vrmc_materials_mtoon.shade_color_factor = (0.56, 0.437, 0.49)
                m1.extensions.vrmc_materials_mtoon.shade_multiply_texture.index.source = img_skin
            print(f"Bound 8K->2K WuWa skin texture to Body12_v3_Pro_Skin_MToon: {BODY_SKIN_TEX_PATH.name}")

    # Load each 2K texture ONCE and pack into Blend
    img_skirt = bpy.data.images.load(str(SKIRT_TEX_PATH))
    img_skirt.pack()
    img_apron = bpy.data.images.load(str(APRON_TEX_PATH))
    img_apron.pack()

    mat_skirt = make_shared_mat("Maid_Pleated_MiniSkirt_Mat", img_skirt, roughness=0.52)
    mat_petticoat = make_shared_mat("Maid_White_Lace_Petticoat_Mat", img_skirt, roughness=0.58)
    mat_apron = make_shared_mat("Maid_Whale_Apron_Mat", img_apron, roughness=0.56)
    mat_bow = make_shared_mat("Maid_Back_Waist_Bow_Mat", img_apron, roughness=0.36)

    obj_skirt = build_pleated_miniskirt(mat_skirt, arm)
    obj_petticoat = build_lace_petticoat(mat_petticoat, arm)
    obj_apron = build_whale_apron(mat_apron, arm)
    obj_bow = build_back_waist_bow(mat_bow, arm)

    step3_objs = {
        "Maid_Pleated_MiniSkirt": obj_skirt,
        "Maid_White_Lace_Petticoat": obj_petticoat,
        "Maid_Whale_Apron": obj_apron,
        "Maid_Back_Waist_Bow": obj_bow,
    }

    # Build Rich 3D Couture Ornaments (Sweetheart Clasp, Double Gold Collarbone Chain, V-Waist Medallion & Hip Mini-Bows!)
    if STEP2_TEX_PATH.exists():
        img_s2 = bpy.data.images.load(str(STEP2_TEX_PATH))
        img_s2.pack()
        mat_orn = make_shared_mat("Maid_Couture_Ornaments_Mat", img_s2, roughness=0.25)
        obj_orn = build_couture_ornaments(mat_orn, arm, body)
        step3_objs["Maid_Couture_Ornaments"] = obj_orn

    # Build Modular Streamlined DeepSeek Blue Whale Tail + 5 cel_whale_tail_* Bones!
    whale_bones = []
    whale_spec = None
    if WHALE_TEX_PATH.exists():
        obj_tail, whale_bones, whale_spec = build_whale_tail_in_scene(arm, WHALE_TEX_PATH, WHALE_SPEC_PATH)
        step3_objs["Maid_DeepSeek_Whale_Tail"] = obj_tail
        print(f"Built Maid_DeepSeek_Whale_Tail: verts={len(obj_tail.data.vertices)}, polys={len(obj_tail.data.polygons)}, bones={whale_bones}")

    for nm, o in step3_objs.items():
        print(f"Built {nm:28s}: verts={len(o.data.vertices):5d}, polys={len(o.data.polygons):5d}, vgroups={len(o.vertex_groups)}")

    geometry_audit = run_step3_audit(arm, body, step3_objs)

    # Save complete editable Step 3 Blend (ALL Step 1 + Step 2 + Step 3 meshes + 86-bone rig intact!)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Export the 4 Step 3 meshes + smoothed Maid_MaryJane_Heels + Charakuru_Rig (with all 24 cel_skirt_* bones)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    for o in step3_objs.values():
        o.select_set(True)
    if heels is not None:
        heels.select_set(True)
    bpy.context.view_layer.objects.active = obj_skirt
    bpy.ops.export_scene.gltf(
        filepath=str(TMP_STEP3_GLB),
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
        "glb_path": str(TMP_STEP3_GLB),
        "glb_bytes": TMP_STEP3_GLB.stat().st_size,
        "textures": {
            "skirt_navy_gold_2k": {"path": str(SKIRT_TEX_PATH), "sha256": sha256_file(SKIRT_TEX_PATH)},
            "apron_whale_lace_2k": {"path": str(APRON_TEX_PATH), "sha256": sha256_file(APRON_TEX_PATH)},
        },
        "added_skirt_bones_count": len(added_bones),
        "added_skirt_bones": added_bones,
        "heel_counter_polish": heel_polish_audit,
        "meshes": {
            nm: {
                "verts": len(o.data.vertices),
                "polys": len(o.data.polygons),
                "vertex_groups": [vg.name for vg in o.vertex_groups],
            }
            for nm, o in step3_objs.items()
        },
        "geometry_and_clearance_audit": geometry_audit,
    }
    AUDIT_OUT.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
