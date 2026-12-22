# Couture Procedural VRM Swarm Pipeline · 高定二次元程序化 VRM 蜂群管线

**3-View Concept Anchor × Parallel Multi-Agent Swarm × 8K→2K Procedural Couture × Native VRM 1.0 (`Body12 v3-Pro`)**

一套经过真实角色完整跑通并视觉验收的 **高定二次元 3D 角色程序化生产管线**：基于本仓库的 [`Body12_v3_pro.vrm`](../body12/v3_pro/README.md)（CC0-1.0），以 **三视图参考 + 4 块放大裁切** 为唯一视觉北极星，用 **零冲突写域的并行多子代理蜂群** 拆解贴图、紧身层、飘逸布料、英雄配饰与 8K UV 皮肤烘焙，最终输出 **可编辑 `.blend` + 原生自包含 VRM 1.0（MToon 1.0 + `VRMC_springBone` + 31/31 线性表情）**。

> **Looking for the plug-and-play Agent Skill?** Install [`skills/couture-procedural-vrm/SKILL.md`](../skills/couture-procedural-vrm/SKILL.md).  
> **Looking for the full engineering specification?** Read [`PIPELINE.md`](PIPELINE.md).  
> **Want to inspect the finished VRM 1.0 showcase model?** Download `DeepSeek_v3pro_Couture_Maid_v0.4.0.vrm` (`43.55 MB`) from **[GitHub Release v0.4.0](https://github.com/mohammadatiq472-source/charakuru-character-tools/releases/tag/v0.4.0)**.

---

## Visual Progression · 全流程视觉验收实拍

### 1. North Star 3-View Concept Anchor · 三视图视觉锚点
All garment sculptors, texture artists, and hero-accessory subagents build against one aligned Front / Side 90° / Back turnaround + 4 detail crops (`bodice`, `skirt/apron`, `side/heels`, `back/bow`).

![3-View Concept North Star](showcase/01_3view_concept_north_star.jpg)

### 2. Step 1 — 8K→2K Lace OTK Stockings & 8.6 cm Unified-Manifold Stiletto Heels
Native `Body12_v3_Pro` (`Highheels = 1.35`, `0` flipped triangles, `+7.05 cm` lift) paired with a single-manifold 80-point almond-toe Mary-Jane stiletto (zero toe slit, zero heel-cup poke) and `8192×4096 → 2048×1024` Venetian lace stockings.

![Step 1 Socks and Heels](showcase/02_step1_8k_socks_86mm_baroque_heels.jpg)

### 3. Step 2 — Tucked Neck + Open-Décolletage Sweetheart Bustier & Puff Sleeves
Side-profile neck tuck (`-17 mm Y / -8 mm Z / -4% radial`) + tight native-weight bustier/corset (`+0.8–2.6 mm`) + 3D back gold criss-cross lacing + off-shoulder sheer puff sleeves.

![Step 2 Bodice and Sleeves](showcase/03_step2_bodice_tucked_neck.jpg)

### 4. Dedicated Hero Accessory Subagent — AAA Coons-Patch Crescent Whale Tail (6-View QA)
Isolated specialist subagent iterated 3 rounds on a single watertight quad manifold (`6,585` verts / `6,826` polys, `0` non-manifold edges) with gold filigree cuffs, pearl catenary chains, ice-sapphire cabochon, and 5-bone `cel_whale_tail` SpringBone rig.

![AAA Whale Tail 6-View Sculpt](showcase/04_aaa_whale_tail_6view_sculpt.jpg)

### 5. Step 3.6 Final — 10-View Three.js MToon 1.0 Showcase Board
10 broad romantic folds + multi-harmonic breeze skirt (`Z = 0.706 m`), scalloped Venetian lace petticoat (`Z = 0.684 m`), Victorian embroidered whale apron, 8K→2K Voronoi-dilated UV anime body skin in lockstep with Head MToon 1.0, `+3.5%` Head+Hair proportion balance, and `walk / wave / turn` SpringBone dynamics.

![Final 10-View MToon Showcase](showcase/05_final_10view_mtoon_couture_maid.jpg)

---

## Verified Showcase Metrics (`v0.4.0` Reference Build)

| Metric | Verified Value |
| --- | --- |
| Base Chassis | [`Body12_v3_pro.vrm`](../body12/v3_pro/Body12_v3_pro.vrm) (`CC0-1.0`) |
| Final Native VRM 1.0 Size | `43,552,752 B` (`41.54 MiB`), SHA-256 `eae04a3428dc00e3244730c258c5b33d3269e776f4201e8064092acd925fb79b` |
| Meshes / MToon 1.0 Materials | `16` meshes / `21` MToon 1.0 materials |
| Total Rig Joints (`skin[0]`) | `91` bones (`62` Body12 + `24` `cel_skirt_*` + `5` `cel_whale_tail_*`), `max_skirt_bone_world_pos_err_mm = 0.0` |
| `VRMC_springBone` Physics | `18` spring chains (`2` Breast + `7` Hair + `8` Skirt + `1` Whale Tail) · `16` colliders · `4` collider groups |
| `VRMC_node_constraint` | `6 / 6` Twist constraints preserved |
| Forbidden Leg Weight Leaks on Flared Cloth | `0` vertices across skirt, petticoat, apron, back bow, whale tail & ornaments |
| Facial Expressions Audit | `31 / 31` preset + custom expressions finite & linear (`maxLinearError = 0`) |
| Procedural Texture Resolution | `8192×4096 → 2048×1024` (garments & tail) · `8192×8192 → 2048×2048` banded Voronoi UV bake (body skin) |

---

## Directory Contents · 目录结构

```text
couture-pipeline/
├── README.md                  # This overview & visual progression showcase
├── PIPELINE.md                # Full technical playbook (UV atlases, MToon lockstep, SpringBone math, Swarm contract)
├── showcase/                  # 5 lightweight JPG verification boards (01..05)
├── specs/                     # Reference physics/collider JSON contracts (skirt + whale tail)
└── scripts/                   # 14 path-sanitized, env-configurable pipeline scripts
    ├── generate_step1_textures_8k.py      # 8K->2K OTK lace stockings & baroque heel atlas
    ├── build_step1_socks_heels_blend.py   # Step 1 Blender builder (Highheels=1.35 + unified 80-pt manifold heels)
    ├── merge_step1_vrm.py                 # Step 1 VRM 1.0 binary merger (+7.05cm ground lift)
    ├── generate_step2_textures_8k.py      # 8K->2K 6-zone bodice/corset/sleeve atlas
    ├── build_step2_bodice_blend.py        # Step 2 Blender builder (neck tuck + sweetheart bustier + puff sleeves)
    ├── merge_step2_vrm.py                 # Step 2 VRM 1.0 binary merger
    ├── generate_step3_textures_8k.py      # 8K->2K skirt filigree + embroidered whale apron atlas
    ├── generate_body_skin_8k.py           # 8K->2K banded barycentric UV skin baker + 96px Voronoi dilation
    ├── generate_whale_tail_8k.py          # 8K->2K dorsal/ventral whale tail & gold/pearl/sapphire atlas
    ├── build_whale_tail_asset.py          # AAA Coons-patch watertight crescent whale tail + 5-bone rig
    ├── build_step3_skirt_blend.py         # Step 3 Blender builder (10-fold breeze skirt + petticoat + apron + bow + tail)
    ├── merge_step3_vrm.py                 # Step 3 VRM 1.0 binary merger (91 bones, 18 springs, porcelain MToon lockstep)
    ├── capture_step3_board.cjs            # Playwright + Three.js @pixiv/three-vrm 10-view MToon capture
    └── compose_step3_board.py             # 5x2 labeled inspection contact-sheet composer
```

---

## Quick Start · 快速复现

All 14 scripts are decoupled from any machine-specific directory via the `COUTURE_WS` environment variable (defaults to current directory `.`).

### Prerequisites
- **Blender 4.2+ / 5.x** (`blender -b --python-exit-code 1 -P ...`)
- **Python 3.11+** with `numpy`, `Pillow`, `opencv-python` (for `generate_body_skin_8k.py` Voronoi dilation)
- **Node.js 22+** with `playwright` and any static host serving `three`, `GLTFLoader.js`, and `@pixiv/three-vrm` (`VIEWER_ORIGIN`, default `http://127.0.0.1:8766`)

### Workspace Layout Expected by the Scripts

```text
$COUTURE_WS/
├── vendor/Body12_v3_pro.vrm               # Copy from ../body12/v3_pro/Body12_v3_pro.vrm
├── output/master_nude_head.{blend,vrm}    # Your Stage 1 Body12 v3-Pro + Head master
└── step3_skirt_final/skirt_design_spec.json  # Copy from specs/skirt_design_spec.json
```

### Run End-to-End (PowerShell / Bash)

```bash
export COUTURE_WS=/path/to/your/character-workspace
mkdir -p "$COUTURE_WS/step3_skirt_final"
cp couture-pipeline/specs/skirt_design_spec.json "$COUTURE_WS/step3_skirt_final/"

# Step 1: 8K->2K stockings + 8.6 cm unified-manifold heels
python couture-pipeline/scripts/generate_step1_textures_8k.py
blender -b --python-exit-code 1 -P couture-pipeline/scripts/build_step1_socks_heels_blend.py
python couture-pipeline/scripts/merge_step1_vrm.py

# Step 2: Neck tuck + sweetheart bustier + back lacing + puff sleeves
python couture-pipeline/scripts/generate_step2_textures_8k.py
blender -b --python-exit-code 1 -P couture-pipeline/scripts/build_step2_bodice_blend.py
python couture-pipeline/scripts/merge_step2_vrm.py

# Step 3: 8K->2K skirt/apron/tail/skin + romantic gown skirt + AAA whale tail + 18-SpringBone VRM 1.0
python couture-pipeline/scripts/generate_step3_textures_8k.py
python couture-pipeline/scripts/generate_whale_tail_8k.py
python couture-pipeline/scripts/generate_body_skin_8k.py
blender -b --python-exit-code 1 -P couture-pipeline/scripts/build_step3_skirt_blend.py
python couture-pipeline/scripts/merge_step3_vrm.py

# Visual QA Gate: 10-view Three.js MToon 1.0 verification board
VIEWER_ORIGIN=http://127.0.0.1:8766 node couture-pipeline/scripts/capture_step3_board.cjs
python couture-pipeline/scripts/compose_step3_board.py
```

---

## License & Attribution · 许可与致谢

- Pipeline code, skill, and documentation are released under this repository's [MITNC-1.0](../LICENSE) license.
- Base body chassis **[Body12 v3-Pro](../body12/v3_pro/README.md)** is built from **SiroinoSotai** (`CC0-1.0`).
- Runtime VRM 1.0 rendering & MToon 1.0 validation use **Three.js** and **@pixiv/three-vrm** (`MIT`).
