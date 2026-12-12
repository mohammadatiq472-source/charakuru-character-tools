/**
 * long-hair-contact / audit.mjs
 *
 * Independent geometric contact audit (evaluator only, never a solver).
 *
 * The audit rebuilds world-space triangles for every collider mesh (body and
 * garment) each frame and tests hair triangles against them using true
 * triangle/triangle intersection (BVH-accelerated, one hair triangle at a time).
 * It is orientation independent, so
 * a hair triangle poking through a cloth panel from the front and out the back
 * is counted on both faces, and the whole collider triangle set is tested so the
 * rim / edge triangles of open cloth panels participate. Boundary (open-edge)
 * collider triangles are additionally reported on their own so edge-region
 * clipping is visible.
 *
 * Inputs are the live world-space meshes plus the per-mesh sample arrays emitted
 * by hair.mjs samples(): before = raw (pre-solve) world XYZ, after = corrected
 * (post-solve) world XYZ, indices = triangle indices into those arrays, movable
 * = per-vertex flag. The audit does not mutate the meshes or samples, and never
 * depends on target-specific vertex numbering.
 *
 * Public API (see INTERFACES.md):
 *   createContactAudit(colliderMeshes, options = {}) -> { update, measure, dispose, info }
 *   update()            refresh baked collider triangles + BVH for the current frame
 *   measure(samples)    return a small JS summary: raw vs corrected true
 *                       triangle-body intersections, excess lift / floating,
 *                       rigidity (edge stretch) and cost, reported separately
 *   dispose()           release baked geometries
 */

import * as THREE from 'three';
import { MeshBVH, ExtendedTriangle } from 'three-mesh-bvh';

export const AUDIT_VERSION = '1.0.0';

const MM = 1000;

const DEFAULTS = Object.freeze({
  // Desired minimum exterior gap (m) a corrected vertex should reach when it
  // was penetrating the collider. Used only to derive "excess" lift. Matches
  // the hair solver's default; callers should pass the solver's actual value.
  clearance: 0.003,
  // A vertex counts as being in the contact neighbourhood (eligible for the
  // excess-lift metric) only if its signed distance BEFORE the solve was below
  // this band. null -> defaults to `clearance`. Free-space hair is ignored.
  contactBand: null,
  // Allowed extra outward push (m) over the amount needed before it is counted
  // as excess lift / floating.
  liftTolerance: 0.0005,
  // Edge-length change (m) above which a triangle edge counts as stretched.
  stretchTolerance: 0.0005,
  // Sample every Nth movable vertex for the (relatively costly) distance pass.
  distanceStride: 1,
  // Hard cap on distance samples per hair mesh.
  maxDistanceSamples: 20000,
  // Report intersections against open-boundary (cloth rim) triangles.
  classifyBoundary: true,
  // Skip boundary classification above this triangle count (keeps cost bounded).
  boundaryMaxTriangles: 200000,
  // Include non-movable vertices in distance / lift metrics.
  includeNonMovableInDistance: false,
  // Cross-product squared length below which a triangle is treated as degenerate.
  degenerateAreaEpsilon: 1e-20,
});

const now = () =>
  typeof performance !== 'undefined' && performance.now
    ? performance.now()
    : Date.now();

function resolveOptions(options) {
  const resolved = { ...DEFAULTS };
  if (options && typeof options === 'object') {
    for (const key of Object.keys(DEFAULTS)) {
      if (options[key] !== undefined) resolved[key] = options[key];
    }
  }
  if (resolved.contactBand == null) resolved.contactBand = resolved.clearance;
  return resolved;
}

function toFloat32(source, label) {
  if (source instanceof Float32Array) return source;
  if (ArrayBuffer.isView(source)) {
    return new Float32Array(source.buffer, source.byteOffset, source.byteLength / 4);
  }
  if (Array.isArray(source)) return Float32Array.from(source);
  throw new TypeError(`createContactAudit: ${label} must be a numeric array`);
}

function toUint32(source) {
  // Always return a private copy: MeshBVH reorders geometry.index in place in
  // the non-indirect path, so a shared caller buffer must never be handed in.
  return Uint32Array.from(source);
}

function triangleCountOf(geometry) {
  const count = geometry.index ? geometry.index.count : geometry.attributes.position.count;
  return Math.floor(count / 3);
}

