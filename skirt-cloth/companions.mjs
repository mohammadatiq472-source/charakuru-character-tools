import * as THREE from 'three';
import {smoothstep} from './proxy.mjs';

/**
 * Auto-detect and bind companion skirt trim / ruffled hem vertices split onto
 * other SkinnedMeshes (e.g. separate material slots weighted >= 95% to the
 * primary skirt's non-body bones) so they follow the same soft-body proxy.
 */
export function bindCompanionSkirtMeshes(vrm, origSkirt, hipsNode, proxy, options = {}) {
  const h = vrm.humanoid;
  const bone = n => h?.getRawBoneNode?.(n) ?? null;
  const excludeBodyBones = new Set([
    hipsNode,
    bone('spine'),
    bone('chest'),
    bone('upperChest'),
    bone('leftUpperLeg'),
    bone('rightUpperLeg'),
  ].filter(Boolean));

  const skirtBones = new Set();
  const oSI = origSkirt.geometry.attributes.skinIndex;
  const oSW = origSkirt.geometry.attributes.skinWeight;
  const oBones = origSkirt.skeleton?.bones ?? [];
  if (oSI && oSW) {
    for (let i = 0; i < oSI.count; i++) {
      for (let k = 0; k < 4; k++) {
        if (oSW.getComponent(i, k) > 0.10) {
          const bn = oBones[oSI.getComponent(i, k)];
          if (bn && !excludeBodyBones.has(bn)) skirtBones.add(bn);
        }
      }
    }
  }
  if (!skirtBones.size) return [];

  const pinY = options.pinY ?? proxy.pinY;
  const fadeSpan = options.fadeSpan ?? proxy.fadeSpan;
  const snapDist = options.companionSnapDist ?? 0.015;
  const minPureWeight = options.companionMinWeight ?? 0.95;
  const proxyCount = proxy.proxyVertices.length;
  const tmpP = new THREE.Vector3();
  const companions = [];

  vrm.scene.traverse(m => {
    if (!m.isSkinnedMesh || m === origSkirt || !m.skeleton || !m.geometry?.attributes?.skinIndex) return;
    const hipsIdx = m.skeleton.bones.indexOf(hipsNode);
    if (hipsIdx < 0) return;

    const si = m.geometry.attributes.skinIndex;
    const sw = m.geometry.attributes.skinWeight;
    const pos = m.geometry.attributes.position;
    const bones = m.skeleton.bones;
    const matched = [];
    for (let i = 0; i < si.count; i++) {
      let ws = 0;
      for (let k = 0; k < 4; k++) {
        const bn = bones[si.getComponent(i, k)];
        if (bn && skirtBones.has(bn)) ws += sw.getComponent(i, k);
      }
      if (ws >= minPureWeight) matched.push(i);
    }
    if (!matched.length) return;

    const n = matched.length;
    const verts = new Int32Array(n);
    const restW = new Float32Array(n * 3);
    const inf = new Uint32Array(n * 4);
    const wgt = new Float32Array(n * 4);
    const gain = new Float32Array(n);
    let maxRestDist = 0;

    for (let ci = 0; ci < n; ci++) {
      const vi = matched[ci];
      verts[ci] = vi;
      tmpP.fromBufferAttribute(pos, vi).applyMatrix4(m.matrixWorld);
      const x = tmpP.x;
      const y = tmpP.y;
      const z = tmpP.z;
      restW[ci * 3] = x;
      restW[ci * 3 + 1] = y;
      restW[ci * 3 + 2] = z;
      gain[ci] = smoothstep((pinY - y) / fadeSpan);

      const sameSide = [];
      const anySide = [];
      for (let pk = 0; pk < proxyCount; pk++) {
        const pv = proxy.proxyVertices[pk];
        const d = Math.hypot(x - pv[0], y - pv[1], z - pv[2]);
        anySide.push([d, pk]);
        if (Math.abs(x) < 0.02 || pv[0] * x >= -0.005) sameSide.push([d, pk]);
      }
      const pool = sameSide.length >= 4 ? sameSide : anySide;
      pool.sort((a, b) => a[0] - b[0]);
      const top4 = pool.slice(0, Math.min(4, pool.length));
      while (top4.length < 4) top4.push(top4[top4.length - 1]);
      if (top4[0][0] > maxRestDist) maxRestDist = top4[0][0];

      if (top4[0][0] < snapDist) {
        inf[ci * 4] = top4[0][1];
        wgt[ci * 4] = 1;
        for (let j = 1; j < 4; j++) {
          inf[ci * 4 + j] = top4[0][1];
          wgt[ci * 4 + j] = 0;
        }
      } else {
        const invD = top4.map(([d]) => 1 / (d * d + 1e-6));
        const sum = invD.reduce((s, w) => s + w, 0);
        for (let j = 0; j < 4; j++) {
          inf[ci * 4 + j] = top4[j][1];
          wgt[ci * 4 + j] = invD[j] / sum;
        }
      }
    }

    const origGeo = m.geometry;
    const compGeo = origGeo.clone();
    compGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(origGeo.attributes.position.array), 3));
    const newSI = compGeo.attributes.skinIndex.clone();
    const newSW = compGeo.attributes.skinWeight.clone();
    for (let ci = 0; ci < n; ci++) {
      const vi = matched[ci];
      newSI.setXYZW(vi, hipsIdx, 0, 0, 0);
      newSW.setXYZW(vi, 1, 0, 0, 0);
    }
    newSI.needsUpdate = true;
    newSW.needsUpdate = true;
    compGeo.setAttribute('skinIndex', newSI);
    compGeo.setAttribute('skinWeight', newSW);

    companions.push({
      mesh: m,
      origGeo,
      compGeo,
      hipsIdx,
      verts,
      restW,
      inf,
      wgt,
      gain,
      maxRestDistMm: +(maxRestDist * 1000).toFixed(1),
    });
  });

  return companions;
}

