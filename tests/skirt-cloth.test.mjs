import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import {
  detectSkirtMesh,
  buildSkirtProxyBinding,
  bindClothTransfer,
  updateRenderSkirt,
  autoFitArmColliders,
  bindCompanionSkirtMeshes,
  updateCompanionSkirtMeshes,
  setCompanionSkirtMeshesEnabled,
  disposeCompanionSkirtMeshes,
  createSoftArmDeflector,
} from '../skirt-cloth/index.mjs';

function makeSkinnedQuadMesh(name, positions, indices, bones, skinIndices, skinWeights) {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setIndex(indices);
  geo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(skinIndices, 4));
  geo.setAttribute('skinWeight', new THREE.Float32BufferAttribute(skinWeights, 4));
  const mesh = new THREE.SkinnedMesh(geo, new THREE.MeshBasicMaterial());
  mesh.name = name;
  const skeleton = new THREE.Skeleton(bones);
  mesh.bind(skeleton);
  return mesh;
}

function makeFakeVrm() {
  const scene = new THREE.Scene();
  const makeBone = (name, x, y, z, parent) => {
    const b = new THREE.Bone();
    b.name = name;
    b.position.set(x, y, z);
    (parent || scene).add(b);
    return b;
  };
  const hips = makeBone('hips', 0, 0.95, 0);
  const leftUpperArm = makeBone('leftUpperArm', 0.12, 0.35, 0, hips);
  const leftLowerArm = makeBone('leftLowerArm', 0.22, -0.10, 0, leftUpperArm);
  const leftHand = makeBone('leftHand', 0.20, -0.10, 0, leftLowerArm);
  const leftMiddleDistal = makeBone('leftMiddleDistal', 0.12, -0.05, 0, leftHand);
  const rightUpperArm = makeBone('rightUpperArm', -0.12, 0.35, 0, hips);
  const rightLowerArm = makeBone('rightLowerArm', -0.22, -0.10, 0, rightUpperArm);
  const rightHand = makeBone('rightHand', -0.20, -0.10, 0, rightLowerArm);
  const rightMiddleDistal = makeBone('rightMiddleDistal', -0.12, -0.05, 0, rightHand);
  const skirtBone = makeBone('Skirt_01', 0, 0, 0, hips);
  const legBone = makeBone('leftUpperLeg', 0.08, -0.05, 0, hips);

  const bones = {
    hips,
    leftUpperArm, leftLowerArm, leftHand, leftMiddleDistal,
    rightUpperArm, rightLowerArm, rightHand, rightMiddleDistal,
    skirtBone, legBone,
  };
  const vrm = {
    scene,
    humanoid: {
      getRawBoneNode: n => bones[n] ?? null,
      getNormalizedBoneNode: n => bones[n] ?? null,
      update() {},
    },
  };
  scene.updateMatrixWorld(true);
  return {vrm, scene, bones};
}

