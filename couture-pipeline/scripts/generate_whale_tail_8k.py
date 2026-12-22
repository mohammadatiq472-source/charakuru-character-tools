"""Generate 8K-supersampled (8192x4096 -> Lanczos 2048x1024) AAA couture anime texture atlas
for DeepSeek 娘赛璐璐 (Body12_v3_pro) — Plump Sculpted DeepSeek Blue Whale Tail:

  Output:
    $COUTURE_WS/step3_skirt_final\\textures\\whale_tail_2k.png

  EXACT 4-ZONE UV ATLAS CONTRACT (Blender UV V=1 -> yv=0 top/root; V=0 -> yv=1 bottom/fluke tips):
    Zone 0 [U in 0.000..0.820]: Seamless Plump Whale Tail Stalk & Sweeping Crescent Fluke
      - Lengthwise V (yv 0.0 -> 1.0): Luminous anime marine gradient harmonized 1:1 with DeepSeek 娘's
        hair, ocean ear fins, midnight-navy maid skirt & smiling whale emblem:
          deep midnight-navy (19, 29, 72) -> rich cobalt-sapphire (34, 68, 156)
          -> vivid DeepSeek royal-sapphire (48, 116, 218) -> radiant ocean-azure (80, 180, 248)
          -> luminous glowing ice-cyan (134, 228, 255) & feathered crystal-aquamarine rim (214, 251, 255)
      - Circumferential U (u0 in [0..1], seamless periodic across dorsal centerline u0=0/1):
          * u0 near 0.0 & 1.0: rich glossy midnight-sapphire dorsal back + sculpted cetacean ridge sheen
          * u0 near 0.25 & 0.75: lateral flanks -> outer sweeping crescent fluke wingtips (extra cyan glow!)
          * u0 centered at 0.50: silky creamy-pearl ventral whale belly stripe framed by a delicate
            anime pale blue-lavender cel rim, tapering cleanly along the peduncle and blooming into
            iridescent translucent-feel pearl-aqua across the fluke underside
      - Subtle luminous water-caustic filament ripples & painterly radiating aqua fin-veins on fluke
      - Razor-sharp 8K champagne-gold celestial constellation stars & baroque ocean-wave filigree scrolls
        on the upper-mid visible stalk (yv 0.34..0.52) and dorsal fluke crown (yv 0.66..0.81)

    Zone 1 [U in 0.820..0.915]: Brushed Couture Champagne-Gold Metal (paired cuffs, bezels, chains)
    Zone 2 [U in 0.915..0.955]: Lustrous Iridescent Ocean-Pearl (draped pearl-chain beads & accents)
    Zone 3 [U in 0.955..1.000]: Faceted DeepSeek Ice-Sapphire Crystal Gem (oval medallion & drop charm)
"""
import os
import gc
import hashlib
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT_PATH = Path(
    Path(os.environ.get("COUTURE_WS", ".")).resolve() / "step3_skirt_final" / "textures" / "whale_tail_2k.png"
)


# ---------------------------------------------------------------------------
# Vector & Smooth Interpolation Helpers
# ---------------------------------------------------------------------------
def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def blend_rgb(r, g, b, ov_r, ov_g, ov_b, alpha):
    a = np.clip(alpha, 0.0, 1.0)
    inv = 1.0 - a
    return r * inv + ov_r * a, g * inv + ov_g * a, b * inv + ov_b * a


def eval_cubic_bezier(p0, p1, p2, p3, n=120):
    t = np.linspace(0.0, 1.0, n, dtype=np.float64)[:, None]
    omt = 1.0 - t
    return (
        (omt ** 3) * np.array(p0, dtype=np.float64)
        + 3.0 * (omt ** 2) * t * np.array(p1, dtype=np.float64)
        + 3.0 * omt * (t ** 2) * np.array(p2, dtype=np.float64)
        + (t ** 3) * np.array(p3, dtype=np.float64)
    )


def draw_calligraphic_curve(draw: ImageDraw.ImageDraw, pts: np.ndarray, w_profile, fill=255):
    n = len(pts)
    if n < 2:
        return
    for i in range(n):
        t = i / (n - 1)
        rad = max(0.5, float(w_profile(t)) * 0.5)
        x, y = float(pts[i, 0]), float(pts[i, 1])
        draw.ellipse((x - rad, y - rad, x + rad, y + rad), fill=fill)


