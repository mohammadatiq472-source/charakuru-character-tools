// Alternative hair/garment contact surface: a low-resolution, multi-axis depth
// envelope. Drop-in replacement for createSurface() from ./surface.mjs.
//
// Contract (see ./README.md):
//   createEnvelope(meshes, options = {}) -> { update(), closest(point, maxDistance, out), dispose(), stats, info() }
//
// Why this exists
// ---------------
// createSurface() answers an exact closest-point query against a per-mesh BVH.
// That is accurate but (a) it trusts the nearest triangle's winding to choose
// the outward normal, which is fragile for thin shells and layered clothing with
// inverted/wrong normals, and (b) it pays a BVH traversal for every hair vertex
// every frame, which is costly for high-density hair.
//
// This module instead rasterises the current skinned garment triangles along a
// few orthogonal + diagonal axes into a low-resolution (~6-9 mm) orthographic
// depth grid that stores the min and max depth of the cloth surface in each
// cell. Queries are then O(number of axes) grid lookups. The outward direction
// is derived from the envelope geometry (which depth boundary is nearest), not
// from authored normals, so wrong winding cannot flip the push outward. Local
// normals come from the finite-difference slope of the depth field, which is
// smooth and winding-independent.
//
// How a query is answered
// -----------------------
//  * For each axis, project the point to a cell and read that cell's [near, far]
//    depth slab. "near" is the surface facing the -axis side, "far" the +axis
//    side.
//  * "Inside" is decided by AND across the projections: the point is inside the
//    garment volume only if it falls inside the slab on every axis that covers
//    it. This multi-projection intersection rejects the thick, boxy false-solid
//    you would get from a single projection.
//  * The nearest outer surface is the closer of the two depth boundaries across
//    all axes. Its distance and push direction are returned.
//  * Very thick cells (e.g. a projection that sees a sleeve in front of the
//    torso through a big air gap) are treated as a hollow shell: only a thin band
//    next to each surface counts as solid, so the gap is not bridged into one
//    board.
//  * Beyond maxOuterDistance the query is rejected immediately (returns false).
//
// Measured trade-offs (for adoption, on c_wp5f7o9i NaturalMotion/Groom)
// --------------------------------------------------------------------
// The query side is much cheaper than an exact BVH: on a 12,096-triangle mesh,
// closest() cost 2.8 us/query versus 13.3 us/query for createSurface (about
// 4.7x), isolating query time only. Correctness tests (box/plane/sphere, wrong
// winding, translated mesh) all pass, and height-field normals track a curved
// surface to dot 0.998-0.999.
//
// On the real character, though, the per-frame cost is dominated by re-rasterising
// the dense body/clothing triangles across every axis, which the query benchmark
// does not capture. Measured over 24 frames at 30 fps with the demo's own timing:
//   surface (BVH):  p50 ~200-236 ms, audit correctedPairs ~577, maxExcessLift ~16.7 mm, maxStretch ~46.5 mm
//   envelope:       p50 ~380-480 ms, audit correctedPairs ~1057, maxExcessLift ~36.7 mm, maxStretch ~93.6 mm
// So for dense single-sided skinned shells (this body/skirt), the exact BVH is
// presently both faster overall and cleaner: a depth envelope loses the inside/
// outside sign that a per-triangle normal gives on a one-sided skin, and the
// per-frame raster dominates when the collider has many more triangles than the
// hair has vertices. This module is the better option when the hair vertex count
// greatly exceeds the collider triangle count, when colliders are low-poly closed
// volumes, or when winding-independent normals for multi-layer thin cloth matter
// more than sub-cell accuracy.
//
// Tuning: axes:'ortho3' drops the diagonal (~25% less raster); a larger cell is
// faster but leaves deeper shallow-penetration error; raise minAxes to 3 for a
// stricter multi-projection AND; lower maxSolidThickness/surfaceBand trades deep
// penetration detection for a same-mesh bridging guard; maxOuterDistance caps the
// hard-reject distance.
//
// World space, metres, Y up. Meshes are read through getVertexPosition() so the
// live skinned/morphed deformation is what gets rasterised, exactly like
// surface.mjs. The original meshes, materials and geometry are never modified.

import * as THREE from 'three';

