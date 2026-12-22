// F02 v2.2 Three.js MToon 1.0 Anime Skin Material Suite (`skin_material_v2_2.mjs`)
// Calibrated against `@pixiv/three-vrm-materials-mtoon` exact GLSL equations:
//   - shadingShift = shadingShiftFactor + tex.r * shadingShiftTextureScale
//     (strictly additive! Since our map is centered at 0.50, use
//      shadingShiftFactor = -0.5 * shadingShiftTextureScale - 0.03 for studio_aces)
//   - Use LIGHTING_PROFILES to adapt albedoScale, toony, shift, matcap, and rim across host renderers.

const MASTER_BASE_HEX = '#F7D9C6'  // healthy, directly-usable anime skin tone
const MASTER_SHADE_HEX = '#DF9F91' // clean translucent warm rose-peach shade base

export const SKIN_PRESETS = {
  ivory_peach:    { label: '自然暖桃肌 (默认)',   headSkinHex: '#F7D9C6', shadeHex: '#DF9F91', matcapGain: 0.18, rimColor: '#FFE1CE' },
  deepseek_soft:  { label: 'DeepSeek 娘柔白偏粉', headSkinHex: '#F6DFD8', shadeHex: '#D9A0A4', matcapGain: 0.18, rimColor: '#FFE0DD' },
  fair_porcelain: { label: '白皙透亮瓷肌',       headSkinHex: '#FBE7DE', shadeHex: '#E3AFAD', matcapGain: 0.18, rimColor: '#FFEAE6' },
  warm_cream:     { label: '柔暖奶油杏肌',       headSkinHex: '#F0C9B0', shadeHex: '#D18F7D', matcapGain: 0.18, rimColor: '#FFD3B2' },
  sunlit_wheat:   { label: '健康暖蜜小麦肌',     headSkinHex: '#DCA885', shadeHex: '#B67764', matcapGain: 0.18, rimColor: '#FFC9A2' },
}

export const LIGHTING_PROFILES = {
  studio_aces: {
    albedoScale: 1.0,
    toony: 0.56,
    shiftScale: 0.24,
    shiftFactor: -0.15,
    matcapGain: 0.18,
    rimMix: 0.85,
  },
  charakuru_stage: {
    albedoScale: 0.66,
    toony: 0.90,
    shiftScale: 0.16,
    shiftFactor: -0.02,
    matcapGain: 0.0,
    rimMix: 0.0,
  },
  jolt_room: {
    albedoScale: 0.72,
    toony: 0.78,
    shiftScale: 0.22,
    shiftFactor: -0.12,
    matcapGain: 0.10,
    rimMix: 0.35,
  },
  world_day: {
    albedoScale: 0.82,
    toony: 0.68,
    shiftScale: 0.24,
    shiftFactor: -0.14,
    matcapGain: 0.12,
    rimMix: 0.50,
  },
}

const MAX_TINT_CHANNEL = 2.20

function loadTex(THREE, loader, url, isColor = true) {
  let resolveReady
  let rejectReady
  const ready = new Promise((res, rej) => {
    resolveReady = res
    rejectReady = rej
  })
  const tex = loader.load(
    url,
    () => resolveReady(),
    undefined,
    err => rejectReady(err instanceof Error ? err : new Error(`Failed to load texture: ${url}`))
  )
  tex.flipY = false // glTF TEXCOORD_0 uses top-left V=0 origin
  tex.wrapS = THREE.ClampToEdgeWrapping
  tex.wrapT = THREE.ClampToEdgeWrapping
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace
  tex.anisotropy = 4
  tex.needsUpdate = true
  return { tex, ready }
}

function computeLinearTintRatio(THREE, targetHex, masterHex) {
  const tgt = new THREE.Color(targetHex)
  const mst = new THREE.Color(masterHex)
  let r = tgt.r / Math.max(mst.r, 1e-4)
  let g = tgt.g / Math.max(mst.g, 1e-4)
  let b = tgt.b / Math.max(mst.b, 1e-4)
  const maxC = Math.max(r, g, b)
  if (maxC > MAX_TINT_CHANNEL) {
    const k = MAX_TINT_CHANNEL / maxC
    r *= k
    g *= k
    b *= k
  }
  return new THREE.Color(r, g, b)
}