// Build a BufferGeometry that wraps a caller-owned Float32Array (no copy) with an
// optional Uint32Array index (no copy).
function makeGeometry(positions, indices) {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  if (indices && indices.length) {
    geometry.setIndex(new THREE.BufferAttribute(indices, 1));
  }
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  return geometry;
}

// Mark triangles whose area is effectively zero so they are skipped by the
// intersection and distance passes (degenerate triangles produce NaN planes).
function computeDegenerateFlags(geometry, epsilon) {
  const pos = geometry.attributes.position;
  const index = geometry.index;
  const triangles = triangleCountOf(geometry);
  const flags = new Uint8Array(triangles);
  const ax = new THREE.Vector3();
  const bx = new THREE.Vector3();
  const cx = new THREE.Vector3();
  const ab = new THREE.Vector3();
  const ac = new THREE.Vector3();
  const cross = new THREE.Vector3();
  for (let t = 0; t < triangles; t += 1) {
    const i0 = index ? index.getX(t * 3) : t * 3;
    const i1 = index ? index.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = index ? index.getX(t * 3 + 2) : t * 3 + 2;
    ax.fromBufferAttribute(pos, i0);
    bx.fromBufferAttribute(pos, i1);
    cx.fromBufferAttribute(pos, i2);
    ab.subVectors(bx, ax);
    ac.subVectors(cx, ax);
    cross.crossVectors(ab, ac);
    if (cross.lengthSq() <= epsilon) flags[t] = 1;
  }
  return flags;
}

// Mark triangles that touch an open mesh boundary edge (an edge used by exactly
// one triangle). These are the rim triangles of cloth panels and similar open
// surfaces whose edges are where hair most often clips through.
function computeBoundaryFlags(geometry) {
  const pos = geometry.attributes.position;
  const index = geometry.index;
  const vertexCount = pos.count;
  const triangles = triangleCountOf(geometry);
  const edgeCounts = new Map();
  const triVerts = new Uint32Array(triangles * 3);
  const key = (a, b) => (a < b ? a * vertexCount + b : b * vertexCount + a);
  for (let t = 0; t < triangles; t += 1) {
    const i0 = index ? index.getX(t * 3) : t * 3;
    const i1 = index ? index.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = index ? index.getX(t * 3 + 2) : t * 3 + 2;
    triVerts[t * 3] = i0;
    triVerts[t * 3 + 1] = i1;
    triVerts[t * 3 + 2] = i2;
    for (const [a, b] of [[i0, i1], [i1, i2], [i2, i0]]) {
      const k = key(a, b);
      edgeCounts.set(k, (edgeCounts.get(k) || 0) + 1);
    }
  }
  const flags = new Uint8Array(triangles);
  let boundaryTriangles = 0;
  for (let t = 0; t < triangles; t += 1) {
    const i0 = triVerts[t * 3];
    const i1 = triVerts[t * 3 + 1];
    const i2 = triVerts[t * 3 + 2];
    if (
      edgeCounts.get(key(i0, i1)) === 1 ||
      edgeCounts.get(key(i1, i2)) === 1 ||
      edgeCounts.get(key(i2, i0)) === 1
    ) {
      flags[t] = 1;
      boundaryTriangles += 1;
    }
  }
  return { flags, boundaryTriangles };
}

function setTriangleFromGeometry(triangle, geometry, triIndex) {
  const pos = geometry.attributes.position;
  const index = geometry.index;
  const a = index ? index.getX(triIndex * 3) : triIndex * 3;
  const b = index ? index.getX(triIndex * 3 + 1) : triIndex * 3 + 1;
  const c = index ? index.getX(triIndex * 3 + 2) : triIndex * 3 + 2;
  triangle.a.fromBufferAttribute(pos, a);
  triangle.b.fromBufferAttribute(pos, b);
  triangle.c.fromBufferAttribute(pos, c);
  triangle.needsUpdate = true;
}