def draw_four_point_star(draw: ImageDraw.ImageDraw, cx, cy, rx, ry, inner_ratio=0.21, fill=255):
    """Crisp concave 4-point celestial sparkle star with curved pinched sides."""
    tips = [
        (cx, cy - ry),
        (cx + rx, cy),
        (cx, cy + ry),
        (cx - rx, cy),
    ]
    mids = [
        (cx + rx * inner_ratio, cy - ry * inner_ratio),
        (cx + rx * inner_ratio, cy + ry * inner_ratio),
        (cx - rx * inner_ratio, cy + ry * inner_ratio),
        (cx - rx * inner_ratio, cy - ry * inner_ratio),
    ]
    pts = []
    for i in range(4):
        p0 = tips[i]
        p3 = tips[(i + 1) % 4]
        ctrl = mids[i]
        c1 = (p0[0] + (2.0 / 3.0) * (ctrl[0] - p0[0]), p0[1] + (2.0 / 3.0) * (ctrl[1] - p0[1]))
        c2 = (p3[0] + (2.0 / 3.0) * (ctrl[0] - p3[0]), p3[1] + (2.0 / 3.0) * (ctrl[1] - p3[1]))
        seg = eval_cubic_bezier(p0, c1, c2, p3, n=24)
        for p in seg[:-1]:
            pts.append((float(p[0]), float(p[1])))
    draw.polygon(pts, fill=fill)


