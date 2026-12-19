import * as THREE from 'three';

function clamp(x, lo, hi) {
  return Math.max(lo, Math.min(hi, x));
}

function quantile(sorted, p) {
  if (!sorted.length) return 0;
  return sorted[Math.min(sorted.length - 1, Math.max(0, Math.floor((sorted.length - 1) * p)))];
}

export function collectBoneSubtree(root) {
  const set = new Set();
  if (!root) return set;
  const stack = [root];
  while (stack.length) {
    const n = stack.pop();
    if (!n || set.has(n)) continue;
    set.add(n);
    if (n.children) {
      for (const c of n.children) stack.push(c);
    }
  }
  return set;
}

export function buildBoneSegment(nodeA, nodeB, fallbackDir, fallbackLen, extendA = 0, extendB = 0) {
  if (!nodeA) return null;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  nodeA.getWorldPosition(a);
  if (nodeB) nodeB.getWorldPosition(b);
  else b.copy(a).addScaledVector(fallbackDir, fallbackLen);
  const dir = b.clone().sub(a);
  const len = dir.length();
  if (len < 1e-4) dir.copy(fallbackDir).normalize();
  else dir.divideScalar(len);
  if (extendA) a.addScaledVector(dir, -extendA);
  if (extendB) b.addScaledVector(dir, extendB);
  return {a, b};
}

/**
 * Rest-pose arm & flared-cuff collider radius fitter.
 * Uses only VRM humanoid bone object references so it works on any humanoid rig.
 */
