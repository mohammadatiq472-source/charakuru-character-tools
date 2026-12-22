/* Generic 6-Pose Extreme Action & Bare-Shoulder Stress Board for Body12 v3-Pro VRM 1.0 Characters.
 * Verified VRM 1.0 right-hand-rule normalized axes (+X left, +Y up, +Z front):
 *   - UpperLeg.rotation.x < 0 -> LIFT THIGH FORWARD (+Z); > 0 -> SWING BACKWARD (-Z)
 *   - LowerLeg.rotation.x > 0 -> BEND KNEE BACKWARD (natural human flex!); < 0 -> FORBIDDEN hyperextension
 *   - Spine/Hips.rotation.x > 0 -> LEAN FORWARD (+Z)
 *
 * Usage:
 *   node capture_action_stress.cjs <path/to/character.vrm> [out_board.jpg]
 * Env:
 *   VIEWER_ORIGIN (default http://127.0.0.1:8766)
 *   PLAYWRIGHT_MODULE (default 'playwright')
 */
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const origin = process.env.VIEWER_ORIGIN || 'http://127.0.0.1:8766';
const vrmPath = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve('step3_couture_final.vrm');
const outBoard = process.argv[3] ? path.resolve(process.argv[3]) : path.join(path.dirname(vrmPath), 'action_stress_6pose_board.jpg');
const outDir = path.join(path.dirname(outBoard), 'tmp_action_stress');
fs.mkdirSync(outDir, { recursive: true });