test('detectSkirtMesh selects by explicit name, skirt name, or bone weight fallback', () => {
  const {vrm, scene, bones} = makeFakeVrm();
  const s1 = makeSkinnedQuadMesh(
    'OuterSkirt_main',
    [0, 1, 0, 0.2, 1, 0, 0.2, 0.5, 0, 0, 0.5, 0],
    [0, 1, 2, 0, 2, 3],
    [bones.hips, bones.skirtBone],
    [0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
    [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
  );
  scene.add(s1);
  assert.equal(detectSkirtMesh(vrm), s1);
  assert.equal(detectSkirtMesh(vrm, {skirtName: 'OuterSkirt_main'}), s1);
  assert.throws(() => detectSkirtMesh(vrm, {skirtName: 'Missing'}));

  s1.name = 'CustomLayer';
  assert.equal(detectSkirtMesh(vrm), s1);
  scene.remove(s1);
  assert.throws(() => detectSkirtMesh(vrm));
});

test('buildSkirtProxyBinding derives relative pinY, preserves slits and maps minor islands cleanly', () => {
  const {scene, bones} = makeFakeVrm();
  const pos = [
    // Main quad (left side, open slit)
    -0.2, 1.0, 0.1,
    -0.05, 1.0, 0.1,
    -0.05, 0.3, 0.1,
    -0.2, 0.3, 0.1,
    // Minor decorative triangle on same side
    -0.18, 0.5, 0.12,
    -0.14, 0.5, 0.12,
    -0.16, 0.45, 0.12,
  ];
  const idx = [0, 1, 2, 0, 2, 3, 4, 5, 6];
  const si = new Array(7 * 4).fill(0);
  const sw = [];
  for (let i = 0; i < 7; i++) sw.push(1, 0, 0, 0);
  const skirt = makeSkinnedQuadMesh('Skirt', pos, idx, [bones.skirtBone], si, sw);
  scene.add(skirt);
  const proxy = buildSkirtProxyBinding(skirt, {hipsY: 0.90});
  assert.equal(proxy.stats.islands, 2);
  assert.equal(proxy.stats.proxyVerts, 4);
  assert.equal(proxy.stats.minorIslandRenderVerts, 3);
  assert.ok(proxy.pinY > 0.90 && proxy.pinY < 1.0);
  assert.ok(proxy.fadeSpan >= 0.055);

  const apply = bindClothTransfer(proxy.binding);
  const renderGeo = skirt.geometry.clone();
  const renderMesh = new THREE.Mesh(renderGeo, new THREE.MeshBasicMaterial());
  const ref = new Float32Array(proxy.proxyVertices.flat());
  const solved = new Float32Array(ref);
  updateRenderSkirt({mesh: renderMesh, base: proxy.worldRest, reference: ref, solved, apply});
  for (let i = 0; i < proxy.worldRest.length; i++) {
    assert.ok(Math.abs(renderGeo.attributes.position.array[i] - proxy.worldRest[i]) < 1e-6);
  }
  renderGeo.dispose();
});

test('autoFitArmColliders toggles cuff collider only for flared sleeves and respects caps', () => {
  const {vrm, scene, bones} = makeFakeVrm();
  const makeRingMesh = (radiusAtDist) => {
    const pos = [];
    const idx = [];
    const si = [];
    const sw = [];
    const lA = bones.leftLowerArm.getWorldPosition(new THREE.Vector3());
    const lB = bones.leftHand.getWorldPosition(new THREE.Vector3());
    for (let s = 0; s < 2; s++) {
      const t = s === 0 ? 0.25 : 0.85;
      const r = s === 0 ? 0.05 : radiusAtDist;
      const c = lA.clone().lerp(lB, t);
      for (let k = 0; k < 6; k++) {
        const a = (k / 6) * Math.PI * 2;
        pos.push(c.x, c.y + Math.cos(a) * r, c.z + Math.sin(a) * r);
        si.push(0, 0, 0, 0);
        sw.push(1, 0, 0, 0);
      }
    }
    for (let k = 0; k < 6; k++) idx.push(k, (k + 1) % 6, 6 + k);
    return makeSkinnedQuadMesh('Sleeve', pos, idx, [bones.leftLowerArm], si, sw);
  };

  const sleek = makeRingMesh(0.052);
  scene.add(sleek);
  const fitSleek = autoFitArmColliders(vrm, null);
  assert.equal(fitSleek.useCuffCollider, false);
  scene.remove(sleek);
  sleek.geometry.dispose();

  const flared = makeRingMesh(0.14);
  scene.add(flared);
  const fitFlared = autoFitArmColliders(vrm, null, {cuffMaxRadius: 0.085});
  assert.equal(fitFlared.useCuffCollider, true);
  assert.ok(fitFlared.cuffRadius <= 0.085);
});

test('bindCompanionSkirtMeshes snaps pure skirt vertices, excludes mixed leg weights and restores cleanly', () => {
  const {vrm, scene, bones} = makeFakeVrm();
  const skirt = makeSkinnedQuadMesh(
    'MainSkirt',
    [0, 1.0, 0.1, 0.2, 1.0, 0.1, 0.2, 0.3, 0.1, 0, 0.3, 0.1],
    [0, 1, 2, 0, 2, 3],
    [bones.hips, bones.skirtBone],
    [0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
    [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
  );
  scene.add(skirt);
  const proxy = buildSkirtProxyBinding(skirt, {hipsY: 0.90});

  const bodyAndRuffle = makeSkinnedQuadMesh(
    'BodyRuffle',
    [
      0.2, 0.305, 0.1, // pure skirtBone, 5mm from proxy vert (should snap!)
      0.0, 0.6, 0.1,   // mixed skirt+leg (must NOT be bound!)
      0.1, 0.5, 0.1,   // pure leg (must NOT be bound!)
    ],
    [0, 1, 2],
    [bones.hips, bones.skirtBone, bones.legBone],
    [1, 0, 0, 0, 1, 2, 0, 0, 2, 0, 0, 0],
    [1, 0, 0, 0, 0.5, 0.5, 0, 0, 1, 0, 0, 0]
  );
  const origGeo = bodyAndRuffle.geometry;
  scene.add(bodyAndRuffle);

  const companions = bindCompanionSkirtMeshes(vrm, skirt, bones.hips, proxy);
  assert.equal(companions.length, 1);
  assert.equal(companions[0].verts.length, 1);
  assert.equal(companions[0].verts[0], 0);

  setCompanionSkirtMeshesEnabled(companions, true);
  assert.notEqual(bodyAndRuffle.geometry, origGeo);

  const ref = new Float32Array(proxy.proxyVertices.flat());
  const solved = new Float32Array(ref);
  // Move proxy vertex matching (0.2, 0.3, 0.1) by +0.05 in Z
  for (let i = 0; i < proxy.proxyVertices.length; i++) {
    const [x, y] = proxy.proxyVertices[i];
    if (Math.abs(x - 0.2) < 1e-4 && Math.abs(y - 0.3) < 1e-4) solved[i * 3 + 2] += 0.05;
  }
  updateCompanionSkirtMeshes(companions, new THREE.Matrix4(), solved, ref);
  const zAfter = bodyAndRuffle.geometry.attributes.position.getZ(0);
  assert.ok(Math.abs(zAfter - 0.15) < 1e-4, `Expected snapped ruffle Z≈0.15, got ${zAfter}`);

  disposeCompanionSkirtMeshes(companions);
  assert.equal(bodyAndRuffle.geometry, origGeo);
});

test('createSoftArmDeflector stays strictly 0 when clear and deflects smoothly on encroachment', () => {
  const {vrm, bones} = makeFakeVrm();
  const proxyVertices = [
    [0.22, 0.96, -0.01], [0.22, 0.96, 0.0], [0.22, 0.96, 0.01],
    [-0.22, 0.96, -0.01], [-0.22, 0.96, 0.0], [-0.22, 0.96, 0.01],
  ];
  const ref = new Float32Array(proxyVertices.flat());
  const solved = new Float32Array(ref);
  const skirtSource = {
    getProxyState: () => ({
      solvedProxyXYZ: solved,
      refProxyXYZ: ref,
      curHipsMat: new THREE.Matrix4(),
      proxyCount: proxyVertices.length,
      hipsNode: bones.hips,
      armRadii: {upperArm: 0.05, forearm: 0.06, cuff: 0.06, hand: 0.05},
    }),
  };
  const defl = createSoftArmDeflector(vrm, skirtSource);

  // Arms far out in T-pose -> strictly 0 deg perturbation
  let st = defl.apply(1 / 60);
  assert.equal(st.degL, 0);
  assert.equal(st.degR, 0);

  // Lower left arm so elbow/forearm penetrates skirt proxy point (0.22, 1.15, 0.0)
  bones.leftUpperArm.rotation.z = -1.45;
  bones.leftLowerArm.position.set(0.18, 0, 0);
  vrm.scene.updateMatrixWorld(true);
  for (let i = 0; i < 10; i++) {
    defl.unapplyFromPose();
    st = defl.apply(1 / 60);
  }
  assert.ok(st.degL > 0, `Expected positive left deflection, got ${st.degL}`);
  assert.equal(st.degR, 0);

  defl.unapplyFromPose();
  defl.reset();
  assert.equal(defl.getStats().degL, 0);
});

test('buildSkirtProxyBinding pins rigid hips-weighted waist vertices even below flat pinY', () => {
  const {scene, bones} = makeFakeVrm();
  // Quad spanning y=0.30..1.00; row at y=0.90 dips below pinY (~0.97) but is 100% hips-weighted
  const pos = [
    -0.2, 1.00, 0.1,  0.2, 1.00, 0.1,
    -0.2, 0.90, 0.1,  0.2, 0.90, 0.1,
    -0.2, 0.30, 0.1,  0.2, 0.30, 0.1,
  ];
  const idx = [0, 1, 3, 0, 3, 2, 2, 3, 5, 2, 5, 4];
  const si = [
    0, 0, 0, 0, 0, 0, 0, 0, // hips
    0, 0, 0, 0, 0, 0, 0, 0, // hips (below flat pinY!)
    1, 0, 0, 0, 1, 0, 0, 0, // skirtBone
  ];
  const sw = [];
  for (let i = 0; i < 6; i++) sw.push(1, 0, 0, 0);
  const skirt = makeSkinnedQuadMesh('Skirt', pos, idx, [bones.hips, bones.skirtBone], si, sw);
  scene.add(skirt);

  const proxy = buildSkirtProxyBinding(skirt, {hipsY: 0.96, pinY: 0.98, fadeSpan: 0.04});
  assert.equal(proxy.stats.hasSkinPin, true);
  // Vertices 2 & 3 at y=0.90 are well below pinY-fadeSpan (0.94), yet fully pinned via hips weight
  assert.equal(proxy.binding.gain[2], 0);
  assert.equal(proxy.binding.gain[3], 0);
  assert.equal(proxy.stats.pinnedProxyVerts, 4);
  // Hem vertices remain free to move
  assert.equal(proxy.binding.gain[4], 1);
  assert.equal(proxy.binding.gain[5], 1);
});

test('buildSkirtProxyBinding clusters dense proxy meshes without bridging across disconnected slits', () => {
  const {scene, bones} = makeFakeVrm();
  const cols = 16;
  const rows = 44; // 704 verts (> 600 triggers clustering)
  const pos = [];
  const idx = [];
  const si = [];
  const sw = [];
  // Two halves separated by a tiny 5mm slit along x=0 (closer than proxyCellSize=0.028!)
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const half = c < cols / 2 ? -1 : 1;
      const localC = half < 0 ? c : c - cols / 2;
      const x = half * (0.0025 + localC * 0.008);
      const y = 0.30 + r * 0.015;
      pos.push(x, y, 0.1);
      si.push(0, 0, 0, 0);
      sw.push(1, 0, 0, 0);
    }
  }
  for (let r = 0; r < rows - 1; r++) {
    for (let c = 0; c < cols - 1; c++) {
      if (c === cols / 2 - 1) continue; // leave open slit disconnected
      const a = r * cols + c;
      const b = a + 1;
      const d = a + cols;
      const e = d + 1;
      idx.push(a, b, e, a, e, d);
    }
  }
  const skirt = makeSkinnedQuadMesh('DenseSkirt', pos, idx, [bones.skirtBone], si, sw);
  scene.add(skirt);

  // Extract main component (half the mesh = 352 verts); make it a single 25x28 connected sheet = 700 verts
  const p2 = [];
  const i2 = [];
  const si2 = [];
  const sw2 = [];
  const C = 25, R = 28;
  for (let r = 0; r < R; r++) {
    for (let c = 0; c < C; c++) {
      p2.push(c * 0.008, 0.30 + r * 0.010, 0.1);
      si2.push(0, 0, 0, 0);
      sw2.push(1, 0, 0, 0);
    }
  }
  for (let r = 0; r < R - 1; r++) {
    for (let c = 0; c < C - 1; c++) {
      const a = r * C + c;
      i2.push(a, a + 1, a + C + 1, a, a + C + 1, a + C);
    }
  }
  const dense = makeSkinnedQuadMesh('DenseSheet', p2, i2, [bones.skirtBone], si2, sw2);
  scene.remove(skirt);
  scene.add(dense);

  const proxy = buildSkirtProxyBinding(dense, {hipsY: 0.56, proxyCellSize: 0.028});
  assert.ok(proxy.stats.proxyVerts < proxy.stats.weldedVerts * 0.5, `Expected significant clustering, got ${proxy.stats.proxyVerts}/${proxy.stats.weldedVerts}`);
  assert.ok(proxy.stats.proxyTris > 0);

  // Identity displacement stays exact within floating-point tolerance
  const apply = bindClothTransfer(proxy.binding);
  const dst = new Float32Array(proxy.worldRest.length);
  const ref = new Float32Array(proxy.proxyVertices.flat());
  apply(proxy.worldRest, ref, ref, dst);
  for (let k = 0; k < dst.length; k++) {
    assert.ok(Math.abs(dst[k] - proxy.worldRest[k]) < 1e-6);
  }
});

test('createSoftArmDeflector scales deflection smoothly down for slim skirts via autoFlareScale', () => {
  const makeSkirtVerts = (halfW) => {
    const verts = [];
    // 12 vertices in arm-swing vertical band (hipsY=0.95 -> [0.60, 0.90])
    for (let i = 0; i < 6; i++) {
      const z = -0.02 + i * 0.008;
      verts.push([halfW, 0.78, z]);
      verts.push([-halfW, 0.78, z]);
    }
    return verts;
  };

  const runForHalfW = (halfW) => {
    const {vrm, bones} = makeFakeVrm();
    const verts = makeSkirtVerts(halfW);
    const ref = new Float32Array(verts.flat());
    const solved = new Float32Array(ref);
    const skirtSource = {
      getProxyState: () => ({
        solvedProxyXYZ: solved,
        refProxyXYZ: ref,
        curHipsMat: new THREE.Matrix4(),
        proxyCount: verts.length,
        hipsNode: bones.hips,
        armRadii: {upperArm: 0.05, forearm: 0.06, cuff: 0.06, hand: 0.05},
      }),
    };
    const defl = createSoftArmDeflector(vrm, skirtSource);
    bones.leftUpperArm.rotation.z = -1.45;
    bones.leftLowerArm.position.set(0.18, 0, 0);
    vrm.scene.updateMatrixWorld(true);
    let st;
    for (let i = 0; i < 12; i++) {
      defl.unapplyFromPose();
      st = defl.apply(1 / 60);
    }
    return st;
  };

  const slim = runForHalfW(0.25);
  const wide = runForHalfW(0.42);
  assert.ok(slim.flareT < wide.flareT, `Expected slim flareT (${slim.flareT}) < wide flareT (${wide.flareT})`);
  assert.ok(slim.flareRatio < wide.flareRatio);
  assert.ok(slim.degL <= 7.0, `Expected slim degL <= 7.0, got ${slim.degL}`);
  assert.ok(wide.degL > slim.degL, `Expected wide degL (${wide.degL}) > slim degL (${slim.degL})`);
});