const DEFAULTS = Object.freeze({
  // Raster cell edge in metres. 0.007 m sits in the requested 6-9 mm band.
  cell: 0.007,
  // "ortho3" (X,Y,Z) or "ortho3+diag" (X,Y,Z plus the body diagonal).
  axes: 'ortho3+diag',
  // Beyond this distance to the nearest outer surface the query is rejected.
  // This is the "outer acceptable distance" hard stop.
  maxOuterDistance: 0.05,
  // A cell whose two surface depths are closer than this is treated as a solid
  // slab; thicker cells are treated as a hollow shell with only a surface band
  // next to each face. The default keeps any single body part solid so that
  // local deep penetration is still detected; set a smaller value only if you
  // see same-mesh bridging across a large interior air gap (it trades away
  // detection of penetrations deeper than surfaceBand).
  maxSolidThickness: 1.0,
  // Half-width of the solid band next to each surface for hollow (thick) cells.
  surfaceBand: 0.010,
  // Minimum covered axes required before a point can be classified as inside.
  minAxes: 2,
  // Dilation radius (in cells) used to close small raster gaps in thin/large
  // triangles. 0.5 keeps thickening below half a cell and limits bridging.
  coverageScale: 0.5,
  // Optional material-group selection, mirroring surface.mjs.
  groups: null,
  filter: null,
  // How far (metres) the fixed-per-axis grid is padded around the first frame.
  boundsPadding: 0.05,
  // Safety cap on grid cells per axis; the effective cell grows if exceeded.
  maxCellsPerAxis: 400000,
});

const EPS = 1e-9;
const now = () =>
  typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now();

// Soft dependency on the shared skinning bake (./skinning.mjs). It is loaded
// best-effort so this module still works if that file is unavailable or not yet
// served during parallel development; the per-frame position read falls back to
// getVertexPosition() in that case.
let bakeWorldPositions = null;
let bakeLoadStarted = false;
function ensureBakeLoader() {
  if (bakeLoadStarted) return;
  bakeLoadStarted = true;
  import('./skinning.mjs')
    .then((mod) => { bakeWorldPositions = mod?.bakeWorldPositions || mod?.default || null; })
    .catch(() => { bakeWorldPositions = null; });
}
const _local = new THREE.Vector3();
const _p0 = new THREE.Vector3();
const _pu = new THREE.Vector3();
const _pv = new THREE.Vector3();
const _n = new THREE.Vector3();
const _e1 = new THREE.Vector3();
const _e2 = new THREE.Vector3();
const _axisNormal = new THREE.Vector3();

function makeOut() {
  return {
    point: new THREE.Vector3(),
    normal: new THREE.Vector3(),
    distance: Infinity,
    signedDistance: Infinity,
    meshName: null,
    meshIndex: -1,
    axisIndex: -1,
  };
}

// Build an orthonormal, right-handed basis {U,V,A} for one projection axis.
// Returns null for a degenerate axis direction.
function buildAxis(direction) {
  const A = direction.clone().normalize();
  if (A.lengthSq() < 0.5) return null;
  // Pick a reference "up" that is not parallel to A, then build U and V.
  const up = Math.abs(A.dot(new THREE.Vector3(0, 1, 0))) < 0.9
    ? new THREE.Vector3(0, 1, 0)
    : new THREE.Vector3(1, 0, 0);
  const U = new THREE.Vector3().crossVectors(up, A).normalize();
  const V = new THREE.Vector3().crossVectors(A, U).normalize();
  return { A, U, V };
}

function resolveAxes(spec) {
  let vectors;
  if (Array.isArray(spec)) {
    vectors = spec.map((v) => (Array.isArray(v) ? new THREE.Vector3().fromArray(v) : v));
  } else if (spec === 'ortho3') {
    vectors = [
      new THREE.Vector3(1, 0, 0),
      new THREE.Vector3(0, 1, 0),
      new THREE.Vector3(0, 0, 1),
    ];
  } else {
    vectors = [
      new THREE.Vector3(1, 0, 0),
      new THREE.Vector3(0, 1, 0),
      new THREE.Vector3(0, 0, 1),
      new THREE.Vector3(1, 1, 1),
    ];
  }
  return vectors.map(buildAxis).filter(Boolean);
}