function triangleNormal(geometry, triIndex, out) {
  const pos = geometry.attributes.position;
  const index = geometry.index;
  const a = index ? index.getX(triIndex * 3) : triIndex * 3;
  const b = index ? index.getX(triIndex * 3 + 1) : triIndex * 3 + 1;
  const c = index ? index.getX(triIndex * 3 + 2) : triIndex * 3 + 2;
  const ax = pos.getX(a);
  const ay = pos.getY(a);
  const az = pos.getZ(a);
  const abx = pos.getX(b) - ax;
  const aby = pos.getY(b) - ay;
  const abz = pos.getZ(b) - az;
  const acx = pos.getX(c) - ax;
  const acy = pos.getY(c) - ay;
  const acz = pos.getZ(c) - az;
  // out = ab x ac (unnormalised face normal)
  return out.set(
    aby * acz - abz * acy,
    abz * acx - abx * acz,
    abx * acy - aby * acx,
  );
}

export function createContactAudit(colliderMeshes, options = {}) {
  if (!Array.isArray(colliderMeshes) || colliderMeshes.length === 0) {
    throw new TypeError('createContactAudit: colliderMeshes must be a non-empty array');
  }
  const opts = resolveOptions(options);

  const colliders = colliderMeshes
    .filter((mesh) => mesh && mesh.isMesh)
    .map((mesh) => ({
      mesh,
      name: mesh.name || '(unnamed)',
      geometry: null,
      bvh: null,
      positions: null,
      index: null,
      triangleCount: 0,
      degenerate: null,
      boundary: null, // { flags, boundaryTriangles } | false | null
      tmpVec: new THREE.Vector3(),
    }));

  if (colliders.length === 0) {
    throw new TypeError('createContactAudit: no mesh objects in colliderMeshes');
  }

  let disposed = false;

  function refreshCollider(state) {
    const { mesh } = state;
    // Ensure this mesh's own world matrix is current. Bone matrices are refreshed
    // from the current pose so skinned world positions reflect this frame.
    mesh.updateWorldMatrix(true, false);
    if (mesh.skeleton && mesh.skeleton.bones) {
      const bones = mesh.skeleton.bones;
      for (let i = 0; i < bones.length; i += 1) {
        bones[i].updateWorldMatrix(true, false);
      }
      mesh.skeleton.update();
    }

    const source = mesh.geometry;
    const posAttr = source.attributes.position;
    const vertexCount = posAttr.count;
    const worldCount = vertexCount * 3;
    if (!state.positions || state.positions.length !== worldCount) {
      state.positions = new Float32Array(worldCount);
    }
    const world = state.positions;
    const tmp = state.tmpVec;
    for (let i = 0; i < vertexCount; i += 1) {
      mesh.getVertexPosition(i, tmp);
      tmp.applyMatrix4(mesh.matrixWorld);
      world[i * 3] = tmp.x;
      world[i * 3 + 1] = tmp.y;
      world[i * 3 + 2] = tmp.z;
    }

    // Bake an index that WE own. Never reuse the mesh's own index buffer: the
    // BVH can reorder geometry.index in place, and we must not touch the
    // character's source buffer. If the mesh is non-indexed we synthesise a
    // sequential index so triangle indexing is uniform.
    const sourceIndex = source.index;
    if (sourceIndex) {
      if (!state.index || state.index.length !== sourceIndex.count) {
        state.index = new Uint32Array(sourceIndex.count);
      }
      const index = state.index;
      for (let i = 0; i < sourceIndex.count; i += 1) index[i] = sourceIndex.getX(i);
    } else {
      if (!state.index || state.index.length !== vertexCount) {
        state.index = new Uint32Array(vertexCount);
      }
      for (let i = 0; i < vertexCount; i += 1) state.index[i] = i;
    }

    if (state.geometry) state.geometry.dispose();
    state.geometry = makeGeometry(world, state.index);
    state.triangleCount = triangleCountOf(state.geometry);

    // Build with indirect:true so the geometry.index order is preserved and the
    // shapecast triangleIndex stays in authored order, letting degenerate and
    // boundary flags be indexed directly by it. Recompute degenerate flags on
    // the final geometry each frame (vertex motion can degenerate a sliver).
    if (state.triangleCount > 0) {
      state.bvh = new MeshBVH(state.geometry, { indirect: true });
      state.degenerate = computeDegenerateFlags(state.geometry, opts.degenerateAreaEpsilon);
    } else {
      state.bvh = null;
      state.degenerate = null;
    }

    // Boundary topology (edge sharing) is independent of vertex motion and the
    // authored index order is stable under indirect, so classify once.
    if (!opts.classifyBoundary) {
      state.boundary = false;
    } else if (state.boundary === null || state.boundary === undefined) {
      if (state.triangleCount > 0 && state.triangleCount <= opts.boundaryMaxTriangles) {
        state.boundary = computeBoundaryFlags(state.geometry);
      } else {
        state.boundary = false;
      }
    }
  }

  function update() {
    if (disposed) throw new Error('createContactAudit: update() after dispose()');
    const started = now();
    for (const state of colliders) refreshCollider(state);
    return { updateMs: now() - started };
  }

  // Enumerate every true (hair triangle, collider triangle) intersection pair
  // between one hair geometry and every collider. Returns counts plus the sets
  // of distinct hair / collider triangles involved.
  //
  // Each hair triangle is queried against the collider BVH with shapecast, the
  // same proven traversal used by raycast / closestPointToPoint. With the BVH
  // built indirect:true, shapecast reports the collider triangleIndex in
  // authored order, so degenerate / boundary flags line up frame to frame. The
  // hair triangle AABB prunes the collider tree and every candidate collider
  // triangle within it is tested with true triangle/triangle intersection.
  function intersectHair(hairGeometry, hairDegenerate, colliderStates) {
    const result = {
      pairs: 0,
      tests: 0,
      boundaryPairs: 0,
      perCollider: [],
      hairTriangles: new Set(),
      colliderTriangles: new Set(),
    };
    const hairCount = triangleCountOf(hairGeometry);
    if (hairCount === 0) return result;

    const hairTri = new ExtendedTriangle();
    const hairBox = new THREE.Box3();

    for (const collider of colliderStates) {
      if (!collider.bvh) {
        result.perCollider.push({
          name: collider.name,
          pairs: 0,
          hairTriangles: 0,
          colliderTriangles: 0,
          boundaryPairs: 0,
          tests: 0,
        });
        continue;
      }
      const per = {
        name: collider.name,
        pairs: 0,
        tests: 0,
        boundaryPairs: 0,
        hairTriangles: new Set(),
        colliderTriangles: new Set(),
      };
      const collDegenerate = collider.degenerate;
      const boundaryFlags = collider.boundary ? collider.boundary.flags : null;
      let currentHair = -1;

      const callbacks = {
        intersectsBounds: (box) => box.intersectsBox(hairBox),
        intersectsTriangle: (triangle, collIndex) => {
          if (collDegenerate && collDegenerate[collIndex]) return false;
          per.tests += 1;
          if (triangle.intersectsTriangle(hairTri)) {
            per.pairs += 1;
            per.hairTriangles.add(currentHair);
            per.colliderTriangles.add(collIndex);
            result.hairTriangles.add(currentHair);
            result.colliderTriangles.add(`${collider.name}#${collIndex}`);
            if (boundaryFlags && boundaryFlags[collIndex]) {
              per.boundaryPairs += 1;
              result.boundaryPairs += 1;
            }
          }
          return false; // keep testing every candidate; we count all pairs
        },
      };

      for (let t = 0; t < hairCount; t += 1) {
        if (hairDegenerate && hairDegenerate[t]) continue;
        currentHair = t;
        setTriangleFromGeometry(hairTri, hairGeometry, t);
        hairBox.makeEmpty();
        hairBox.expandByPoint(hairTri.a);
        hairBox.expandByPoint(hairTri.b);
        hairBox.expandByPoint(hairTri.c);
        collider.bvh.shapecast(callbacks);
      }

      result.pairs += per.pairs;
      result.tests += per.tests;
      result.perCollider.push({
        name: per.name,
        pairs: per.pairs,
        hairTriangles: per.hairTriangles.size,
        colliderTriangles: per.colliderTriangles.size,
        boundaryPairs: per.boundaryPairs,
        tests: per.tests,
      });
    }
    return result;
  }

  function signedDistance(point, colliderStates, scratch) {
    let bestDistance = Infinity;
    let bestSigned = Infinity;
    let bestMesh = -1;
    let bestFace = -1;
    const target = scratch.target;
    for (let i = 0; i < colliderStates.length; i += 1) {
      const collider = colliderStates[i];
      if (!collider.bvh) continue;
      target.point = target.point || new THREE.Vector3();
      const hit = collider.bvh.closestPointToPoint(point, target, 0, Infinity);
      if (!hit) continue;
      const distance = target.distance;
      if (distance < bestDistance) {
        bestDistance = distance;
        const normal = triangleNormal(collider.geometry, target.faceIndex, scratch.normal);
        const offset = scratch.offset.copy(point).sub(target.point);
        const sign = normal.dot(offset) >= 0 ? 1 : -1;
        bestSigned = distance * sign;
        bestMesh = i;
        bestFace = target.faceIndex;
      }
    }
    return { signed: bestSigned, distance: bestDistance, mesh: bestMesh, face: bestFace };
  }

  function distanceMetrics(before, after, movable, colliderStates) {
    const vertexCount = Math.floor(before.length / 3);
    const limit = Math.min(opts.maxDistanceSamples, Math.ceil(vertexCount / opts.distanceStride));
    const point = new THREE.Vector3();
    const scratch = {
      target: { point: new THREE.Vector3(), distance: 0, faceIndex: -1 },
      normal: new THREE.Vector3(),
      offset: new THREE.Vector3(),
    };

    let samples = 0;
    let contactSamples = 0;
    let maxExcess = 0;
    let sumExcess = 0;
    let excessCount = 0;
    let maxPushed = 0;
    let minSignedAfter = Infinity;
    let insideBefore = 0;
    let insideAfter = 0;

    for (let i = 0; i < vertexCount && samples < limit; i += opts.distanceStride) {
      if (movable && !opts.includeNonMovableInDistance && !movable[i]) continue;

      point.set(before[i * 3], before[i * 3 + 1], before[i * 3 + 2]);
      const beforeDist = signedDistance(point, colliderStates, scratch);
      point.set(after[i * 3], after[i * 3 + 1], after[i * 3 + 2]);
      const afterDist = signedDistance(point, colliderStates, scratch);
      if (!Number.isFinite(beforeDist.signed) || !Number.isFinite(afterDist.signed)) continue;

      samples += 1;
      if (beforeDist.signed < 0) insideBefore += 1;
      if (afterDist.signed < 0) insideAfter += 1;
      if (afterDist.signed < minSignedAfter) minSignedAfter = afterDist.signed;

      // Excess lift / floating is only meaningful where the solver had a reason
      // to move the vertex: inside the collider or within the contact band
      // before the solve. Free-space hair that merely swings is never flagged.
      if (beforeDist.signed >= opts.contactBand) continue;
      contactSamples += 1;

      const needed = Math.max(0, opts.clearance - beforeDist.signed);
      const pushed = afterDist.signed - beforeDist.signed;
      if (pushed > maxPushed) maxPushed = pushed;

      const excess = Math.max(0, pushed - needed - opts.liftTolerance);
      if (excess > 0) {
        excessCount += 1;
        sumExcess += excess;
        if (excess > maxExcess) maxExcess = excess;
      }
    }

    return {
      samples,
      contactSamples,
      clearanceMm: opts.clearance * MM,
      contactBandMm: opts.contactBand * MM,
      liftToleranceMm: opts.liftTolerance * MM,
      maxExcessLiftMm: maxExcess * MM,
      meanExcessLiftMm: excessCount ? (sumExcess / excessCount) * MM : 0,
      excessCount,
      maxPushedMm: maxPushed * MM,
      minSignedAfterMm: Number.isFinite(minSignedAfter) ? minSignedAfter * MM : null,
      insideBeforeCount: insideBefore,
      insideAfterCount: insideAfter,
    };
  }

  function rigidityMetrics(before, after, indices) {
    const triCount = indices ? indices.length / 3 : before.length / 9;
    const tris = Math.floor(triCount);
    let edgeCount = 0;
    let maxStretch = 0;
    let sumStretch = 0;
    let overCount = 0;
    const lengthOf = (arr, ia, ib) => {
      const dx = arr[ia * 3] - arr[ib * 3];
      const dy = arr[ia * 3 + 1] - arr[ib * 3 + 1];
      const dz = arr[ia * 3 + 2] - arr[ib * 3 + 2];
      return Math.sqrt(dx * dx + dy * dy + dz * dz);
    };
    const vertexAt = (t, k) => (indices ? indices[t * 3 + k] : t * 3 + k);
    for (let t = 0; t < tris; t += 1) {
      const i0 = vertexAt(t, 0);
      const i1 = vertexAt(t, 1);
      const i2 = vertexAt(t, 2);
      for (const [a, b] of [[i0, i1], [i1, i2], [i2, i0]]) {
        const stretch = Math.abs(lengthOf(after, a, b) - lengthOf(before, a, b));
        edgeCount += 1;
        sumStretch += stretch;
        if (stretch > maxStretch) maxStretch = stretch;
        if (stretch > opts.stretchTolerance) overCount += 1;
      }
    }
    return {
      edges: edgeCount,
      maxStretchMm: maxStretch * MM,
      meanStretchMm: edgeCount ? (sumStretch / edgeCount) * MM : 0,
      overToleranceCount: overCount,
      toleranceMm: opts.stretchTolerance * MM,
    };
  }

  function summarizeIntersections(raw, corrected) {
    return {
      rawPairs: raw.pairs,
      correctedPairs: corrected.pairs,
      resolvedPairs: raw.pairs - corrected.pairs,
      rawHairTriangles: raw.hairTriangles.size,
      correctedHairTriangles: corrected.hairTriangles.size,
      rawColliderTriangles: raw.colliderTriangles.size,
      correctedColliderTriangles: corrected.colliderTriangles.size,
      rawBoundaryPairs: raw.boundaryPairs,
      correctedBoundaryPairs: corrected.boundaryPairs,
    };
  }

  function measure(samples) {
    if (disposed) throw new Error('createContactAudit: measure() after dispose()');
    if (!Array.isArray(samples)) {
      throw new TypeError('createContactAudit: measure(samples) needs the hair samples() array');
    }
    const started = now();
    let intersectMs = 0;
    let distanceMs = 0;
    let rigidityMs = 0;
    let hairTrianglesTotal = 0;
    let colliderTrianglesTotal = 0;
    let triangleTests = 0;

    const collidersWithBvh = colliders.filter((c) => c.bvh);
    for (const c of collidersWithBvh) colliderTrianglesTotal += c.triangleCount;

    const meshes = [];
    const totals = {
      rawPairs: 0,
      correctedPairs: 0,
      resolvedPairs: 0,
      rawHairTriangles: 0,
      correctedHairTriangles: 0,
      rawBoundaryPairs: 0,
      correctedBoundaryPairs: 0,
      maxExcessLiftMm: 0,
      maxStretchMm: 0,
      insideAfterCount: 0,
    };

    for (const sample of samples) {
      const meshName = sample && sample.meshName ? sample.meshName : '(unnamed hair mesh)';
      const before = toFloat32(sample.before, `${meshName}.before`);
      const after = toFloat32(sample.after, `${meshName}.after`);
      if (before.length !== after.length) {
        throw new Error(`createContactAudit: ${meshName} before/after length mismatch`);
      }
      const indices = sample.indices ? toUint32(sample.indices) : null;
      const movable = sample.movable || null;

      const beforeGeometry = makeGeometry(before, indices);
      const afterGeometry = makeGeometry(after, indices);
      const beforeDegenerate = computeDegenerateFlags(beforeGeometry, opts.degenerateAreaEpsilon);
      const afterDegenerate = computeDegenerateFlags(afterGeometry, opts.degenerateAreaEpsilon);
      hairTrianglesTotal += triangleCountOf(beforeGeometry);

      const intersectStart = now();
      const raw = intersectHair(beforeGeometry, beforeDegenerate, collidersWithBvh);
      const corrected = intersectHair(afterGeometry, afterDegenerate, collidersWithBvh);
      intersectMs += now() - intersectStart;
      triangleTests += raw.tests + corrected.tests;

      const distanceStartAt = now();
      const distance = distanceMetrics(before, after, movable, collidersWithBvh);
      distanceMs += now() - distanceStartAt;

      const rigidityStart = now();
      const rigidity = rigidityMetrics(before, after, indices);
      rigidityMs += now() - rigidityStart;

      const merged = summarizeIntersections(raw, corrected);
      // Merge per-collider breakdown across raw and corrected for compactness.
      const perCollider = raw.perCollider.map((rawEntry) => {
        const correctedEntry =
          corrected.perCollider.find((entry) => entry.name === rawEntry.name) || { pairs: 0 };
        return {
          name: rawEntry.name,
          rawPairs: rawEntry.pairs,
          correctedPairs: correctedEntry.pairs,
          rawBoundaryPairs: rawEntry.boundaryPairs,
          correctedBoundaryPairs: correctedEntry.boundaryPairs || 0,
          rawHairTriangles: rawEntry.hairTriangles,
          correctedHairTriangles: correctedEntry.hairTriangles || 0,
        };
      });

      meshes.push({
        meshName,
        triangles: triangleCountOf(beforeGeometry),
        intersections: { ...merged, perCollider },
        distance,
        rigidity,
      });

      totals.rawPairs += merged.rawPairs;
      totals.correctedPairs += merged.correctedPairs;
      totals.resolvedPairs += merged.resolvedPairs;
      totals.rawHairTriangles += merged.rawHairTriangles;
      totals.correctedHairTriangles += merged.correctedHairTriangles;
      totals.rawBoundaryPairs += merged.rawBoundaryPairs;
      totals.correctedBoundaryPairs += merged.correctedBoundaryPairs;
      if (distance.maxExcessLiftMm > totals.maxExcessLiftMm) {
        totals.maxExcessLiftMm = distance.maxExcessLiftMm;
      }
      if (rigidity.maxStretchMm > totals.maxStretchMm) totals.maxStretchMm = rigidity.maxStretchMm;
      totals.insideAfterCount += distance.insideAfterCount;

      beforeGeometry.dispose();
      afterGeometry.dispose();
    }

    return {
      ok: true,
      version: AUDIT_VERSION,
      colliders: collidersWithBvh.map((c) => ({
        name: c.name,
        triangles: c.triangleCount,
        boundaryTriangles: c.boundary ? c.boundary.boundaryTriangles : null,
      })),
      hairMeshes: meshes,
      totals,
      cost: {
        intersectMs,
        distanceMs,
        rigidityMs,
        totalMs: now() - started,
        hairTriangles: hairTrianglesTotal,
        colliderTriangles: colliderTrianglesTotal,
        triangleTests,
      },
      definitions: DEFINITIONS,
    };
  }

  function dispose() {
    if (disposed) return;
    for (const c of colliders) {
      if (c.geometry) c.geometry.dispose();
      c.geometry = null;
      c.bvh = null;
      c.positions = null;
      c.index = null;
    }
    disposed = true;
  }

  return {
    update,
    measure,
    dispose,
    info: {
      version: AUDIT_VERSION,
      options: opts,
      colliders: colliders.map((c) => ({ name: c.name, mesh: c.mesh })),
    },
  };
}