export function autoFitArmColliders(vrm, excludeMesh, options = {}) {
  vrm.scene.updateMatrixWorld(true);
  const h = vrm.humanoid;
  const bone = n => h.getRawBoneNode(n);
  const meshes = [];
  vrm.scene.traverse(o => {
    if (o.isSkinnedMesh && o !== excludeMesh && o.skeleton && o.geometry?.attributes?.position) {
      meshes.push(o);
    }
  });

  const maxOutlier = options.armFitMaxOutlier ?? 0.25;
  const minWeight = options.armFitMinWeight ?? 0.30;
  const pad = options.armFitPad ?? 0.004;
  const maxUpperR = options.upperArmMaxRadius ?? 0.062;
  const maxForearmR = options.forearmMaxRadius ?? 0.082;
  const maxCuffR = options.cuffMaxRadius ?? 0.085;
  const maxWristR = options.wristMaxRadius ?? 0.062;
  const maxHandR = options.handMaxRadius ?? 0.056;

  const v = new THREE.Vector3();
  const a = new THREE.Vector3();
  const va = new THREE.Vector3();

  function measureSide(upperNode, lowerNode, handNode, midNode) {
    const upperSet = upperNode ? new Set([upperNode]) : new Set();
    const lowerSet = lowerNode ? new Set([lowerNode]) : new Set();
    const handSet = collectBoneSubtree(handNode);

    const upperD = [];
    const foreProxD = [];
    const foreDistD = [];
    const handProxD = [];
    const handDistD = [];

    const hasUpper = upperNode && lowerNode;
    const hasLower = lowerNode && handNode;
    const hasHand = handNode && midNode;

    const uA = new THREE.Vector3(), uB = new THREE.Vector3(), uAB = new THREE.Vector3();
    const lA = new THREE.Vector3(), lB = new THREE.Vector3(), lAB = new THREE.Vector3();
    const hA = new THREE.Vector3(), hB = new THREE.Vector3(), hAB = new THREE.Vector3();
    if (hasUpper) { upperNode.getWorldPosition(uA); lowerNode.getWorldPosition(uB); uAB.subVectors(uB, uA); }
    if (hasLower) { lowerNode.getWorldPosition(lA); handNode.getWorldPosition(lB); lAB.subVectors(lB, lA); }
    if (hasHand) { handNode.getWorldPosition(hA); midNode.getWorldPosition(hB); hAB.subVectors(hB, hA); }
    const uLenSq = Math.max(1e-8, uAB.lengthSq());
    const lLenSq = Math.max(1e-8, lAB.lengthSq());
    const hLenSq = Math.max(1e-8, hAB.lengthSq());

    for (const mesh of meshes) {
      const pos = mesh.geometry.attributes.position;
      const si = mesh.geometry.attributes.skinIndex;
      const sw = mesh.geometry.attributes.skinWeight;
      if (!si || !sw) continue;
      const bones = mesh.skeleton.bones;
      for (let i = 0; i < pos.count; i++) {
        let wu = 0, wl = 0, wh = 0;
        for (let k = 0; k < 4; k++) {
          const w = sw.getComponent(i, k);
          if (w <= 0) continue;
          const bn = bones[si.getComponent(i, k)];
          if (!bn) continue;
          if (upperSet.has(bn)) wu += w;
          if (lowerSet.has(bn)) wl += w;
          if (handSet.has(bn)) wh += w;
        }
        if (wu < minWeight && wl < minWeight && wh < minWeight) continue;
        v.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
        if (wu >= minWeight && hasUpper) {
          va.subVectors(v, uA);
          const t = clamp(va.dot(uAB) / uLenSq, 0, 1);
          const d = a.copy(uA).addScaledVector(uAB, t).distanceTo(v);
          if (d < maxOutlier) upperD.push(d);
        }
        if (wl >= minWeight && hasLower) {
          va.subVectors(v, lA);
          const t = clamp(va.dot(lAB) / lLenSq, 0, 1);
          const d = a.copy(lA).addScaledVector(lAB, t).distanceTo(v);
          if (d < maxOutlier) {
            if (t < 0.55) foreProxD.push(d);
            else foreDistD.push(d);
          }
        }
        if (wh >= minWeight && hasHand) {
          va.subVectors(v, hA);
          const t = clamp(va.dot(hAB) / hLenSq, 0, 1);
          const d = a.copy(hA).addScaledVector(hAB, t).distanceTo(v);
          if (d < maxOutlier) {
            if (t < 0.45) handProxD.push(d);
            else handDistD.push(d);
          }
        }
      }
    }

    upperD.sort((x, y) => x - y);
    foreProxD.sort((x, y) => x - y);
    foreDistD.sort((x, y) => x - y);
    handProxD.sort((x, y) => x - y);
    handDistD.sort((x, y) => x - y);

    const upperArm = clamp(quantile(upperD, 0.85) + pad, 0.045, maxUpperR);
    const forearmProx = clamp(quantile(foreProxD, 0.90) + pad, 0.048, maxForearmR);
    const cuff = clamp(quantile(foreDistD, 0.85) + pad, forearmProx, maxCuffR);
    const wrist = clamp(quantile(handProxD, 0.85) + pad, 0.046, maxWristR);
    const hand = clamp(quantile(handDistD, 0.88) + pad, 0.042, maxHandR);
    return {upperArm, forearmProx, cuff, wrist, hand};
  }

  const L = measureSide(bone('leftUpperArm'), bone('leftLowerArm'), bone('leftHand'), bone('leftMiddleDistal'));
  const R = measureSide(bone('rightUpperArm'), bone('rightLowerArm'), bone('rightHand'), bone('rightMiddleDistal'));
  const upperArmRadius = Math.max(L.upperArm, R.upperArm);
  const forearmRadius = Math.max(L.forearmProx, R.forearmProx);
  const cuffRadius = Math.max(L.cuff, R.cuff);
  const wristRadius = Math.max(L.wrist, R.wrist);
  const handRadius = Math.max(L.hand, R.hand);

  return {
    upperArmRadius: +upperArmRadius.toFixed(4),
    forearmRadius: +forearmRadius.toFixed(4),
    cuffRadius: +cuffRadius.toFixed(4),
    wristRadius: +wristRadius.toFixed(4),
    handRadius: +handRadius.toFixed(4),
    useCuffCollider: cuffRadius > forearmRadius + 0.010,
    useWristCollider: wristRadius > handRadius + 0.012,
    left: L,
    right: R,
  };
}

function makeShortSeg(nodeA, nodeB, tMid, halfLen, fallbackDir) {
  if (!nodeA || !nodeB) return null;
  const pa = new THREE.Vector3();
  const pb = new THREE.Vector3();
  nodeA.getWorldPosition(pa);
  nodeB.getWorldPosition(pb);
  const dir = pb.clone().sub(pa);
  const len = dir.length();
  if (len < 1e-4) dir.copy(fallbackDir).normalize();
  else dir.divideScalar(len);
  const c = pa.clone().lerp(pb, tMid);
  return {
    a: c.clone().addScaledVector(dir, -halfLen),
    b: c.clone().addScaledVector(dir, halfLen),
  };
}

