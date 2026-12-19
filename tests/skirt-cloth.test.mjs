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
  const proxyVertices = [[0.22, 0.96, 0.0], [-0.22, 0.96, 0.0]];
  const ref = new Float32Array(proxyVertices.flat());
  const solved = new Float32Array(ref);
  const skirtSource = {
    getProxyState: () => ({
      solvedProxyXYZ: solved,
      refProxyXYZ: ref,
      curHipsMat: new THREE.Matrix4(),
      proxyCount: 2,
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
