// Long hair <-> garment contact layer.
//
// Contract (see ./README.md):
//   createHairContact(meshes, surface, options) ->
//     { step(dt), dispose(), stats, samples(), setEnabled(bool) }
//
// Runs AFTER the humanoid/spring simulation and BEFORE rendering. It never
// re-implements or replaces the spring; it layers a small world-space
// correction on top of the current (native) skinned result.
//
// Rendering strategy (post-skinning world-space proxy):
//   Each selected hair SkinnedMesh gets a sibling proxy Mesh in world space.
//   Every frame the native spring output is baked with bakeWorldPositions(), the
//   contact solver computes world corrections, and the proxy's position and
//   normal attributes are rewritten with the corrected world positions/normals.
//   The proxy clones the original MToon materials (textures untouched), so the
//   body and its outline draw through the normal MToon pipeline while the real
//   skinned mesh is hidden. setEnabled(false|true) toggles proxy vs original
//   visibility - the same animation, no reload. No original VRM data or node
//   transforms are modified; samples() always exposes native (before) and
//   corrected (after) world positions for the audit.
//
// World space, meters, Y up.

import * as THREE from 'three';
import { bakeWorldPositions } from './skinning.mjs';
import { smoothContactField } from './cage.mjs';

const DEFAULTS = {
  clearance: 0.003,       // keep hair this far off the garment surface (m)
  maxLift: 0.035,         // hard cap on any single vertex correction (m)
  searchMargin: 0.010,    // extra query radius beyond clearance (m)
  smoothIterations: 3,    // neighbour Laplacian passes per frame
  smoothLambda: 0.6,      // 0 = none, 1 = full neighbour average
  contactFloor: 1.0,      // fraction of the required contact push re-enforced
  approachTau: 0.035,     // seconds to move toward a contact target
  releaseTau: 0.090,      // seconds to spring back once contact is gone
  maxSpeed: 1.2,          // cap on correction speed (m/s)
  rootFraction: 0.12,     // top fraction of a strand kept fixed
  fullFraction: 0.72,     // below this fraction the strand is fully movable
  minMovable: 0.02,       // weights below this are treated as fixed
  epsilon: 1e-7,
  // Triangle-centre contact pass (garment collars poking through a hair
  // triangle centre that no vertex samples).
  triangleContacts: true, // enable the post-vertex triangle pass
  triangleIterations: 2,  // 1-2 correction passes per frame
  triangleDepth: 0.0,     // only act when a sample is this far inside (m)
  cageSize: 0,            // grid spacing (m); 0 disables the cage smoothing pass
  enabled: true,              // show corrected surface by default
  updateSurface: false,       // caller normally updates via body.update()
  updateWorldMatrices: true,  // refresh skin matrices for baking
};

function clamp(value, min, max) {
  return value < min ? min : value > max ? max : value;
}