function srgbChannelToLinear(c) {
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)
}

function hexToLinearRgb(hex) {
  const clean = String(hex).replace(/^#/, '')
  const full = clean.length === 3
    ? clean.split('').map(ch => ch + ch).join('')
    : clean.padEnd(6, '0').slice(0, 6)
  const n = parseInt(full, 16)
  return [
    srgbChannelToLinear(((n >> 16) & 0xff) / 255),
    srgbChannelToLinear(((n >> 8) & 0xff) / 255),
    srgbChannelToLinear((n & 0xff) / 255),
  ]
}

export function createBody12MToonSkin(THREE, MToonMaterial, textureLoader, texDirUrl = './textures', options = {}) {
  const baseUrl = texDirUrl.replace(/\/$/, '')
  const mapLoaded = loadTex(THREE, textureLoader, `${baseUrl}/body12_basecolor_1k.png`, true)
  const shadeLoaded = loadTex(THREE, textureLoader, `${baseUrl}/body12_shade_sss_512.png`, true)
  const shiftLoaded = loadTex(THREE, textureLoader, `${baseUrl}/body12_shading_shift_512.png`, false)
  const rimLoaded = loadTex(THREE, textureLoader, `${baseUrl}/body12_spec_rim_mask_1k.png`, false)
  const matcapLoaded = loadTex(THREE, textureLoader, `${baseUrl}/body12_matcap_silk_256.png`, true)

  const map = mapLoaded.tex
  const shadeMap = shadeLoaded.tex
  const shiftMap = shiftLoaded.tex
  const rimMask = rimLoaded.tex
  const matcapTex = matcapLoaded.tex
  matcapTex.flipY = false // MToon samples sphereUv.y = 0.5 - 0.5 * dot(y, normal) -> top row (V=0) is +Y highlight!

  let activeProfileName = (options.lightingProfile && LIGHTING_PROFILES[options.lightingProfile])
    ? options.lightingProfile
    : 'studio_aces'
  let activeProfile = LIGHTING_PROFILES[activeProfileName]

  const shiftScale = options.shadingShiftTextureScale ?? activeProfile.shiftScale
  const shiftFactor = options.shadingShiftFactor ?? activeProfile.shiftFactor

  const mat = new MToonMaterial({
    color: new THREE.Color(1, 1, 1),
    map,
    shadeColorFactor: new THREE.Color(1, 1, 1),
    shadeMultiplyTexture: shadeMap,
    shadingShiftFactor: shiftFactor,
    shadingShiftTexture: shiftMap,
    shadingShiftTextureScale: shiftScale,
    shadingToonyFactor: options.shadingToonyFactor ?? activeProfile.toony,
    giEqualizationFactor: options.giEqualizationFactor ?? 0.78,
    matcapTexture: matcapTex,
    matcapFactor: new THREE.Color(0.18, 0.18 * 0.88, 0.18 * 0.80),
    parametricRimColorFactor: new THREE.Color('#FFE1CE'),
    rimMultiplyTexture: rimMask,
    rimLightingMixFactor: options.rimLightingMixFactor ?? activeProfile.rimMix,
    parametricRimFresnelPowerFactor: options.parametricRimFresnelPowerFactor ?? 4.0,
    parametricRimLiftFactor: options.parametricRimLiftFactor ?? 0.0,
    normalMap: null, // Pure smooth anime skin (zero Y-inversion artifacts)
    transparent: false,
    depthWrite: true,
    side: THREE.FrontSide,
  })
  mat.name = 'Body12_MToon_v2_2'

  /**
   * 1-line skin tone + host lighting alignment API (no texture repainting needed!)
   * @param {object} cfg
   * @param {string} [cfg.preset] - key in SKIN_PRESETS
   * @param {string} [cfg.headSkinHex] - target character head base skin hex (e.g. '#F6DFD8')
   * @param {string} [cfg.shadeHex] - optional override warm shadow tint
   * @param {string} [cfg.lightingProfile] - key in LIGHTING_PROFILES
   * @param {number} [cfg.albedoScale] - optional override albedo scale
   * @param {number} [cfg.toony] - optional override shadingToonyFactor
   * @param {number} [cfg.shiftFactor] - optional override shadingShiftFactor
   * @param {number} [cfg.shiftScale] - optional override shadingShiftTextureScale
   * @param {number} [cfg.matcapGain] - silk sheen intensity (0..0.35)
   * @param {number} [cfg.rimMix] - optional override rimLightingMixFactor
   * @param {string} [cfg.rimColor] - optional override parametricRimColorFactor
   */
  function setSkinTint(cfg = {}) {
    if (cfg.lightingProfile && LIGHTING_PROFILES[cfg.lightingProfile]) {
      activeProfileName = cfg.lightingProfile
      activeProfile = LIGHTING_PROFILES[activeProfileName]
    }
    const albedoScale = cfg.albedoScale ?? activeProfile.albedoScale ?? 1.0

    const p = (cfg.preset && SKIN_PRESETS[cfg.preset]) ? SKIN_PRESETS[cfg.preset] : SKIN_PRESETS.ivory_peach
    const targetHex = cfg.headSkinHex || p.headSkinHex
    const ratio = computeLinearTintRatio(THREE, targetHex, MASTER_BASE_HEX)
    mat.color.copy(ratio).multiplyScalar(albedoScale)

    let shadeRatio
    if (cfg.shadeHex) {
      shadeRatio = computeLinearTintRatio(THREE, cfg.shadeHex, MASTER_SHADE_HEX)
    } else if (cfg.headSkinHex) {
      // Derive proportional warm rose-peach shade: target * (MASTER_SHADE / MASTER_BASE) / MASTER_SHADE === target / MASTER_BASE
      shadeRatio = ratio.clone()
    } else {
      shadeRatio = computeLinearTintRatio(THREE, p.shadeHex, MASTER_SHADE_HEX)
    }
    mat.shadeColorFactor.copy(shadeRatio).multiplyScalar(albedoScale)

    if (cfg.toony !== undefined) {
      mat.shadingToonyFactor = cfg.toony
    } else if (cfg.lightingProfile) {
      mat.shadingToonyFactor = activeProfile.toony
    }

    if (cfg.shiftScale !== undefined) {
      mat.shadingShiftTextureScale = cfg.shiftScale
    } else if (cfg.lightingProfile) {
      mat.shadingShiftTextureScale = activeProfile.shiftScale
    }

    if (cfg.shiftFactor !== undefined) {
      mat.shadingShiftFactor = cfg.shiftFactor
    } else if (cfg.lightingProfile) {
      mat.shadingShiftFactor = activeProfile.shiftFactor
    }

    const mg = cfg.matcapGain ?? activeProfile.matcapGain ?? p.matcapGain ?? 0.18
    mat.matcapFactor.setRGB(mg * 1.0, mg * 0.88, mg * 0.80)

    if (cfg.rimMix !== undefined) {
      mat.rimLightingMixFactor = cfg.rimMix
    } else if (cfg.lightingProfile) {
      mat.rimLightingMixFactor = activeProfile.rimMix
    }

    mat.parametricRimColorFactor.set(cfg.rimColor || p.rimColor)
    mat.userData.lightingProfile = activeProfileName
    mat.uniformsNeedUpdate = true
  }

  setSkinTint({
    preset: options.preset || 'ivory_peach',
    headSkinHex: options.headSkinHex,
    shadeHex: options.shadeHex,
    lightingProfile: activeProfileName,
    albedoScale: options.albedoScale,
    toony: options.shadingToonyFactor,
    shiftFactor: options.shadingShiftFactor,
    shiftScale: options.shadingShiftTextureScale,
    matcapGain: options.matcapGain,
    rimMix: options.rimLightingMixFactor,
    rimColor: options.rimColor,
  })

  const textures = { map, shadeMap, shiftMap, rimMask, matcapTex }
  mat.userData.setSkinTint = setSkinTint
  mat.userData.presets = SKIN_PRESETS
  mat.userData.lightingProfiles = LIGHTING_PROFILES
  mat.userData.textures = textures
  mat.userData.ready = Promise.all([
    mapLoaded.ready,
    shadeLoaded.ready,
    shiftLoaded.ready,
    rimLoaded.ready,
    matcapLoaded.ready,
  ]).then(() => undefined)
  mat.userData.dispose = () => {
    for (const tex of Object.values(textures)) {
      tex?.dispose?.()
    }
    mat.dispose?.()
  }
  return mat
}

export function matchHeadMToon(bodyMat, headMat, opts = {}) {
  if (!bodyMat || !headMat) return bodyMat
  const albedoScale = opts.albedoScale ?? 1.0
  if (headMat.color && bodyMat.color) {
    bodyMat.color.copy(headMat.color).multiplyScalar(albedoScale)
  }
  if (opts.copyShade !== false && headMat.shadeColorFactor && bodyMat.shadeColorFactor) {
    bodyMat.shadeColorFactor.copy(headMat.shadeColorFactor).multiplyScalar(albedoScale)
  }
  if (typeof headMat.shadingToonyFactor === 'number') {
    bodyMat.shadingToonyFactor = headMat.shadingToonyFactor
  }
  if (typeof headMat.shadingShiftFactor === 'number') {
    const shiftScale = bodyMat.shadingShiftTextureScale ?? 0.24
    bodyMat.shadingShiftFactor = headMat.shadingShiftFactor - 0.5 * shiftScale
  }
  if (typeof headMat.giEqualizationFactor === 'number') {
    bodyMat.giEqualizationFactor = headMat.giEqualizationFactor
  }
  if (opts.disableMatcap && bodyMat.matcapFactor) {
    bodyMat.matcapFactor.setRGB(0, 0, 0)
  }
  if (opts.disableRim) {
    if (typeof bodyMat.rimLightingMixFactor === 'number') bodyMat.rimLightingMixFactor = 0
    if (bodyMat.parametricRimColorFactor) bodyMat.parametricRimColorFactor.setRGB(0, 0, 0)
  }
  bodyMat.uniformsNeedUpdate = true
  return bodyMat
}

export function attachBody12MToonSkin(THREE, MToonMaterial, mesh, textureLoader, texDirUrl = './textures', options = {}) {
  const surfaceMat = createBody12MToonSkin(THREE, MToonMaterial, textureLoader, texDirUrl, options)
  mesh.castShadow = options.castShadow ?? true
  mesh.receiveShadow = options.receiveShadow ?? false
  if (!options.outline) {
    mesh.material = surfaceMat
    return { surface: surfaceMat, outline: null, material: surfaceMat }
  }

  const oCfg = typeof options.outline === 'object' ? options.outline : {}
  const outlineMat = typeof surfaceMat.clone === 'function'
    ? surfaceMat.clone()
    : new MToonMaterial({
        color: surfaceMat.color?.clone?.() ?? new THREE.Color(1, 1, 1),
        map: surfaceMat.map,
        shadeColorFactor: surfaceMat.shadeColorFactor?.clone?.() ?? new THREE.Color(1, 1, 1),
        shadeMultiplyTexture: surfaceMat.shadeMultiplyTexture,
        shadingShiftFactor: surfaceMat.shadingShiftFactor,
        shadingShiftTexture: surfaceMat.shadingShiftTexture,
        shadingShiftTextureScale: surfaceMat.shadingShiftTextureScale,
        shadingToonyFactor: surfaceMat.shadingToonyFactor,
        giEqualizationFactor: surfaceMat.giEqualizationFactor,
        transparent: false,
        depthWrite: true,
      })

  outlineMat.name = 'Body12_MToon_Outline_v2_2'
  outlineMat.isOutline = true
  outlineMat.side = THREE.BackSide
  outlineMat.outlineWidthMode = 'worldCoordinates'
  outlineMat.outlineWidthFactor = oCfg.widthMeters ?? 0.0011
  outlineMat.outlineColorFactor = new THREE.Color(oCfg.color ?? '#6b4745')
  outlineMat.outlineLightingMixFactor = oCfg.lightingMix ?? 0.25
  outlineMat.uniformsNeedUpdate = true

  const geom = mesh.geometry
  if (geom) {
    const count = geom.index ? geom.index.count : geom.attributes.position.count
    geom.clearGroups()
    geom.addGroup(0, count, 0)
    geom.addGroup(0, count, 1)
  }
  mesh.material = [surfaceMat, outlineMat]

  const prevDispose = surfaceMat.userData.dispose
  surfaceMat.userData.dispose = () => {
    outlineMat.dispose?.()
    prevDispose?.()
  }

  return { surface: surfaceMat, outline: outlineMat, material: mesh.material }
}

export function createBody12StandardSkinFallback(THREE, textureLoader, texDirUrl = './textures', options = {}) {
  const baseUrl = texDirUrl.replace(/\/$/, '')
  const mapLoaded = loadTex(THREE, textureLoader, `${baseUrl}/body12_basecolor_1k.png`, true)
  const roughLoaded = loadTex(THREE, textureLoader, `${baseUrl}/body12_roughness_512.png`, false)

  const map = mapLoaded.tex
  const rough = roughLoaded.tex
  const normalMap = options.normalMap ?? null

  const s = options.normalStrength ?? 0.20
  const hasTangent = options.hasTangent ?? Boolean(options.mesh?.geometry?.attributes?.tangent)

  const mat = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color(1, 1, 1),
    map,
    roughnessMap: rough,
    roughness: 1.0,
    metalness: 0.0,
    normalMap,
    normalScale: new THREE.Vector2(s, hasTangent ? s : -s),
    clearcoat: 0.08,
    clearcoatRoughness: 0.36,
    sheen: 0.18,
    sheenColor: new THREE.Color('#ffd9c8'),
    sheenRoughness: 0.55,
  })
  mat.name = 'Body12_PBR_Fallback_v2_2'

  let activeProfileName = (options.lightingProfile && LIGHTING_PROFILES[options.lightingProfile])
    ? options.lightingProfile
    : 'studio_aces'
  let activeProfile = LIGHTING_PROFILES[activeProfileName]

  function setSkinTint(cfg = {}) {
    if (cfg.lightingProfile && LIGHTING_PROFILES[cfg.lightingProfile]) {
      activeProfileName = cfg.lightingProfile
      activeProfile = LIGHTING_PROFILES[activeProfileName]
    }
    const albedoScale = cfg.albedoScale ?? activeProfile.albedoScale ?? 1.0
    const p = (cfg.preset && SKIN_PRESETS[cfg.preset]) ? SKIN_PRESETS[cfg.preset] : SKIN_PRESETS.ivory_peach
    const targetHex = cfg.headSkinHex || p.headSkinHex
    const ratio = computeLinearTintRatio(THREE, targetHex, MASTER_BASE_HEX)
    mat.color.copy(ratio).multiplyScalar(albedoScale)
    mat.sheenColor.set(cfg.rimColor || p.rimColor)
    mat.userData.lightingProfile = activeProfileName
    mat.needsUpdate = true
  }

  setSkinTint({
    preset: options.preset || 'ivory_peach',
    headSkinHex: options.headSkinHex,
    lightingProfile: activeProfileName,
    albedoScale: options.albedoScale,
    rimColor: options.rimColor,
  })

  const textures = normalMap ? { map, rough, normalMap } : { map, rough }
  mat.userData.setSkinTint = setSkinTint
  mat.userData.presets = SKIN_PRESETS
  mat.userData.lightingProfiles = LIGHTING_PROFILES
  mat.userData.textures = textures
  mat.userData.ready = Promise.all([
    mapLoaded.ready,
    roughLoaded.ready,
  ]).then(() => undefined)
  mat.userData.dispose = () => {
    for (const tex of Object.values(textures)) {
      tex?.dispose?.()
    }
    mat.dispose?.()
  }
  return mat
}

