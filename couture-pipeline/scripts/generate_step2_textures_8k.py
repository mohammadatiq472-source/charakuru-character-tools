"""Generate 8K-supersampled (8192x4096) procedural couture anime texture atlas
downsampled via Lanczos to crisp 2K (2048x1024) runtime PNG for Step 2
(DeepSeek 娘 Body12_v3_pro short-skirt maid bodice & sleeves):

  Output:
    $COUTURE_WS/step2_bodice_sleeves\\textures\\bodice_corset_2k.png

  EXACT 6-ZONE UV ATLAS CONTRACT (Blender UV V=1 -> yv=0 top; V=0 -> yv=1 bottom):
    Zone 0 [0.00, 0.34]: Deep Midnight-Navy Couture Corset & Puff-Sleeve Cloth
                         - Base deep midnight-navy RGB~(21, 29, 64), silky matte anime cloth
                         - Subtle vertical princess-seam weave & faint tonal sapphire-indigo damask shimmer
                         - Top edge yv in [0.00, 0.08]: crisp champagne-gold filigree piping + tiny gold stitch line
                         - Bottom hem/cuff yv in [0.80, 0.99]: DeepSeek maid champagne-gold 4-pt star & baroque
                           wave embroidery border sandwiched between two crisp gold trim bands
    Zone 1 [0.34, 0.58]: Snow-White Maid Blouse & Double-Tier Venetian Ruffled Lace
                         - Crisp snow-white cotton/silk RGB~(251, 252, 255) + gentle vertical micro-pleat
                           cool-lavender shadow shading
                         - Top yv in [0.00, 0.16] AND bottom yv in [0.84, 1.00]: mirrored double-tier
                           Venetian scalloped floral eyelet lace with cool-lavender cel relief and
                           fine ice-blue / champagne-gold accent thread line
    Zone 2 [0.58, 0.72]: Brushed Champagne-Gold Metal RGB~(242, 204, 104)
                         - Smooth vertical cel specular highlight, brushed sheen & embossed inner border sheen
    Zone 3 [0.72, 0.86]: Deep-Navy & Royal-Sapphire Layered Satin Ribbon RGB~(30, 74, 178)
                         - Diagonal silk weave & fold highlight, framed by crisp champagne-gold borders
                           at yv < 0.08 and yv > 0.92
    Zone 4 [0.86, 0.94]: Luminous DeepSeek Sky-Sapphire Ribbon Accent RGB~(72, 160, 248)
                         - Silky sheen + fine pearl-white edge lines
    Zone 5 [0.94, 1.00]: Faceted DeepSeek Ice-Sapphire Crystal Gem
                         - Sparkling cyan-sapphire oval faceted jewel highlight for center of chest brooch
"""
import os
import hashlib
import math
from pathlib import Path

import numpy as np
from PIL import Image

