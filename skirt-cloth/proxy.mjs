import * as THREE from 'three';

export function smoothstep(x) {
  const t = Math.max(0, Math.min(1, x));
  return t * t * (3 - 2 * t);
}

/**
 * Locate the primary skirt SkinnedMesh on a VRM without character-specific names.
 * Prefers standalone meshes whose name matches `/skirt|裙/i` (excluding hair/tail/bow),
 * and falls back to meshes predominantly weighted (>60%) to skirt-named bones.
 */
export function detectSkirtMesh(vrm, options = {}) {
  const meshes = [];
  vrm.scene.traverse(o => { if (o.isSkinnedMesh) meshes.push(o); });
  if (options.skirtName) {
    const exact = meshes.find(o => o.name === options.skirtName);
    if (!exact) throw new Error(`SkinnedMesh not found: ${options.skirtName}`);
    return exact;
  }
  const byName = meshes
    .filter(o => /skirt|裙/i.test(o.name) && !/hair|tail|bow|ribbon|发/i.test(o.name))
    .sort((a, b) => (b.geometry?.attributes?.position?.count ?? 0) - (a.geometry?.attributes?.position?.count ?? 0));
  if (byName.length) return byName[0];

  let best = null;
  let bestScore = 0;
  for (const m of meshes) {
    const si = m.geometry?.attributes?.skinIndex;
    const sw = m.geometry?.attributes?.skinWeight;
    const bones = m.skeleton?.bones;
    if (!si || !sw || !bones) continue;
    let totalW = 0;
    let skirtW = 0;
    for (let i = 0; i < si.count; i++) {
      for (let k = 0; k < 4; k++) {
        const w = sw.getComponent(i, k);
        if (w <= 0) continue;
        totalW += w;
        if (/skirt|裙/i.test(bones[si.getComponent(i, k)]?.name || '')) skirtW += w;
      }
    }
    const frac = totalW > 0 ? skirtW / totalW : 0;
    if (frac > 0.60 && frac * si.count > bestScore) {
      bestScore = frac * si.count;
      best = m;
    }
  }
  if (!best) throw new Error('Could not auto-detect a skirt SkinnedMesh');
  return best;
}

/**
 * Weld a skirt SkinnedMesh in rest world space, extract its largest connected
 * shell as a soft-body proxy (preserving open-front slits without cylindrical
 * wrapping), and build a 4-influence displacement transfer binding back to all
 * render vertices (including minor decorative islands on the same side).
 */