// Stable triangle index, optionally restricted to selected material groups.
function buildTriangleIndex(geometry, groupsFilter) {
  const indexAttr = geometry.index;
  const sourceCount = indexAttr ? indexAttr.count : geometry.attributes.position.count;
  const groups = geometry.groups;
  const useGroups = Array.isArray(groupsFilter) && groupsFilter.length > 0 && groups.length > 0;

  if (!useGroups) {
    if (indexAttr) return Uint32Array.from(indexAttr.array);
    const sequential = new Uint32Array(sourceCount);
    for (let i = 0; i < sourceCount; i += 1) sequential[i] = i;
    return sequential;
  }

  let total = 0;
  for (const group of groups) {
    if (groupsFilter.includes(group.materialIndex)) total += group.count;
  }
  const result = new Uint32Array(total);
  let cursor = 0;
  for (const group of groups) {
    if (!groupsFilter.includes(group.materialIndex)) continue;
    const start = Math.max(0, group.start);
    const end = Math.min(sourceCount, group.start + group.count);
    for (let i = start; i < end; i += 1) {
      result[cursor] = indexAttr ? indexAttr.getX(i) : i;
      cursor += 1;
    }
  }
  return cursor === result.length ? result : result.subarray(0, cursor);
}

function readLocalPosition(mesh, sourcePosition, index, target) {
  if (typeof mesh.getVertexPosition === 'function') {
    mesh.getVertexPosition(index, target);
    return target;
  }
  target.fromBufferAttribute(sourcePosition, index);
  const boneTransform = mesh.applyBoneTransform || mesh.boneTransform;
  if (mesh.isSkinnedMesh && typeof boneTransform === 'function') {
    boneTransform.call(mesh, index, target);
  }
  return target;
}

function isOutlineOnly(mesh) {
  const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  return materials.length > 0 && materials.every((m) => m && m.isOutline);
}