export function exportBody12VrmMToonExtension(options = {}) {
  const baseUrl = (options.texDirUrl || './textures').replace(/\/$/, '')
  const lpName = (options.lightingProfile && LIGHTING_PROFILES[options.lightingProfile])
    ? options.lightingProfile
    : 'studio_aces'
  const lp = LIGHTING_PROFILES[lpName]
  const p = (options.preset && SKIN_PRESETS[options.preset]) ? SKIN_PRESETS[options.preset] : SKIN_PRESETS.ivory_peach

  const albedoScale = options.albedoScale ?? lp.albedoScale ?? 1.0
  const targetHex = options.headSkinHex || p.headSkinHex
  const tgt = hexToLinearRgb(targetHex)
  const mstBase = hexToLinearRgb(MASTER_BASE_HEX)
  const mstShade = hexToLinearRgb(MASTER_SHADE_HEX)

  let shadeR, shadeG, shadeB
  if (options.shadeHex) {
    const sh = hexToLinearRgb(options.shadeHex)
    shadeR = sh[0] / Math.max(mstShade[0], 1e-4)
    shadeG = sh[1] / Math.max(mstShade[1], 1e-4)
    shadeB = sh[2] / Math.max(mstShade[2], 1e-4)
  } else if (options.headSkinHex) {
    shadeR = tgt[0] / Math.max(mstBase[0], 1e-4)
    shadeG = tgt[1] / Math.max(mstBase[1], 1e-4)
    shadeB = tgt[2] / Math.max(mstBase[2], 1e-4)
  } else {
    const sh = hexToLinearRgb(p.shadeHex)
    shadeR = sh[0] / Math.max(mstShade[0], 1e-4)
    shadeG = sh[1] / Math.max(mstShade[1], 1e-4)
    shadeB = sh[2] / Math.max(mstShade[2], 1e-4)
  }
  const maxS = Math.max(shadeR, shadeG, shadeB)
  if (maxS > MAX_TINT_CHANNEL) {
    const k = MAX_TINT_CHANNEL / maxS
    shadeR *= k
    shadeG *= k
    shadeB *= k
  }

  const mg = options.matcapGain ?? lp.matcapGain ?? p.matcapGain ?? 0.18
  const rimCol = hexToLinearRgb(options.rimColor || p.rimColor)
  const outline = options.outline
    ? (typeof options.outline === 'object' ? options.outline : {})
    : null
  const outlineColor = outline ? hexToLinearRgb(outline.color ?? '#6b4745') : [0, 0, 0]

  return {
    specVersion: '1.0',
    transparentWithZWrite: false,
    renderQueueOffsetNumber: 0,
    shadeColorFactor: [shadeR * albedoScale, shadeG * albedoScale, shadeB * albedoScale],
    shadingShiftFactor: options.shadingShiftFactor ?? lp.shiftFactor,
    shadingShiftTexture: {
      uri: `${baseUrl}/body12_shading_shift_512.png`,
      scale: options.shadingShiftTextureScale ?? lp.shiftScale,
    },
    shadingToonyFactor: options.shadingToonyFactor ?? lp.toony,
    giEqualizationFactor: options.giEqualizationFactor ?? 0.78,
    matcapFactor: [mg * 1.0, mg * 0.88, mg * 0.80],
    matcapTexture: {
      uri: `${baseUrl}/body12_matcap_silk_256.png`,
    },
    parametricRimColorFactor: rimCol,
    rimMultiplyTexture: {
      uri: `${baseUrl}/body12_spec_rim_mask_1k.png`,
    },
    rimLightingMixFactor: options.rimLightingMixFactor ?? lp.rimMix,
    parametricRimFresnelPowerFactor: options.parametricRimFresnelPowerFactor ?? 4.0,
    parametricRimLiftFactor: options.parametricRimLiftFactor ?? 0.0,
    outlineWidthMode: outline ? 'worldCoordinates' : 'none',
    outlineWidthFactor: outline ? (outline.widthMeters ?? 0.0011) : 0,
    outlineColorFactor: outlineColor,
    outlineLightingMixFactor: outline ? (outline.lightingMix ?? 0.25) : 0,
    colorSpaceContract: {
      warning: 'VRM 1.0 / glTF loaders may decode shadingShiftTexture and rimMultiplyTexture as sRGB if not explicitly forced to linear (NoColorSpace). Force linear colorSpace on body12_shading_shift_512.png and body12_spec_rim_mask_1k.png to avoid gamma-shifted shading thresholds and rim masks.',
      srgbTextures: ['body12_basecolor_1k.png', 'body12_shade_sss_512.png', 'body12_matcap_silk_256.png'],
      linearTextures: ['body12_shading_shift_512.png', 'body12_spec_rim_mask_1k.png'],
    },
  }
}