export function buildSkirtProxyBinding(skirtMesh, options = {}) {
  const weldScale = options.weldScale ?? 5000; // 0.2 mm
  const pos = skirtMesh.geometry.attributes.position;
  const idx = skirtMesh.geometry.index;
  if (!idx) throw new Error('Expected indexed skirt geometry');

  skirtMesh.updateMatrixWorld(true);
  const vCount = pos.count;
  const worldRest = new Float32Array(vCount * 3);
  const wMap = new Map();
  const vToW = new Int32Array(vCount);
  const wPos = [];
  const p = new THREE.Vector3();
  let skirtMinY = Infinity;
  let skirtMaxY = -Infinity;

  // Detect whether the skirt has both skirt-named bones and rigid (hips/spine/pelvis) bones
  const useSkinPin = options.useSkinPin !== false;
  const si = skirtMesh.geometry.attributes.skinIndex;
  const sw = skirtMesh.geometry.attributes.skinWeight;
  const bones = skirtMesh.skeleton?.bones;
  const vertSkinPinW = new Float32Array(vCount);
  let hasSkinPin = false;
  if (useSkinPin && skirtMesh.isSkinnedMesh && si && sw && bones?.length) {
    let hasSkirtBone = false;
    let hasRigidBone = false;
    const isSkirtBone = new Uint8Array(bones.length);
    for (let bi = 0; bi < bones.length; bi++) {
      if (/skirt|裙/i.test(bones[bi]?.name || '')) {
        isSkirtBone[bi] = 1;
        hasSkirtBone = true;
      } else {
        hasRigidBone = true;
      }
    }
    if (hasSkirtBone && hasRigidBone) {
      hasSkinPin = true;
      for (let i = 0; i < vCount; i++) {
        let rigidW = 0;
        for (let k = 0; k < 4; k++) {
          const w = sw.getComponent(i, k);
          if (w <= 0) continue;
          const bIdx = si.getComponent(i, k);
          if (bIdx >= 0 && bIdx < isSkirtBone.length && !isSkirtBone[bIdx]) rigidW += w;
        }
        rigidW = Math.max(0, Math.min(1, rigidW));
        vertSkinPinW[i] = smoothstep((rigidW - 0.35) / 0.50);
      }
    }
  }

  const wMaxSkinPinW = [];
  for (let i = 0; i < vCount; i++) {
    p.fromBufferAttribute(pos, i).applyMatrix4(skirtMesh.matrixWorld);
    worldRest[i * 3] = p.x;
    worldRest[i * 3 + 1] = p.y;
    worldRest[i * 3 + 2] = p.z;
    if (p.y < skirtMinY) skirtMinY = p.y;
    if (p.y > skirtMaxY) skirtMaxY = p.y;
    const key = `${Math.round(p.x * weldScale)},${Math.round(p.y * weldScale)},${Math.round(p.z * weldScale)}`;
    let wid = wMap.get(key);
    if (wid === undefined) {
      wid = wPos.length;
      wMap.set(key, wid);
      wPos.push([p.x, p.y, p.z]);
      wMaxSkinPinW.push(vertSkinPinW[i]);
    } else if (vertSkinPinW[i] > wMaxSkinPinW[wid]) {
      wMaxSkinPinW[wid] = vertSkinPinW[i];
    }
    vToW[i] = wid;
  }

  // Derive waist pin height and fade span relative to hips / skirt height when omitted
  const hipsY = options.hipsY ?? (skirtMinY + (skirtMaxY - skirtMinY) * 0.85);
  const pinY = options.pinY ?? Math.min(skirtMaxY - 0.04, hipsY + Math.max(0.05, (skirtMaxY - hipsY) * 0.58));
  const fadeSpan = options.fadeSpan ?? Math.max(0.055, (skirtMaxY - skirtMinY) * 0.075);

  const adj = Array.from({length: wPos.length}, () => new Set());
  const wTris = [];
  const triSeen = new Set();
  for (let t = 0; t < idx.count; t += 3) {
    const a = vToW[idx.getX(t)];
    const b = vToW[idx.getX(t + 1)];
    const c = vToW[idx.getX(t + 2)];
    if (a === b || b === c || c === a) continue;
    adj[a].add(b); adj[b].add(a);
    adj[b].add(c); adj[c].add(b);
    adj[c].add(a); adj[a].add(c);
    const tk = [a, b, c].sort((x, y) => x - y).join(',');
    if (!triSeen.has(tk)) {
      triSeen.add(tk);
      wTris.push([a, b, c]);
    }
  }

  const visited = new Uint8Array(wPos.length);
  const comps = [];
  for (let i = 0; i < wPos.length; i++) {
    if (visited[i]) continue;
    const q = [i];
    const comp = [];
    visited[i] = 1;
    while (q.length) {
      const u = q.pop();
      comp.push(u);
      for (const nb of adj[u]) {
        if (!visited[nb]) {
          visited[nb] = 1;
          q.push(nb);
        }
      }
    }
    comps.push(comp);
  }
  comps.sort((a, b) => b.length - a.length);
  const mainComp = comps[0];
  const oldToRawProxy = new Int32Array(wPos.length).fill(-1);
  const rawVerts = [];
  const rawPinWeights = new Float32Array(mainComp.length);
  for (let pi = 0; pi < mainComp.length; pi++) {
    const wi = mainComp[pi];
    oldToRawProxy[wi] = pi;
    const xyz = wPos[wi];
    rawVerts.push(xyz);
    const yPinW = 1 - smoothstep((pinY - xyz[1]) / fadeSpan);
    const skinPinW = hasSkinPin ? wMaxSkinPinW[wi] : 0;
    rawPinWeights[pi] = Math.max(yPinW, skinPinW);
  }

  const rawTriangles = [];
  for (const [a, b, c] of wTris) {
    const pa = oldToRawProxy[a];
    const pb = oldToRawProxy[b];
    const pc = oldToRawProxy[c];
    if (pa >= 0 && pb >= 0 && pc >= 0) rawTriangles.push([pa, pb, pc]);
  }

  // Topology-preserving spatial clustering (opt-in via proxyCellSize > 0).
  // Default is 0 (full welded shell) because coarse clustering increases p99 edge
  // stretch on pleated/multi-layer skirts while WASM cleanup already meets <10 ms/frame.
  const proxyCellSize = options.proxyCellSize ?? 0;
  let proxyVertices = rawVerts;
  let proxyTriangles = rawTriangles;
  let proxyPinWeights = rawPinWeights;
  const oldToProxy = new Int32Array(wPos.length).fill(-1);
  let clusterAdj = null;

  if (proxyCellSize > 0 && mainComp.length > 600) {
    const invCell = 1 / proxyCellSize;
    const cellKey = new Array(mainComp.length);
    const cellBuckets = new Map();
    for (let pi = 0; pi < mainComp.length; pi++) {
      const [x, y, z] = rawVerts[pi];
      const k = `${Math.round(x * invCell)},${Math.round(y * invCell)},${Math.round(z * invCell)}`;
      cellKey[pi] = k;
      let b = cellBuckets.get(k);
      if (!b) { b = []; cellBuckets.set(k, b); }
      b.push(pi);
    }

    const rawToCluster = new Int32Array(mainComp.length).fill(-1);
    const cVerts = [];
    const cPins = [];
    for (const [, members] of cellBuckets) {
      if (members.length === 1) {
        const pi = members[0];
        const cid = cVerts.length;
        rawToCluster[pi] = cid;
        cVerts.push(rawVerts[pi]);
        cPins.push(rawPinWeights[pi]);
        continue;
      }
      const inCell = new Set(members);
      const localSeen = new Set();
      for (const start of members) {
        if (localSeen.has(start)) continue;
        const q = [start];
        const grp = [];
        localSeen.add(start);
        while (q.length) {
          const u = q.pop();
          grp.push(u);
          const wiU = mainComp[u];
          for (const wiNb of adj[wiU]) {
            const nb = oldToRawProxy[wiNb];
            if (nb >= 0 && inCell.has(nb) && !localSeen.has(nb)) {
              localSeen.add(nb);
              q.push(nb);
            }
          }
        }
        const cid = cVerts.length;
        let sx = 0, sy = 0, sz = 0, pinSum = 0, anyPinned = false;
        for (const u of grp) {
          rawToCluster[u] = cid;
          const xyz = rawVerts[u];
          sx += xyz[0]; sy += xyz[1]; sz += xyz[2];
          const pw = rawPinWeights[u];
          if (pw >= 0.999) anyPinned = true;
          pinSum += pw;
        }
        const invN = 1 / grp.length;
        cVerts.push([sx * invN, sy * invN, sz * invN]);
        cPins.push(anyPinned ? 1 : pinSum * invN);
      }
    }

    const cTris = [];
    const cTriSeen = new Set();
    clusterAdj = Array.from({length: cVerts.length}, () => new Set());
    for (const [pa, pb, pc] of rawTriangles) {
      const ca = rawToCluster[pa];
      const cb = rawToCluster[pb];
      const cc = rawToCluster[pc];
      if (ca === cb || cb === cc || cc === ca) continue;
      const tk = ca < cb
        ? (cb < cc ? `${ca},${cb},${cc}` : (ca < cc ? `${ca},${cc},${cb}` : `${cc},${ca},${cb}`))
        : (ca < cc ? `${cb},${ca},${cc}` : (cb < cc ? `${cb},${cc},${ca}` : `${cc},${cb},${ca}`));
      if (!cTriSeen.has(tk)) {
        cTriSeen.add(tk);
        cTris.push([ca, cb, cc]);
        clusterAdj[ca].add(cb); clusterAdj[cb].add(ca);
        clusterAdj[cb].add(cc); clusterAdj[cc].add(cb);
        clusterAdj[cc].add(ca); clusterAdj[ca].add(cc);
      }
    }

    for (let pi = 0; pi < mainComp.length; pi++) {
      oldToProxy[mainComp[pi]] = rawToCluster[pi];
    }
    proxyVertices = cVerts;
    proxyTriangles = cTris;
    proxyPinWeights = Float32Array.from(cPins);
  } else {
    for (let pi = 0; pi < mainComp.length; pi++) {
      oldToProxy[mainComp[pi]] = pi;
    }
  }

  const influences = new Array(vCount);
  const weights = new Array(vCount);
  const gain = new Array(vCount);
  let minorMapped = 0;

  for (let v = 0; v < vCount; v++) {
    const x = worldRest[v * 3];
    const y = worldRest[v * 3 + 1];
    const z = worldRest[v * 3 + 2];
    const yGain = smoothstep((pinY - y) / fadeSpan);
    const skinPinW = hasSkinPin ? vertSkinPinW[v] : 0;
    gain[v] = Math.min(yGain, 1 - skinPinW);

    const pi = oldToProxy[vToW[v]];
    if (pi >= 0) {
      if (clusterAdj && clusterAdj[pi].size > 0) {
        const pv = proxyVertices[pi];
        const cands = [[Math.hypot(x - pv[0], y - pv[1], z - pv[2]), pi]];
        for (const nb of clusterAdj[pi]) {
          const nv = proxyVertices[nb];
          cands.push([Math.hypot(x - nv[0], y - nv[1], z - nv[2]), nb]);
        }
        cands.sort((a, b) => a[0] - b[0]);
        const top4 = cands.slice(0, Math.min(4, cands.length));
        while (top4.length < 4) top4.push(top4[top4.length - 1]);
        const invD = top4.map(([d]) => 1 / (d + 0.005));
        const sum = invD.reduce((s, w) => s + w, 0);
        influences[v] = top4.map(([, k]) => k);
        weights[v] = invD.map(w => w / sum);
      } else {
        influences[v] = [pi, pi, pi, pi];
        weights[v] = [1, 0, 0, 0];
      }
      continue;
    }

    minorMapped++;
    const sameSide = [];
    const anySide = [];
    for (let k = 0; k < proxyVertices.length; k++) {
      const pv = proxyVertices[k];
      const d = Math.hypot(x - pv[0], y - pv[1], z - pv[2]);
      anySide.push([d, k]);
      if (Math.abs(x) < 0.02 || pv[0] * x >= -0.005) sameSide.push([d, k]);
    }
    const pool = sameSide.length >= 4 ? sameSide : anySide;
    pool.sort((a, b) => a[0] - b[0]);
    const top4 = pool.slice(0, Math.min(4, pool.length));
    while (top4.length < 4) top4.push(top4[top4.length - 1]);
    const invD = top4.map(([d]) => 1 / (d + 1e-4));
    const sum = invD.reduce((s, w) => s + w, 0);
    influences[v] = top4.map(([, k]) => k);
    weights[v] = invD.map(w => w / sum);
  }

  const binding = {
    version: 1,
    vertexCount: vCount,
    proxyVertexCount: proxyVertices.length,
    influences,
    weights,
    gain,
  };

  return {
    binding,
    proxyVertices,
    proxyTriangles,
    proxyPinWeights,
    worldRest,
    pinY,
    fadeSpan,
    stats: {
      renderVerts: vCount,
      weldedVerts: wPos.length,
      proxyVerts: proxyVertices.length,
      proxyTris: proxyTriangles.length,
      islands: comps.length,
      minorIslandRenderVerts: minorMapped,
      pinnedProxyVerts: Array.from(proxyPinWeights).filter(w => w >= 0.999).length,
      pinY: +pinY.toFixed(4),
      fadeSpan: +fadeSpan.toFixed(4),
      proxyCellSize: mainComp.length > 600 ? proxyCellSize : 0,
      hasSkinPin,
    },
  };
}

