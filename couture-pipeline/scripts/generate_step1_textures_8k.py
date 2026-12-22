"""Generate 8K-supersampled (8192x4096) procedural couture anime textures downsampled via
Lanczos to crisp 2K (2048x1024) runtime PNGs for Step 1 v2:
  1. Pure-white OTK stockings: double-tier Venetian scalloped floral lace + ice-blue satin band + fine silver-gold thread
  2. Ornate midnight-navy Mary-Jane stiletto atlas (6 clean UV zones):
       [0.00..0.46]: Deep midnight-navy glossy patent & subtle tonal damask brocade + champagne-gold baroque filigree collar trim
       [0.46..0.58]: Soft blush-cream quilted leather insole
       [0.58..0.70]: Obsidian outsole & royal-sapphire sculpted arch shank
       [0.70..0.82]: Warm brushed champagne-gold filigree metal (buckle, piping, stiletto collar ring, clasp)
       [0.82..0.94]: Royal DeepSeek sapphire satin ribbon with crisp champagne-gold edge trim
       [0.94..1.00]: Faceted ice-sapphire crystal gem (vamp brooch & buckle cabochon)
"""
import os
import math
import numpy as np
from pathlib import Path
from PIL import Image

WS = Path(os.environ.get("COUTURE_WS", ".")).resolve()
OUT_DIR = WS / "step1_legs_heels" / "textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def build_otk_sock_texture():
    W, H = 8192, 4096
    y_norm = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]  # 0=top cuff (V=1), 1=toe (V=0)
    x_norm = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]

    # Silky pure-white anime stocking with subtle vertical sheen & micro-rib
    rib = 0.006 * np.sin(x_norm * 2.0 * math.pi * 240.0)
    foot_density = np.clip((y_norm - 0.80) / 0.20, 0.0, 1.0)
    r = np.full((H, W), 0.994, dtype=np.float32) - 0.014 * foot_density + rib
    g = np.full((H, W), 0.994, dtype=np.float32) - 0.015 * foot_density + rib
    b = np.full((H, W), 1.000, dtype=np.float32) - 0.007 * foot_density + rib

    # 1) Ice-sapphire satin ribbon accent band (y_norm in [0.062, 0.075])
    band_m = (y_norm >= 0.062) & (y_norm <= 0.075)
    band_sheen = 0.05 * np.sin(((y_norm - 0.062) / 0.013) * math.pi)
    r = np.where(band_m, 0.80 + band_sheen, r)
    g = np.where(band_m, 0.89 + band_sheen, g)
    b = np.where(band_m, 0.99, b)

    # Fine champagne-gold metallic stitch borders hugging the ribbon band
    gold_stitch = (np.abs(y_norm - 0.0605) < 0.0011) | (np.abs(y_norm - 0.0765) < 0.0011)
    r = np.where(gold_stitch, 0.91, r)
    g = np.where(gold_stitch, 0.83, g)
    b = np.where(gold_stitch, 0.62, b)

    # 2) Double-tier Venetian floral scalloped lace (y_norm in [0.004, 0.059])
    n_rep = 32.0
    u_rep = (x_norm * n_rep) % 1.0
    arch1 = 0.011 + 0.008 * np.sin(u_rep * math.pi)
    arch2 = 0.044 + 0.009 * np.sin(((x_norm * n_rep + 0.5) % 1.0) * math.pi)
    lace_zone = (y_norm >= 0.004) & (y_norm <= 0.058)

    # Main floral eyelet rings + 4-petal mini lace buds
    dx = (u_rep - 0.5) * 2.0
    dy = (y_norm - 0.030) / 0.015
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    petal_r = 0.42 + 0.10 * np.cos(4.0 * ang)
    eyelet = lace_zone & (rad < petal_r) & (rad > petal_r - 0.14)
    inner_dot = lace_zone & (rad < 0.13)
    scallop_rim = lace_zone & ((np.abs(y_norm - arch1) < 0.0028) | (np.abs(y_norm - arch2) < 0.0024))
    # Subtle lattice mesh dots between scallops
    mesh_dot = lace_zone & (np.sin(x_norm * 2.0 * math.pi * 128.0) > 0.72) & (np.sin(y_norm * 2.0 * math.pi * 80.0) > 0.72)

    r = np.where(eyelet | scallop_rim, 0.88, r)
    g = np.where(eyelet | scallop_rim, 0.90, g)
    b = np.where(eyelet | scallop_rim, 0.97, b)
    r = np.where(mesh_dot & ~(eyelet | scallop_rim), 0.93, r)
    g = np.where(mesh_dot & ~(eyelet | scallop_rim), 0.94, g)
    b = np.where(mesh_dot & ~(eyelet | scallop_rim), 0.99, b)
    r = np.where(inner_dot, 0.96, r)
    g = np.where(inner_dot, 0.97, g)
    b = np.where(inner_dot, 1.00, b)

    # Soft elastic gather lines under ribbon
    gather_zone = (y_norm >= 0.079) & (y_norm <= 0.098)
    g_wave = 0.016 * np.sin(x_norm * 2.0 * math.pi * 64.0) * np.sin(((y_norm - 0.079) / 0.019) * math.pi)
    r = np.where(gather_zone, r - g_wave, r)
    g = np.where(gather_zone, g - g_wave * 0.88, g)
    b = np.where(gather_zone, b - g_wave * 0.45, b)

    rgb8 = np.clip(np.stack([r, g, b], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    img_2k = Image.fromarray(rgb8, mode="RGB").resize((2048, 1024), Image.Resampling.LANCZOS)
    out_p = OUT_DIR / "sock_otk_basecolor_2k.png"
    img_2k.save(out_p, optimize=True)
    print(f"Saved 8K->2K OTK sock texture: {out_p} ({out_p.stat().st_size:,} B)")


def build_maryjane_heel_atlas():
    # 8192 x 4096 -> Lanczos 2048 x 1024
    W, H = 8192, 4096
    yv = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]  # 0=top(V=1, collar rim), 1=bottom(V=0, sole edge)
    xu = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]

    # ------------------------------------------------------------------
    # Zone 0 [0.00..0.46]: Couture Midnight-Navy Patent & Tonal Damask Brocade
    #                      + Baroque Champagne-Gold Filigree Trim & Pearl Dots
    # ------------------------------------------------------------------
    z0 = xu < 0.46
    u0 = np.clip(xu / 0.46, 0.0, 1.0)  # normalized [0..1] around entire shoe perimeter

    # Subtle glossy patent leather reflection curves
    gloss = 0.095 * np.exp(-((yv - 0.42) / 0.16) ** 2) + 0.045 * np.exp(-((yv - 0.78) / 0.11) ** 2)

    # Tonal damask / rococo floral brocade pattern woven delicately into the midnight-navy body (yv in [0.16..0.90])
    # Uses smooth 2D trigonometric fleur-de-lis / diamond filigree lattice so it tiles seamlessly at u0=0..1!
    t_u = u0 * 2.0 * math.pi * 24.0
    t_v = yv * 2.0 * math.pi * 10.0
    diamond_vine = np.abs(np.sin(t_u * 0.5) * np.cos(t_v * 0.5))
    vine_line = np.exp(-((diamond_vine - 0.50) / 0.065) ** 2)
    # Tiny 4-point star-flower at each diamond center
    star_u = (u0 * 24.0) % 1.0 - 0.5
    star_v = (yv * 10.0) % 1.0 - 0.5
    sr = np.sqrt(star_u * star_u + star_v * star_v)
    sa = np.arctan2(star_v, star_u)
    star_shape = np.exp(-((sr / (0.15 + 0.07 * np.cos(4.0 * sa))) ** 4))
    brocade_mask = (yv > 0.16) & (yv < 0.90)
    brocade = np.where(brocade_mask, np.clip(0.55 * vine_line + 0.85 * star_shape, 0.0, 1.0), 0.0)

    r0 = 0.075 + gloss * 0.85 + brocade * 0.055
    g0 = 0.108 + gloss * 1.10 + brocade * 0.088
    b0 = 0.238 + gloss * 1.65 + brocade * 0.165

    # Fine golden damask hairline accent on the strongest star centers (gives rich couture sparkle!)
    gold_spark = brocade_mask & (star_shape > 0.86)
    r0 = np.where(gold_spark, r0 * 0.45 + 0.55 * 0.88, r0)
    g0 = np.where(gold_spark, g0 * 0.45 + 0.55 * 0.74, g0)
    b0 = np.where(gold_spark, b0 * 0.45 + 0.55 * 0.38, b0)

    # Top collar ornate border (yv in [0.00..0.15]):
    #   - Crisp white-ivory delicate picot scallop right at rim (yv < 0.032)
    #   - Champagne-gold continuous filigree trim line (yv in [0.032..0.052])
    #   - Baroque gold wave scroll + pearl micro-dots (yv in [0.055..0.135])
    u_scroll = u0 * 2.0 * math.pi * 36.0
    picot_curve = 0.022 + 0.008 * np.abs(np.sin(u_scroll * 0.5))
    in_picot = yv < picot_curve
    gold_band = (yv >= picot_curve) & (yv < picot_curve + 0.015)

    # Swirling gold baroque wave under collar band
    wave1 = 0.086 + 0.024 * np.sin(u_scroll)
    wave2 = 0.086 - 0.024 * np.sin(u_scroll)
    in_scroll = (yv > 0.048) & (yv < 0.132) & ((np.abs(yv - wave1) < 0.0052) | (np.abs(yv - wave2) < 0.0052))

    # Crisp luminous pearl micro-studs centered inside each baroque scroll arch!
    pu = ((u0 * 36.0 + 0.25) % 0.5) - 0.25
    pv = (yv - 0.086) * 4.5
    prad = np.sqrt((pu * 2.2) ** 2 + pv ** 2)
    in_pearl = prad < 0.095
    pearl_hi = prad < 0.045

    # Fine champagne-gold welt pinstripe along very bottom sole junction (yv in [0.915..0.945])
    gold_welt = (yv >= 0.918) & (yv <= 0.942)
    # Fine gold embroidery stitch line just above welt
    welt_dots = (np.abs(yv - 0.896) < 0.0045) & (np.sin(u0 * 2.0 * math.pi * 120.0) > 0.2)

    gold_r, gold_g, gold_b = 0.94, 0.79, 0.42
    r0 = np.where(gold_band | in_scroll | gold_welt | welt_dots, gold_r, r0)
    g0 = np.where(gold_band | in_scroll | gold_welt | welt_dots, gold_g, g0)
    b0 = np.where(gold_band | in_scroll | gold_welt | welt_dots, gold_b, b0)

    r0 = np.where(in_picot, 0.98, r0)
    g0 = np.where(in_picot, 0.985, g0)
    b0 = np.where(in_picot, 1.00, b0)

    r0 = np.where(in_pearl, np.where(pearl_hi, 1.00, 0.93), r0)
    g0 = np.where(in_pearl, np.where(pearl_hi, 0.99, 0.94), g0)
    b0 = np.where(in_pearl, np.where(pearl_hi, 1.00, 0.98), b0)

    # ------------------------------------------------------------------
    # Zone 1 [0.46..0.58]: Quilted Blush-Cream Leather Insole
    # ------------------------------------------------------------------
    z1 = (xu >= 0.46) & (xu < 0.58)
    u1 = (xu - 0.46) / 0.12
    quilt = (np.abs(np.sin((u1 * 8.0 + yv * 14.0) * math.pi)) < 0.05) | (np.abs(np.sin((u1 * 8.0 - yv * 14.0) * math.pi)) < 0.05)
    r1 = np.where(quilt, 0.89, 0.96 - 0.03 * yv)
    g1 = np.where(quilt, 0.81, 0.89 - 0.03 * yv)
    b1 = np.where(quilt, 0.78, 0.86 - 0.02 * yv)

    # ------------------------------------------------------------------
    # Zone 2 [0.58..0.70]: Matte Obsidian Outsole + Sapphire Arch Accent
    # ------------------------------------------------------------------
    z2 = (xu >= 0.58) & (xu < 0.70)
    arch_glow = 0.04 * np.exp(-((yv - 0.52) / 0.18) ** 2)
    r2 = 0.055 + arch_glow * 0.4
    g2 = 0.065 + arch_glow * 0.9
    b2 = 0.110 + arch_glow * 2.2

    # ------------------------------------------------------------------
    # Zone 3 [0.70..0.82]: Brushed Champagne-Gold Filigree Metal
    # ------------------------------------------------------------------
    z3 = (xu >= 0.70) & (xu < 0.82)
    mg = 0.18 * np.exp(-((yv - 0.28) / 0.15) ** 2) - 0.11 * np.exp(-((yv - 0.78) / 0.18) ** 2)
    r3 = 0.94 + mg * 0.55
    g3 = 0.79 + mg * 0.58
    b3 = 0.39 + mg * 0.42

    # ------------------------------------------------------------------
    # Zone 4 [0.82..0.94]: Royal DeepSeek Sapphire Satin Ribbon + Gold Border Trim
    # ------------------------------------------------------------------
    z4 = (xu >= 0.82) & (xu < 0.94)
    sg = 0.18 * np.exp(-((yv - 0.44) / 0.17) ** 2) - 0.05 * np.sin(yv * math.pi * 6.0)
    rib_gold = (yv < 0.075) | (yv > 0.925)
    # Subtle woven diagonal silk shimmer
    u4 = (xu - 0.82) / 0.12
    silk_pat = 0.025 * np.sin((u4 * 18.0 + yv * 10.0) * 2.0 * math.pi)
    r4 = np.where(rib_gold, 0.94, 0.15 + sg * 0.75 + silk_pat)
    g4 = np.where(rib_gold, 0.80, 0.43 + sg * 1.05 + silk_pat)
    b4 = np.where(rib_gold, 0.42, 0.89 + sg * 0.85 + silk_pat)

    # ------------------------------------------------------------------
    # Zone 5 [0.94..1.00]: Faceted DeepSeek Ice-Sapphire Crystal Gem
    # ------------------------------------------------------------------
    u5 = (xu - 0.94) / 0.06
    facet = 0.28 * np.exp(-(((u5 - 0.35) / 0.22) ** 2 + ((yv - 0.30) / 0.22) ** 2))
    r5 = 0.30 + facet * 2.2
    g5 = 0.76 + facet * 0.9
    b5 = 1.00 * np.ones_like(yv)

    img = np.zeros((H, W, 3), dtype=np.float32)
    img[:, :, 0] = np.where(z0, r0, np.where(z1, r1, np.where(z2, r2, np.where(z3, r3, np.where(z4, r4, r5)))))
    img[:, :, 1] = np.where(z0, g0, np.where(z1, g1, np.where(z2, g2, np.where(z3, g3, np.where(z4, g4, g5)))))
    img[:, :, 2] = np.where(z0, b0, np.where(z1, b1, np.where(z2, b2, np.where(z3, b3, np.where(z4, b4, b5)))))

    rgb8 = np.clip(img * 255.0, 0, 255).astype(np.uint8)
    img_2k = Image.fromarray(rgb8, mode="RGB").resize((2048, 1024), Image.Resampling.LANCZOS)
    out_p = OUT_DIR / "heels_navy_basecolor_2k.png"
    img_2k.save(out_p, optimize=True)
    print(f"Saved 8K->2K ornate Mary-Jane stiletto atlas: {out_p} ({out_p.stat().st_size:,} B)")


if __name__ == "__main__":
    build_otk_sock_texture()
    build_maryjane_heel_atlas()