export function updateCompanionSkirtMeshes(companions, curHipsMat, solvedProxyXYZ, refMovedXYZ) {
  if (!companions?.length) return;
  const mBone = new THREE.Matrix4();
  const mHipsSkin = new THREE.Matrix4();
  const mInv = new THREE.Matrix4();
  const bW = new THREE.Vector3();
  const pL = new THREE.Vector3();
  for (const c of companions) {
    c.mesh.skeleton.update();
    mBone.fromArray(c.mesh.skeleton.boneMatrices, c.hipsIdx * 16);
    mHipsSkin
      .multiplyMatrices(c.mesh.matrixWorld, c.mesh.bindMatrixInverse)
      .multiply(mBone)
      .multiply(c.mesh.bindMatrix);
    mInv.copy(mHipsSkin).invert();
    const posAttr = c.compGeo.attributes.position;
    const n = c.verts.length;
    for (let ci = 0; ci < n; ci++) {
      const vi = c.verts[ci];
      const bi = ci * 3;
      bW.set(c.restW[bi], c.restW[bi + 1], c.restW[bi + 2]).applyMatrix4(curHipsMat);
      const g = c.gain[ci];
      let dx = 0, dy = 0, dz = 0;
      const row = ci * 4;
      for (let j = 0; j < 4; j++) {
        const pk3 = c.inf[row + j] * 3;
        const w = c.wgt[row + j] * g;
        dx += (solvedProxyXYZ[pk3] - refMovedXYZ[pk3]) * w;
        dy += (solvedProxyXYZ[pk3 + 1] - refMovedXYZ[pk3 + 1]) * w;
        dz += (solvedProxyXYZ[pk3 + 2] - refMovedXYZ[pk3 + 2]) * w;
      }
      pL.set(bW.x + dx, bW.y + dy, bW.z + dz).applyMatrix4(mInv);
      posAttr.setXYZ(vi, pL.x, pL.y, pL.z);
    }
    posAttr.needsUpdate = true;
    c.compGeo.computeBoundingSphere();
  }
}

export function setCompanionSkirtMeshesEnabled(companions, enabled) {
  for (const c of companions) c.mesh.geometry = enabled ? c.compGeo : c.origGeo;
}

export function disposeCompanionSkirtMeshes(companions) {
  for (const c of companions.splice(0)) {
    c.mesh.geometry = c.origGeo;
    c.compGeo.dispose();
  }
}