export function createEnvelope(meshes, options = {}) {
  ensureBakeLoader();
  const opts = { ...DEFAULTS, ...options };
  const list = Array.isArray(meshes) ? meshes : [meshes];
  const filter = typeof opts.filter === 'function' ? opts.filter : null;
  const groupsFilter = Array.isArray(opts.groups) ? opts.groups : null;
  const axes = resolveAxes(opts.axes);
  if (axes.length === 0) throw new Error('createEnvelope: no valid axes');

  const records = [];

  for (const mesh of list) {
    if (!mesh || !mesh.isMesh) continue;
    const geometry = mesh.geometry;
    if (!geometry || !geometry.attributes || !geometry.attributes.position) continue;
    if (filter && !filter(mesh)) continue;
    if (isOutlineOnly(mesh)) continue;

    const sourcePosition = geometry.attributes.position;
    const indexArray = buildTriangleIndex(geometry, groupsFilter);
    if (indexArray.length < 3) continue;

    const count = sourcePosition.count;
    const worldPositions = new Float32Array(count * 3);
    const worldBounds = new THREE.Box3();

    // One raster grid per axis; allocated lazily on the first update so the
    // extents can be measured from the live posed geometry.
    const grids = axes.map(() => ({
      allocated: false,
      originU: 0,
      originV: 0,
      stride: 0,
      nu: 0,
      nv: 0,
      near: null,
      far: null,
    }));

    records.push({
      mesh,
      name: mesh.name || `mesh${records.length}`,
      sourcePosition,
      indexArray,
      count,
      worldPositions,
      worldBounds,
      grids,
      triangles: Math.floor(indexArray.length / 3),
      // Scratch projection buffers (one per axis is unnecessary; reuse).
      pu: new Float32Array(count),
      pv: new Float32Array(count),
      pd: new Float32Array(count),
    });
  }

  const stats = {
    meshes: records.length,
    axes: axes.map((axis) => axis.A.toArray().map((v) => Math.round(v * 1000) / 1000)),
    cell: opts.cell,
    totalTriangles: records.reduce((sum, r) => sum + r.triangles, 0),
    updateMs: 0,
    queries: 0,
    queryMs: 0,
    frames: 0,
  };

  // Ensure a per-axis grid covers [minU,maxU]x[minV,maxV] with a padded,
  // cell-aligned origin. A fresh allocation is made only when the live geometry
  // leaves the current padded region, so steady-state frames do not reallocate.
  function ensureGrid(record, axisIndex, minU, maxU, minV, maxV) {
    const grid = record.grids[axisIndex];
    const pad = opts.boundsPadding;
    let cell = opts.cell;

    const fits = grid.allocated && grid.cell === cell &&
      minU >= grid.originU && maxU <= grid.originU + grid.nu * cell &&
      minV >= grid.originV && maxV <= grid.originV + grid.nv * cell;
    if (fits) return grid;

    // Coarsen if a single axis would exceed the cell cap.
    for (;;) {
      const originU = Math.floor((minU - pad) / cell) * cell;
      const originV = Math.floor((minV - pad) / cell) * cell;
      const nu = Math.ceil((maxU + pad - originU) / cell) + 1;
      const nv = Math.ceil((maxV + pad - originV) / cell) + 1;
      if (nu * nv <= opts.maxCellsPerAxis) {
        grid.allocated = true;
        grid.cell = cell;
        grid.originU = originU;
        grid.originV = originV;
        grid.stride = nu;
        grid.nu = nu;
        grid.nv = nv;
        grid.near = new Float32Array(nu * nv);
        grid.far = new Float32Array(nu * nv);
        return grid;
      }
      cell *= 1.5;
    }
  }

  function rasterizeAxis(record, axisIndex, axis) {
    const { count, indexArray, worldPositions, pu, pv, pd } = record;
    const grid = record.grids[axisIndex];
    if (!grid.allocated) return;
    const { U, V, A } = axis;
    const cell = grid.cell;
    const originU = grid.originU;
    const originV = grid.originV;
    const stride = grid.stride;
    const nu = grid.nu;
    const nv = grid.nv;
    const near = grid.near;
    const far = grid.far;

    near.fill(Infinity);
    far.fill(-Infinity);

    // Project every vertex once for this axis.
    for (let i = 0; i < count; i += 1) {
      const x = worldPositions[i * 3];
      const y = worldPositions[i * 3 + 1];
      const z = worldPositions[i * 3 + 2];
      pu[i] = x * U.x + y * U.y + z * U.z;
      pv[i] = x * V.x + y * V.y + z * V.z;
      pd[i] = x * A.x + y * A.y + z * A.z;
    }

    const covRadius = cell * opts.coverageScale;
    const triangleCount = Math.floor(indexArray.length / 3);

    for (let t = 0; t < triangleCount; t += 1) {
      const i0 = indexArray[t * 3];
      const i1 = indexArray[t * 3 + 1];
      const i2 = indexArray[t * 3 + 2];

      const u0 = pu[i0], v0 = pv[i0], d0 = pd[i0];
      const u1 = pu[i1], v1 = pv[i1], d1 = pd[i1];
      const u2 = pu[i2], v2 = pv[i2], d2 = pd[i2];

      const triMinU = Math.min(u0, u1, u2);
      const triMaxU = Math.max(u0, u1, u2);
      const triMinV = Math.min(v0, v1, v2);
      const triMaxV = Math.max(v0, v1, v2);

      let iu0 = Math.floor((triMinU - originU - covRadius) / cell);
      let iu1 = Math.ceil((triMaxU - originU + covRadius) / cell);
      let iv0 = Math.floor((triMinV - originV - covRadius) / cell);
      let iv1 = Math.ceil((triMaxV - originV + covRadius) / cell);
      if (iu0 < 0) iu0 = 0;
      if (iv0 < 0) iv0 = 0;
      if (iu1 > nu - 1) iu1 = nu - 1;
      if (iv1 > nv - 1) iv1 = nv - 1;
      if (iu0 > iu1 || iv0 > iv1) continue;

      // uv edges and area: the area gates the edge-distance fallback for thin
      // slivers, and the barycentric denominator is reused per covered cell.
      const e0x = u1 - u0, e0y = v1 - v0;
      const e1x = u2 - u0, e1y = v2 - v0;
      const den = e0x * e1y - e1x * e0y;
      const invDen = Math.abs(den) > 1e-12 ? 1 / den : 0;
      const thin = Math.abs(den) < cell * cell * 0.5;

      for (let iv = iv0; iv <= iv1; iv += 1) {
        const vc = originV + (iv + 0.5) * cell;
        const rowBase = iv * stride;
        for (let iu = iu0; iu <= iu1; iu += 1) {
          const uc = originU + (iu + 0.5) * cell;
          let depth = NaN;
          if (invDen !== 0) {
            const rx = uc - u0, ry = vc - v0;
            const w1 = (rx * e1y - e1x * ry) * invDen;
            const w2 = (e0x * ry - rx * e0y) * invDen;
            const w0 = 1 - w1 - w2;
            if (w0 >= -1e-6 && w1 >= -1e-6 && w2 >= -1e-6) {
              depth = w0 * d0 + w1 * d1 + w2 * d2;
            }
          }
          if (depth !== depth && thin) {
            // Fallback for slivers: if the cell centre is within covRadius of
            // the triangle in uv, use the nearest point's depth.
            depth = nearestTriangleDepth(uc, vc, u0, v0, d0, u1, v1, d1, u2, v2, d2, covRadius);
          }
          if (depth !== depth) continue;
          const idx = rowBase + iu;
          if (depth < near[idx]) near[idx] = depth;
          if (depth > far[idx]) far[idx] = depth;
        }
      }
    }
  }

  // Depth at the point of the uv triangle nearest to (px,py), or NaN if the
  // nearest uv point is farther than radius.
  function nearestTriangleDepth(px, py, ax, ay, ad, bx, by, bd, cx, cy, cd, radius) {
    let bestDist2 = radius * radius;
    let bestDepth = NaN;
    const seg = (x0, y0, d0, x1, y1, d1) => {
      const ex = x1 - x0, ey = y1 - y0;
      const len2 = ex * ex + ey * ey;
      let s = len2 > 1e-16 ? ((px - x0) * ex + (py - y0) * ey) / len2 : 0;
      if (s < 0) s = 0; else if (s > 1) s = 1;
      const qx = x0 + ex * s, qy = y0 + ey * s;
      const dx = px - qx, dy = py - qy;
      const dist2 = dx * dx + dy * dy;
      if (dist2 <= bestDist2) {
        bestDist2 = dist2;
        bestDepth = d0 + (d1 - d0) * s;
      }
    };
    seg(ax, ay, ad, bx, by, bd);
    seg(bx, by, bd, cx, cy, cd);
    seg(cx, cy, cd, ax, ay, ad);
    return bestDepth;
  }

  // Fill record.worldPositions with current world-space vertices and refresh the
  // AABB. Prefers the shared skinning bake; falls back to getVertexPosition if it
  // is unavailable or throws.
  function bakeRecord(record) {
    const { mesh, sourcePosition, count, worldPositions, worldBounds } = record;
    mesh.updateWorldMatrix(true, false);

    let baked = false;
    if (typeof bakeWorldPositions === 'function') {
      try {
        bakeWorldPositions(mesh, worldPositions);
        baked = true;
      } catch (error) {
        baked = false;
      }
    }
    if (!baked) {
      for (let i = 0; i < count; i += 1) {
        readLocalPosition(mesh, sourcePosition, i, _local);
        _local.applyMatrix4(mesh.matrixWorld);
        worldPositions[i * 3] = _local.x;
        worldPositions[i * 3 + 1] = _local.y;
        worldPositions[i * 3 + 2] = _local.z;
      }
    }

    worldBounds.makeEmpty();
    for (let i = 0; i < count; i += 1) {
      const x = worldPositions[i * 3];
      const y = worldPositions[i * 3 + 1];
      const z = worldPositions[i * 3 + 2];
      if (x < worldBounds.min.x) worldBounds.min.x = x;
      if (y < worldBounds.min.y) worldBounds.min.y = y;
      if (z < worldBounds.min.z) worldBounds.min.z = z;
      if (x > worldBounds.max.x) worldBounds.max.x = x;
      if (y > worldBounds.max.y) worldBounds.max.y = y;
      if (z > worldBounds.max.z) worldBounds.max.z = z;
    }
  }

  function update() {
    const start = now();
    for (const record of records) {
      const { count, worldPositions } = record;
      bakeRecord(record);

      for (let a = 0; a < axes.length; a += 1) {
        const axis = axes[a];
        const { U, V, A } = axis;
        let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
        for (let i = 0; i < count; i += 1) {
          const x = worldPositions[i * 3];
          const y = worldPositions[i * 3 + 1];
          const z = worldPositions[i * 3 + 2];
          const u = x * U.x + y * U.y + z * U.z;
          const v = x * V.x + y * V.y + z * V.z;
          if (u < minU) minU = u;
          if (u > maxU) maxU = u;
          if (v < minV) minV = v;
          if (v > maxV) maxV = v;
        }
        ensureGrid(record, a, minU, maxU, minV, maxV);
        rasterizeAxis(record, a, axis);
      }
    }
    stats.updateMs = now() - start;
    stats.frames += 1;
  }

  // Sample the depth field at a cell by axis index; returns Infinity if empty.
  function cellDepth(grid, iu, iv, which) {
    if (iu < 0 || iv < 0 || iu >= grid.nu || iv >= grid.nv) return Infinity;
    const idx = iv * grid.stride + iu;
    return which === 'near' ? grid.near[idx] : grid.far[idx];
  }

  // Build a smooth, winding-independent normal from the slope of the chosen
  // depth field. Falls back to the axis-aligned boundary normal at grid edges.
  function refineNormal(grid, axis, iu, iv, boundary, desiredOuter, target) {
    const cell = grid.cell;
    const h0 = cellDepth(grid, iu, iv, boundary);
    if (!Number.isFinite(h0)) {
      target.copy(desiredOuter);
      return target;
    }
    let hu = cellDepth(grid, iu + 1, iv, boundary);
    let hv = cellDepth(grid, iu, iv + 1, boundary);
    if (!Number.isFinite(hu)) hu = cellDepth(grid, iu - 1, iv, boundary);
    if (!Number.isFinite(hv)) hv = cellDepth(grid, iu, iv - 1, boundary);
    if (!Number.isFinite(hu)) hu = h0;
    if (!Number.isFinite(hv)) hv = h0;

    const uc = grid.originU + (iu + 0.5) * cell;
    const vc = grid.originV + (iv + 0.5) * cell;
    const { U, V, A } = axis;

    _p0.copy(U).multiplyScalar(uc).addScaledVector(V, vc).addScaledVector(A, h0);
    _pu.copy(U).multiplyScalar(uc + cell).addScaledVector(V, vc).addScaledVector(A, hu);
    _pv.copy(U).multiplyScalar(uc).addScaledVector(V, vc + cell).addScaledVector(A, hv);

    _e1.subVectors(_pu, _p0);
    _e2.subVectors(_pv, _p0);
    _n.crossVectors(_e1, _e2);
    if (_n.lengthSq() < 1e-20) {
      target.copy(desiredOuter);
      return target;
    }
    _n.normalize();
    if (_n.dot(desiredOuter) < 0) _n.negate();
    target.copy(_n);
    return target;
  }

  function closest(point, maxDistance = Infinity, out = makeOut()) {
    if (!out.point) out.point = new THREE.Vector3();
    if (!out.normal) out.normal = new THREE.Vector3();

    const queryStart = now();
    const limit = Math.min(
      Number.isFinite(maxDistance) ? maxDistance : Infinity,
      opts.maxOuterDistance,
    );

    let best = null; // { abs, signed, normal, point, meshName, meshIndex, axisIndex }

    for (let r = 0; r < records.length; r += 1) {
      const record = records[r];
      // Quick reject against the mesh AABB expanded by the limit.
      if (Number.isFinite(limit)) {
        const b = record.worldBounds;
        if (point.x < b.min.x - limit || point.x > b.max.x + limit ||
            point.y < b.min.y - limit || point.y > b.max.y + limit ||
            point.z < b.min.z - limit || point.z > b.max.z + limit) {
          continue;
        }
      }

      let covered = 0;
      let insideCount = 0;
      let axisBest = null;

      for (let a = 0; a < axes.length; a += 1) {
        const grid = record.grids[a];
        if (!grid.allocated) continue;
        const { U, V, A } = axes[a];
        const u = point.x * U.x + point.y * U.y + point.z * U.z;
        const v = point.x * V.x + point.y * V.y + point.z * V.z;
        const d = point.x * A.x + point.y * A.y + point.z * A.z;

        const iu = Math.floor((u - grid.originU) / grid.cell);
        const iv = Math.floor((v - grid.originV) / grid.cell);
        if (iu < 0 || iv < 0 || iu >= grid.nu || iv >= grid.nv) continue;
        const idx = iv * grid.stride + iu;
        const nearD = grid.near[idx];
        if (!Number.isFinite(nearD)) continue;
        const farD = grid.far[idx];

        covered += 1;

        // Solid test with a hollow band for over-thick (bridging) cells.
        const thickness = farD - nearD;
        let insideAxis;
        if (thickness <= opts.maxSolidThickness) {
          insideAxis = d >= nearD - EPS && d <= farD + EPS;
        } else {
          const band = opts.surfaceBand;
          insideAxis = (d >= nearD - EPS && d <= nearD + band) ||
                       (d >= farD - band && d <= farD + EPS);
        }
        if (insideAxis) insideCount += 1;

        const distNear = Math.abs(d - nearD);
        const distFar = Math.abs(d - farD);
        const boundary = distNear <= distFar ? 'near' : 'far';
        const boundaryDepth = boundary === 'near' ? nearD : farD;
        const dist = Math.min(distNear, distFar);

        if (axisBest === null || dist < axisBest.dist) {
          axisBest = { dist, boundary, boundaryDepth, axisIndex: a, iu, iv, d };
        }
      }

      if (axisBest === null) continue;

      const insideSolid = covered >= opts.minAxes && insideCount === covered;
      const abs = axisBest.dist;
      if (abs > limit) continue;
      // Prefer a true penetration when distances tie (contact correctness).
      const better = best === null ||
        abs < best.abs - 1e-9 ||
        (Math.abs(abs - best.abs) <= 1e-9 && insideSolid && best.signed > 0);
      if (!better) continue;

      const axis = axes[axisBest.axisIndex];
      const desiredOuter = axisBest.boundary === 'near'
        ? _axisNormal.copy(axis.A).negate()
        : _axisNormal.copy(axis.A);
      const normal = new THREE.Vector3();
      refineNormal(record.grids[axisBest.axisIndex], axis, axisBest.iu, axisBest.iv,
        axisBest.boundary, desiredOuter, normal);

      // Surface point: move along the axis to the chosen boundary depth.
      const surface = new THREE.Vector3().copy(point)
        .addScaledVector(axis.A, axisBest.boundaryDepth - axisBest.d);

      best = {
        abs,
        signed: insideSolid ? -abs : abs,
        normal,
        point: surface,
        meshName: record.name,
        meshIndex: r,
        axisIndex: axisBest.axisIndex,
      };
    }

    stats.queries += 1;
    stats.queryMs += now() - queryStart;

    if (best === null) {
      out.distance = Infinity;
      out.signedDistance = Infinity;
      out.meshName = null;
      out.meshIndex = -1;
      out.axisIndex = -1;
      return false;
    }

    out.point.copy(best.point);
    out.normal.copy(best.normal);
    out.distance = best.abs;
    out.signedDistance = best.signed;
    out.meshName = best.meshName;
    out.meshIndex = best.meshIndex;
    out.axisIndex = best.axisIndex;
    return true;
  }

  function info() {
    return {
      kind: 'envelope',
      meshes: records.map((r) => ({
        name: r.name,
        triangles: r.triangles,
        vertices: r.count,
        cellsPerAxis: r.grids.map((g) => (g.allocated ? `${g.nu}x${g.nv}` : 'none')),
      })),
      axes: stats.axes,
      cell: stats.cell,
      maxOuterDistance: opts.maxOuterDistance,
      totalTriangles: stats.totalTriangles,
      frames: stats.frames,
    };
  }

  function dispose() {
    for (const record of records) {
      for (const grid of record.grids) {
        grid.near = null;
        grid.far = null;
        grid.allocated = false;
      }
      record.worldPositions = null;
    }
    records.length = 0;
  }

  update();

  return { update, closest, dispose, stats, info };
}

export default createEnvelope;