(async () => {
  const vrmBytes = fs.readFileSync(vrmPath);
  const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--disable-dev-shm-usage'] });
  const errors = [];
  const writes = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
    page.on('pageerror', (e) => { console.error('PAGEERROR:', e.message); errors.push(e.message); });
    page.on('request', (r) => { if (!['GET', 'HEAD'].includes(r.method())) writes.push(`${r.method()} ${r.url()}`); });
    await page.route(`${origin}/**`, async (route) => {
      const p = new URL(route.request().url()).pathname;
      if (p === '/__action_qa/vrm') return route.fulfill({ body: vrmBytes, contentType: 'model/gltf-binary' });
      return route.continue();
    });
    await page.goto(`${origin}/app/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(400);

    const shots = await page.evaluate(async () => {
      const THREE = await import('three');
      const { GLTFLoader } = await import('/vendor/GLTFLoader.js');
      const { VRMLoaderPlugin } = await import('/vendor/three-vrm.module.js');

      const W = 540, H = 640;
      const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
      renderer.setSize(W, H);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.NoToneMapping;
      renderer.domElement.style.cssText = 'position:fixed;inset:0;z-index:99999;';
      document.body.appendChild(renderer.domElement);

      const scene = new THREE.Scene();
      scene.background = new THREE.Color('#e8ecf2');
      scene.add(new THREE.AmbientLight(0xffffff, 0.54));
      const key = new THREE.DirectionalLight(0xffffff, 1.44);
      key.position.set(1.1, 1.9, 2.3);
      scene.add(key);

      const ground = new THREE.Mesh(
        new THREE.CircleGeometry(1.5, 48),
        new THREE.MeshBasicMaterial({ color: 0xd8dfe9, side: THREE.DoubleSide })
      );
      ground.rotation.x = -Math.PI / 2;
      scene.add(ground);

      const loader = new GLTFLoader();
      loader.register((p) => new VRMLoaderPlugin(p));
      const gltf = await loader.loadAsync('/__action_qa/vrm');
      const vrm = gltf.userData.vrm;
      scene.add(vrm.scene);

      const d2r = THREE.MathUtils.degToRad;
      const b = (nm) => vrm.humanoid.getNormalizedBoneNode(nm);
      const cam = new THREE.PerspectiveCamera(26, W / H, 0.02, 50);
      if (vrm.lookAt) vrm.lookAt.target = cam;

      function curlHands(lMode, rMode) {
        for (const [side, style] of [['left', lMode], ['right', rMode]]) {
          const s = side === 'left' ? -1 : 1;
          const presets = { open: [8, 14, 18, 22], grace: [16, 28, 40, 50], fist: [72, 78, 82, 86] };
          const angs = presets[style] || presets.grace;
          ['Index', 'Middle', 'Ring', 'Little'].forEach((f, i) => {
            const p = b(`${side}${f}Proximal`), m = b(`${side}${f}Intermediate`), d = b(`${side}${f}Distal`);
            if (p) p.rotation.z = d2r(s * angs[i]);
            if (m) m.rotation.z = d2r(s * angs[i] * 1.15);
            if (d) d.rotation.z = d2r(s * angs[i] * 0.75);
          });
        }
      }

      function setPose(mode, t) {
        const e = 1 - Math.pow(1 - t, 2.0);
        vrm.humanoid.resetNormalizedPose();
        vrm.scene.position.set(0, 0, 0);
        if (vrm.expressionManager) {
          for (const nm of ['happy', 'blink_smile', 'angry', 'surprised', 'relaxed']) {
            try { vrm.expressionManager.setValue(nm, 0); } catch {}
          }
        }
        if (mode === 'arm_closeup') {
          if (b('leftShoulder')) b('leftShoulder').rotation.z = d2r(-6);
          if (b('rightShoulder')) b('rightShoulder').rotation.z = d2r(6);
          if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = d2r(-62); b('leftUpperArm').rotation.x = d2r(4); }
          if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = d2r(62); b('rightUpperArm').rotation.x = d2r(4); }
          if (b('leftLowerArm')) b('leftLowerArm').rotation.y = d2r(-14);
          if (b('rightLowerArm')) b('rightLowerArm').rotation.y = d2r(14);
          curlHands('grace', 'grace');
          if (vrm.expressionManager) { try { vrm.expressionManager.setValue('happy', 0.25); } catch {} }
        } else if (mode === 'high_wave') {
          if (b('rightShoulder')) b('rightShoulder').rotation.z = d2r(-16 * e);
          if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = d2r(60 - 110 * e); b('rightUpperArm').rotation.x = d2r(-16 * e); }
          if (b('rightLowerArm')) { b('rightLowerArm').rotation.z = d2r(-36 * e); b('rightLowerArm').rotation.y = d2r(18 * e); }
          if (b('leftShoulder')) b('leftShoulder').rotation.z = d2r(-5);
          if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = d2r(-52); b('leftUpperArm').rotation.x = d2r(10); }
          if (b('leftLowerArm')) b('leftLowerArm').rotation.y = d2r(-38);
          if (b('spine')) b('spine').rotation.y = d2r(-8 * e);
          if (b('head')) { b('head').rotation.y = d2r(10 * e); b('head').rotation.z = d2r(6 * e); }
          curlHands('grace', 'open');
          if (vrm.expressionManager) { try { vrm.expressionManager.setValue('happy', 0.85); } catch {} }
        } else if (mode === 'slash') {
          if (b('hips')) b('hips').rotation.y = d2r(-18 + 38 * e);
          if (b('spine')) { b('spine').rotation.y = d2r(-10 + 28 * e); b('spine').rotation.x = d2r(10 * e); }
          if (b('rightShoulder')) { b('rightShoulder').rotation.y = d2r(-18 * e); b('rightShoulder').rotation.z = d2r(4); }
          if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = d2r(32 * e); b('rightUpperArm').rotation.y = d2r(-58 * e); b('rightUpperArm').rotation.x = d2r(-24 * e); }
          if (b('rightLowerArm')) b('rightLowerArm').rotation.y = d2r(42 * e);
          if (b('leftShoulder')) b('leftShoulder').rotation.y = d2r(14 * e);
          if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = d2r(-42); b('leftUpperArm').rotation.y = d2r(28 * e); b('leftUpperArm').rotation.x = d2r(18 * e); }
          if (b('leftLowerArm')) b('leftLowerArm').rotation.y = d2r(-55 * e);
          if (b('leftUpperLeg')) b('leftUpperLeg').rotation.x = d2r(-28 * e);
          if (b('leftLowerLeg')) b('leftLowerLeg').rotation.x = d2r(28 * e);
          if (b('rightUpperLeg')) b('rightUpperLeg').rotation.x = d2r(24 * e);
          if (b('rightLowerLeg')) b('rightLowerLeg').rotation.x = d2r(20 * e);
          if (b('head')) b('head').rotation.y = d2r(-18 * e);
          curlHands('fist', 'fist');
          if (vrm.expressionManager) { try { vrm.expressionManager.setValue('angry', 0.55); } catch {} }
        } else if (mode === 'sprint') {
          vrm.scene.position.set(0, 0, -0.50 * (1 - e));
          if (b('hips')) b('hips').rotation.y = d2r(-8 + 16 * e);
          if (b('spine')) { b('spine').rotation.x = d2r(12 * e); b('spine').rotation.y = d2r(-12 * e); }
          if (b('leftUpperLeg')) b('leftUpperLeg').rotation.x = d2r(-44 * e);
          if (b('leftLowerLeg')) b('leftLowerLeg').rotation.x = d2r(38 * e);
          if (b('rightUpperLeg')) b('rightUpperLeg').rotation.x = d2r(32 * e);
          if (b('rightLowerLeg')) b('rightLowerLeg').rotation.x = d2r(44 * e);
          if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = d2r(54); b('rightUpperArm').rotation.x = d2r(-36 * e); }
          if (b('rightLowerArm')) b('rightLowerArm').rotation.y = d2r(62 * e);
          if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = d2r(-54); b('leftUpperArm').rotation.x = d2r(34 * e); }
          if (b('leftLowerArm')) b('leftLowerArm').rotation.y = d2r(-52 * e);
          curlHands('fist', 'fist');
          if (vrm.expressionManager) { try { vrm.expressionManager.setValue('happy', 0.45); } catch {} }
        } else if (mode === 'high_kick') {
          if (b('hips')) { b('hips').rotation.y = d2r(-16 * e); b('hips').rotation.x = d2r(-8 * e); }
          if (b('spine')) b('spine').rotation.y = d2r(14 * e);
          if (b('leftUpperLeg')) { b('leftUpperLeg').rotation.x = d2r(-72 * e); b('leftUpperLeg').rotation.z = d2r(-8 * e); }
          if (b('leftLowerLeg')) b('leftLowerLeg').rotation.x = d2r(14 * e);
          if (b('rightUpperLeg')) b('rightUpperLeg').rotation.x = d2r(12 * e);
          if (b('rightLowerLeg')) b('rightLowerLeg').rotation.x = d2r(12 * e);
          if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = d2r(-36); b('leftUpperArm').rotation.x = d2r(22 * e); }
          if (b('leftLowerArm')) b('leftLowerArm').rotation.y = d2r(-45 * e);
          if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = d2r(34); b('rightUpperArm').rotation.x = d2r(-24 * e); }
          if (b('rightLowerArm')) b('rightLowerArm').rotation.y = d2r(65 * e);
          curlHands('fist', 'fist');
          if (vrm.expressionManager) { try { vrm.expressionManager.setValue('angry', 0.55); } catch {} }
        } else if (mode === 'crouch') {
          vrm.scene.position.set(0, -0.32 * e, 0);
          if (b('hips')) b('hips').rotation.x = d2r(16 * e);
          if (b('spine')) b('spine').rotation.x = d2r(16 * e);
          if (b('leftUpperLeg')) { b('leftUpperLeg').rotation.x = d2r(-68 * e); b('leftUpperLeg').rotation.z = d2r(-8 * e); }
          if (b('leftLowerLeg')) b('leftLowerLeg').rotation.x = d2r(86 * e);
          if (b('leftFoot')) b('leftFoot').rotation.x = d2r(-18 * e);
          if (b('rightUpperLeg')) { b('rightUpperLeg').rotation.x = d2r(-52 * e); b('rightUpperLeg').rotation.z = d2r(8 * e); }
          if (b('rightLowerLeg')) b('rightLowerLeg').rotation.x = d2r(72 * e);
          if (b('rightFoot')) b('rightFoot').rotation.x = d2r(-16 * e);
          if (b('leftUpperArm')) { b('leftUpperArm').rotation.z = d2r(-46); b('leftUpperArm').rotation.x = d2r(-24 * e); }
          if (b('leftLowerArm')) b('leftLowerArm').rotation.y = d2r(-50 * e);
          if (b('rightUpperArm')) { b('rightUpperArm').rotation.z = d2r(42); b('rightUpperArm').rotation.x = d2r(22 * e); }
          if (b('rightLowerArm')) b('rightLowerArm').rotation.y = d2r(44 * e);
          if (b('head')) b('head').rotation.x = d2r(-22 * e);
          curlHands('fist', 'grace');
          if (vrm.expressionManager) { try { vrm.expressionManager.setValue('angry', 0.40); } catch {} }
        }
      }

      const views = [
        { name: '01_shoulder', label: '01 Bare Shoulders & Armpits (-62d)', mode: 'arm_closeup', yaw: 12,  ty: 1.34, tz: 0.03, dist: 1.24 },
        { name: '02_wave',     label: '02 Overhead Wave (+75d Raise)',      mode: 'high_wave',   yaw: 16,  ty: 1.18, tz: 0.02, dist: 2.55 },
        { name: '03_slash',    label: '03 Cross-Body Action Slash',         mode: 'slash',       yaw: -28, ty: 1.00, tz: 0.02, dist: 2.95 },
        { name: '04_sprint',   label: '04 Dynamic Sprint Stride',           mode: 'sprint',      yaw: 46,  ty: 0.90, tz: 0.02, dist: 3.35 },
        { name: '05_kick',     label: '05 Forward High Kick (-72d)',        mode: 'high_kick',   yaw: 48,  ty: 0.88, tz: 0.02, dist: 3.45 },
        { name: '06_crouch',   label: '06 Deep Agile Combat Crouch',        mode: 'crouch',      yaw: 32,  ty: 0.72, tz: 0.02, dist: 3.00 },
      ];

      const out = [];
      for (const v of views) {
        const rad = (v.yaw * Math.PI) / 180;
        cam.position.set(Math.sin(rad) * v.dist, v.ty, v.tz + Math.cos(rad) * v.dist);
        cam.lookAt(0, v.ty, v.tz);
        cam.updateMatrixWorld();

        setPose(v.mode, v.mode === 'arm_closeup' ? 1.0 : 0.0);
        vrm.scene.updateMatrixWorld(true);
        if (vrm.springBoneManager) vrm.springBoneManager.reset();
        if (v.mode === 'arm_closeup') {
          for (let i = 0; i < 30; i++) vrm.update(1 / 60);
        } else {
          for (let i = 0; i < 8; i++) vrm.update(1 / 60);
          for (let i = 1; i <= 20; i++) { setPose(v.mode, i / 20); vrm.update(1 / 60); }
          for (let i = 0; i < 3; i++) vrm.update(1 / 60);
        }
        vrm.scene.updateMatrixWorld(true);
        renderer.render(scene, cam);
        out.push({ name: v.name, label: v.label, dataUrl: renderer.domElement.toDataURL('image/png') });
      }
      renderer.dispose();
      return out;
    });

    for (const s of shots) {
      fs.writeFileSync(path.join(outDir, `${s.name}.png`), Buffer.from(s.dataUrl.split(',')[1], 'base64'));
    }

    const meta = shots.map((s) => [s.name + '.png', s.label]);
    const pyCode = `
from PIL import Image, ImageDraw
from pathlib import Path
out_dir = Path(${JSON.stringify(outDir)})
meta = ${JSON.stringify(meta)}
imgs = [(Image.open(out_dir / f).convert("RGB"), lbl) for f, lbl in meta]
w, h = imgs[0][0].size
board = Image.new("RGB", (w * 3, h * 2), (232, 236, 242))
draw = ImageDraw.Draw(board)
for idx, (im, lbl) in enumerate(imgs):
    x = (idx % 3) * w; y = (idx // 3) * h
    board.paste(im, (x, y))
    draw.rectangle([x + 10, y + 10, x + 360, y + 40], fill=(255, 255, 255))
    draw.text((x + 18, y + 18), lbl, fill=(24, 28, 38))
board.save(${JSON.stringify(outBoard)}, "JPEG", quality=93, optimize=True)
print("SAVED 6-POSE ACTION STRESS BOARD:", ${JSON.stringify(outBoard)})
`;
    const py = spawnSync('python', ['-c', pyCode], { encoding: 'utf8' });
    if (py.status !== 0) throw new Error(py.stderr);
    console.log(py.stdout.trim());
    if (errors.length) throw new Error('Page errors: ' + errors.join('; '));
    if (writes.length) throw new Error('Unexpected writes: ' + writes.join('; '));
    console.log('PASS: 6-pose action stress board complete (0 pageErrors, 0 writes)');
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