const DEFINITIONS = Object.freeze({
  raw: 'Hair state before the solver (samples.before), world space.',
  corrected: 'Hair state after the solver (samples.after), world space.',
  pairs: 'True count of (hair triangle, collider triangle) pairs intersecting in 3D. Orientation independent, so front and back faces both count; every collider triangle is tested, so cloth panel rim / edge triangles are included.',
  hairTriangles: 'Distinct hair triangles participating in at least one intersection pair.',
  boundaryPairs: 'Intersection pairs where the collider triangle touches an open mesh boundary edge (cloth rim), isolated to expose edge-region clipping.',
  excessLift: 'Evaluated only for movable vertices already in the contact neighbourhood before the solve (signedBefore < contactBand), never for free-space hair. For those: needed = max(0, clearance - signedBefore); pushed = signedAfter - signedBefore; excess = max(0, pushed - needed - liftTolerance), reported in mm. contactSamples counts the vertices that were eligible; insideBefore/insideAfter count vertices inside a collider in each state.',
  indices: 'Collider and hair indices are private copies. Collider BVHs are built with indirect:true so geometry.index order is never reordered and the shapecast triangleIndex stays in authored order, matching the degenerate and boundary flag arrays frame to frame.',
  signedDistance: 'Distance to the nearest collider surface, positive on the collider exterior (along the face normal) and negative inside. insideAfterCount counts corrected vertices still inside a collider.',
  rigidity: 'Triangle edge-length change between raw and corrected states (rigidity proxy), reported in mm separately from intersection counts.',
  cost: 'Timings and triangle-test counts, reported separately from geometry results.',
});