function smoothstep(edge0, edge1, x) {
  if (edge1 <= edge0) return x >= edge1 ? 1 : 0;
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

function rootOf(object) {
  let node = object;
  while (node && node.parent) node = node.parent;
  return node;
}

// Reusable skinned-normal baking (matching bakeWorldPositions' palette).
const normalCaches = new WeakMap();
const normalVec = new THREE.Vector3();

function ensureNormalAttribute(geometry, count) {
  let attribute = geometry.getAttribute('normal');
  if (!attribute) {
    attribute = new THREE.BufferAttribute(new Float32Array(count * 3), 3);
    geometry.setAttribute('normal', attribute);
  }
  return attribute;
}

function bakeWorldNormals(mesh, out) {
  const geometry = mesh.geometry;
  const position = geometry.getAttribute('position');
  const normal = geometry.getAttribute('normal');
  const count = position.count;
  if (!normal) {
    out.fill(0);
    return out;
  }
  const skinIndex = geometry.getAttribute('skinIndex');
  const skinWeight = geometry.getAttribute('skinWeight');
  const plainTransform = !mesh.isSkinnedMesh || !skinIndex || !skinWeight ||
    !mesh.skeleton || !mesh.skeleton.bones.length;

  if (plainTransform) {
    const normalMatrix = new THREE.Matrix3().getNormalMatrix(mesh.matrixWorld);
    for (let i = 0; i < count; i++) {
      normalVec.fromBufferAttribute(normal, i).applyMatrix3(normalMatrix).normalize();
      out[i * 3] = normalVec.x;
      out[i * 3 + 1] = normalVec.y;
      out[i * 3 + 2] = normalVec.z;
    }
    return out;
  }

  const bones = mesh.skeleton.bones;
  const boneInverses = mesh.skeleton.boneInverses;
  let cache = normalCaches.get(mesh);
  if (!cache || cache.mats.length !== bones.length * 9) {
    cache = { mats: new Float32Array(bones.length * 9), world: new THREE.Matrix4(), tmp: new THREE.Matrix4() };
    normalCaches.set(mesh, cache);
  }
  cache.world.multiplyMatrices(mesh.matrixWorld, mesh.bindMatrixInverse);
  for (let b = 0; b < bones.length; b++) {
    cache.tmp.multiplyMatrices(cache.world, bones[b].matrixWorld)
      .multiply(boneInverses[b])
      .multiply(mesh.bindMatrix);
    const e = cache.tmp.elements;
    const o = b * 9;
    cache.mats[o] = e[0]; cache.mats[o + 1] = e[1]; cache.mats[o + 2] = e[2];
    cache.mats[o + 3] = e[4]; cache.mats[o + 4] = e[5]; cache.mats[o + 5] = e[6];
    cache.mats[o + 6] = e[8]; cache.mats[o + 7] = e[9]; cache.mats[o + 8] = e[10];
  }
  const indexArray = skinIndex.array;
  const weightArray = skinWeight.array;
  const mats = cache.mats;
  for (let i = 0; i < count; i++) {
    const x = normal.getX(i);
    const y = normal.getY(i);
    const z = normal.getZ(i);
    let X = 0, Y = 0, Z = 0;
    for (let j = i * 4; j < i * 4 + 4; j++) {
      const w = weightArray[j];
      if (!w) continue;
      const b = indexArray[j] * 9;
      X += w * (mats[b] * x + mats[b + 3] * y + mats[b + 6] * z);
      Y += w * (mats[b + 1] * x + mats[b + 4] * y + mats[b + 7] * z);
      Z += w * (mats[b + 2] * x + mats[b + 5] * y + mats[b + 8] * z);
    }
    const length = Math.sqrt(X * X + Y * Y + Z * Z) || 1;
    out[i * 3] = X / length;
    out[i * 3 + 1] = Y / length;
    out[i * 3 + 2] = Z / length;
  }
  return out;
}

export function createHairContact(meshes, surface, options = {}) {
  if (!surface || typeof surface.closest !== 'function') {
    throw new TypeError('createHairContact: surface with closest() is required');
  }

  const opts = { ...DEFAULTS, ...options };
  const list = (Array.isArray(meshes) ? meshes : [meshes]).filter(Boolean);
  // Optional secondary, front-authoritative actual-surface query (front-contact
  // .mjs). Where region(point) is true it replaces the polar shell for that
  // point; elsewhere the polar shell is used unchanged so back hair is intact.
  const frontSurface = opts.front && typeof opts.front.closest === 'function' ? opts.front : null;
  const exposureOption = opts.exposure || null;
  const minExposure = Number.isFinite(opts.minExposure) ? opts.minExposure : 0.35;
  // On a mesh that ships an author label, the final depth field (front-depth.mjs)
  // fully owns the labelled lock vertices, so the per-point front BVH push is
  // skipped for them (less work, no double handling); the untagged rest keeps the
  // original polar behaviour. For meshes without a label the generic front push
  // is opt-in (front.genericEnabled()), so ordinary characters keep the old
  // default and cannot regress from an untested surface estimate.
  const hasAuthorFn = frontSurface && typeof frontSurface.hasAuthor === 'function'
    ? (name) => frontSurface.hasAuthor(name) : () => false;
  const frontGeneric = frontSurface
    ? (typeof frontSurface.genericEnabled === 'function' ? frontSurface.genericEnabled() : true)
    : false;
  const states = [];
  const worldRoots = new Set();
  let enabled = !!opts.enabled;

  const tmpBase = new THREE.Vector3();
  const regionPoint = new THREE.Vector3();
  const out = {
    point: new THREE.Vector3(),
    normal: new THREE.Vector3(),
    distance: 0,
    signedDistance: 0,
    meshName: '',
  };

  function resolveExposure(name, count) {
    if (!exposureOption) return null;
    let arr = typeof exposureOption === 'function' ? exposureOption(name)
      : (exposureOption.get ? exposureOption.get(name) : exposureOption[name]);
    if (arr && arr.length === count) return arr;
    return null;
  }
  function inFront(x, y, z) {
    if (!frontSurface || typeof frontSurface.region !== 'function') return false;
    regionPoint.set(x, y, z);
    return frontSurface.region(regionPoint);
  }

  function triangleIndices(geometry, count) {
    if (geometry.index && geometry.index.array) return Uint32Array.from(geometry.index.array);
    const indices = new Uint32Array(count);
    for (let i = 0; i < count; i++) indices[i] = i;
    return indices;
  }

  function buildNeighbours(indices, count) {
    const sets = new Array(count);
    for (let i = 0; i < count; i++) sets[i] = new Set();
    const link = (a, b) => {
      if (a === b || a >= count || b >= count) return;
      sets[a].add(b);
      sets[b].add(a);
    };
    for (let t = 0; t + 2 < indices.length; t += 3) {
      const a = indices[t], b = indices[t + 1], c = indices[t + 2];
      link(a, b); link(b, c); link(c, a);
    }
    return sets.map((set) => Array.from(set));
  }

  function cloneMaterials(material) {
    if (Array.isArray(material)) return material.map((entry) => entry && entry.clone());
    return material ? material.clone() : new THREE.MeshBasicMaterial({ color: 0xff00ff });
  }

  function bakeBase(mesh, out3) {
    if (mesh.isSkinnedMesh) return bakeWorldPositions(mesh, out3);
    const position = mesh.geometry.getAttribute('position');
    for (let i = 0; i < position.count; i++) {
      mesh.getVertexPosition(i, tmpBase).applyMatrix4(mesh.matrixWorld);
      out3[i * 3] = tmpBase.x;
      out3[i * 3 + 1] = tmpBase.y;
      out3[i * 3 + 2] = tmpBase.z;
    }
    return out3;
  }

  // Build one state (solver buffers + world-space proxy) per hair mesh.
  for (const mesh of list) {
    if (!mesh || !mesh.geometry) continue;
    const position = mesh.geometry.getAttribute && mesh.geometry.getAttribute('position');
    if (!position) continue;
    mesh.updateWorldMatrix(true, false);

    const count = position.count;
    const baseWorld = new Float32Array(count * 3);
    bakeBase(mesh, baseWorld);

    const refY = new Float32Array(count);
    let minY = Infinity, maxY = -Infinity;
    for (let i = 0; i < count; i++) {
      const y = baseWorld[i * 3 + 1];
      refY[i] = y;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }

    // World-space proxy: clone geometry (own buffers) + clone MToon materials.
    const proxyGeometry = mesh.geometry.clone();
    ensureNormalAttribute(proxyGeometry, count);
    const proxyMaterial = cloneMaterials(mesh.material);
    const proxy = new THREE.Mesh(proxyGeometry, proxyMaterial);
    proxy.name = (mesh.name || 'hair') + '_contactProxy';
    proxy.frustumCulled = false;
    proxy.matrixAutoUpdate = false;
    proxy.matrixWorld.identity();
    const root = rootOf(mesh);
    if (root) root.add(proxy);

    const state = {
      mesh,
      name: mesh.name || (mesh.parent && mesh.parent.name) || 'hair',
      count,
      baseWorld,
      refY,
      minY,
      maxY,
      movable: new Float32Array(count),
      corr: new Float32Array(count * 3),
      target: new Float32Array(count * 3),
      smoothA: new Float32Array(count * 3),
      smoothB: new Float32Array(count * 3),
      contactNx: new Float32Array(count),
      contactNy: new Float32Array(count),
      contactNz: new Float32Array(count),
      contactMag: new Float32Array(count),
      triSum: new Float32Array(count * 3),
      triCount: new Float32Array(count),
      proxy,
      proxyGeometry,
      proxyPosition: proxyGeometry.getAttribute('position'),
      proxyNormal: proxyGeometry.getAttribute('normal'),
      originalVisible: mesh.visible,
      indices: triangleIndices(mesh.geometry, count),
      neighbours: buildNeighbours(triangleIndices(mesh.geometry, count), count),
      queryCount: 0,
      contactCount: 0,
      clippedCount: 0,
    };
    opts.back?.init(state);
    state.exposure = resolveExposure(state.name, count);
    state.author = hasAuthorFn(state.name);
    states.push(state);
    for (const r of new Set([rootOf(mesh)])) if (r) worldRoots.add(r);
    if (mesh.skeleton && mesh.skeleton.bones) {
      for (const bone of mesh.skeleton.bones) {
        const r = rootOf(bone);
        if (r) worldRoots.add(r);
      }
    }
  }

  // Movable weights: fixed near the root, enabled toward the lower region.
  const useGlobalBand = Number.isFinite(opts.rootY) && Number.isFinite(opts.floorY) &&
    opts.rootY > opts.floorY;
  for (const state of states) {
    const top = useGlobalBand ? opts.rootY : state.maxY;
    const bottom = useGlobalBand ? opts.floorY : state.minY;
    const span = Math.max(1e-4, top - bottom);
    const rootFraction = clamp(opts.rootFraction, 0, 0.98);
    const fullFraction = clamp(Math.max(opts.fullFraction, rootFraction + 1e-3), rootFraction + 1e-3, 1);
    for (let i = 0; i < state.count; i++) {
      state.movable[i] = smoothstep(rootFraction, fullFraction, clamp((top - state.refY[i]) / span, 0, 1));
      if(opts.layerWeight){
        const j=3*i,p=state.baseWorld;
        state.movable[i]*=opts.layerWeight(p[j],p[j+1],p[j+2]);
      }
    }
    // Initialise proxy with the native world pose.
    writeProxy(state, state.corr);
  }

  const stats = {
    enabled,
    mode: 'proxy',
    triangleContacts: opts.triangleContacts !== false,
    meshes: states.length,
    vertices: states.reduce((sum, s) => sum + s.count, 0),
    movableVertices: states.reduce((sum, s) => {
      let n = 0;
      for (let i = 0; i < s.count; i++) if (s.movable[i] > opts.minMovable) n++;
      return sum + n;
    }, 0),
    meshNames: states.map((s) => s.name),
    smoothingIterations: Math.max(0, Math.floor(opts.smoothIterations)),
    frame: 0,
    lastDt: 0,
    queries: 0,
    contacting: 0,
    clipped: 0,
    triangleFixes: 0,
    maxOffsetMm: 0,
    maxStepMm: 0,
  };

  let disposed = false;
  let triangleContacts = opts.triangleContacts !== false;

  function applyVisibility(state) {
    state.proxy.visible = enabled;
    state.mesh.visible = enabled ? false : state.originalVisible;
  }
  for (const state of states) applyVisibility(state);

  function refreshWorldMatrices() {
    if (!opts.updateWorldMatrices) return;
    for (const root of worldRoots) root.updateMatrixWorld(true);
  }

  function writeProxy(state, corr) {
    const count = state.count;
    const base = state.baseWorld;
    const positions = state.proxyPosition.array;
    for (let i = 0; i < count * 3; i++) positions[i] = base[i] + corr[i];
    state.proxyPosition.needsUpdate = true;
    bakeWorldNormals(state.mesh, state.proxyNormal.array);
    state.proxyNormal.needsUpdate = true;
  }

  function step(dt) {
    if (disposed) return;
    const delta = Number.isFinite(dt) && dt > 0 ? Math.min(dt, 0.1) : 1 / 60;
    if (opts.updateSurface && typeof surface.update === 'function') surface.update();
    refreshWorldMatrices();

    const maxDistance = opts.clearance + Math.max(0, opts.maxLift) + opts.searchMargin;
    const approachK = 1 - Math.exp(-delta / Math.max(1e-4, opts.approachTau));
    const releaseK = 1 - Math.exp(-delta / Math.max(1e-4, opts.releaseTau));
    const maxMove = opts.maxSpeed * delta;
    const maxLift = Math.max(0, opts.maxLift);
    const iterations = Math.max(0, Math.floor(opts.smoothIterations));
    const lambda = clamp(opts.smoothLambda, 0, 1);
    const contactFloor = clamp(opts.contactFloor, 0, 1);

    let queries = 0, contacting = 0, clipped = 0, maxOffsetMm = 0, maxStepMm = 0, triangleFixes = 0;

    for (const state of states) {
      const queriesBefore = queries, contactingBefore = contacting, clippedBefore = clipped;
      const { count, movable, target, corr } = state;
      bakeBase(state.mesh, state.baseWorld);
      // A complete, caller-provided world-space constraint needs no generic
      // nearest-surface queries, smoothing passes or temporal relaxation.
      if (opts.directConstraint) {
        corr.fill(0);
        opts.directConstraint(state, corr, delta);
        writeProxy(state, corr);
        continue;
      }
      target.fill(0);
      state.contactMag.fill(0);

      // Raw contact target in world space, weighted by movability.
      for (let i = 0; i < count; i++) {
        const i3 = i * 3;
        if (state.rearOnly?.[i]) continue;
        const weight = movable[i];
        if (weight <= opts.minMovable) continue;
        tmpBase.set(state.baseWorld[i3], state.baseWorld[i3 + 1], state.baseWorld[i3 + 2]);
        queries++;
        const inBand = inFront(tmpBase.x, tmpBase.y, tmpBase.z);
        let useFront = false;
        if (inBand && state.author) {
          // Labelled in-band vertices are the depth field's job; the generic
          // per-point push is skipped for them (no double correction, less cost).
          if (state.exposure && state.exposure[i] >= minExposure) continue;
          // untagged remainder keeps the original polar behaviour
        } else if (inBand && frontGeneric) {
          useFront = true;
        }
        const hit = useFront ? frontSurface.closest(tmpBase, maxDistance, out) : surface.closest(tmpBase, maxDistance, out);
        if (!hit) continue;
        let lift;
        if (useFront) {
          if (!Number.isFinite(out.targetLift)) continue;
          lift = out.targetLift * weight;
        } else {
          if (out.signedDistance >= opts.clearance) continue;
          lift = Math.min(opts.clearance - out.signedDistance, maxLift) * weight;
        }
        if (lift <= 0) continue;
        target[i3] = out.normal.x * lift;
        target[i3 + 1] = out.normal.y * lift;
        target[i3 + 2] = out.normal.z * lift;
        state.contactNx[i] = out.normal.x;
        state.contactNy[i] = out.normal.y;
        state.contactNz[i] = out.normal.z;
        state.contactMag[i] = lift;
        contacting++;
      }

      // Neighbour Laplacian smoothing removes isolated spikes; root is a
      // Dirichlet boundary at zero so the correction fades toward the roots.
      let source = state.smoothA;
      let sink = state.smoothB;
      source.set(target);
      for (let iteration = 0; iteration < iterations; iteration++) {
        for (let i = 0; i < count; i++) {
          const i3 = i * 3;
          if (movable[i] <= opts.minMovable) { sink[i3] = 0; sink[i3 + 1] = 0; sink[i3 + 2] = 0; continue; }
          const neighbours = state.neighbours[i];
          if (!neighbours.length) {
            sink[i3] = source[i3]; sink[i3 + 1] = source[i3 + 1]; sink[i3 + 2] = source[i3 + 2];
            continue;
          }
          let sx = 0, sy = 0, sz = 0;
          for (let k = 0; k < neighbours.length; k++) {
            const j3 = neighbours[k] * 3;
            sx += source[j3]; sy += source[j3 + 1]; sz += source[j3 + 2];
          }
          const inv = 1 / neighbours.length;
          sink[i3] = source[i3] * (1 - lambda) + sx * inv * lambda;
          sink[i3 + 1] = source[i3 + 1] * (1 - lambda) + sy * inv * lambda;
          sink[i3 + 2] = source[i3 + 2] * (1 - lambda) + sz * inv * lambda;
        }
        const swap = source; source = sink; sink = swap;
      }
      const smooth = source;

      // Re-enforce the contact floor along each normal, then clamp.
      for (let i = 0; i < count; i++) {
        const i3 = i * 3;
        const required = state.contactMag[i];
        if (required > 0) {
          const nx = state.contactNx[i], ny = state.contactNy[i], nz = state.contactNz[i];
          const have = smooth[i3] * nx + smooth[i3 + 1] * ny + smooth[i3 + 2] * nz;
          const need = required * contactFloor - have;
          if (need > 0) {
            smooth[i3] += nx * need;
            smooth[i3 + 1] += ny * need;
            smooth[i3 + 2] += nz * need;
          }
          const length = Math.hypot(smooth[i3], smooth[i3 + 1], smooth[i3 + 2]);
          if (length > maxLift && length > 0) {
            const scale = maxLift / length;
            smooth[i3] *= scale; smooth[i3 + 1] *= scale; smooth[i3 + 2] *= scale;
            clipped++;
          }
        }
      }

      // Cage field smoothing (cage.mjs, owned by another module): a grid-space
      // pass that presses local shoulder/back spikes down further.
      if (opts.cageSize > 0) {
        smoothContactField(state.baseWorld, smooth, movable, opts.cageSize, state);
      }

      // Triangle-centre contact pass: vertex sampling can miss a thin garment
      // collar poking through the middle of a hair triangle. For triangles that
      // are near contact (or large), test the deformed edge midpoints and
      // centroid and, where still inside, push the three corners by the deficit
      // along the contact normal. Corrections are averaged per shared vertex
      // (no over-push), run 1-2 passes, are bounded by maxLift and scaled by the
      // corner's original root weight (movable).
      if (triangleContacts) {
        const passes = Math.max(1, Math.min(2, Math.floor(opts.triangleIterations) || 1));
        const triangles = state.indices;
        for (let pass = 0; pass < passes; pass++) {
          state.triSum.fill(0);
          state.triCount.fill(0);
          let fixes = 0;
          for (let t = 0; t + 2 < triangles.length; t += 3) {
            const a = triangles[t], b = triangles[t + 1], c = triangles[t + 2];
            if (state.rearOnly?.[a] && state.rearOnly[b] && state.rearOnly[c]) continue;
            const cornerContact = state.contactMag[a] > 0 || state.contactMag[b] > 0 || state.contactMag[c] > 0;
            const a3 = a * 3, b3 = b * 3, c3 = c * 3;
            const ax = state.baseWorld[a3] + smooth[a3], ay = state.baseWorld[a3 + 1] + smooth[a3 + 1], az = state.baseWorld[a3 + 2] + smooth[a3 + 2];
            const bx = state.baseWorld[b3] + smooth[b3], by = state.baseWorld[b3 + 1] + smooth[b3 + 1], bz = state.baseWorld[b3 + 2] + smooth[b3 + 2];
            const cx = state.baseWorld[c3] + smooth[c3], cy = state.baseWorld[c3 + 1] + smooth[c3 + 1], cz = state.baseWorld[c3 + 2] + smooth[c3 + 2];
            const gx = (ax + bx + cx) / 3, gy = (ay + by + cy) / 3, gz = (az + bz + cz) / 3;
            tmpBase.set(gx, gy, gz);
            const triFront = inFront(gx, gy, gz);
            let skipTri = false, useTriFront = false;
            if (triFront && state.author) {
              if (state.exposure && state.exposure[a] >= minExposure &&
                  state.exposure[b] >= minExposure && state.exposure[c] >= minExposure) skipTri = true;
            } else if (triFront && frontGeneric) {
              useTriFront = true;
            }
            if (skipTri) continue; // depth field owns this labelled triangle
            const hit = useTriFront ? frontSurface.closest(tmpBase, maxDistance, out) : surface.closest(tmpBase, maxDistance, out);
            if (!hit && !cornerContact) continue;

            let bestDeficit = 0, bnx = 0, bny = 0, bnz = 0;
            if (hit) {
              const def = (useTriFront && Number.isFinite(out.targetLift))
                ? out.targetLift
                : (out.signedDistance < opts.triangleDepth ? opts.clearance - out.signedDistance : 0);
              if (def > bestDeficit) { bestDeficit = def; bnx = out.normal.x; bny = out.normal.y; bnz = out.normal.z; }
            }
            const midAB = [(ax + bx) / 2, (ay + by) / 2, (az + bz) / 2];
            const midBC = [(bx + cx) / 2, (by + cy) / 2, (bz + cz) / 2];
            const midCA = [(cx + ax) / 2, (cy + ay) / 2, (cz + az) / 2];
            for (const mid of [midAB, midBC, midCA]) {
              tmpBase.set(mid[0], mid[1], mid[2]);
              const midFront = inFront(mid[0], mid[1], mid[2]);
              const useMidFront = midFront && !state.author && frontGeneric;
              const midHit = useMidFront ? frontSurface.closest(tmpBase, maxDistance, out) : surface.closest(tmpBase, maxDistance, out);
              if (midHit) {
                const def = (useMidFront && Number.isFinite(out.targetLift))
                  ? out.targetLift
                  : (out.signedDistance < opts.triangleDepth ? opts.clearance - out.signedDistance : 0);
                if (def > bestDeficit) { bestDeficit = def; bnx = out.normal.x; bny = out.normal.y; bnz = out.normal.z; }
              }
            }
            if (bestDeficit <= 0) continue;
            const magnitude = Math.min(bestDeficit, maxLift);
            for (const corner of [a, b, c]) {
              const weight = movable[corner];
              if (weight <= opts.minMovable) continue;
              if (useTriFront && state.exposure && state.exposure[corner] < minExposure) continue;
              const o = corner * 3;
              state.triSum[o] += bnx * magnitude * weight;
              state.triSum[o + 1] += bny * magnitude * weight;
              state.triSum[o + 2] += bnz * magnitude * weight;
              state.triCount[corner] += 1;
            }
            fixes++;
          }
          if (!fixes) break;
          triangleFixes += fixes;
          for (let i = 0; i < count; i++) {
            const hits = state.triCount[i];
            if (!hits) continue;
            const i3 = i * 3;
            let sx = smooth[i3] + state.triSum[i3] / hits;
            let sy = smooth[i3 + 1] + state.triSum[i3 + 1] / hits;
            let sz = smooth[i3 + 2] + state.triSum[i3 + 2] / hits;
            const length = Math.hypot(sx, sy, sz);
            if (length > maxLift && length > 0) {
              const scale = maxLift / length;
              sx *= scale; sy *= scale; sz *= scale;
              clipped++;
            }
            smooth[i3] = sx; smooth[i3 + 1] = sy; smooth[i3 + 2] = sz;
          }
        }
      }

      // Temporal easing toward the smoothed target.
      for (let i = 0; i < count; i++) {
        const i3 = i * 3;
        let cx = corr[i3], cy = corr[i3 + 1], cz = corr[i3 + 2];
        const dx = smooth[i3] - cx, dy = smooth[i3 + 1] - cy, dz = smooth[i3 + 2] - cz;
        const distance = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (distance > opts.epsilon) {
          const targetLen = Math.hypot(smooth[i3], smooth[i3 + 1], smooth[i3 + 2]);
          const currentLen = Math.hypot(cx, cy, cz);
          const k = targetLen >= currentLen ? approachK : releaseK;
          let move = distance * k;
          if (move > maxMove) move = maxMove;
          const scale = move / distance;
          cx += dx * scale; cy += dy * scale; cz += dz * scale;
          if (move > maxStepMm) maxStepMm = move;
        }
        let length = Math.hypot(cx, cy, cz);
        if (length > maxLift && length > 0) {
          const scale = maxLift / length;
          cx *= scale; cy *= scale; cz *= scale;
          length = maxLift;
        }
        if (length < opts.epsilon) { cx = 0; cy = 0; cz = 0; length = 0; }
        corr[i3] = cx; corr[i3 + 1] = cy; corr[i3 + 2] = cz;
        if (length * 1000 > maxOffsetMm) maxOffsetMm = length * 1000;
      }

      frontSurface?.constrain?.(state,corr);
      opts.back?.apply(state,corr);
      writeProxy(state, corr);
      state.queryCount = queries - queriesBefore;
      state.contactCount = contacting - contactingBefore;
      state.clippedCount = clipped - clippedBefore;
    }

    stats.frame++;
    stats.lastDt = delta;
    stats.queries = queries;
    stats.contacting = contacting;
    stats.clipped = clipped;
    stats.triangleFixes = triangleFixes;
    stats.maxOffsetMm = maxOffsetMm;
    stats.maxStepMm = maxStepMm * 1000;
    stats.enabled = enabled;
  }

  // before = native spring world positions, after = corrected world positions,
  // both over all vertices. indices are the triangle indices for triangle-truth
  // intersection in the audit.
  function samples() {
    const result = [];
    for (const state of states) {
      const count = state.count;
      const before = new Float32Array(count * 3);
      const after = new Float32Array(count * 3);
      const movable = new Float32Array(count);
      before.set(state.baseWorld);
      const corr = state.corr;
      for (let i = 0; i < count * 3; i++) after[i] = state.baseWorld[i] + corr[i];
      movable.set(state.movable);
      result.push({ meshName: state.name, before, after, indices: state.indices, movable });
    }
    return result;
  }

  function setEnabled(next) {
    enabled = !!next;
    stats.enabled = enabled;
    for (const state of states) applyVisibility(state);
    return enabled;
  }

  function isEnabled() {
    return enabled;
  }

  function setTriangleContacts(next) {
    triangleContacts = !!next;
    stats.triangleContacts = triangleContacts;
    return triangleContacts;
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    for (const state of states) {
      if (state.proxy.parent) state.proxy.parent.remove(state.proxy);
      state.mesh.visible = state.originalVisible;
      state.proxyGeometry.dispose();
      const materials = Array.isArray(state.proxy.material) ? state.proxy.material : [state.proxy.material];
      for (const material of materials) if (material) material.dispose();
    }
    states.length = 0;
  }

  return { step, dispose, stats, samples, setEnabled, isEnabled, setTriangleContacts };
}

export default createHairContact;
