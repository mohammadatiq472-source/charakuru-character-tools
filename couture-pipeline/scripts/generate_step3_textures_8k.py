"""Generate 8K-supersampled (8192x4096 -> Lanczos 2048x1024) couture anime textures
for DeepSeek 娘赛璐璐 (Body12_v3_pro short-skirt maid edition) — Step 3:

1. step3_skirt_final/textures/skirt_navy_gold_2k.png:
   - U in [0.00..0.75]: Midnight-navy (RGB ~ (21, 29, 64)) pleated A-line mini-skirt cloth
     with soft vertical pleat trough shading, faint tonal rococo damask sheen, and along the
     bottom hem (yv in [0.76..0.99], i.e. V -> 0.0) an ultra-crisp champagne-gold baroque
     filigree scroll + 4-point celestial star & crescent border matching DeepSeek 娘's
     authentic dress hem.
   - U in [0.75..0.90]: Royal-sapphire vertical pinstriped center-front box-pleat accent
     panel with continuous matching baroque champagne-gold hem border.
   - U in [0.90..1.00]: Crisp snow-white double-layer Venetian scalloped eyelet lace
     petticoat peek hem (yv in [0.55..1.00] dense floral scallop lace).

2. step3_skirt_final/textures/apron_whale_lace_2k.png:
   - U in [0.00..0.60]: Crisp snow-white Victorian maid front apron body with delicate
     vertical gathered silk shading, fine cool-lavender stitch seams, and a razor-sharp
     authentic DeepSeek blue whale emblem (cute rounded sapphire-navy whale + white smiling
     belly crescent + friendly eye + graceful curved double water spout) in
     U in [0.22..0.44], yv in [0.58..0.82].
   - U in [0.60..0.85]: Crisp white double-tier Venetian scalloped eyelet lace ruffle strip
     (yv -> 1.0 scalloped outer lace edge) for the apron's curved ruffled perimeter border.
   - U in [0.85..1.00]: Luminous pearl-white & soft-ice satin ribbon with subtle champagne-
     gold edge thread for the sculpted back waist maid bow & waist sash.
"""
import os
import gc
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

WS = Path(os.environ.get("COUTURE_WS", ".")).resolve()
OUT_DIR = WS / "step3_skirt_final" / "textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Vector / Calligraphic Drawing Helpers (rendered at 8K for razor-sharp 2K)
# ---------------------------------------------------------------------------
def eval_cubic_bezier(p0, p1, p2, p3, n=120):
    t = np.linspace(0.0, 1.0, n, dtype=np.float64)[:, None]
    omt = 1.0 - t
    pts = (
        (omt ** 3) * np.array(p0)
        + 3.0 * (omt ** 2) * t * np.array(p1)
        + 3.0 * omt * (t ** 2) * np.array(p2)
        + (t ** 3) * np.array(p3)
    )
    return pts


def draw_calligraphic_curve(draw: ImageDraw.ImageDraw, pts: np.ndarray, w_profile, fill):
    """Draw a smooth variable-width calligraphic stroke along 2D polyline `pts`."""
    n = len(pts)
    if n < 2:
        return
    # Draw overlapping anti-aliased circles + connecting polygons for ultra-smooth tapering
    for i in range(n):
        t = i / (n - 1)
        r = max(0.5, float(w_profile(t)) * 0.5)
        x, y = float(pts[i, 0]), float(pts[i, 1])
        draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def draw_four_point_star(draw: ImageDraw.ImageDraw, cx, cy, rx, ry, inner_ratio=0.25, fill=(255, 255, 255, 255)):
    """Crisp concave 4-point celestial sparkle star (✦) with curved pinched sides."""
    pts = []
    # Build smooth concave diamond with 4 curved quadrants
    tips = [
        (cx, cy - ry),      # top
        (cx + rx, cy),      # right
        (cx, cy + ry),      # bottom
        (cx - rx, cy),      # left
    ]
    mids = [
        (cx + rx * inner_ratio, cy - ry * inner_ratio),
        (cx + rx * inner_ratio, cy + ry * inner_ratio),
        (cx - rx * inner_ratio, cy + ry * inner_ratio),
        (cx - rx * inner_ratio, cy - ry * inner_ratio),
    ]
    for i in range(4):
        p0 = tips[i]
        p3 = tips[(i + 1) % 4]
        ctrl = mids[i]
        # Quadratic Bezier via cubic lift
        c1 = (p0[0] + 2.0 / 3.0 * (ctrl[0] - p0[0]), p0[1] + 2.0 / 3.0 * (ctrl[1] - p0[1]))
        c2 = (p3[0] + 2.0 / 3.0 * (ctrl[0] - p3[0]), p3[1] + 2.0 / 3.0 * (ctrl[1] - p3[1]))
        seg = eval_cubic_bezier(p0, c1, c2, p3, n=24)
        for p in seg[:-1]:
            pts.append((float(p[0]), float(p[1])))
    draw.polygon(pts, fill=fill)


def draw_crescent(draw: ImageDraw.ImageDraw, cx, cy, r_outer, r_inner, offset_x, offset_y, fill):
    """Draw a crisp stylized crescent moon via high-res mask subtraction."""
    pad = int(math.ceil(r_outer)) + 4
    sz = pad * 2
    m = Image.new("L", (sz, sz), 0)
    md = ImageDraw.Draw(m)
    md.ellipse((pad - r_outer, pad - r_outer, pad + r_outer, pad + r_outer), fill=255)
    md.ellipse(
        (
            pad + offset_x - r_inner,
            pad + offset_y - r_inner,
            pad + offset_x + r_inner,
            pad + offset_y + r_inner,
        ),
        fill=0,
    )
    # Paint using mask onto underlying image via temporary RGBA patch? Better: return mask+bbox
    return m, (int(round(cx - pad)), int(round(cy - pad)))