export function sampleBodyCapsules(vrm, cfg, radii) {
  const h = vrm.humanoid;
  const bone = n => h.getRawBoneNode(n);
  const up = new THREE.Vector3(0, 1, 0);
  const lLower = bone('leftLowerArm'), lHand = bone('leftHand'), lMid = bone('leftMiddleDistal');
  const rLower = bone('rightLowerArm'), rHand = bone('rightHand'), rMid = bone('rightMiddleDistal');

  const lHandDir = new THREE.Vector3(1, 0, 0);
  if (lLower && lHand) {
    lLower.getWorldPosition(lHandDir);
    const hp = new THREE.Vector3();
    lHand.getWorldPosition(hp);
    lHandDir.subVectors(hp, lHandDir).normalize();
  }
  const rHandDir = new THREE.Vector3(-1, 0, 0);
  if (rLower && rHand) {
    rLower.getWorldPosition(rHandDir);
    const hp = new THREE.Vector3();
    rHand.getWorldPosition(hp);
    rHandDir.subVectors(hp, rHandDir).normalize();
  }

  const specs = [
    {id: 'pelvis', isArm: false, radius: radii.pelvis, seg: buildBoneSegment(bone('hips'), bone('spine'), up, 0.14, 0.09, -0.02)},
    {id: 'upperLegL', isArm: false, radius: radii.upperLeg, seg: buildBoneSegment(bone('leftUpperLeg'), bone('leftLowerLeg'), new THREE.Vector3(0, -1, 0), 0.36, 0, 0)},
    {id: 'upperLegR', isArm: false, radius: radii.upperLeg, seg: buildBoneSegment(bone('rightUpperLeg'), bone('rightLowerLeg'), new THREE.Vector3(0, -1, 0), 0.36, 0, 0)},
    {id: 'lowerLegL', isArm: false, radius: radii.lowerLeg, seg: buildBoneSegment(bone('leftLowerLeg'), bone('leftFoot'), new THREE.Vector3(0, -1, 0), 0.36, 0, 0)},
    {id: 'lowerLegR', isArm: false, radius: radii.lowerLeg, seg: buildBoneSegment(bone('rightLowerLeg'), bone('rightFoot'), new THREE.Vector3(0, -1, 0), 0.36, 0, 0)},
    {id: 'upperArmL', isArm: true, radius: radii.upperArm, seg: buildBoneSegment(bone('leftUpperArm'), lLower, new THREE.Vector3(1, 0, 0), 0.24, -0.04, -0.01)},
    {id: 'upperArmR', isArm: true, radius: radii.upperArm, seg: buildBoneSegment(bone('rightUpperArm'), rLower, new THREE.Vector3(-1, 0, 0), 0.24, -0.04, -0.01)},
    {id: 'forearmL', isArm: true, radius: radii.forearm, seg: buildBoneSegment(lLower, lHand, lHandDir, 0.22, -0.01, -0.01)},
    {id: 'forearmR', isArm: true, radius: radii.forearm, seg: buildBoneSegment(rLower, rHand, rHandDir, 0.22, -0.01, -0.01)},
    {id: 'handL', isArm: true, radius: radii.hand, seg: buildBoneSegment(lHand, lMid, lHandDir, 0.13, -0.01, -0.01)},
    {id: 'handR', isArm: true, radius: radii.hand, seg: buildBoneSegment(rHand, rMid, rHandDir, 0.13, -0.01, -0.01)},
  ];

  if (cfg.useCuffCollider && radii.cuff > 0) {
    specs.push(
      {id: 'cuffL', isArm: true, radius: radii.cuff, seg: makeShortSeg(lLower, lHand, 0.78, 0.035, lHandDir)},
      {id: 'cuffR', isArm: true, radius: radii.cuff, seg: makeShortSeg(rLower, rHand, 0.78, 0.035, rHandDir)},
    );
  }
  if (cfg.useWristCollider && radii.wrist > 0) {
    specs.push(
      {id: 'wristL', isArm: true, radius: radii.wrist, seg: makeShortSeg(lHand, lMid, 0.18, 0.025, lHandDir)},
      {id: 'wristR', isArm: true, radius: radii.wrist, seg: makeShortSeg(rHand, rMid, 0.18, 0.025, rHandDir)},
    );
  }

  const yAxis = new THREE.Vector3(0, 1, 0);
  return specs.filter(s => s.seg).map(s => {
    const center = s.seg.a.clone().add(s.seg.b).multiplyScalar(0.5);
    const axis = s.seg.b.clone().sub(s.seg.a);
    const len = axis.length();
    const halfH = Math.max(0.01, len * 0.5);
    if (len > 1e-5) axis.divideScalar(len);
    else axis.set(0, 1, 0);
    const quat = new THREE.Quaternion().setFromUnitVectors(yAxis, axis);
    return {id: s.id, isArm: s.isArm, radius: s.radius, halfH, center, quat};
  });
}
