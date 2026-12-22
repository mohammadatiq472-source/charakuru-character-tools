/* Capture 10 high-resolution MToon inspection views of the completed Step 3 DeepSeek 娘 Short-Skirt Maid (WuWa Bustier + Pleated Skirt + Whale Apron + 8-Chain Skirt Physics + 8.6cm Ornate Heels). */
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const origin = process.env.VIEWER_ORIGIN || 'http://127.0.0.1:8766';
const wsDir = path.resolve(process.env.COUTURE_WS || '.');
const step3Dir = path.join(wsDir, 'step3_skirt_final');
const vrmPath = process.env.VRM_PATH || path.join(step3Dir, 'step3_couture_final.vrm');
const outDir = path.join(step3Dir, 'tmp_views');
fs.mkdirSync(outDir, { recursive: true });

(async () => {
  const vrmBytes = fs.readFileSync(vrmPath);
  const browser = await chromium.launch({
    channel: 'chrome',
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  const page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
  await page.route(`${origin}/**`, async route => {
    const p = new URL(route.request().url()).pathname;
    if (p === '/__st3/vrm') return route.fulfill({ body: vrmBytes, contentType: 'model/gltf-binary' });
    return route.continue();
  });
  await page.goto(`${origin}/app/`, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(500);

  const shots = await page.evaluate(async () => {
    const THREE = await import('three');
    const { GLTFLoader } = await import('/vendor/GLTFLoader.js');
    const { VRMLoaderPlugin } = await import('/vendor/three-vrm.module.js');

    const W = 520, H = 640;
    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    renderer.setSize(W, H);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.NoToneMapping;
    document.body.innerHTML = '';
    document.body.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#e3e7ee');
    scene.add(new THREE.AmbientLight(0xffffff, 0.50));
    const key = new THREE.DirectionalLight(0xffffff, 1.48);
    key.position.set(1.0, 1.8, 2.2);
    scene.add(key);

    const ground = new THREE.Mesh(
      new THREE.CircleGeometry(1.5, 48),
      new THREE.MeshBasicMaterial({ color: 0xd5dce6, side: THREE.DoubleSide })
    );
    ground.rotation.x = -Math.PI / 2;
    scene.add(ground);

    const loader = new GLTFLoader();
    loader.register(p => new VRMLoaderPlugin(p));
    const gltf = await loader.loadAsync('/__st3/vrm');
    const vrm = gltf.userData.vrm;
    scene.add(vrm.scene);

    function setPose(mode) {
      vrm.humanoid.resetNormalizedPose();
      const b = (nm) => vrm.humanoid.getNormalizedBoneNode(nm);
      if (vrm.expressionManager) {
        for (const nm of ['happy', 'blink_smile', 'aa', 'relaxed']) {
          try { vrm.expressionManager.setValue(nm, 0); } catch {}
        }
      }
      if (mode === 'rest') {
        if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = THREE.MathUtils.degToRad(-66); b('leftUpperArm').rotation.x = THREE.MathUtils.degToRad(4); }
        if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = THREE.MathUtils.degToRad(66); b('rightUpperArm').rotation.x = THREE.MathUtils.degToRad(4); }
        if (b('leftLowerArm')) b('leftLowerArm').rotation.y = THREE.MathUtils.degToRad(-8);
        if (b('rightLowerArm')) b('rightLowerArm').rotation.y = THREE.MathUtils.degToRad(8);
      } else if (mode === 'walk') {
        // Natural graceful runway/anime step (verified VRM 1.0 axes: UpperLeg -X = forward, LowerLeg +X = backward knee flex!)
        if (b('leftUpperLeg')) b('leftUpperLeg').rotation.x = THREE.MathUtils.degToRad(-28);
        if (b('leftLowerLeg')) b('leftLowerLeg').rotation.x = THREE.MathUtils.degToRad(24);
        if (b('leftFoot')) b('leftFoot').rotation.x = THREE.MathUtils.degToRad(-8);
        if (b('rightUpperLeg')) b('rightUpperLeg').rotation.x = THREE.MathUtils.degToRad(14);
        if (b('rightLowerLeg')) b('rightLowerLeg').rotation.x = THREE.MathUtils.degToRad(12);
        if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = THREE.MathUtils.degToRad(-64); b('leftUpperArm').rotation.x = THREE.MathUtils.degToRad(-12); }
        if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = THREE.MathUtils.degToRad(64); b('rightUpperArm').rotation.x = THREE.MathUtils.degToRad(14); }
        if (b('spine')) b('spine').rotation.y = THREE.MathUtils.degToRad(8);
        if (b('head')) b('head').rotation.y = THREE.MathUtils.degToRad(-6);
        if (vrm.expressionManager) { try { vrm.expressionManager.setValue('happy', 0.65); } catch {} }
      } else if (mode === 'wave') {
        if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = THREE.MathUtils.degToRad(-38); b('rightUpperArm').rotation.x = THREE.MathUtils.degToRad(-14); }
        if (b('rightLowerArm')) { b('rightLowerArm').rotation.z = THREE.MathUtils.degToRad(-55); b('rightLowerArm').rotation.y = THREE.MathUtils.degToRad(18); }
        if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = THREE.MathUtils.degToRad(-66); b('leftUpperArm').rotation.x = THREE.MathUtils.degToRad(6); }
        if (b('spine')) b('spine').rotation.y = THREE.MathUtils.degToRad(-8);
        if (b('head')) { b('head').rotation.y = THREE.MathUtils.degToRad(10); b('head').rotation.z = THREE.MathUtils.degToRad(5); }
        if (vrm.expressionManager) { try { vrm.expressionManager.setValue('happy', 0.90); } catch {} }
      } else if (mode === 'turn') {
        // Dynamic 3/4 turn testing hair-over-back-bow clearance & skirt sway
        if (b('hips')) b('hips').rotation.y = THREE.MathUtils.degToRad(16);
        if (b('spine')) b('spine').rotation.y = THREE.MathUtils.degToRad(14);
        if (b('chest')) b('chest').rotation.y = THREE.MathUtils.degToRad(10);
        if (b('head')) b('head').rotation.y = THREE.MathUtils.degToRad(-18);
        if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = THREE.MathUtils.degToRad(-54); b('leftUpperArm').rotation.x = THREE.MathUtils.degToRad(-10); }
        if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = THREE.MathUtils.degToRad(62); b('rightUpperArm').rotation.x = THREE.MathUtils.degToRad(10); }
        if (vrm.expressionManager) { try { vrm.expressionManager.setValue('blink_smile', 0.85); } catch {} }
      }
      if (vrm.springBoneManager) vrm.springBoneManager.reset();
      for (let i = 0; i < 36; i++) vrm.update(1 / 60);
      vrm.scene.updateMatrixWorld(true);
    }

    const cam = new THREE.PerspectiveCamera(26, W / H, 0.02, 50);
    const views = [
      // Row 1: Complete 360 Full-Body + Side Profile Check
      { name: 'full_front',   mode: 'rest', yaw: 0,   ty: 0.92, tz: 0.02, dist: 4.10 },
      { name: 'full_45',      mode: 'rest', yaw: 40,  ty: 0.92, tz: 0.02, dist: 4.10 },
      { name: 'full_side90',  mode: 'rest', yaw: 90,  ty: 0.92, tz: 0.02, dist: 4.10 },
      { name: 'full_back',    mode: 'rest', yaw: 180, ty: 0.92, tz: 0.02, dist: 4.10 },
      { name: 'macro_wuwa_bust', mode: 'rest', yaw: 18, ty: 1.33, tz: 0.03, dist: 1.25 },
      // Row 2: Whale Apron Macro, Back Bow & Hair Macro, Walk Skirt Physics, Wave, Turn
      { name: 'macro_apron_whale', mode: 'rest', yaw: 14,  ty: 0.94, tz: 0.04, dist: 1.48 },
      { name: 'macro_back_bow',    mode: 'rest', yaw: 156, ty: 1.02, tz: -0.02, dist: 1.52 },
      { name: 'pose_walk',         mode: 'walk', yaw: 34,  ty: 0.88, tz: 0.02, dist: 3.15 },
      { name: 'pose_wave',         mode: 'wave', yaw: 16,  ty: 1.18, tz: 0.02, dist: 2.35 },
      { name: 'pose_turn',         mode: 'turn', yaw: -26, ty: 1.08, tz: 0.02, dist: 2.55 },
    ];

    const out = {};
    for (const v of views) {
      setPose(v.mode);
      const rad = v.yaw * Math.PI / 180;
      cam.position.set(Math.sin(rad) * v.dist, v.ty, v.tz + Math.cos(rad) * v.dist);
      cam.lookAt(0, v.ty, v.tz);
      cam.updateMatrixWorld();
      renderer.render(scene, cam);
      out[v.name] = renderer.domElement.toDataURL('image/png');
    }
    renderer.dispose();
    return out;
  });

  for (const [k, url] of Object.entries(shots)) {
    fs.writeFileSync(path.join(outDir, `${k}.png`), Buffer.from(url.split(',')[1], 'base64'));
  }
  console.log('Captured', Object.keys(shots).length, 'Step 3 final full-outfit views');
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