# ---------------------------------------------------------------------------
# Baroque Champagne-Gold Hem Filigree Tile (8K density, seamless left-right)
# ---------------------------------------------------------------------------
def build_gold_hem_tile(tile_w: int, tile_h: int) -> Image.Image:
    """Build one seamless bilaterally symmetric baroque gold filigree medallion tile
    covering yv in [0.76..0.99] (tile_h = round(0.23 * 4096) = 942 px).

    Direct visual lineage from DeepSeek 娘's authentic skirt hem (ref_r62_dress_tex.png):
      - Double crisp champagne-gold hem stripes at bottom (thick lower band + fine upper hairline)
      - Central crossed gothic-baroque ribbon diamond knot supporting a crown 4-point celestial star
      - Symmetrical calligraphic S-scroll vine wings with curling volutes & delicate leaf tendrils
      - Flanking inward-facing crescent moons cradled in the outer scroll curls
      - Secondary 4-point sparkle stars at tile junctions + tiny gold pearl micro-dots
    """
    # Render a crisp single-channel alpha mask at full 8K tile resolution, then color with
    # luminous metallic champagne-gold gradient + delicate dark drop shadow!
    mask = Image.new("L", (tile_w, tile_h), 0)
    draw = ImageDraw.Draw(mask)

    def px(u, v):
        return (u * tile_w, v * tile_h)

    # Vertical coordinate `v` inside tile [0..1] maps to global yv in [0.76..0.99]:
    #   v = 0.00 -> yv = 0.760 (upper border air)
    #   v = 0.15 -> yv = 0.795 (crown star apex)
    #   v = 0.75 -> yv = 0.933 (just above fine hairline)
    #   v = 0.77..0.80 -> yv = 0.937..0.944 (fine upper gold hairline)
    #   v = 0.835..0.905 -> yv = 0.952..0.968 (primary thick champagne-gold hem band)
    #   v = 0.91..1.00 -> yv = 0.970..0.990 (deep navy bottom margin)

    # 1. Double horizontal champagne-gold hem lines
    draw.rectangle((0, int(0.835 * tile_h), tile_w, int(0.905 * tile_h)), fill=255)
    draw.rectangle((0, int(0.768 * tile_h), tile_w, int(0.796 * tile_h)), fill=255)

    # Helper to draw mirrored strokes across u = 0.5
    def mirror_bezier(c0, c1, c2, c3, w_fn, n=140):
        for side in (1, -1):
            p0 = px(0.5 + side * c0[0], c0[1])
            p1 = px(0.5 + side * c1[0], c1[1])
            p2 = px(0.5 + side * c2[0], c2[1])
            p3 = px(0.5 + side * c3[0], c3[1])
            pts = eval_cubic_bezier(p0, p1, p2, p3, n=n)
            draw_calligraphic_curve(draw, pts, w_fn, 255)

    s = tile_w / 512.0  # stroke scale factor relative to 512px tile

    # 2. Central gothic-baroque crossed ribbon diamond knot (matches ref_r62 center motif!)
    # Sweeps from upper-center arch down-across centerline to base above hairline, then flares out
    mirror_bezier(
        (0.000, 0.360),
        (0.072, 0.435),
        (0.092, 0.565),
        (0.000, 0.698),
        lambda t: (10.5 + 4.8 * math.sin(t * math.pi)) * s,
    )
    # Lower ribbon tails crossing out from bottom knot to kiss the upper hairline
    mirror_bezier(
        (0.000, 0.698),
        (0.058, 0.748),
        (0.115, 0.758),
        (0.205, 0.756),
        lambda t: (11.0 * (1.0 - 0.55 * t)) * s,
    )
    # Inner crossed lattice swoop rising from bottom center out into the main wing scroll
    mirror_bezier(
        (0.000, 0.618),
        (0.085, 0.545),
        (0.165, 0.455),
        (0.275, 0.530),
        lambda t: (8.5 + 6.5 * math.sin(t * math.pi)) * s,
    )

    # 3. Main sweeping baroque S-scroll vine wing (from mid-center out to outer spiral volute)
    mirror_bezier(
        (0.058, 0.500),
        (0.150, 0.425),
        (0.245, 0.592),
        (0.352, 0.525),
        lambda t: (9.5 + 7.0 * math.sin(t * math.pi)) * s,
    )
    # Outer dramatic upward baroque curl (C-volute sweeping outside the crescent moon)
    mirror_bezier(
        (0.352, 0.525),
        (0.435, 0.480),
        (0.460, 0.295),
        (0.378, 0.260),
        lambda t: (12.8 * (1.0 - 0.42 * t) + 3.0 * math.sin(t * math.pi)) * s,
    )
    # Inner spiral tip completing the upper curl cleanly above crescent
    mirror_bezier(
        (0.378, 0.260),
        (0.332, 0.248),
        (0.322, 0.305),
        (0.355, 0.322),
        lambda t: (7.0 * (1.0 - 0.35 * t)) * s,
    )
    # Lower return scroll sweeping back under the wing toward the hairline & connecting cleanly to tile edge
    mirror_bezier(
        (0.275, 0.530),
        (0.320, 0.635),
        (0.415, 0.680),
        (0.500, 0.635),
        lambda t: (9.0 + 4.5 * math.sin(t * math.pi)) * s,
    )
    # Secondary curling filigree tendril rising at u ~ 0.24
    mirror_bezier(
        (0.195, 0.505),
        (0.215, 0.395),
        (0.260, 0.355),
        (0.240, 0.420),
        lambda t: (7.5 * (1.0 - 0.35 * t)) * s,
    )
    # Delicate acanthus leaf flicks & baroque flourishes
    mirror_bezier(
        (0.125, 0.478),
        (0.140, 0.395),
        (0.175, 0.365),
        (0.160, 0.325),
        lambda t: (6.5 * (1.0 - 0.55 * t)) * s,
    )
    mirror_bezier(
        (0.315, 0.605),
        (0.265, 0.675),
        (0.210, 0.695),
        (0.185, 0.655),
        lambda t: (7.5 * (1.0 - 0.40 * t)) * s,
    )
    # Graceful gothic ogee crown arch linking seamlessly at u = 0.0 / 1.0 (smooth S-inflection!)
    mirror_bezier(
        (0.408, 0.635),
        (0.448, 0.595),
        (0.468, 0.505),
        (0.500, 0.478),
        lambda t: (8.5 * (1.0 - 0.22 * t) + 2.0 * math.sin(t * math.pi)) * s,
    )
    # Tiny delicate inward ogee curl crowning the junction arch
    mirror_bezier(
        (0.500, 0.478),
        (0.475, 0.455),
        (0.462, 0.415),
        (0.478, 0.398),
        lambda t: (6.2 * (1.0 - 0.40 * t)) * s,
    )
    # Tiny graceful lower wave-crest scroll kissing the edge junction
    mirror_bezier(
        (0.390, 0.725),
        (0.435, 0.745),
        (0.470, 0.715),
        (0.500, 0.720),
        lambda t: (6.5 * (0.7 + 0.3 * math.sin(t * math.pi))) * s,
    )

    # 4. Crisp 4-point celestial stars (✦)
    # Prominent central crown star right above the gothic diamond apex
    draw_four_point_star(draw, 0.500 * tile_w, 0.210 * tile_h, 28 * s, 44 * s, inner_ratio=0.22, fill=255)
    # Smaller companion diamond-star directly inside the upper crown peak
    draw_four_point_star(draw, 0.500 * tile_w, 0.355 * tile_h, 13 * s, 20 * s, inner_ratio=0.28, fill=255)
    # Secondary junction stars at tile seam u = 0.0 and u = 1.0 (half-drawn on each edge for seamless wrap!)
    for ux in (0.0, 1.0):
        draw_four_point_star(draw, ux * tile_w, 0.305 * tile_h, 22 * s, 35 * s, inner_ratio=0.23, fill=255)
    # Flanking dainty sparkle stars above mid-wings
    for side in (1, -1):
        draw_four_point_star(
            draw,
            (0.5 + side * 0.218) * tile_w,
            0.250 * tile_h,
            15 * s,
            24 * s,
            inner_ratio=0.23,
            fill=255,
        )
        # Micro star inside lower wing pocket
        draw_four_point_star(
            draw,
            (0.5 + side * 0.140) * tile_w,
            0.610 * tile_h,
            10 * s,
            15 * s,
            inner_ratio=0.26,
            fill=255,
        )

    # 5. Symmetrical Graceful Crescent Moons (☾ / ☽) framed cleanly inside the open scroll window
    for side in (1, -1):
        cx = (0.5 + side * 0.335) * tile_w
        cy = 0.405 * tile_h
        r_out = 21.5 * s
        r_in = 17.5 * s
        # Face gracefully inward-upward toward the central crown star
        off_x = -side * 9.0 * s
        off_y = -4.2 * s
        cm, (bx, by) = draw_crescent(draw, cx, cy, r_out, r_in, off_x, off_y, 255)
        sub = mask.crop((bx, by, bx + cm.width, by + cm.height))
        merged = Image.fromarray(np.maximum(np.array(sub), np.array(cm)), mode="L")
        mask.paste(merged, (bx, by))

    # 6. Delicate pearl-gold stardust micro-dots along the upper baroque contour
    dot_coords = [
        (0.000, 0.085, 6.0),
        (0.075, 0.285, 5.2),
        (0.115, 0.235, 4.2),
        (0.285, 0.215, 4.5),
        (0.320, 0.180, 3.8),
        (0.425, 0.250, 4.5),
        (0.455, 0.405, 4.0),
        (0.095, 0.695, 4.2),
        (0.270, 0.720, 4.2),
    ]
    for du, dv, dr in dot_coords:
        sides = (0,) if du == 0.0 else (1, -1)
        for side in sides:
            x, y = px(0.5 + side * du, dv)
            r = dr * s
            draw.ellipse((x - r, y - r, x + r, y + r), fill=255)

    # Convert crisp mask into richly shaded champagne-gold metallic RGBA tile + subtle raised bullion sheen
    m_arr = np.array(mask, dtype=np.float32) / 255.0

    # Inner bright bevel highlight (slightly eroded core glows warm champagne-ivory!)
    core_mask = mask.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(radius=2.5 * s))
    core_arr = np.array(core_mask, dtype=np.float32) / 255.0

    # Subtle vertical & diagonal metallic gold shimmer gradient
    yv_t = np.linspace(0.0, 1.0, tile_h, dtype=np.float32)[:, None]
    xu_t = np.linspace(0.0, 1.0, tile_w, dtype=np.float32)[None, :]
    sheen = 0.06 * np.sin((xu_t * 2.0 + yv_t * 3.0) * math.pi) + 0.05 * np.exp(-((yv_t - 0.87) / 0.03) ** 2)

    # Authentic DeepSeek champagne-gold palette (from ref_r62_dress_tex.png + Step 1 Mary-Jane gold):
    # Outer antique champagne gold -> bright luminous gold core
    gr = np.clip(0.90 + 0.09 * core_arr + sheen * 0.7, 0.0, 1.0)
    gg = np.clip(0.73 + 0.14 * core_arr + sheen * 0.8, 0.0, 1.0)
    gb = np.clip(0.36 + 0.19 * core_arr + sheen * 0.6, 0.0, 1.0)

    # Subtle dark hairline embroidery shadow offset (+3px down) behind gold for crisp separation
    sh_mask = Image.new("L", (tile_w, tile_h), 0)
    sh_mask.paste(mask, (0, int(round(3.5 * s))))
    sh_mask = sh_mask.filter(ImageFilter.GaussianBlur(radius=2.2 * s))
    sh_arr = (np.array(sh_mask, dtype=np.float32) / 255.0) * 0.42

    rgba = np.zeros((tile_h, tile_w, 4), dtype=np.uint8)
    # Encode gold RGBA (shadow is handled cleanly during compositing)
    rgba[:, :, 0] = np.clip(gr * 255.0, 0, 255).astype(np.uint8)
    rgba[:, :, 1] = np.clip(gg * 255.0, 0, 255).astype(np.uint8)
    rgba[:, :, 2] = np.clip(gb * 255.0, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.clip(m_arr * 255.0, 0, 255).astype(np.uint8)

    return Image.fromarray(rgba, mode="RGBA"), sh_arr


# ---------------------------------------------------------------------------
# Venetian Double-Layer Scalloped Eyelet Lace Generator (vectorized 8K)
# ---------------------------------------------------------------------------
def render_venetian_lace_strip(
    u_local: np.ndarray,
    yv: np.ndarray,
    y_start: float,
    y_end: float,
    n_scallops: float,
    tier_split: float = 0.50,
    base_rgb=(0.985, 0.988, 1.000),
):
    """Render ultra-crisp double-tier Venetian scalloped floral eyelet lace in [y_start..y_end].
    Returns (r, g, b) float32 arrays matching broadcast shape of (yv, u_local).
    """
    H = yv.shape[0]
    W = u_local.shape[1]
    r = np.full((H, W), base_rgb[0], dtype=np.float32)
    g = np.full((H, W), base_rgb[1], dtype=np.float32)
    b = np.full((H, W), base_rgb[2], dtype=np.float32)

    # Local v in [0..1] over the lace zone
    vl = (yv - y_start) / max(1e-6, (y_end - y_start))
    in_lace = (vl >= 0.0) & (vl <= 1.0)

    # Subtle gathered fabric above lace zone (if yv < y_start)
    gather = 0.032 * np.sin(u_local * 2.0 * math.pi * n_scallops * 2.0)
    r = np.where(yv < y_start, np.clip(0.975 - gather * 0.9, 0.85, 1.0), r)
    g = np.where(yv < y_start, np.clip(0.978 - gather * 0.8, 0.87, 1.0), g)
    b = np.where(yv < y_start, np.clip(0.996 - gather * 0.35, 0.93, 1.0), b)

    # Embroidered satin-stitch tuck band right at lace header (vl in [0.00..0.06])
    header_band = (vl >= 0.0) & (vl <= 0.055)
    header_eye = header_band & (np.abs(vl - 0.028) < 0.015) & (np.sin(u_local * 2.0 * math.pi * n_scallops * 4.0) > 0.35)
    r = np.where(header_band, 0.945, r)
    g = np.where(header_band, 0.952, g)
    b = np.where(header_band, 0.985, b)
    r = np.where(header_eye, 0.825, r)
    g = np.where(header_eye, 0.842, g)
    b = np.where(header_eye, 0.930, b)

    def apply_tier(v_top, v_bot, phase_shift, depth_scale):
        nonlocal r, g, b
        t_h = v_bot - v_top
        vt = (vl - v_top) / max(1e-6, t_h)  # [0..1] within tier
        u_rep = (u_local * n_scallops + phase_shift) % 1.0  # [0..1] per scallop arch

        # Graceful scalloped bottom arch curving down at center u_rep=0.5
        scallop_edge = 0.72 + 0.24 * np.sin(u_rep * math.pi)
        # Small decorative scalloped sub-lobes along the outer arch (picot lace rim!)
        picot_wave = 0.028 * np.abs(np.sin(u_rep * 7.0 * math.pi))
        outer_curve = scallop_edge + picot_wave

        in_tier = (vt >= 0.0) & (vt <= outer_curve)
        below_tier = (vt > outer_curve) & (vt <= 1.05)

        # Fine hexagonal/diamond tulle mesh ground inside the lace tier
        mesh_a = np.abs(np.sin((u_local * n_scallops * 8.0 + vt * 6.0) * math.pi))
        mesh_b = np.abs(np.sin((u_local * n_scallops * 8.0 - vt * 6.0) * math.pi))
        is_mesh_hole = in_tier & (mesh_a > 0.28) & (mesh_b > 0.28) & (vt > 0.10) & (vt < scallop_edge - 0.08)

        # Soft cool-lavender cel-shaded sheer tulle background
        r = np.where(is_mesh_hole, 0.905 - 0.015 * depth_scale, r)
        g = np.where(is_mesh_hole, 0.916 - 0.014 * depth_scale, g)
        b = np.where(is_mesh_hole, 0.972 - 0.008 * depth_scale, b)

        # Raised pure-white tulle threads
        is_thread = in_tier & (~is_mesh_hole)
        r = np.where(is_thread, 0.988, r)
        g = np.where(is_thread, 0.990, g)
        b = np.where(is_thread, 1.000, b)

        # Central Venetian 5-petal floral eyelet medallion inside each scallop arch!
        # Balanced round proportions in both 2D atlas and 3D ruffle UV wrap
        dx = (u_rep - 0.5) * 2.05
        dy = (vt - 0.50) / 0.25
        rad = np.sqrt(dx * dx + dy * dy)
        ang = np.arctan2(dy, dx)
        petal_outer = 0.66 + 0.18 * np.cos(5.0 * ang)
        petal_inner = 0.44 + 0.14 * np.cos(5.0 * ang)

        # Embroidered raised white satin petal ring
        petal_rim = in_tier & (rad <= petal_outer) & (rad >= petal_inner)
        # Open eyelet cavity (shaded soft cool-lavender so it pops on pure-white cloth!)
        eyelet_cavity = in_tier & (rad < petal_inner) & (rad > 0.16)
        # Central embroidered white pearl button
        center_bud = in_tier & (rad <= 0.16)

        # Flanking teardrop eyelet buds on left & right of each scallop
        for ux_c in (0.16, 0.84):
            ddx = (u_rep - ux_c) * 4.2
            ddy = (vt - 0.44) / 0.22
            drad = np.sqrt(ddx * ddx + ddy * ddy)
            side_eye = in_tier & (drad < 0.38)
            side_rim = in_tier & (drad >= 0.38) & (drad < 0.56)
            r = np.where(side_eye, 0.815, r)
            g = np.where(side_eye, 0.832, g)
            b = np.where(side_eye, 0.928, b)
            r = np.where(side_rim, 0.998, r)
            g = np.where(side_rim, 0.999, g)
            b = np.where(side_rim, 1.000, b)

        # Thick raised embroidered scallop border & crisp picot arch edge
        arch_band = in_tier & (vt >= scallop_edge - 0.11) & (vt <= outer_curve)
        # Subtle cel-shaded lavender groove hugging the inner side of the scallop band
        arch_groove = in_tier & (vt >= scallop_edge - 0.14) & (vt < scallop_edge - 0.11)

        r = np.where(eyelet_cavity, 0.800, r)
        g = np.where(eyelet_cavity, 0.818, g)
        b = np.where(eyelet_cavity, 0.922, b)

        r = np.where(arch_groove, 0.845, r)
        g = np.where(arch_groove, 0.860, g)
        b = np.where(arch_groove, 0.945, b)

        r = np.where(petal_rim | center_bud | arch_band, 0.998, r)
        g = np.where(petal_rim | center_bud | arch_band, 0.999, g)
        b = np.where(petal_rim | center_bud | arch_band, 1.000, b)

        # Soft shadow directly beneath the upper tier's scalloped edge cast onto lower tier
        cast_sh = below_tier & (vt - outer_curve < 0.085)
        sh_f = np.clip(1.0 - (vt - outer_curve) / 0.085, 0.0, 1.0)
        r = np.where(cast_sh, r * (1.0 - 0.15 * sh_f), r)
        g = np.where(cast_sh, g * (1.0 - 0.13 * sh_f), g)
        b = np.where(cast_sh, b * (1.0 - 0.06 * sh_f), b)

    # Lower tier drawn FIRST, then upper tier overlaps cleanly on top with cast scallop shadow!
    apply_tier(tier_split - 0.06, 1.00, phase_shift=0.5, depth_scale=1.0)
    apply_tier(0.055, tier_split + 0.04, phase_shift=0.0, depth_scale=0.0)

    return r, g, b


def _write_rgb_zone(img_u8: np.ndarray, x0: int, x1: int, r: np.ndarray, g: np.ndarray, b: np.ndarray):
    """In-place clip & pack float32 [0..1] RGB arrays into uint8 canvas slice to keep RAM tiny."""
    for ci, ch in enumerate((r, g, b)):
        np.clip(ch, 0.0, 1.0, out=ch)
        ch *= 255.0
        img_u8[:, x0:x1, ci] = ch.astype(np.uint8)


# ---------------------------------------------------------------------------
# Texture 1: skirt_navy_gold_2k.png
# ---------------------------------------------------------------------------
def build_skirt_navy_gold():
    W, H = 8192, 4096
    yv = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]  # 0=waist(V=1), 1=hem(V=0)

    # Single compact 96 MiB uint8 canvas (instead of multiple 384 MiB float32 copies)
    img_u8 = np.zeros((H, W, 3), dtype=np.uint8)

    # ------------------------------------------------------------------
    # Zone 0 [U in 0.00..0.75]: Midnight-Navy Pleated Mini-Skirt Cloth
    #   Base RGB ~ (21, 29, 64) = (0.082, 0.114, 0.251)
    #   Processed in 4 horizontal bands so peak temporary RAM stays < 80 MiB!
    # ------------------------------------------------------------------
    w0 = int(round(0.75 * W))  # 6144 px
    u0 = np.linspace(0.0, 1.0, w0, dtype=np.float32)[None, :]
    pleat_wave = np.sin(u0 * 2.0 * math.pi * 24.0)
    waist_dash = np.sin(u0 * 2.0 * math.pi * 240.0) > -0.1
    sin_tu = np.sin(u0 * math.pi * 36.0)
    su = (u0 * 36.0) % 1.0 - 0.5

    band_h = 1024
    for y0 in range(0, H, band_h):
        y1 = min(H, y0 + band_h)
        yvb = yv[y0:y1, :]
        pleat_mod = pleat_wave * (0.022 + 0.014 * (1.0 - yvb))
        drape_sheen = 0.018 * np.exp(-((yvb - 0.38) / 0.28) ** 2)

        dvine = np.abs(sin_tu * np.cos(yvb * math.pi * 12.0))
        vline = np.exp(-((dvine - 0.50) / 0.075) ** 2)
        sv = (yvb * 12.0) % 1.0 - 0.5
        srad = np.sqrt(su * su + sv * sv)
        sang = np.arctan2(sv, su)
        sstar = np.exp(-((srad / (0.14 + 0.06 * np.cos(4.0 * sang))) ** 4))
        damask_env = np.clip((yvb - 0.03) / 0.06, 0.0, 1.0) * np.clip((0.75 - yvb) / 0.06, 0.0, 1.0)
        damask = damask_env * np.clip(0.45 * vline + 0.65 * sstar, 0.0, 1.0)

        r0 = 0.082 + pleat_mod * 0.72 + drape_sheen * 0.70 + damask * 0.016
        g0 = 0.114 + pleat_mod * 0.92 + drape_sheen * 0.95 + damask * 0.024
        b0 = 0.251 + pleat_mod * 1.45 + drape_sheen * 1.55 + damask * 0.052

        if y0 == 0:
            waist_seam = (np.abs(yvb - 0.018) < 0.0022) & waist_dash
            r0 = np.where(waist_seam, r0 + 0.035, r0)
            g0 = np.where(waist_seam, g0 + 0.045, g0)
            b0 = np.where(waist_seam, b0 + 0.075, b0)

        _write_rgb_zone(img_u8[y0:y1], 0, w0, r0, g0, b0)
        del pleat_mod, drape_sheen, dvine, vline, sv, srad, sang, sstar, damask_env, damask, r0, g0, b0

    # ------------------------------------------------------------------
    # Zone 1 [U in 0.75..0.90]: Royal-Sapphire Vertical Pinstriped Center Box-Pleat Panel
    #   Directly echoing DeepSeek 娘's signature center blue striped dress panel!
    # ------------------------------------------------------------------
    w1_start = w0                     # 6144
    w1_end = int(round(0.90 * W))     # 7373
    w1 = w1_end - w1_start            # 1229 px
    u1 = np.linspace(0.0, 1.0, w1, dtype=np.float32)[None, :]

    edge_fold = np.exp(-((u1 / 0.085) ** 2)) + np.exp(-(((1.0 - u1) / 0.085) ** 2))
    center_glow = 0.045 * np.exp(-(((u1 - 0.50) / 0.34) ** 2))
    v_sheen = 0.025 * np.exp(-((yv - 0.42) / 0.30) ** 2)

    r1 = 0.145 + center_glow * 0.65 + v_sheen * 0.60 - edge_fold * 0.075
    g1 = 0.245 + center_glow * 0.95 + v_sheen * 0.90 - edge_fold * 0.135
    b1 = 0.625 + center_glow * 1.15 + v_sheen * 1.10 - edge_fold * 0.285

    stripe_phase = np.abs(np.sin(u1 * 10.0 * math.pi))
    pinstripe = np.exp(-((stripe_phase / 0.055) ** 2)) * np.clip((0.945 - yv) / 0.02, 0.0, 1.0)
    r1 = r1 * (1.0 - 0.36 * pinstripe) + 0.46 * (0.36 * pinstripe)
    g1 = g1 * (1.0 - 0.36 * pinstripe) + 0.60 * (0.36 * pinstripe)
    b1 = b1 * (1.0 - 0.36 * pinstripe) + 0.94 * (0.36 * pinstripe)

    _write_rgb_zone(img_u8, w1_start, w1_end, r1, g1, b1)
    del r1, g1, b1, pinstripe

    # ------------------------------------------------------------------
    # Zone 2 [U in 0.90..1.00]: Crisp Snow-White Double-Layer Venetian Lace Petticoat Peek
    #   Dense floral scalloped eyelet lace in yv in [0.55..1.00]!
    # ------------------------------------------------------------------
    w2_start = w1_end
    w2 = W - w2_start                 # 819 px
    u2 = np.linspace(0.0, 1.0, w2, dtype=np.float32)[None, :]
    r2, g2, b2 = render_venetian_lace_strip(
        u2, yv, y_start=0.545, y_end=0.996, n_scallops=5.0, tier_split=0.50
    )
    _write_rgb_zone(img_u8, w2_start, W, r2, g2, b2)
    del r2, g2, b2

    # ------------------------------------------------------------------
    # Composite Authentic 8K Baroque Champagne-Gold Hem Border (yv in [0.76..0.99])
    # Seamlessly across BOTH Zone 0 (12 medallions) and Zone 1 (2 medallions)!
    # ------------------------------------------------------------------
    y_hem_0 = int(round(0.76 * H))    # 3113
    y_hem_1 = int(round(0.99 * H))    # 4055
    hem_h = y_hem_1 - y_hem_0         # 942 px

    tile0, sh0 = build_gold_hem_tile(512, hem_h)
    tile1, sh1 = build_gold_hem_tile(w1 // 2, hem_h)

    # Apply subtle embroidery drop shadow directly onto the hem band slice in-place!
    for k in range(12):
        x0 = k * 512
        x1 = x0 + 512
        band = img_u8[y_hem_0:y_hem_1, x0:x1, :].astype(np.float32)
        band *= (1.0 - sh0[:, :, None])
        img_u8[y_hem_0:y_hem_1, x0:x1, :] = np.clip(band, 0, 255).astype(np.uint8)
    tw1 = tile1.width
    for k in range(2):
        x0 = w1_start + k * tw1
        x1 = min(w1_end, x0 + tw1)
        sw = x1 - x0
        band = img_u8[y_hem_0:y_hem_1, x0:x1, :].astype(np.float32)
        band *= (1.0 - sh1[:, :sw, None])
        img_u8[y_hem_0:y_hem_1, x0:x1, :] = np.clip(band, 0, 255).astype(np.uint8)

    base_rgb = Image.fromarray(img_u8, mode="RGB")
    del img_u8, sh0, sh1

    for k in range(12):
        base_rgb.paste(tile0, (k * 512, y_hem_0), tile0)
    for k in range(2):
        x0 = w1_start + k * tw1
        if x0 + tw1 <= w1_end:
            base_rgb.paste(tile1, (x0, y_hem_0), tile1)
        else:
            crop_t = tile1.crop((0, 0, w1_end - x0, hem_h))
            base_rgb.paste(crop_t, (x0, y_hem_0), crop_t)

    # Lanczos 8K -> 2K supersampled downsample
    out_2k = base_rgb.resize((2048, 1024), Image.Resampling.LANCZOS)
    del base_rgb, tile0, tile1
    gc.collect()
    out_p = OUT_DIR / "skirt_navy_gold_2k.png"
    out_2k.save(out_p, optimize=True)
    print(f"Saved 8K->2K skirt_navy_gold_2k.png: {out_p} ({out_p.stat().st_size:,} B)")


# ---------------------------------------------------------------------------
# Authentic DeepSeek Blue Whale Emblem Renderer (vector Bézier at 8K!)
# ---------------------------------------------------------------------------
def render_authentic_deepseek_whale(box_w: int, box_h: int) -> Image.Image:
    """Render an ultra-crisp, adorable, authentic DeepSeek blue whale emblem matching
    DeepSeek 娘's apron in 对照_袖肩与围裙.jpg & ref_r62_dress_tex.png!

    Design anatomy (facing LEFT, perched gracefully in apron lower front):
      - Big plump cute rounded whale head on the LEFT, sweeping gracefully up along
        the rounded dorsal back, dipping into a sleek S-curved tapering tail peduncle
        on the RIGHT, ending in a charming bilobed forked tail fluke!
      - Signature pure-white smiling lower belly crescent with graceful S-wave upper
        smile line, framed underneath by a crisp DeepSeek sapphire-navy chin/belly outline!
      - Cute crisp white dot eye nestled above the smile curve!
      - Iconic graceful water spout directly above the crown of the head: two symmetrical
        curling outer fountain arcs ending in plump rounded water-drop curls + slender
        central rising jet & subtle twin splash flecks!
    """
    # Render at 2x local supersample on top of 8K for mathematical perfection!
    ss = 2
    W, H = box_w * ss, box_h * ss
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # Normalized local emblem coordinate space:
    #   x in [0..1] across box_w, y in [0..1] down box_h
    # Preserve visual aspect ratio so the whale is NEVER squashed!
    # Center the whale around (0.50, 0.56), scale using uniform pixel unit `S`
    # Account for apron UV aspect (U in 0..0.60 -> 4915 px vs V -> 4096 px, ratio 1.20):
    # Making the emblem slightly wider in texture pixels (~1.16x) yields a balanced ~1.25:1
    # plump cute whale on a 1:1 3D front apron panel!
    S_y = H * 0.88
    S_x = S_y * 1.16
    ox = W * 0.50
    oy = H * 0.58

    def pt(nx, ny):
        """Map design coords nx in [-0.60..+0.60], ny in [-0.55..+0.45] to canvas px."""
        return (ox + nx * S_x, oy + ny * S_y)

    def poly_from_beziers(segs, n_per_seg=100):
        out = []
        for (p0, p1, p2, p3) in segs:
            pts = eval_cubic_bezier(pt(*p0), pt(*p1), pt(*p2), pt(*p3), n=n_per_seg)
            for p in pts[:-1]:
                out.append((float(p[0]), float(p[1])))
        return out

    # Authentic DeepSeek mascot sapphire-navy palette (harmonized with ref_r62 & brand blue)
    WHALE_DARK = (38, 56, 146)
    WHALE_MAIN = (48, 72, 170)
    WHALE_LIGHT = (72, 104, 204)

    # ------------------------------------------------------------------
    # 1. Complete Outer Whale Silhouette (head + dorsal back + tail + bilobed fluke + belly)
    #    Carefully sculpted to match the EXACT iconic silhouette in ref_r62_dress_tex.png!
    # ------------------------------------------------------------------
    body_segs = [
        # Front round forehead & cheek (from front chin (-0.43, 0.08) up around round head crown)
        ((-0.430,  0.075), (-0.485, -0.055), (-0.430, -0.250), (-0.235, -0.285)),
        # Plump rounded dorsal back crest sweeping cleanly toward tail dip
        ((-0.235, -0.285), (-0.045, -0.320), ( 0.085, -0.220), ( 0.165, -0.085)),
        # Graceful concave dorsal tail peduncle sweeping right & slightly up into upper tail fluke
        (( 0.165, -0.085), ( 0.230,  0.025), ( 0.305,  0.035), ( 0.365, -0.025)),
        # Upper tail fluke lobe (cute plump rounded teardrop curving up-right)
        (( 0.365, -0.025), ( 0.395, -0.105), ( 0.455, -0.175), ( 0.500, -0.135)),
        (( 0.500, -0.135), ( 0.535, -0.100), ( 0.490, -0.005), ( 0.420,  0.025)),
        # Fluke notch & lower tail fluke lobe (cute teardrop curving down-right)
        (( 0.420,  0.025), ( 0.485,  0.060), ( 0.505,  0.145), ( 0.455,  0.170)),
        (( 0.455,  0.170), ( 0.405,  0.195), ( 0.355,  0.135), ( 0.340,  0.078)),
        # Underside of tail peduncle curving gracefully downward & forward into plump round belly
        (( 0.340,  0.078), ( 0.265,  0.125), ( 0.175,  0.115), ( 0.100,  0.175)),
        # Plump rounded lower belly sweeping smoothly to the front chin
        (( 0.100,  0.175), (-0.015,  0.270), (-0.215,  0.295), (-0.345,  0.215)),
        ((-0.345,  0.215), (-0.395,  0.185), (-0.415,  0.128), (-0.430,  0.075)),
    ]
    body_poly = poly_from_beziers(body_segs, n_per_seg=90)

    # Render silhouette mask so we can give the whale a subtle cel-illustrated sapphire gradient!
    body_mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(body_mask).polygon(body_poly, fill=255)

    # Build smooth subtle sapphire-navy shading gradient across whale body
    bm_np = np.array(body_mask, dtype=np.float32) / 255.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # Soft top-left dorsal sheen
    d_hi = np.exp(-((((xx - (ox - 0.14 * S_x)) / (0.38 * S_x)) ** 2) + (((yy - (oy - 0.22 * S_y)) / (0.28 * S_y)) ** 2)))
    d_lo = np.clip((yy - (oy - 0.05 * S_y)) / (0.35 * S_y), 0.0, 1.0)

    wr = WHALE_MAIN[0] * (1.0 - 0.32 * d_lo) + (WHALE_LIGHT[0] - WHALE_MAIN[0]) * 0.65 * d_hi
    wg = WHALE_MAIN[1] * (1.0 - 0.32 * d_lo) + (WHALE_LIGHT[1] - WHALE_MAIN[1]) * 0.65 * d_hi
    wb = WHALE_MAIN[2] * (1.0 - 0.25 * d_lo) + (WHALE_LIGHT[2] - WHALE_MAIN[2]) * 0.65 * d_hi

    body_rgba = np.zeros((H, W, 4), dtype=np.uint8)
    body_rgba[:, :, 0] = np.clip(wr, 0, 255).astype(np.uint8)
    body_rgba[:, :, 1] = np.clip(wg, 0, 255).astype(np.uint8)
    body_rgba[:, :, 2] = np.clip(wb, 0, 255).astype(np.uint8)
    body_rgba[:, :, 3] = np.clip(bm_np * 255.0, 0, 255).astype(np.uint8)
    canvas = Image.alpha_composite(canvas, Image.fromarray(body_rgba, mode="RGBA"))

    # ------------------------------------------------------------------
    # 2. Iconic Pure-White Smiling Belly Crescent (inside lower head/belly)
    #    Matches ref_r62_dress_tex.png EXACTLY:
    #      - Joyful smooth upward-arched smiling cheek/mouth line sweeping cleanly from
    #        front snout (-0.422, 0.068) under the cute eye and back toward lower belly (0.042, 0.205)
    #      - Seamless crisp sapphire-navy lower-chin outline tapering cleanly into lower tail curve!
    # ------------------------------------------------------------------
    belly_segs = [
        # Joyful curved smile divide (sweeps gracefully UP-RIGHT under the eye, then eases smoothly into rear belly!)
        ((-0.418,  0.078), (-0.310,  0.128), (-0.175,  0.095), (-0.060,  0.138)),
        ((-0.060,  0.138), ( 0.005,  0.162), ( 0.045,  0.186), ( 0.052,  0.194)),
        # Follow inset lower belly contour cleanly back to front chin (leaving uniform crisp navy outline!)
        (( 0.052,  0.194), (-0.050,  0.256), (-0.215,  0.276), (-0.335,  0.204)),
        ((-0.335,  0.204), (-0.382,  0.174), (-0.405,  0.128), (-0.418,  0.078)),
    ]
    belly_poly = poly_from_beziers(belly_segs, n_per_seg=80)

    belly_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(belly_layer)
    bdraw.polygon(belly_poly, fill=(252, 253, 255, 255))

    # Uniform crisp sapphire-navy lower-chin outline smoothly tapering cleanly into the blue belly edge
    chin_outline_segs = [
        ((-0.428,  0.075), (-0.412,  0.130), (-0.392,  0.182), (-0.340,  0.212)),
        ((-0.340,  0.212), (-0.215,  0.290), (-0.045,  0.268), ( 0.060,  0.198)),
    ]
    outline_w = S_y * 0.023
    pts_c0 = eval_cubic_bezier(*[pt(*p) for p in chin_outline_segs[0]], n=90)
    draw_calligraphic_curve(bdraw, pts_c0, lambda t: outline_w, WHALE_DARK + (255,))
    pts_c1 = eval_cubic_bezier(*[pt(*p) for p in chin_outline_segs[1]], n=110)
    draw_calligraphic_curve(bdraw, pts_c1, lambda t: outline_w * (1.0 - 0.35 * (t ** 2)), WHALE_DARK + (255,))

    # Crisp smiling cheek/mouth stroke along top of white belly
    smile_pts = eval_cubic_bezier(*[pt(*p) for p in belly_segs[0]], n=90)
    draw_calligraphic_curve(bdraw, smile_pts, lambda t: outline_w * (0.65 - 0.35 * t), WHALE_DARK + (255,))

    canvas = Image.alpha_composite(canvas, belly_layer)

    # ------------------------------------------------------------------
    # 3. Cute Friendly Eye (crisp luminous white dot nestled above the smile!)
    # ------------------------------------------------------------------
    eye_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    edraw = ImageDraw.Draw(eye_layer)
    ex, ey = pt(-0.312, 0.015)
    erx = S_x * 0.025
    ery = S_y * 0.031
    edraw.ellipse((ex - erx, ey - ery, ex + erx, ey + ery), fill=(255, 255, 255, 255))
    # Subtle soft glossy specular sheen along upper dorsal head
    hi_pts = eval_cubic_bezier(
        pt(-0.345, -0.145), pt(-0.305, -0.220), pt(-0.195, -0.250), pt(-0.115, -0.225), n=80
    )
    draw_calligraphic_curve(
        edraw,
        hi_pts,
        lambda t: S_y * 0.020 * math.sin(t * math.pi),
        (145, 178, 245, 100),
    )
    canvas = Image.alpha_composite(canvas, eye_layer)

    # ------------------------------------------------------------------
    # 4. Iconic Graceful Curved Double Water Spout + Central Spray Jet
    #    Directly matching ref_r62_dress_tex.png (rising above crown at nx ~ -0.215)!
    # ------------------------------------------------------------------
    spout_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(spout_layer)
    spout_color = WHALE_MAIN + (255,)

    # Left curling fountain arc (rising smoothly from blowhole, curling gracefully LEFT into plump droplet curl)
    l_arc = eval_cubic_bezier(
        pt(-0.232, -0.345),
        pt(-0.242, -0.478),
        pt(-0.335, -0.535),
        pt(-0.376, -0.448),
        n=120,
    )
    draw_calligraphic_curve(
        sdraw,
        l_arc,
        lambda t: S_y * (0.014 + 0.035 * (t ** 0.72)),
        spout_color,
    )
    lx, ly = pt(-0.376, -0.448)
    lr = S_y * 0.025
    sdraw.ellipse((lx - lr, ly - lr, lx + lr, ly + lr), fill=spout_color)

    # Right curling fountain arc (symmetrical, curling gracefully RIGHT into plump droplet curl)
    r_arc = eval_cubic_bezier(
        pt(-0.198, -0.345),
        pt(-0.188, -0.478),
        pt(-0.095, -0.535),
        pt(-0.054, -0.448),
        n=120,
    )
    draw_calligraphic_curve(
        sdraw,
        r_arc,
        lambda t: S_y * (0.014 + 0.035 * (t ** 0.72)),
        spout_color,
    )
    rx, ry = pt(-0.054, -0.448)
    sdraw.ellipse((rx - lr, ry - lr, rx + lr, ry + lr), fill=spout_color)

    # Graceful central vertical rising teardrop spray jet (classic 3-prong DeepSeek whale spout!)
    c_jet = eval_cubic_bezier(
        pt(-0.215, -0.342),
        pt(-0.215, -0.415),
        pt(-0.215, -0.480),
        pt(-0.215, -0.538),
        n=80,
    )
    draw_calligraphic_curve(
        sdraw,
        c_jet,
        lambda t: S_y * (0.010 + 0.022 * math.sin(t * math.pi * 0.78)),
        spout_color,
    )
    cx_t, cy_t = pt(-0.215, -0.538)
    cr = S_y * 0.015
    sdraw.ellipse((cx_t - cr, cy_t - cr, cx_t + cr, cy_t + cr), fill=spout_color)

    # Two dainty curved mini splash ticks flanking the lower base of the spout (echoing ref_r62!)
    for side in (-1, 1):
        sub_arc = eval_cubic_bezier(
            pt(-0.215 + side * 0.048, -0.348),
            pt(-0.215 + side * 0.088, -0.388),
            pt(-0.215 + side * 0.130, -0.398),
            pt(-0.215 + side * 0.152, -0.365),
            n=60,
        )
        draw_calligraphic_curve(
            sdraw,
            sub_arc,
            lambda t: S_y * (0.010 + 0.016 * (t ** 0.7)),
            spout_color,
        )

    canvas = Image.alpha_composite(canvas, spout_layer)

    # Downsample 2x local supersample cleanly into 8K box resolution
    return canvas.resize((box_w, box_h), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# Texture 2: apron_whale_lace_2k.png
# ---------------------------------------------------------------------------
def build_apron_whale_lace():
    W, H = 8192, 4096
    yv = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]  # 0=top/waist(V=1), 1=bottom/edge(V=0)

    img_u8 = np.zeros((H, W, 3), dtype=np.uint8)

    # ------------------------------------------------------------------
    # Zone 0 [U in 0.00..0.60]: Crisp Snow-White Victorian Maid Apron Body
    #   + delicate vertical gathered silk shading + fine cool-lavender stitch seams
    #   + Razor-sharp Authentic DeepSeek Blue Whale Emblem in U~[0.22..0.44], yv~[0.58..0.82]
    # ------------------------------------------------------------------
    w0 = int(round(0.60 * W))         # 4915 px
    u0 = np.linspace(0.0, 1.0, w0, dtype=np.float32)[None, :]
    pleat_a = np.sin(u0 * 2.0 * math.pi * 11.0) * 0.55 + np.sin(u0 * 2.0 * math.pi * 23.0 + 0.4) * 0.25
    side_v = np.exp(-((u0 / 0.055) ** 2)) + np.exp(-(((1.0 - u0) / 0.055) ** 2))
    dash_u = np.sin(u0 * 2.0 * math.pi * 220.0) > -0.15
    u0_in = (u0 > 0.03) & (u0 < 0.97)
    u0_v_lines = (np.abs(u0 - 0.045) < 0.0016) | (np.abs(u0 - 0.955) < 0.0016)
    u0_pintuck = (
        (np.abs(u0 - 0.082) < 0.0022) | (np.abs(u0 - 0.098) < 0.0022)
        | (np.abs(u0 - 0.902) < 0.0022) | (np.abs(u0 - 0.918) < 0.0022)
    )
    hem_eye_u = (np.sin(u0 * 2.0 * math.pi * 88.0) > 0.45) & (u0 > 0.06) & (u0 < 0.94)

    band_h = 1024
    for y0 in range(0, H, band_h):
        y1 = min(H, y0 + band_h)
        yvb = yv[y0:y1, :]
        gather_env = np.exp(-((yvb / 0.42) ** 1.6)) * 0.85 + 0.15 * np.exp(-(((yvb - 0.55) / 0.35) ** 2))
        arch_dist = np.sqrt(((u0 - 0.50) * 1.65) ** 2 + ((yvb - 0.18) * 1.15) ** 2)
        drape_soft = 0.012 * np.sin(arch_dist * 14.0) * np.clip(1.0 - yvb * 0.65, 0.2, 1.0)
        shade = np.clip(0.022 * gather_env * (0.5 - 0.5 * pleat_a) + np.maximum(0.0, -drape_soft), 0.0, 0.06)

        r0 = 0.992 - shade * 1.25 - side_v * 0.032
        g0 = 0.993 - shade * 1.10 - side_v * 0.028
        b0 = 1.000 - shade * 0.42 - side_v * 0.010

        dash_v = np.sin(yvb * 2.0 * math.pi * 190.0) > -0.15
        stitch_h = (
            ((np.abs(yvb - 0.034) < 0.0018) | (np.abs(yvb - 0.050) < 0.0014)
             | (np.abs(yvb - 0.924) < 0.0018) | (np.abs(yvb - 0.942) < 0.0015))
            & dash_u & u0_in
        )
        stitch_v = u0_v_lines & dash_v & (yvb > 0.034) & (yvb < 0.942)
        pintuck = u0_pintuck & (yvb > 0.055) & (yvb < 0.918)

        r0 = np.where(stitch_h | stitch_v, 0.745, r0)
        g0 = np.where(stitch_h | stitch_v, 0.768, g0)
        b0 = np.where(stitch_h | stitch_v, 0.905, b0)

        r0 = np.where(pintuck, r0 - 0.042, r0)
        g0 = np.where(pintuck, g0 - 0.038, g0)
        b0 = np.where(pintuck, b0 - 0.015, b0)

        hem_eye = (np.abs(yvb - 0.900) < 0.0055) & hem_eye_u
        r0 = np.where(hem_eye, 0.855, r0)
        g0 = np.where(hem_eye, 0.870, g0)
        b0 = np.where(hem_eye, 0.955, b0)

        _write_rgb_zone(img_u8[y0:y1], 0, w0, r0, g0, b0)
        del gather_env, arch_dist, drape_soft, shade, r0, g0, b0

    # ------------------------------------------------------------------
    # Zone 1 [U in 0.60..0.85]: Crisp White Double-Tier Venetian Scalloped Eyelet Lace Ruffle
    #   yv -> 1.0 is the scalloped outer lace edge!
    # ------------------------------------------------------------------
    w1_start = w0                     # 4915
    w1_end = int(round(0.85 * W))     # 6963
    w1 = w1_end - w1_start            # 2048 px
    u1 = np.linspace(0.0, 1.0, w1, dtype=np.float32)[None, :]

    r1, g1, b1 = render_venetian_lace_strip(
        u1, yv, y_start=0.285, y_end=0.996, n_scallops=10.0, tier_split=0.49
    )
    _write_rgb_zone(img_u8, w1_start, w1_end, r1, g1, b1)
    del r1, g1, b1

    # ------------------------------------------------------------------
    # Zone 2 [U in 0.85..1.00]: Luminous Pearl-White & Soft-Ice Satin Ribbon
    #   + Subtle Champagne-Gold Edge Thread (for sculpted back waist maid bow & sash!)
    # ------------------------------------------------------------------
    w2_start = w1_end                 # 6963
    w2 = W - w2_start                 # 1229 px
    u2 = np.linspace(0.0, 1.0, w2, dtype=np.float32)[None, :]

    sat_hi = np.exp(-(((yv - 0.36) / 0.19) ** 2))
    sat_edge = np.exp(-((yv / 0.12) ** 2)) + np.exp(-(((1.0 - yv) / 0.12) ** 2))
    twill = 0.008 * np.sin((u2 * 48.0 + yv * 26.0) * 2.0 * math.pi)
    u_fold = 0.014 * np.sin(u2 * 2.0 * math.pi * 3.0)

    r2 = 0.945 + 0.052 * sat_hi - 0.055 * sat_edge + twill + u_fold * 0.8
    g2 = 0.962 + 0.036 * sat_hi - 0.038 * sat_edge + twill + u_fold * 0.7
    b2 = 0.996 + 0.004 * sat_hi - 0.008 * sat_edge + twill * 0.5 + u_fold * 0.3

    gold_edge = ((yv >= 0.034) & (yv <= 0.058)) | ((yv >= 0.942) & (yv <= 0.966))
    gold_stitch = (
        ((np.abs(yv - 0.074) < 0.0038) | (np.abs(yv - 0.926) < 0.0038))
        & (np.sin(u2 * 2.0 * math.pi * 90.0) > 0.15)
    )
    gsheen = 0.05 * np.sin(u2 * 2.0 * math.pi * 6.0)
    r2 = np.where(gold_edge | gold_stitch, 0.935 + gsheen, r2)
    g2 = np.where(gold_edge | gold_stitch, 0.790 + gsheen * 0.9, g2)
    b2 = np.where(gold_edge | gold_stitch, 0.440 + gsheen * 0.6, b2)

    _write_rgb_zone(img_u8, w2_start, W, r2, g2, b2)
    del r2, g2, b2

    # Convert compact uint8 buffer to PIL RGB and composite Authentic DeepSeek Blue Whale Emblem!
    apron_rgb = Image.fromarray(img_u8, mode="RGB")
    del img_u8

    wx0 = int(round(0.22 * W))        # 1802
    wx1 = int(round(0.44 * W))        # 3604
    wy0 = int(round(0.58 * H))        # 2376
    wy1 = int(round(0.82 * H))        # 3359
    whale_img = render_authentic_deepseek_whale(wx1 - wx0, wy1 - wy0)
    apron_rgb.paste(whale_img, (wx0, wy0), whale_img)
    del whale_img

    # Lanczos 8K -> 2K supersampled downsample
    out_2k = apron_rgb.resize((2048, 1024), Image.Resampling.LANCZOS)
    del apron_rgb
    gc.collect()
    out_p = OUT_DIR / "apron_whale_lace_2k.png"
    out_2k.save(out_p, optimize=True)
    print(f"Saved 8K->2K apron_whale_lace_2k.png: {out_p} ({out_p.stat().st_size:,} B)")


if __name__ == "__main__":
    build_skirt_navy_gold()
    build_apron_whale_lace()