# ---------------------------------------------------------------------------
# Zone 0 [0.000..0.820]: Plump Whale Tail Stalk & Sweeping Crescent Fluke
# ---------------------------------------------------------------------------
def eval_ocean_gradient(yv: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Smooth 7-stop DeepSeek marine gradient from midnight-navy root (yv=0)
    through vivid royal-sapphire stalk (yv~0.48) & azure peduncle (yv~0.68)
    to glowing translucent-feel ice-cyan & aquamarine crescent fluke tips (yv=1.0).
    """
    stops_y = np.array([0.00, 0.22, 0.46, 0.66, 0.80, 0.92, 0.98, 1.00], dtype=np.float32)
    stops_rgb = np.array(
        [
            [18, 28, 72],      # 0.00: Deep midnight-navy (skirt/corset match)
            [30, 62, 154],     # 0.22: Rich cobalt-sapphire (upper hair match)
            [42, 114, 222],    # 0.46: Vivid DeepSeek royal-sapphire (whale emblem match)
            [62, 166, 248],    # 0.66: Radiant ocean-azure (peduncle -> fluke palm)
            [98, 214, 255],    # 0.80: Vibrant luminous sky-cyan (mid fluke crescent)
            [154, 240, 255],   # 0.92: Glowing translucent-feel ice-cyan (outer blades)
            [198, 249, 255],   # 0.98: Crystal seafoam-aqua feathered margin
            [224, 253, 255],   # 1.00: Luminous ice-white-cyan trailing rim glow
        ],
        dtype=np.float32,
    ) / 255.0

    flat = yv.ravel()
    r = np.interp(flat, stops_y, stops_rgb[:, 0]).reshape(yv.shape)
    g = np.interp(flat, stops_y, stops_rgb[:, 1]).reshape(yv.shape)
    b = np.interp(flat, stops_y, stops_rgb[:, 2]).reshape(yv.shape)
    return r, g, b


def render_zone0_whale_tail_to_buffer(img_u8: np.ndarray, w0: int, H: int):
    """Render Zone 0 [U in 0.00..0.82] in horizontal bands at full 8K resolution."""
    u0 = ((np.arange(w0, dtype=np.float32) + 0.5) / w0)[None, :]
    d_ventral = np.abs(u0 - 0.50)             # 0 at belly center, 0.5 at dorsal seam
    d_dorsal = np.minimum(u0, 1.0 - u0)       # 0 at dorsal ridge, 0.5 at belly center
    d_tip = np.abs(d_dorsal - 0.25)           # 0 at left/right outer wingtips (u0=0.25 & 0.75)

    band_h = 512
    for y0 in range(0, H, band_h):
        y1 = min(H, y0 + band_h)
        yvb = ((np.arange(y0, y1, dtype=np.float32) + 0.5) / H)[:, None]

        # 1. Rich luminous anime marine base gradient (yv=0 root -> yv=1 feathered fluke tips)
        r, g, b = eval_ocean_gradient(yvb)

        # 2. Sculpted cetacean dorsal shading & glossy anime aquatic specular ribbons
        #    Deeper royal-navy along dorsal crest -> bright glossy cyan-azure bounce along rounded flanks!
        fluke_zone = smoothstep(0.64, 0.88, yvb)
        dorsal_depth = np.exp(-((d_dorsal / 0.17) ** 2)) * (1.0 - 0.58 * fluke_zone)
        r = np.clip(r - dorsal_depth * 0.052, 0.0, 1.0)
        g = np.clip(g - dorsal_depth * 0.064, 0.0, 1.0)
        b = np.clip(b - dorsal_depth * 0.042, 0.0, 1.0)

        # Crisp glossy dorsal twin specular highlight ribbons flanking the cetacean dorsal ridge
        dorsal_hi = (
            np.exp(-(((d_dorsal - 0.065) / 0.036) ** 2))
            * smoothstep(0.10, 0.28, yvb)
            * (1.0 - 0.42 * smoothstep(0.84, 0.99, yvb))
        )
        # Soft luminous aquatic sheen along plump rounded flanks (u0 ~ 0.22 & 0.78)
        flank_sheen = (
            np.exp(-(((np.abs(d_dorsal - 0.22)) / 0.080) ** 2))
            * smoothstep(0.16, 0.74, yvb)
        )
        r = np.clip(r + dorsal_hi * 0.145 + flank_sheen * 0.065, 0.0, 1.0)
        g = np.clip(g + dorsal_hi * 0.235 + flank_sheen * 0.125, 0.0, 1.0)
        b = np.clip(b + dorsal_hi * 0.250 + flank_sheen * 0.115, 0.0, 1.0)

        # 3. Sweeping Crescent Fluke Translucent-Feel Aquamarine Tip Glow & Delicate Painterly Fin Veins!
        #    Outer wingtips (u0 ~ 0.25 & 0.75) and feathered trailing edge (yv -> 1.0) glow like crystal water!
        fluke_t = smoothstep(0.66, 0.96, yvb)
        lobe_tip_glow = np.exp(-((d_tip / 0.135) ** 2)) * fluke_t
        tip_rim = smoothstep(0.84, 0.995, yvb)
        # Subtle radial painterly translucent fin-rays fanning organically across both crescent lobes
        ray_ang = (d_dorsal / 0.25) * math.pi * 10.0 - yvb * 5.2
        fin_rays = (
            (0.5 + 0.5 * np.cos(ray_ang)) ** 3.2
            * smoothstep(0.65, 0.80, yvb)
            * (1.0 - smoothstep(0.95, 1.00, yvb))
            * smoothstep(0.03, 0.11, d_dorsal)
            * (1.0 - 0.45 * smoothstep(0.32, 0.46, d_dorsal))
        )
        r, g, b = blend_rgb(r, g, b, 0.56, 0.93, 1.00, lobe_tip_glow * 0.42)
        r, g, b = blend_rgb(r, g, b, 0.74, 0.97, 1.00, fin_rays * 0.20)
        r, g, b = blend_rgb(r, g, b, 0.84, 0.99, 1.00, tip_rim * 0.48)

        # 4. Subtle Luminous Ocean Water-Caustic Shimmer (seamless periodic in u0!)
        t_u = u0 * (2.0 * math.pi)
        t_v = yvb * (2.0 * math.pi)
        w1 = np.sin(5.0 * t_u + 8.5 * t_v + 0.65 * np.sin(3.0 * t_u - 4.0 * t_v))
        w2 = np.sin(-4.0 * t_u + 11.0 * t_v + 0.80 * np.cos(4.0 * t_u + 5.0 * t_v))
        w3 = np.cos(7.0 * t_u - 6.5 * t_v + 0.50 * np.sin(2.0 * t_u + 9.0 * t_v))
        net_a = np.exp(-((np.abs(w1 + 0.85 * w2) / 0.25) ** 2))
        net_b = np.exp(-((np.abs(w2 - 0.75 * w3) / 0.23) ** 2))
        caustic_web = np.clip(0.68 * net_a + 0.55 * net_b, 0.0, 1.0)
        caustic_nodes = np.clip(net_a * net_b * 1.35, 0.0, 1.0)

        caustic_env = (
            0.24 * smoothstep(0.24, 0.44, yvb) * (1.0 - smoothstep(0.64, 0.72, yvb))
            + 0.42 * smoothstep(0.64, 0.80, yvb) * (1.0 - smoothstep(0.95, 0.995, yvb))
        )
        caustic_u_mask = 0.30 + 0.70 * smoothstep(0.11, 0.23, d_ventral)
        caustic_a = caustic_web * caustic_env * caustic_u_mask
        node_a = caustic_nodes * caustic_env * caustic_u_mask * 0.72
        r, g, b = blend_rgb(r, g, b, 0.56, 0.94, 1.00, caustic_a * 0.54)
        r, g, b = blend_rgb(r, g, b, 0.88, 0.99, 1.00, node_a * 0.62)

        # 5. Silky Creamy-Pearl Ventral Whale Belly with Anime Pale Blue-Lavender Cel Rim (u0 = 0.50!)
        #    Echoes DeepSeek 娘's smiling blue-and-white whale emblem: full contoured pearl-white belly
        #    along the plump stalk, tapering smoothly to a cute cetacean teardrop across the fluke palm
        #    so the outer sweeping crescent fluke blades glow vivid sapphire -> azure -> ice-cyan on BOTH sides!
        belly_hw = (
            0.165
            - 0.052 * smoothstep(0.20, 0.66, yvb)
            - 0.070 * smoothstep(0.66, 0.88, yvb)
            + 0.007 * np.sin(yvb * math.pi * 3.0) * (1.0 - smoothstep(0.62, 0.74, yvb))
        )
        belly_hw = np.maximum(belly_hw, 0.025)
        belly_mask = 1.0 - smoothstep(belly_hw - 0.013, belly_hw + 0.016, d_ventral)
        # Gracefully dissolve pearl belly into luminous azure/cyan fluke underside by yv=0.86
        belly_strength = 0.96 * (1.0 - 0.88 * smoothstep(0.66, 0.88, yvb))

        # Subtle anime blue-lavender cel rim hugging the whale belly border
        outer_cel_rim = (
            np.exp(-(((d_ventral - (belly_hw + 0.008)) / 0.016) ** 2))
            * (1.0 - 0.82 * smoothstep(0.66, 0.86, yvb))
        )
        r, g, b = blend_rgb(r, g, b, 0.58, 0.78, 0.98, outer_cel_rim * 0.60)

        # Delicate creamy-pearl ventral shading with soft blue-lavender edge roll-off
        belly_u_rel = np.clip(d_ventral / np.maximum(belly_hw, 1e-4), 0.0, 1.0)
        belly_edge_sh = 0.080 * (belly_u_rel ** 2.3)
        pleat_groove = (
            0.014
            * np.exp(-((belly_u_rel / 0.70) ** 2))
            * (0.5 - 0.5 * np.cos(belly_u_rel * 6.0 * math.pi))
            * (1.0 - smoothstep(0.64, 0.78, yvb))
        )
        br = np.clip(0.978 - belly_edge_sh * 1.45 - pleat_groove * 1.4 - 0.14 * fluke_t, 0.0, 1.0)
        bg = np.clip(0.988 - belly_edge_sh * 0.95 - pleat_groove * 0.9 - 0.02 * fluke_t, 0.0, 1.0)
        bb = np.clip(1.000 - belly_edge_sh * 0.15 - pleat_groove * 0.25, 0.0, 1.0)
        r, g, b = blend_rgb(r, g, b, br, bg, bb, belly_mask * belly_strength)

        # 6. Delicate luminous sea-mist micro-sparkles along the glowing ice-cyan crescent margins
        sp1 = np.sin(u0 * 2.0 * math.pi * 19.0 + 0.4) * np.sin(yvb * 2.0 * math.pi * 31.0 + 1.1)
        sp2 = np.cos(u0 * 2.0 * math.pi * 25.0 - 0.8) * np.sin(yvb * 2.0 * math.pi * 39.0 - 0.5)
        spark_dots = smoothstep(0.942, 0.994, np.maximum(sp1, sp2)) * smoothstep(0.74, 0.94, yvb)
        r, g, b = blend_rgb(r, g, b, 0.97, 1.00, 1.00, spark_dots * 0.80)

        img_u8[y0:y1, 0:w0, 0] = np.clip(np.rint(r * 255.0), 0, 255).astype(np.uint8)
        img_u8[y0:y1, 0:w0, 1] = np.clip(np.rint(g * 255.0), 0, 255).astype(np.uint8)
        img_u8[y0:y1, 0:w0, 2] = np.clip(np.rint(b * 255.0), 0, 255).astype(np.uint8)

        del r, g, b, w1, w2, w3, net_a, net_b, caustic_web, caustic_nodes, belly_mask


def composite_gold_filigree_and_stars_on_zone0(img_u8: np.ndarray, w0: int, H: int):
    """Paint razor-sharp 8K champagne-gold baroque filigree scrolls & 4-point celestial
    constellation stars onto Zone 0's visible mid-stalk (yv 0.34..0.52) and dorsal fluke
    crown (yv 0.66..0.81), wrapping seamlessly across the dorsal seam u0 = 0.0 / 1.0!
    """
    def paint_gold_band(yv_lo: float, yv_hi: float, draw_fn):
        y0 = int(round(yv_lo * H))
        y1 = int(round(yv_hi * H))
        bh = y1 - y0
        mask = Image.new("L", (w0, bh), 0)
        draw = ImageDraw.Draw(mask)

        def px_wrap(du: float, v_loc: float):
            u = du % 1.0
            x = u * w0
            y = v_loc * bh
            pts = [(x, y)]
            if x < 0.08 * w0:
                pts.append((x + w0, y))
            elif x > 0.92 * w0:
                pts.append((x - w0, y))
            return pts

        def draw_mirrored_bezier(c0, c1, c2, c3, w_fn, n=120):
            for side in (1.0, -1.0):
                base_u = 0.0 if side > 0 else 1.0
                p0 = ((base_u + side * c0[0]) * w0, c0[1] * bh)
                p1 = ((base_u + side * c1[0]) * w0, c1[1] * bh)
                p2 = ((base_u + side * c2[0]) * w0, c2[1] * bh)
                p3 = ((base_u + side * c3[0]) * w0, c3[1] * bh)
                pts = eval_cubic_bezier(p0, p1, p2, p3, n=n)
                draw_calligraphic_curve(draw, pts, w_fn, fill=255)

        def draw_star_at(du: float, v_loc: float, rx_px: float, ry_px: float, inner=0.21):
            for cx, cy in px_wrap(du, v_loc):
                draw_four_point_star(draw, cx, cy, rx_px, ry_px, inner_ratio=inner, fill=255)

        def draw_dot_at(du: float, v_loc: float, r_px: float):
            for cx, cy in px_wrap(du, v_loc):
                draw.ellipse((cx - r_px, cy - r_px, cx + r_px, cy + r_px), fill=255)

        draw_fn(draw_mirrored_bezier, draw_star_at, draw_dot_at, w0, bh)

        m_arr = np.array(mask, dtype=np.float32) / 255.0
        core_mask = mask.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(radius=3.5))
        core_arr = np.array(core_mask, dtype=np.float32) / 255.0

        sh_mask = Image.new("L", (w0, bh), 0)
        sh_mask.paste(mask, (0, 6))
        sh_mask = sh_mask.filter(ImageFilter.GaussianBlur(radius=4.5))
        sh_arr = (np.array(sh_mask, dtype=np.float32) / 255.0) * 0.45

        xu_b = np.linspace(0.0, 1.0, w0, dtype=np.float32)[None, :]
        yv_b = np.linspace(0.0, 1.0, bh, dtype=np.float32)[:, None]
        sheen = 0.055 * np.sin((xu_b * 6.0 + yv_b * 3.0) * math.pi)
        gr = np.clip(0.93 + 0.07 * core_arr + sheen * 0.7, 0.0, 1.0)
        gg = np.clip(0.78 + 0.14 * core_arr + sheen * 0.8, 0.0, 1.0)
        gb = np.clip(0.40 + 0.22 * core_arr + sheen * 0.6, 0.0, 1.0)

        sub = img_u8[y0:y1, 0:w0, :].astype(np.float32) / 255.0
        sr, sg, sb = sub[:, :, 0], sub[:, :, 1], sub[:, :, 2]

        sr, sg, sb = blend_rgb(sr, sg, sb, 0.04, 0.09, 0.26, sh_arr * (1.0 - m_arr))
        sr, sg, sb = blend_rgb(sr, sg, sb, gr, gg, gb, m_arr)

        img_u8[y0:y1, 0:w0, 0] = np.clip(np.rint(sr * 255.0), 0, 255).astype(np.uint8)
        img_u8[y0:y1, 0:w0, 1] = np.clip(np.rint(sg * 255.0), 0, 255).astype(np.uint8)
        img_u8[y0:y1, 0:w0, 2] = np.clip(np.rint(sb * 255.0), 0, 255).astype(np.uint8)

    # Band A: Visible Mid-Stalk Ocean Constellation & Baroque Wave Scroll (yv 0.34..0.52)
    def draw_stalk_filigree(m_bez, star_at, dot_at, bw, bh):
        s = bw / 6717.0
        m_bez(
            (0.000, 0.14), (0.044, 0.24), (0.072, 0.42), (0.024, 0.62),
            lambda t: (15.5 + 9.5 * math.sin(t * math.pi)) * s,
        )
        m_bez(
            (0.024, 0.62), (0.010, 0.72), (0.052, 0.80), (0.094, 0.72),
            lambda t: (13.5 * (1.0 - 0.35 * t)) * s,
        )
        m_bez(
            (0.094, 0.72), (0.124, 0.64), (0.118, 0.49), (0.086, 0.51),
            lambda t: (12.5 * (1.0 - 0.45 * t)) * s,
        )
        m_bez(
            (0.055, 0.36), (0.110, 0.29), (0.156, 0.39), (0.138, 0.46),
            lambda t: (12.0 * (1.0 - 0.45 * t)) * s,
        )
        star_at(0.000, 0.36, 46 * s, 70 * s, inner=0.19)
        star_at(0.000, 0.78, 30 * s, 46 * s, inner=0.21)
        for side in (1.0, -1.0):
            star_at(side * 0.162, 0.26, 28 * s, 42 * s, inner=0.21)
            star_at(side * 0.192, 0.58, 22 * s, 33 * s, inner=0.22)
            star_at(side * 0.088, 0.16, 17 * s, 26 * s, inner=0.23)
            for du, dv, r in [
                (0.050, 0.19, 8.5),
                (0.118, 0.22, 7.0),
                (0.178, 0.42, 8.0),
                (0.140, 0.76, 7.5),
                (0.060, 0.86, 7.0),
            ]:
                dot_at(side * du, dv, r * s)

    paint_gold_band(0.34, 0.52, draw_stalk_filigree)

    # Band B: Sweeping Crescent Fluke Crown Royal Oceanic Filigree & Starburst (yv 0.66..0.81)
    # Aligned 1:1 with the seamless peduncle->fluke transition (V=0.19..0.34)!
    def draw_fluke_base_filigree(m_bez, star_at, dot_at, bw, bh):
        s = bw / 6717.0
        # Broad aristocratic ocean-wave scroll wings fanning gracefully onto both crescent lobes!
        m_bez(
            (0.000, 0.18), (0.055, 0.22), (0.118, 0.40), (0.172, 0.62),
            lambda t: (15.5 + 10.5 * math.sin(t * math.pi)) * s,
        )
        m_bez(
            (0.172, 0.62), (0.205, 0.76), (0.236, 0.72), (0.218, 0.56),
            lambda t: (14.0 * (1.0 - 0.42 * t)) * s,
        )
        # Inner delicate counter-curl framing the dorsal crown star
        m_bez(
            (0.000, 0.44), (0.048, 0.48), (0.092, 0.64), (0.122, 0.78),
            lambda t: (12.0 * (1.0 - 0.38 * t)) * s,
        )
        m_bez(
            (0.084, 0.34), (0.132, 0.26), (0.178, 0.35), (0.165, 0.44),
            lambda t: (11.0 * (1.0 - 0.45 * t)) * s,
        )
        # Royal central dorsal 4-point crown star + companion crescent lobe stars!
        star_at(0.000, 0.32, 52 * s, 72 * s, inner=0.18)
        star_at(0.000, 0.68, 30 * s, 42 * s, inner=0.21)
        # Subtle twin celestial 4-point stars on the ventral fluke crescent blades (visible in Front 0°/45°!)
        for side in (1.0, -1.0):
            star_at(side * 0.135, 0.24, 26 * s, 36 * s, inner=0.21)
            star_at(side * 0.198, 0.46, 30 * s, 42 * s, inner=0.20)
            star_at(side * 0.232, 0.78, 22 * s, 30 * s, inner=0.22)
            # Delicate ventral fluke constellation accents near u0 ~ 0.35 & 0.65 (yv ~ 0.74..0.79)
            star_at(0.50 + side * 0.145, 0.56, 22 * s, 30 * s, inner=0.21)
            dot_at(0.50 + side * 0.190, 0.44, 6.5 * s)
            dot_at(0.50 + side * 0.105, 0.68, 6.0 * s)
            for du, dv, r in [
                (0.065, 0.16, 8.0),
                (0.114, 0.54, 7.5),
                (0.175, 0.80, 8.0),
                (0.222, 0.35, 7.0),
                (0.052, 0.80, 6.5),
            ]:
                dot_at(side * du, dv, r * s)

    paint_gold_band(0.66, 0.81, draw_fluke_base_filigree)


# ---------------------------------------------------------------------------
# Zone 1 [0.820..0.915]: Brushed Couture Champagne-Gold Metal
# ---------------------------------------------------------------------------
def render_zone1_champagne_gold(u1: np.ndarray, yv: np.ndarray):
    hi_primary = 0.155 * np.exp(-(((yv - 0.28) / 0.15) ** 2))
    hi_secondary = 0.065 * np.exp(-(((yv - 0.62) / 0.12) ** 2))
    lo_shadow = -0.110 * np.exp(-(((yv - 0.84) / 0.17) ** 2))
    cel_v = hi_primary + hi_secondary + lo_shadow

    cyl_u = 0.034 * np.cos(u1 * 2.0 * math.pi * 2.0 - 0.4)
    brush = 0.0045 * np.sin(u1 * 2.0 * math.pi * 76.0) + 0.0035 * np.sin(yv * 2.0 * math.pi * 170.0)

    r = np.clip(0.930 + (cel_v + cyl_u) * 0.50 + brush, 0.0, 1.0)
    g = np.clip(0.774 + (cel_v + cyl_u) * 0.62 + brush * 0.90, 0.0, 1.0)
    b = np.clip(0.376 + (cel_v + cyl_u) * 0.68 + brush * 0.55, 0.0, 1.0)

    dv_edge = np.minimum(yv, 1.0 - yv)
    groove = np.exp(-(((dv_edge - 0.105) / 0.013) ** 2))
    chamfer = np.exp(-(((dv_edge - 0.066) / 0.017) ** 2))
    bead = (0.5 + 0.5 * np.cos(u1 * 2.0 * math.pi * 32.0)) * np.exp(-(((dv_edge - 0.058) / 0.018) ** 2))
    mid_wave = np.abs(yv - (0.50 + 0.095 * np.sin(u1 * 2.0 * math.pi * 8.0)))
    fil_hi = np.exp(-((mid_wave / 0.017) ** 2)) * 0.052

    r = np.clip(r - 0.078 * groove + 0.062 * chamfer + 0.045 * bead + fil_hi, 0.0, 1.0)
    g = np.clip(g - 0.084 * groove + 0.072 * chamfer + 0.050 * bead + fil_hi * 0.95, 0.0, 1.0)
    b = np.clip(b - 0.070 * groove + 0.078 * chamfer + 0.060 * bead + fil_hi * 0.85, 0.0, 1.0)
    return r, g, b


# ---------------------------------------------------------------------------
# Zone 2 [0.915..0.955]: Lustrous Iridescent Ocean-Pearl
# ---------------------------------------------------------------------------
def render_zone2_ocean_pearl(u2: np.ndarray, yv: np.ndarray):
    """Silky luminous cream-white pearl with delicate rose-lavender & ice-aqua nacre shimmer."""
    # Sphere-like wrapped highlight (clean on spherical beads!)
    hi_top = np.exp(-(((yv - 0.28) / 0.16) ** 2)) * (0.70 + 0.30 * np.cos((u2 - 0.38) * 2.0 * math.pi))
    rim_cool = np.exp(-(((yv - 0.78) / 0.18) ** 2))
    nacre_rose = np.exp(-(((yv - 0.52) / 0.20) ** 2)) * (0.5 + 0.5 * np.sin(u2 * 2.0 * math.pi))

    r = np.clip(0.955 + 0.045 * hi_top - 0.085 * rim_cool + 0.025 * nacre_rose, 0.0, 1.0)
    g = np.clip(0.952 + 0.048 * hi_top - 0.045 * rim_cool + 0.006 * nacre_rose, 0.0, 1.0)
    b = np.clip(0.975 + 0.025 * hi_top + 0.015 * rim_cool + 0.012 * nacre_rose, 0.0, 1.0)

    # Crisp anime pinpoint glossy pearl highlight
    spot = np.exp(-((((u2 - 0.36) / 0.16) ** 2) + (((yv - 0.24) / 0.09) ** 2)))
    r, g, b = blend_rgb(r, g, b, 1.00, 1.00, 1.00, spot * 0.85)
    return r, g, b


# ---------------------------------------------------------------------------
# Zone 3 [0.955..1.000]: Faceted DeepSeek Ice-Sapphire Crystal Gem
# ---------------------------------------------------------------------------
def render_zone3_ice_sapphire_gem(u3: np.ndarray, yv: np.ndarray):
    dx = (u3 - 0.50) * 2.0
    dy = (yv - 0.50) * 2.0
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    rim_depth = smoothstep(0.30, 1.05, rad)
    r = 0.15 - 0.11 * rim_depth
    g = 0.68 - 0.42 * rim_depth
    b = 1.00 - 0.15 * rim_depth

    crown_facets = 0.5 + 0.5 * np.cos(8.0 * ang - 0.55)
    pavilion_facets = 0.5 + 0.5 * np.cos(16.0 * ang + 0.25)

    table_r = 0.50 + 0.032 * np.cos(8.0 * ang)
    in_table = 1.0 - smoothstep(table_r - 0.04, table_r + 0.04, rad)
    in_crown = smoothstep(table_r - 0.03, table_r + 0.05, rad) * (1.0 - smoothstep(0.88, 1.05, rad))
    table_bevel = np.exp(-(((rad - table_r) / 0.038) ** 2))
    outer_bevel = np.exp(-(((rad - 0.84) / 0.045) ** 2))

    facet_light = in_crown * ((crown_facets - 0.45) * 0.22 + (pavilion_facets - 0.5) * 0.09)
    facet_light += in_table * (0.07 - 0.09 * dy + 0.05 * (crown_facets - 0.5))
    r = np.clip(r + facet_light * 0.85 + table_bevel * 0.18 + outer_bevel * 0.09, 0.0, 1.0)
    g = np.clip(g + facet_light * 0.95 + table_bevel * 0.22 + outer_bevel * 0.12, 0.0, 1.0)
    b = np.clip(b + facet_light * 0.35 + table_bevel * 0.09, 0.0, 1.0)

    caustic_arc = (
        np.exp(-(((rad - 0.54) / 0.22) ** 2))
        * smoothstep(-0.05, 0.55, dy)
        * (1.0 - smoothstep(0.85, 1.05, rad))
    )
    caustic_pool = np.exp(-(((dx - 0.05) / 0.52) ** 2 + ((dy - 0.42) / 0.30) ** 2))
    caustic = np.clip(0.58 * caustic_arc + 0.68 * caustic_pool, 0.0, 1.0)
    r = np.clip(r + caustic * 0.40, 0.0, 1.0)
    g = np.clip(g + caustic * 0.30, 0.0, 1.0)
    b = np.clip(b + caustic * 0.06, 0.0, 1.0)

    sdx = dx + 0.28
    sdy = dy + 0.42
    spec_halo = np.exp(-((sdx / 0.34) ** 2 + (sdy / 0.22) ** 2))
    spec_oval = 1.0 - smoothstep(0.14, 0.26, np.sqrt((sdx / 1.10) ** 2 + (sdy / 0.68) ** 2))
    pin2 = np.exp(-(((dx - 0.28) / 0.14) ** 2 + ((dy + 0.22) / 0.09) ** 2))
    pin3 = np.exp(-(((dx - 0.16) / 0.20) ** 2 + ((dy - 0.46) / 0.09) ** 2))

    sparkle = np.clip(0.68 * spec_halo + 0.98 * spec_oval + 0.65 * pin2 + 0.42 * pin3, 0.0, 1.0)
    r, g, b = blend_rgb(r, g, b, 1.00, 1.00, 1.00, sparkle)
    return r, g, b


# ---------------------------------------------------------------------------
# Master 8K -> 2K Atlas Builder
# ---------------------------------------------------------------------------
def build_whale_tail_atlas() -> Path:
    W, H = 8192, 4096
    x_z1 = int(round(0.820 * W))  # 6717
    x_z2 = int(round(0.915 * W))  # 7496
    x_z3 = int(round(0.955 * W))  # 7823

    img_u8 = np.zeros((H, W, 3), dtype=np.uint8)

    render_zone0_whale_tail_to_buffer(img_u8, x_z1, H)
    composite_gold_filigree_and_stars_on_zone0(img_u8, x_z1, H)
    print(f"Rendered Zone 0 Whale Tail & Fluke: U=[0.000, 0.820] -> 8K cols [0, {x_z1})")

    yv = ((np.arange(H, dtype=np.float32) + 0.5) / H)[:, None]

    # Zone 1 [0.820..0.915]: Brushed Couture Champagne-Gold Metal
    w1 = x_z2 - x_z1
    u1 = ((np.arange(w1, dtype=np.float32) + 0.5) / w1)[None, :]
    r1, g1, b1 = render_zone1_champagne_gold(u1, yv)
    img_u8[:, x_z1:x_z2, 0] = np.clip(np.rint(r1 * 255.0), 0, 255).astype(np.uint8)
    img_u8[:, x_z1:x_z2, 1] = np.clip(np.rint(g1 * 255.0), 0, 255).astype(np.uint8)
    img_u8[:, x_z1:x_z2, 2] = np.clip(np.rint(b1 * 255.0), 0, 255).astype(np.uint8)
    del r1, g1, b1
    print(f"Rendered Zone 1 Champagne-Gold Metal: U=[0.820, 0.915] -> 8K cols [{x_z1}, {x_z2})")

    # Zone 2 [0.915..0.955]: Lustrous Iridescent Ocean-Pearl
    w2 = x_z3 - x_z2
    u2 = ((np.arange(w2, dtype=np.float32) + 0.5) / w2)[None, :]
    r2, g2, b2 = render_zone2_ocean_pearl(u2, yv)
    img_u8[:, x_z2:x_z3, 0] = np.clip(np.rint(r2 * 255.0), 0, 255).astype(np.uint8)
    img_u8[:, x_z2:x_z3, 1] = np.clip(np.rint(g2 * 255.0), 0, 255).astype(np.uint8)
    img_u8[:, x_z2:x_z3, 2] = np.clip(np.rint(b2 * 255.0), 0, 255).astype(np.uint8)
    del r2, g2, b2
    print(f"Rendered Zone 2 Iridescent Ocean-Pearl: U=[0.915, 0.955] -> 8K cols [{x_z2}, {x_z3})")

    # Zone 3 [0.955..1.000]: Faceted Ice-Sapphire Crystal Gem
    w3 = W - x_z3
    u3 = ((np.arange(w3, dtype=np.float32) + 0.5) / w3)[None, :]
    r3, g3, b3 = render_zone3_ice_sapphire_gem(u3, yv)
    img_u8[:, x_z3:W, 0] = np.clip(np.rint(r3 * 255.0), 0, 255).astype(np.uint8)
    img_u8[:, x_z3:W, 1] = np.clip(np.rint(g3 * 255.0), 0, 255).astype(np.uint8)
    img_u8[:, x_z3:W, 2] = np.clip(np.rint(b3 * 255.0), 0, 255).astype(np.uint8)
    del r3, g3, b3
    print(f"Rendered Zone 3 Ice-Sapphire Gem: U=[0.955, 1.000] -> 8K cols [{x_z3}, {W})")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    img_8k = Image.fromarray(img_u8, mode="RGB")
    del img_u8
    img_2k = img_8k.resize((2048, 1024), Image.Resampling.LANCZOS)
    del img_8k
    gc.collect()

    img_2k.save(OUT_PATH, optimize=True)
    raw = OUT_PATH.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    print(f"Saved 8K->2K whale tail atlas: {OUT_PATH}")
    print(f"Size: {len(raw):,} B | Resolution: {img_2k.size} | SHA-256: {sha[:16]} ({sha})")
    return OUT_PATH


if __name__ == "__main__":
    build_whale_tail_atlas()