/**
 * Compile a 4-influence displacement transfer function from proxy vertices
 * onto a high-resolution render mesh while keeping seams, UVs and indices intact.
 */
export function bindClothTransfer(binding) {
  const {vertexCount, proxyVertexCount, influences, weights, gain} = binding;
  if (
    binding.version !== 1 ||
    !Number.isSafeInteger(vertexCount) ||
    !Number.isSafeInteger(proxyVertexCount) ||
    influences.length !== vertexCount ||
    weights.length !== vertexCount ||
    gain.length !== vertexCount
  ) {
    throw new Error('Unexpected cloth transfer binding');
  }
  const index = new Uint32Array(vertexCount * 4);
  const factors = new Float32Array(vertexCount * 4);
  for (let v = 0; v < vertexCount; v++) {
    let total = 0;
    if (influences[v].length !== 4 || weights[v].length !== 4 || !(gain[v] >= 0 && gain[v] <= 1)) {
      throw new Error(`Invalid cloth transfer row ${v}`);
    }
    for (let j = 0; j < 4; j++) {
      const k = influences[v][j];
      const w = weights[v][j];
      if (!Number.isSafeInteger(k) || k < 0 || k >= proxyVertexCount || !(w >= 0 && w <= 1)) {
        throw new Error(`Invalid cage weight at ${v}`);
      }
      index[4 * v + j] = k * 3;
      factors[4 * v + j] = w * gain[v];
      total += w;
    }
    if (Math.abs(total - 1) > 1e-5) throw new Error(`Unnormalized cage binding at ${v}`);
  }
  return (base, reference, solved, dst) => {
    if (
      base.length !== vertexCount * 3 ||
      dst.length !== base.length ||
      solved.length !== proxyVertexCount * 3 ||
      reference.length !== solved.length
    ) {
      throw new Error('Cloth input does not match the model binding');
    }
    for (let vertex = 0; vertex < vertexCount; vertex++) {
      const p = vertex * 3;
      const row = vertex * 4;
      for (let axis = 0; axis < 3; axis++) {
        let value = base[p + axis];
        for (let j = 0; j < 4; j++) {
          const k = index[row + j] + axis;
          value += (solved[k] - reference[k]) * factors[row + j];
        }
        dst[p + axis] = value;
      }
    }
    return dst;
  };
}

export function updateRenderSkirt({mesh, base, reference, solved, apply, recomputeNormals = true}) {
  if (mesh.isSkinnedMesh) throw new Error('Expected the post-skin render mesh');
  const position = mesh.geometry.getAttribute('position');
  apply(base, reference, solved, position.array);
  position.needsUpdate = true;
  if (recomputeNormals) mesh.geometry.computeVertexNormals();
  mesh.geometry.computeBoundingSphere();
}