OUT_PATH = Path(
    Path(os.environ.get("COUTURE_WS", ".")).resolve() / "step2_bodice_sleeves" / "textures" / "bodice_corset_2k.png"
)


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def blend_rgb(
    r: np.ndarray,
    g: np.ndarray,
    b: np.ndarray,
    ov_r: np.ndarray | float,
    ov_g: np.ndarray | float,
    ov_b: np.ndarray | float,
    alpha: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    a = np.clip(alpha, 0.0, 1.0)
    inv = 1.0 - a
    return (
        r * inv + ov_r * a,
        g * inv + ov_g * a,
        b * inv + ov_b * a,
    )


def render_zone0_navy_corset(
    u0: np.ndarray, yv: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zone 0 [0.00, 0.34]: Deep midnight-navy corset & puff-sleeve cloth with
    subtle princess-seam weave, faint tonal damask, top gold piping/filigree/stitch,
    and bottom champagne-gold star & baroque wave embroidery border.
    """
    H = yv.shape[0]
    W0 = u0.shape[1]

    # 1) Base silky matte deep midnight-navy cloth matching Step 1 RGB~(21, 29, 64)
    #    Gentle vertical cel cloth luminance arc (matte-silky, zero plastic gloss)
    soft_arc = 0.010 * np.exp(-((yv - 0.42) / 0.30) ** 2)
    r = np.broadcast_to(0.074 + soft_arc * 0.70, (H, W0)).copy()
    g = np.broadcast_to(0.104 + soft_arc * 0.94, (H, W0)).copy()
    b = np.broadcast_to(0.233 + soft_arc * 1.44, (H, W0)).copy()

    # Very fine silky vertical micro-weave (amplitude ~0.0025, completely clean/non-noisy)
    body_fade = smoothstep(0.078, 0.105, yv) * (1.0 - smoothstep(0.775, 0.800, yv))
    micro_twill = 0.0024 * np.sin(u0 * 2.0 * math.pi * 160.0) * body_fade
    r += micro_twill * 0.75
    g += micro_twill * 0.95
    b += micro_twill * 1.35

    # 2) Subtle vertical princess-seam tailoring lines (8 evenly spaced panels)
    n_panels = 8.0
    pu = (u0 * n_panels) % 1.0
    d_seam = np.minimum(pu, 1.0 - pu)  # 0 at seam line
    seam_trough = np.exp(-((d_seam / 0.016) ** 2)) * body_fade
    seam_ridge = np.exp(-(((d_seam - 0.032) / 0.022) ** 2)) * body_fade
    # Subtle tonal princess-seam topstitch dashes hugging each seam
    stitch_dash = smoothstep(0.15, 0.55, np.sin(yv * 2.0 * math.pi * 110.0))
    seam_stitch = np.exp(-(((d_seam - 0.024) / 0.0055) ** 2)) * stitch_dash * body_fade

    r = r - 0.016 * seam_trough + 0.009 * seam_ridge + 0.008 * seam_stitch
    g = g - 0.021 * seam_trough + 0.013 * seam_ridge + 0.012 * seam_stitch
    b = b - 0.042 * seam_trough + 0.026 * seam_ridge + 0.024 * seam_stitch

    # 3) Very refined faint tonal sapphire-indigo damask shimmer inside panels
    damask_env = smoothstep(0.105, 0.155, yv) * (1.0 - smoothstep(0.725, 0.775, yv))
    # Ogee diamond vine lattice aligned with the 8 panels, 6 vertical repeats
    du_rad = u0 * 2.0 * math.pi * n_panels
    dv_rad = (yv - 0.10) / 0.68 * 2.0 * math.pi * 6.0
    ogee_field = np.abs(np.cos(du_rad * 0.5) * np.sin(dv_rad * 0.5))
    ogee_vine = np.exp(-(((ogee_field - 0.48) / 0.070) ** 2))

    # Delicate tonal 4-petal fleur-de-lis inside each panel center (pu=0.5)
    fc_u = (u0 * n_panels) % 1.0 - 0.5
    fc_v = ((yv - 0.10) / 0.68 * 6.0) % 1.0 - 0.5
    fr = np.sqrt((fc_u * 1.08) ** 2 + fc_v ** 2)
    fa = np.arctan2(fc_v, fc_u)
    fleur_r = 0.145 + 0.058 * np.cos(4.0 * fa)
    fleur_body = 1.0 - smoothstep(fleur_r - 0.028, fleur_r + 0.020, fr)
    fleur_ring = np.exp(-(((fr - (fleur_r + 0.055)) / 0.018) ** 2))

    damask = np.clip(0.45 * ogee_vine + 0.70 * fleur_body + 0.35 * fleur_ring, 0.0, 1.0)
    damask *= damask_env * (1.0 - seam_trough)

    # Very restrained tonal indigo-sapphire shift (refined jacquard, NOT noisy)
    r += damask * 0.017
    g += damask * 0.029
    b += damask * 0.068

    # Champagne-gold helper palette matching Zone 2 & Step 1
    def gold_band_color(t_local: np.ndarray):
        """Cylindrical champagne-gold piping/band shading for t_local in [0, 1]."""
        hi = np.exp(-(((t_local - 0.36) / 0.24) ** 2))
        lo = np.exp(-(((t_local - 0.88) / 0.20) ** 2))
        gr = np.clip(0.91 + 0.11 * hi - 0.16 * lo, 0.0, 1.0)
        gg = np.clip(0.75 + 0.15 * hi - 0.17 * lo, 0.0, 1.0)
        gb = np.clip(0.36 + 0.20 * hi - 0.13 * lo, 0.0, 1.0)
        return gr, gg, gb

    # ------------------------------------------------------------------
    # 4) Top edge (yv in [0.00, 0.08], V -> 1.0):
    #    Crisp champagne-gold filigree piping + delicate scroll + tiny gold stitch line
    # ------------------------------------------------------------------
    # Dark velvet collar backing strip (0.00..0.08)
    top_ground = 1.0 - smoothstep(0.072, 0.082, yv)
    r, g, b = blend_rgb(r, g, b, 0.062, 0.089, 0.208, top_ground * 0.75)

    # (a) Crisp raised champagne-gold piping band at yv in [0.002, 0.023]
    pipe_a = smoothstep(0.0005, 0.0028, yv) * (1.0 - smoothstep(0.0215, 0.0240, yv))
    # Dark bevel just beneath piping
    pipe_bevel = np.exp(-(((yv - 0.0255) / 0.0022) ** 2))
    r, g, b = blend_rgb(r, g, b, 0.032, 0.048, 0.125, pipe_bevel * 0.90)

    t_pipe = np.clip((yv - 0.002) / 0.021, 0.0, 1.0)
    pgr, pgg, pgb = gold_band_color(t_pipe)
    # Subtle braided filigree rope twist sheen along piping
    rope_hi = 0.045 * np.sin((u0 * 96.0 + yv * 42.0) * 2.0 * math.pi)
    r, g, b = blend_rgb(
        r, g, b,
        np.clip(pgr + rope_hi, 0.0, 1.0),
        np.clip(pgg + rope_hi * 0.9, 0.0, 1.0),
        np.clip(pgb + rope_hi * 0.6, 0.0, 1.0),
        pipe_a,
    )

    # (b) Delicate champagne-gold filigree scroll trim (yv in [0.028, 0.056])
    n_top_fil = 20.0
    tf_ang = u0 * 2.0 * math.pi * n_top_fil
    fw1 = 0.042 + 0.0095 * np.sin(tf_ang)
    fw2 = 0.042 - 0.0095 * np.sin(tf_ang)
    d_fw = np.minimum(np.abs(yv - fw1), np.abs(yv - fw2))
    fil_scroll = 1.0 - smoothstep(0.0014, 0.0025, d_fw)

    # Tiny luminous gold-pearl micro-beads inside each top filigree loop
    fu_cell = ((u0 * n_top_fil + 0.25) % 0.5) - 0.25
    fv_cell = (yv - 0.042) / 0.017
    f_bead_r = np.sqrt((fu_cell * 2.6) ** 2 + fv_cell ** 2)
    f_bead = 1.0 - smoothstep(0.18, 0.28, f_bead_r)
    f_bead_hi = 1.0 - smoothstep(0.05, 0.14, f_bead_r)

    top_fil_env = smoothstep(0.026, 0.030, yv) * (1.0 - smoothstep(0.054, 0.058, yv))
    r, g, b = blend_rgb(r, g, b, 0.95, 0.80, 0.41, fil_scroll * top_fil_env)
    r, g, b = blend_rgb(
        r, g, b,
        0.95 + 0.05 * f_bead_hi,
        0.84 + 0.13 * f_bead_hi,
        0.54 + 0.30 * f_bead_hi,
        f_bead * top_fil_env,
    )

    # (c) Crisp tiny gold couture stitch line at yv ~ 0.0665
    n_stitch = 64.0
    su_cell = (u0 * n_stitch) % 1.0 - 0.5
    st_u = 1.0 - smoothstep(0.24, 0.31, np.abs(su_cell))
    st_v = 1.0 - smoothstep(0.0013, 0.0023, np.abs(yv - 0.0665))
    stitch_a = st_u * st_v
    # Subtle dark seam groove under stitch line
    stitch_groove = np.exp(-(((yv - 0.0665) / 0.0040) ** 2))
    r, g, b = blend_rgb(r, g, b, 0.042, 0.062, 0.155, stitch_groove * 0.65)
    r, g, b = blend_rgb(r, g, b, 0.95, 0.81, 0.43, stitch_a)

    # ------------------------------------------------------------------
    # 5) Bottom hem / sleeve cuff embroidery border (yv in [0.80, 0.99], V -> 0.0):
    #    Iconic DeepSeek maid champagne-gold 4-point star & baroque wave embroidery
    #    sandwiched between two crisp champagne-gold trim bands!
    # ------------------------------------------------------------------
    # Rich velvety deep midnight-navy embroidery ground band
    cuff_ground = smoothstep(0.795, 0.803, yv) * (1.0 - smoothstep(0.988, 0.996, yv))
    r, g, b = blend_rgb(r, g, b, 0.060, 0.087, 0.205, cuff_ground * 0.88)

    # Dark edge bevels framing upper and lower gold bands
    bevel_mask = (
        np.exp(-(((yv - 0.800) / 0.0022) ** 2))
        + np.exp(-(((yv - 0.825) / 0.0022) ** 2))
        + np.exp(-(((yv - 0.963) / 0.0022) ** 2))
        + np.exp(-(((yv - 0.988) / 0.0022) ** 2))
    )
    r, g, b = blend_rgb(r, g, b, 0.030, 0.044, 0.118, np.clip(bevel_mask, 0.0, 1.0) * 0.92)

    # Upper crisp champagne-gold trim band (yv in [0.802, 0.823])
    band_top_a = smoothstep(0.8008, 0.8030, yv) * (1.0 - smoothstep(0.8218, 0.8240, yv))
    t_btop = np.clip((yv - 0.802) / 0.021, 0.0, 1.0)
    btr, btg, btb = gold_band_color(t_btop)
    r, g, b = blend_rgb(r, g, b, btr, btg, btb, band_top_a)

    # Lower crisp champagne-gold trim band (yv in [0.965, 0.986])
    band_bot_a = smoothstep(0.9638, 0.9660, yv) * (1.0 - smoothstep(0.9848, 0.9870, yv))
    t_bbot = np.clip((yv - 0.965) / 0.021, 0.0, 1.0)
    bbr, bbg, bbb = gold_band_color(t_bbot)
    r, g, b = blend_rgb(r, g, b, bbr, bbg, bbb, band_bot_a)

    # Fine inner champagne-gold pinstripe rules framing the embroidery channel
    pinstripe_a = np.maximum(
        1.0 - smoothstep(0.0014, 0.0026, np.abs(yv - 0.833)),
        1.0 - smoothstep(0.0014, 0.0026, np.abs(yv - 0.955)),
    )
    r, g, b = blend_rgb(r, g, b, 0.93, 0.78, 0.40, pinstripe_a * 0.92)

    # --- Iconic DeepSeek Star & Baroque Wave Embroidery (yv in [0.838, 0.950]) ---
    # 10 periodic medallions across Zone 0 (each 69.6px wide x 115px tall at 2K ->
    # crisp in 2D atlas and ideally proportioned on both cuffs and corset hem!)
    n_emb = 10.0
    yc = 0.894
    emb_env = smoothstep(0.836, 0.841, yv) * (1.0 - smoothstep(0.947, 0.952, yv))

    u_cell = (u0 * n_emb) % 1.0  # [0, 1)
    phi = u_cell * 2.0 * math.pi

    # (1) Intertwined baroque ogee wave garlands framing the stars
    #     Wide open cartouches at u_cell=0.5 (primary star) and u_cell=0.0/1.0 (secondary star)
    amp_main = 0.039
    w_top = yc - amp_main * np.cos(phi)
    w_bot = yc + amp_main * np.cos(phi)
    # Calligraphic stroke weight slightly thicker at crests/troughs, delicate at crossings
    stroke_w = 0.0024 + 0.0010 * (np.cos(phi) ** 2)
    d_w1 = np.abs(yv - w_top)
    d_w2 = np.abs(yv - w_bot)
    d_wave = np.minimum(d_w1, d_w2)
    wave_alpha = (1.0 - smoothstep(stroke_w - 0.0005, stroke_w + 0.0011, d_wave)) * emb_env
    # Subtle warm gold-core shading on wave ribbons
    wave_core = 1.0 - smoothstep(0.0, stroke_w * 0.75, d_wave)

    # Secondary inner filigree acanthus scroll curves flanking the primary star (u_cell near 0.5)
    dx_p = u_cell - 0.5  # [-0.5, 0.5]
    dy_c = yv - yc
    # Graceful baroque scroll arcs hugging top/bottom of primary star cartouche
    scroll_env_u = np.exp(-((dx_p / 0.23) ** 4))
    sc_upper = yc - (0.044 - 0.011 * np.cos(dx_p * 2.0 * math.pi * 2.0))
    sc_lower = yc + (0.044 - 0.011 * np.cos(dx_p * 2.0 * math.pi * 2.0))
    d_sc = np.minimum(np.abs(yv - sc_upper), np.abs(yv - sc_lower))
    scroll_alpha = (1.0 - smoothstep(0.0012, 0.0023, d_sc)) * scroll_env_u * emb_env

    # (2) Primary radiant DeepSeek 4-point celestial star at (u_cell = 0.5, yv = yc)
    #     Concave astroid superellipse (p=0.58) for razor-sharp anime star points!
    rx1, ry1 = 0.245, 0.0315
    p_star = 0.58
    st1 = ((np.abs(dx_p) / rx1) ** p_star + (np.abs(dy_c) / ry1) ** p_star) ** (1.0 / p_star)
    # Subtle 45-deg secondary diagonal burst rays behind primary star
    du_rot = (dx_p / rx1 + dy_c / ry1) * 0.7071
    dv_rot = (dx_p / rx1 - dy_c / ry1) * 0.7071
    st1_diag = ((np.abs(du_rot) / 0.44) ** 0.62 + (np.abs(dv_rot) / 0.44) ** 0.62) ** (1.0 / 0.62)
    st1_min = np.minimum(st1, st1_diag)
    star1_a = (1.0 - smoothstep(0.95, 1.03, st1_min)) * emb_env
    star1_hi = 1.0 - smoothstep(0.15, 0.68, st1_min)

    # (3) Secondary baroque 4-point star at (u_cell = 0.0 / 1.0, yv = yc)
    dx_s = ((u_cell + 0.5) % 1.0) - 0.5  # 0 at u_cell=0 and u_cell=1
    rx2, ry2 = 0.165, 0.0215
    st2 = ((np.abs(dx_s) / rx2) ** p_star + (np.abs(dy_c) / ry2) ** p_star) ** (1.0 / p_star)
    star2_a = (1.0 - smoothstep(0.94, 1.04, st2)) * emb_env
    star2_hi = 1.0 - smoothstep(0.15, 0.65, st2)

    # (4) Crisp diamond clasp knots at wave crossings (u_cell = 0.25, 0.75)
    dx_k = np.minimum(np.abs(u_cell - 0.25), np.abs(u_cell - 0.75))
    knot_d = (dx_k / 0.048) + (np.abs(dy_c) / 0.0082)
    knot_a = (1.0 - smoothstep(0.90, 1.08, knot_d)) * emb_env

    # (5) Sparkling constellation pearl-gold dots above & below wave crossings and secondary stars
    dot_d1 = np.sqrt((dx_k / 0.028) ** 2 + ((np.abs(dy_c) - 0.031) / 0.0050) ** 2)
    dot_d2 = np.sqrt((dx_s / 0.024) ** 2 + ((np.abs(dy_c) - 0.030) / 0.0044) ** 2)
    # Flanking tiny side sparkle dots inside primary star cartouche
    dot_d3 = np.sqrt(((np.abs(dx_p) - 0.155) / 0.020) ** 2 + ((np.abs(dy_c) - 0.017) / 0.0036) ** 2)
    dot_min = np.minimum(np.minimum(dot_d1, dot_d2), dot_d3)
    dots_a = (1.0 - smoothstep(0.82, 1.10, dot_min)) * emb_env
    dots_hi = 1.0 - smoothstep(0.10, 0.65, dot_min)

    # Soft dark drop-shadow behind embroidery for dimensional couture stitch relief
    emb_shadow = np.clip(
        np.maximum.reduce([wave_alpha, star1_a, star2_a, knot_a]), 0.0, 1.0
    )
    # Shift shadow slightly by reading an expanded halo
    halo_w = (1.0 - smoothstep(stroke_w + 0.001, stroke_w + 0.0038, d_wave)) * emb_env
    halo_s1 = (1.0 - smoothstep(1.02, 1.18, st1_min)) * emb_env
    r, g, b = blend_rgb(
        r, g, b, 0.032, 0.048, 0.128, np.clip(np.maximum(halo_w, halo_s1) * 0.55, 0.0, 1.0)
    )

    # Composite gold embroidery layers cleanly
    r, g, b = blend_rgb(
        r, g, b,
        0.90 + 0.08 * wave_core,
        0.74 + 0.12 * wave_core,
        0.35 + 0.14 * wave_core,
        np.clip(np.maximum(wave_alpha, scroll_alpha * 0.88), 0.0, 1.0),
    )
    r, g, b = blend_rgb(r, g, b, 0.96, 0.83, 0.45, knot_a)
    r, g, b = blend_rgb(
        r, g, b,
        0.94 + 0.06 * dots_hi,
        0.82 + 0.15 * dots_hi,
        0.46 + 0.34 * dots_hi,
        dots_a,
    )
    r, g, b = blend_rgb(
        r, g, b,
        0.93 + 0.07 * star2_hi,
        0.78 + 0.17 * star2_hi,
        0.39 + 0.33 * star2_hi,
        star2_a,
    )
    r, g, b = blend_rgb(
        r, g, b,
        0.94 + 0.06 * star1_hi,
        0.79 + 0.18 * star1_hi,
        0.40 + 0.38 * star1_hi,
        star1_a,
    )

    # Very bottom dark hem turn-under (yv in [0.988, 1.00])
    bot_hem = smoothstep(0.987, 0.991, yv)
    r, g, b = blend_rgb(r, g, b, 0.055, 0.080, 0.188, bot_hem * 0.85)

    return r, g, b


def render_zone1_white_blouse_lace(
    u1: np.ndarray, yv: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zone 1 [0.34, 0.58]: Pure snow-white maid blouse RGB~(251, 252, 255)
    with gentle vertical fine micro-pleat lavender-white shading AND mirrored
    double-tier Venetian scalloped floral eyelet lace on BOTH top [0.00, 0.16]
    and bottom [0.84, 1.00] edges.
    """
    H = yv.shape[0]
    W1 = u1.shape[1]

    # 1) Pure crisp snow-white anime cotton/silk base RGB~(251, 252, 255)
    r = np.full((H, W1), 0.986, dtype=np.float32)
    g = np.full((H, W1), 0.990, dtype=np.float32)
    b = np.full((H, W1), 1.000, dtype=np.float32)

    # Gentle vertical fine micro-pleat cool-lavender shadow shading across blouse body
    body_m = smoothstep(0.155, 0.185, yv) * (1.0 - smoothstep(0.815, 0.845, yv))
    # Smooth soft pleats (24 across u1) + fine silk micro-rib (120 across u1)
    pleat_wave = 0.5 - 0.5 * np.cos(u1 * 2.0 * math.pi * 24.0)
    # Softly sharpen pleat valley like crisp pressed blouse pleats
    pleat_shadow = (pleat_wave ** 1.45) * body_m
    silk_micro = 0.0028 * np.sin(u1 * 2.0 * math.pi * 120.0) * body_m

    # Very gentle lavender-white cel tint in pleat troughs (keeps overall snow-white ~251,252,255)
    r = r - 0.022 * pleat_shadow + silk_micro
    g = g - 0.018 * pleat_shadow + silk_micro * 0.92
    b = b - 0.004 * pleat_shadow + silk_micro * 0.35

    # Subtle luminous silk center glow across blouse torso
    center_glow = 0.006 * np.exp(-(((yv - 0.50) / 0.24) ** 2)) * body_m
    r = np.clip(r + center_glow, 0.0, 1.0)
    g = np.clip(g + center_glow, 0.0, 1.0)

    # ------------------------------------------------------------------
    # 2) Mirrored Double-Tier Venetian Scalloped Floral Eyelet Lace:
    #    Top edge yv in [0.00, 0.16] AND bottom edge yv in [0.84, 1.00]
    # ------------------------------------------------------------------
    d = np.minimum(yv, 1.0 - yv)  # 0 at outer lace edge (both V=1 and V=0)
    n_lace = 12.0
    u_rep = (u1 * n_lace) % 1.0
    u_rep2 = (u1 * n_lace + 0.5) % 1.0

    # Soft gather shadow just inside the accent band (d in [0.155, 0.175])
    gather_env = smoothstep(0.153, 0.160, d) * (1.0 - smoothstep(0.166, 0.178, d))
    gather_fold = (0.5 + 0.5 * np.sin(u1 * 2.0 * math.pi * 48.0)) * gather_env
    r -= 0.028 * gather_fold
    g -= 0.024 * gather_fold
    b -= 0.007 * gather_fold

    # (a) Outer Scallop Contour (Tier 1 edge pointing toward d=0)
    arch1 = 0.028 - 0.016 * np.sin(u_rep * math.pi)
    outside_arch1 = 1.0 - smoothstep(arch1 - 0.0022, arch1 + 0.0010, d)

    # Subtle cool-lavender cel backing outside the outer scallop crest so scallop silhouette pops crisply
    r, g, b = blend_rgb(r, g, b, 0.895, 0.916, 0.978, outside_arch1)

    # Delicate pearl picot loops crowning each outer scallop arch (3 tiny loops per arch)
    picot_u = ((u_rep * 3.0) % 1.0) - 0.5
    picot_d = (d - (arch1 - 0.0038)) / 0.0034
    picot_rad = np.sqrt((picot_u * 3.4) ** 2 + picot_d ** 2)
    picot_a = (1.0 - smoothstep(0.75, 1.05, picot_rad)) * (
        smoothstep(0.08, 0.18, u_rep) * (1.0 - smoothstep(0.82, 0.92, u_rep))
    )
    picot_shadow = (1.0 - smoothstep(0.95, 1.30, picot_rad)) * (
        smoothstep(0.08, 0.18, u_rep) * (1.0 - smoothstep(0.82, 0.92, u_rep))
    )
    r, g, b = blend_rgb(r, g, b, 0.77, 0.80, 0.93, picot_shadow * 0.75)
    r, g, b = blend_rgb(r, g, b, 1.00, 1.00, 1.00, picot_a)

    # (b) Delicate open Venetian diamond tulle mesh inside lace zone (arch1 < d < 0.130)
    in_lace_body = smoothstep(arch1 - 0.0008, arch1 + 0.0020, d) * (
        1.0 - smoothstep(0.128, 0.132, d)
    )
    # 45-deg diamond lattice (pixel aspect in Zone 1: W1=1966, H=4096 -> ratio ~0.48)
    # Choose u-freq = 48, d-freq = 100 so mesh diamonds are exact 45-deg squares!
    m1 = np.abs(np.sin((u1 * 48.0 + d * 100.0) * math.pi))
    m2 = np.abs(np.sin((u1 * 48.0 - d * 100.0) * math.pi))
    mesh_net = (1.0 - smoothstep(0.08, 0.22, np.minimum(m1, m2))) * in_lace_body
    # Soft sheer lace-ground lavender tint between raised embroidery
    r, g, b = blend_rgb(r, g, b, 0.955, 0.964, 0.996, in_lace_body * 0.55)
    r, g, b = blend_rgb(r, g, b, 0.855, 0.880, 0.962, mesh_net * 0.72)

    # (c) Tier 1 Scallop Arch Satin Cord + Cool-Lavender Cel Relief
    d_arch1 = np.abs(d - arch1)
    arch1_shadow = 1.0 - smoothstep(0.0032, 0.0062, d_arch1)
    arch1_cord = 1.0 - smoothstep(0.0018, 0.0033, d_arch1)
    r, g, b = blend_rgb(r, g, b, 0.755, 0.790, 0.928, arch1_shadow * 0.85)
    r, g, b = blend_rgb(r, g, b, 1.00, 1.00, 1.00, arch1_cord)

    # (d) Tier 1 Venetian 6-Petal Floral Eyelet Blossom (centered at u_rep=0.5, d=0.052)
    #     Aspect ratio inside 1 lace repeat: width = 491.5/12 = 40.96px at 2K;
    #     0.040 in d = 40.96px at 2K -> dx = u_rep - 0.5, dy = (d - 0.052) / 0.040 is 1:1 square!
    dx1 = u_rep - 0.5
    dy1 = (d - 0.052) / 0.040
    rad1 = np.sqrt(dx1 * dx1 + dy1 * dy1)
    ang1 = np.arctan2(dy1, dx1)
    petal_r1 = 0.30 + 0.088 * np.cos(6.0 * ang1)

    eyelet_hole1 = (1.0 - smoothstep(petal_r1 - 0.115, petal_r1 - 0.075, rad1)) * in_lace_body
    eyelet_rim_shadow1 = (
        (1.0 - smoothstep(petal_r1 - 0.010, petal_r1 + 0.045, rad1))
        * smoothstep(petal_r1 - 0.130, petal_r1 - 0.085, rad1)
        * in_lace_body
    )
    eyelet_rim_white1 = (
        (1.0 - smoothstep(petal_r1 - 0.020, petal_r1 + 0.015, rad1))
        * smoothstep(petal_r1 - 0.095, petal_r1 - 0.055, rad1)
        * in_lace_body
    )
    center_pearl1 = (1.0 - smoothstep(0.085, 0.125, rad1)) * in_lace_body

    # Flanking mini leaf eyelets between adjacent Tier 1 blossoms (at u_rep=0/1, d=0.054)
    dx_leaf = ((u_rep + 0.5) % 1.0) - 0.5
    dy_leaf = (d - 0.055) / 0.040
    rad_leaf = np.sqrt((dx_leaf * 1.45) ** 2 + (dy_leaf * 0.95) ** 2)
    leaf_hole = (1.0 - smoothstep(0.11, 0.16, rad_leaf)) * in_lace_body
    leaf_rim = (
        (1.0 - smoothstep(0.17, 0.23, rad_leaf))
        * smoothstep(0.11, 0.15, rad_leaf)
        * in_lace_body
    )

    r, g, b = blend_rgb(r, g, b, 0.805, 0.838, 0.952, np.maximum(eyelet_hole1, leaf_hole))
    r, g, b = blend_rgb(r, g, b, 0.745, 0.782, 0.922, eyelet_rim_shadow1 * 0.90)
    r, g, b = blend_rgb(r, g, b, 1.00, 1.00, 1.00, np.maximum(eyelet_rim_white1, leaf_rim))
    r, g, b = blend_rgb(r, g, b, 0.995, 0.997, 1.00, center_pearl1)

    # (e) Tier 2 Offset Scalloped Lace Arch & 4-Petal Eyelet Buds (d in [0.076, 0.128])
    arch2 = 0.089 - 0.0115 * np.sin(u_rep2 * math.pi)
    d_arch2 = np.abs(d - arch2)
    arch2_shadow = (1.0 - smoothstep(0.0026, 0.0054, d_arch2)) * in_lace_body
    arch2_cord = (1.0 - smoothstep(0.0014, 0.0028, d_arch2)) * in_lace_body
    r, g, b = blend_rgb(r, g, b, 0.760, 0.796, 0.930, arch2_shadow * 0.85)
    r, g, b = blend_rgb(r, g, b, 1.00, 1.00, 1.00, arch2_cord)

    dx2 = u_rep2 - 0.5
    dy2 = (d - 0.107) / 0.040
    rad2 = np.sqrt(dx2 * dx2 + dy2 * dy2)
    ang2 = np.arctan2(dy2, dx2)
    bud_r = 0.21 + 0.062 * np.cos(4.0 * ang2)
    bud_hole = (1.0 - smoothstep(bud_r - 0.095, bud_r - 0.055, rad2)) * in_lace_body
    bud_shadow = (
        (1.0 - smoothstep(bud_r - 0.008, bud_r + 0.042, rad2))
        * smoothstep(bud_r - 0.105, bud_r - 0.065, rad2)
        * in_lace_body
    )
    bud_white = (
        (1.0 - smoothstep(bud_r - 0.015, bud_r + 0.014, rad2))
        * smoothstep(bud_r - 0.075, bud_r - 0.042, rad2)
        * in_lace_body
    )
    bud_dot = (1.0 - smoothstep(0.060, 0.095, rad2)) * in_lace_body

    r, g, b = blend_rgb(r, g, b, 0.815, 0.846, 0.955, bud_hole)
    r, g, b = blend_rgb(r, g, b, 0.750, 0.786, 0.924, bud_shadow * 0.88)
    r, g, b = blend_rgb(r, g, b, 1.00, 1.00, 1.00, bud_white)
    r, g, b = blend_rgb(r, g, b, 0.995, 0.998, 1.00, bud_dot)

    # (f) Fine Ice-Blue Satin Accent Band & Champagne-Gold Accent Thread Lines (d in [0.130, 0.158])
    ice_band_a = smoothstep(0.1365, 0.1385, d) * (1.0 - smoothstep(0.1495, 0.1515, d))
    ice_sheen = 0.08 * np.sin(np.clip((d - 0.137) / 0.014, 0.0, 1.0) * math.pi)
    r, g, b = blend_rgb(
        r, g, b,
        0.74 + ice_sheen,
        0.87 + ice_sheen * 0.85,
        0.995,
        ice_band_a,
    )

    # Crisp champagne-gold metallic accent thread lines hugging the ice-blue ribbon band
    gold_thread_a = np.maximum(
        1.0 - smoothstep(0.0014, 0.0026, np.abs(d - 0.1338)),
        1.0 - smoothstep(0.0014, 0.0026, np.abs(d - 0.1542)),
    )
    # Subtle metallic stitch modulation along the gold thread
    gt_sheen = 0.03 * np.sin(u1 * 2.0 * math.pi * 72.0)
    r, g, b = blend_rgb(
        r, g, b,
        0.92 + gt_sheen,
        0.80 + gt_sheen * 0.85,
        0.47 + gt_sheen * 0.50,
        gold_thread_a,
    )

    return r, g, b


def render_zone2_champagne_gold(
    u2: np.ndarray, yv: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zone 2 [0.58, 0.72]: Brushed Champagne-Gold Metal RGB~(242, 204, 104)
    with smooth vertical cel specular highlight & embossed inner border sheen.
    """
    H = yv.shape[0]
    W2 = u2.shape[1]

    # Smooth vertical cel specular highlight & warm antique-gold bottom roll-off
    hi_primary = 0.145 * np.exp(-(((yv - 0.27) / 0.15) ** 2))
    hi_secondary = 0.055 * np.exp(-(((yv - 0.61) / 0.12) ** 2))
    lo_shadow = -0.105 * np.exp(-(((yv - 0.83) / 0.17) ** 2))
    cel_v = hi_primary + hi_secondary + lo_shadow

    # Gentle horizontal cylindrical sheen for rounded buttons/piping
    cyl_u = 0.035 * np.exp(-(((u2 - 0.44) / 0.28) ** 2)) - 0.025 * ((u2 - 0.50) * 2.0) ** 4

    # Ultra-fine brushed metal satin grain (subtle & clean)
    brush = 0.0045 * np.sin(u2 * 2.0 * math.pi * 75.0) + 0.0035 * np.sin(
        yv * 2.0 * math.pi * 190.0
    )

    # Base warm champagne-gold RGB~(242, 204, 104) -> (0.949, 0.800, 0.408)
    r = np.clip(0.922 + (cel_v + cyl_u) * 0.50 + brush, 0.0, 1.0)
    g = np.clip(0.764 + (cel_v + cyl_u) * 0.62 + brush * 0.90, 0.0, 1.0)
    b = np.clip(0.365 + (cel_v + cyl_u) * 0.68 + brush * 0.55, 0.0, 1.0)

    # Refined embossed inner border bevel sheen (subtle jewelers' relief, clean for buttons/brooch/piping)
    dv_edge = np.minimum(yv, 1.0 - yv)
    du_edge = np.minimum(u2, 1.0 - u2)
    v_groove = np.exp(-(((dv_edge - 0.048) / 0.008) ** 2))
    v_chamfer = np.exp(-(((dv_edge - 0.068) / 0.012) ** 2))
    u_groove = np.exp(-(((du_edge - 0.062) / 0.013) ** 2)) * smoothstep(0.042, 0.060, dv_edge)
    u_chamfer = np.exp(-(((du_edge - 0.090) / 0.018) ** 2)) * smoothstep(0.056, 0.075, dv_edge)

    groove = np.clip(np.maximum(v_groove, u_groove), 0.0, 1.0)
    chamfer = np.clip(np.maximum(v_chamfer, u_chamfer), 0.0, 1.0)

    r = np.clip(r - 0.058 * groove + 0.052 * chamfer, 0.0, 1.0)
    g = np.clip(g - 0.064 * groove + 0.062 * chamfer, 0.0, 1.0)
    b = np.clip(b - 0.054 * groove + 0.068 * chamfer, 0.0, 1.0)

    return r, g, b


def render_zone3_sapphire_satin_ribbon(
    u3: np.ndarray, yv: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zone 3 [0.72, 0.86]: Deep-Navy & Royal-Sapphire Layered Satin Ribbon
    RGB~(30, 74, 178) with diagonal silk weave & fold highlight, framed by crisp
    champagne-gold ribbon edge borders at yv < 0.08 and yv > 0.92.
    """
    # Deep midnight-navy to royal-sapphire satin gradient + silky fold highlight
    fold_hi = 0.165 * np.exp(-(((yv - 0.44) / 0.18) ** 2))
    fold_sec = 0.055 * np.exp(-(((yv - 0.72) / 0.10) ** 2))
    edge_deep = -0.075 * np.exp(-(((np.minimum(yv, 1.0 - yv) - 0.085) / 0.065) ** 2))
    # Subtle lengthwise silk sheen undulation
    fold_u = 0.025 * np.sin(u3 * 2.0 * math.pi * 2.0 + 0.6)

    # Fine 45-degree diagonal silk twill weave
    silk_diag = 0.017 * np.sin((u3 * 22.0 + yv * 46.0) * 2.0 * math.pi)
    silk_cross = 0.005 * np.sin((u3 * 44.0 - yv * 92.0) * 2.0 * math.pi)
    satin_v = fold_hi + fold_sec + edge_deep + fold_u + silk_diag + silk_cross

    # Centered authentically around RGB~(30, 74, 178) -> (0.118, 0.290, 0.698)
    r = np.clip(0.076 + satin_v * 0.42, 0.0, 1.0)
    g = np.clip(0.205 + satin_v * 0.84, 0.0, 1.0)
    b = np.clip(0.588 + satin_v * 1.08, 0.0, 1.0)

    # Crisp champagne-gold ribbon edge borders at yv < 0.08 and yv > 0.92
    d_edge = np.minimum(yv, 1.0 - yv)
    gold_border_a = 1.0 - smoothstep(0.0775, 0.0805, d_edge)
    t_gb = np.clip(d_edge / 0.080, 0.0, 1.0)
    gb_hi = np.exp(-(((t_gb - 0.42) / 0.26) ** 2))
    gb_weave = 0.018 * np.sin(u3 * 2.0 * math.pi * 48.0)

    gr = np.clip(0.91 + 0.08 * gb_hi + gb_weave, 0.0, 1.0)
    gg = np.clip(0.76 + 0.12 * gb_hi + gb_weave * 0.85, 0.0, 1.0)
    gb = np.clip(0.37 + 0.16 * gb_hi + gb_weave * 0.50, 0.0, 1.0)

    # Dark satin hairline bevel right inside the gold border
    bevel_a = np.exp(-(((d_edge - 0.0825) / 0.0032) ** 2))
    r, g, b = blend_rgb(r, g, b, 0.045, 0.110, 0.340, bevel_a * 0.85)
    r, g, b = blend_rgb(r, g, b, gr, gg, gb, gold_border_a)

    # Fine delicate gold inner pinstripe thread at d_edge ~ 0.098
    pin_a = 1.0 - smoothstep(0.0018, 0.0032, np.abs(d_edge - 0.098))
    r, g, b = blend_rgb(r, g, b, 0.94, 0.80, 0.42, pin_a * 0.88)

    return r, g, b


def render_zone4_sky_sapphire_accent(
    u4: np.ndarray, yv: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zone 4 [0.86, 0.94]: Luminous DeepSeek Sky-Sapphire Ribbon Accent
    RGB~(72, 160, 248) with silky sheen and fine pearl-white edge lines.
    """
    # Silky luminous sky-sapphire base centered around RGB~(72, 160, 248) -> (0.282, 0.627, 0.973)
    sheen_hi = 0.160 * np.exp(-(((yv - 0.42) / 0.20) ** 2))
    sheen_sec = 0.048 * np.exp(-(((yv - 0.74) / 0.11) ** 2))
    edge_depth = -0.085 * np.exp(-(((np.minimum(yv, 1.0 - yv) - 0.065) / 0.060) ** 2))
    silk_diag = 0.015 * np.sin((u4 * 14.0 + yv * 44.0) * 2.0 * math.pi)
    sv = sheen_hi + sheen_sec + edge_depth + silk_diag

    r = np.clip(0.188 + sv * 0.92, 0.0, 1.0)
    g = np.clip(0.535 + sv * 0.90, 0.0, 1.0)
    b = np.clip(0.950 + sv * 0.24, 0.0, 1.0)

    # Fine pearl-white edge line & couture accent thread along top & bottom
    d_edge = np.minimum(yv, 1.0 - yv)
    pearl_band_a = 1.0 - smoothstep(0.020, 0.0235, d_edge)
    pearl_sheen = 0.04 * np.sin(np.clip(d_edge / 0.023, 0.0, 1.0) * math.pi)
    # Soft azure hairline bevel right inside the fine pearl edge
    az_bevel = np.exp(-(((d_edge - 0.026) / 0.0032) ** 2))
    r, g, b = blend_rgb(r, g, b, 0.10, 0.36, 0.82, az_bevel * 0.72)
    r, g, b = blend_rgb(
        r, g, b,
        np.clip(0.955 + pearl_sheen, 0.0, 1.0),
        np.clip(0.980 + pearl_sheen * 0.5, 0.0, 1.0),
        1.000,
        pearl_band_a,
    )

    # Delicate hairline pearl-white stitch thread at d_edge ~ 0.039
    pearl_line = 1.0 - smoothstep(0.0016, 0.0030, np.abs(d_edge - 0.039))
    r, g, b = blend_rgb(r, g, b, 0.95, 0.98, 1.00, pearl_line * 0.90)

    return r, g, b


def render_zone5_crystal_gem(
    u5: np.ndarray, yv: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zone 5 [0.94, 1.00]: Faceted DeepSeek Ice-Sapphire Crystal Gem
    Sparkling cyan-sapphire oval jewel highlight for center of chest brooch.
    """
    # Centered normalized oval coordinates in [-1, 1] x [-1, 1]
    dx = (u5 - 0.50) * 2.0
    dy = (yv - 0.50) * 2.0
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    # Rich sapphire-to-ice-cyan jewel depth gradient:
    # Deep royal cobalt bezel rim -> vivid electric cyan-sapphire heart
    rim_depth = smoothstep(0.32, 1.05, rad)
    r = 0.17 - 0.12 * rim_depth
    g = 0.70 - 0.42 * rim_depth
    b = 1.00 - 0.16 * rim_depth

    # Smooth continuous brilliant-cut oval facets (zero discontinuous seams/stripes!)
    # 8-fold crown facets + gentle 16-fold pavilion shimmer
    crown_facets = 0.5 + 0.5 * np.cos(8.0 * ang - 0.55)
    pavilion_facets = 0.5 + 0.5 * np.cos(16.0 * ang + 0.25)

    # Octagonal-oval inner table boundary (rad ~ 0.52) with soft jewel-edge glint
    table_r = 0.50 + 0.032 * np.cos(8.0 * ang)
    in_table = 1.0 - smoothstep(table_r - 0.04, table_r + 0.04, rad)
    in_crown = smoothstep(table_r - 0.03, table_r + 0.05, rad) * (
        1.0 - smoothstep(0.88, 1.05, rad)
    )
    table_bevel = np.exp(-(((rad - table_r) / 0.038) ** 2))
    outer_bevel = np.exp(-(((rad - 0.84) / 0.045) ** 2))

    # Apply subtle luminous faceted crystal light play across crown and inner table
    facet_light = in_crown * ((crown_facets - 0.45) * 0.20 + (pavilion_facets - 0.5) * 0.08)
    facet_light += in_table * (0.06 - 0.08 * dy + 0.04 * (crown_facets - 0.5))
    r = np.clip(r + facet_light * 0.85 + table_bevel * 0.16 + outer_bevel * 0.08, 0.0, 1.0)
    g = np.clip(g + facet_light * 0.95 + table_bevel * 0.20 + outer_bevel * 0.11, 0.0, 1.0)
    b = np.clip(b + facet_light * 0.35 + table_bevel * 0.08, 0.0, 1.0)

    # Iconic anime gemstone internal luminous cyan-aquamarine caustic crescent at lower half
    caustic_arc = (
        np.exp(-(((rad - 0.54) / 0.22) ** 2))
        * smoothstep(-0.05, 0.55, dy)
        * (1.0 - smoothstep(0.85, 1.05, rad))
    )
    caustic_pool = np.exp(-(((dx - 0.05) / 0.52) ** 2 + ((dy - 0.42) / 0.30) ** 2))
    caustic = np.clip(0.55 * caustic_arc + 0.65 * caustic_pool, 0.0, 1.0)
    r = np.clip(r + caustic * 0.38, 0.0, 1.0)
    g = np.clip(g + caustic * 0.28, 0.0, 1.0)
    b = np.clip(b + caustic * 0.06, 0.0, 1.0)

    # Crisp smooth glossy oval specular highlight at upper-left (u5=0.36, yv=0.29)
    sdx = dx + 0.28
    sdy = dy + 0.42
    spec_halo = np.exp(-((sdx / 0.34) ** 2 + (sdy / 0.22) ** 2))
    spec_oval = 1.0 - smoothstep(0.14, 0.26, np.sqrt((sdx / 1.10) ** 2 + (sdy / 0.68) ** 2))

    # Secondary small oval sparkle dot at (u5=0.64, yv=0.39)
    pin2 = np.exp(-(((dx - 0.28) / 0.14) ** 2 + ((dy + 0.22) / 0.09) ** 2))
    # Subtle lower rim sparkle at (u5=0.58, yv=0.73)
    pin3 = np.exp(-(((dx - 0.16) / 0.20) ** 2 + ((dy - 0.46) / 0.09) ** 2))

    sparkle = np.clip(0.65 * spec_halo + 0.96 * spec_oval + 0.62 * pin2 + 0.40 * pin3, 0.0, 1.0)
    r, g, b = blend_rgb(r, g, b, 1.00, 1.00, 1.00, sparkle)

    return r, g, b


def build_bodice_corset_atlas() -> Path:
    W, H = 8192, 4096
    # Pixel-center normalized coordinates for symmetric 4:1 Lanczos downsampling
    yv = ((np.arange(H, dtype=np.float32) + 0.5) / H)[:, None]  # 0=top(V=1), 1=bottom(V=0)
    xu = (np.arange(W, dtype=np.float32) + 0.5) / W  # 0=left(U=0), 1=right(U=1)

    rgb8 = np.zeros((H, W, 3), dtype=np.uint8)

    zones = [
        ("Zone 0 Navy Corset & Sleeves", 0.00, 0.34, render_zone0_navy_corset),
        ("Zone 1 Snow-White Blouse & Lace", 0.34, 0.58, render_zone1_white_blouse_lace),
        ("Zone 2 Champagne-Gold Metal", 0.58, 0.72, render_zone2_champagne_gold),
        ("Zone 3 Royal-Sapphire Satin Ribbon", 0.72, 0.86, render_zone3_sapphire_satin_ribbon),
        ("Zone 4 Sky-Sapphire Ribbon Accent", 0.86, 0.94, render_zone4_sky_sapphire_accent),
        ("Zone 5 Ice-Sapphire Crystal Gem", 0.94, 1.00, render_zone5_crystal_gem),
    ]

    for name, u_lo, u_hi, fn in zones:
        if u_hi >= 1.0:
            mask = (xu >= u_lo) & (xu <= 1.0)
        else:
            mask = (xu >= u_lo) & (xu < u_hi)
        cols = np.flatnonzero(mask)
        x0, x1 = int(cols[0]), int(cols[-1]) + 1
        u_local = np.clip((xu[x0:x1] - u_lo) / (u_hi - u_lo), 0.0, 1.0)[None, :]

        zr, zg, zb = fn(u_local, yv)
        rgb8[:, x0:x1, 0] = np.clip(np.rint(zr * 255.0), 0, 255).astype(np.uint8)
        rgb8[:, x0:x1, 1] = np.clip(np.rint(zg * 255.0), 0, 255).astype(np.uint8)
        rgb8[:, x0:x1, 2] = np.clip(np.rint(zb * 255.0), 0, 255).astype(np.uint8)
        print(f"Rendered {name}: U=[{u_lo:.2f}, {u_hi:.2f}] -> 8K cols [{x0}, {x1})")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    img_2k = Image.fromarray(rgb8, mode="RGB").resize((2048, 1024), Image.Resampling.LANCZOS)
    img_2k.save(OUT_PATH, optimize=True)

    raw_bytes = OUT_PATH.read_bytes()
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
    print(f"Saved 8K->2K bodice atlas: {OUT_PATH}")
    print(f"Size: {len(raw_bytes):,} B | SHA-256: {sha256_hex[:16]} ({sha256_hex})")
    return OUT_PATH


if __name__ == "__main__":
    build_bodice_corset_atlas()
