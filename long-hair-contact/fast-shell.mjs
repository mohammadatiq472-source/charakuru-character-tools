// Cached, generic acceleration wrapper around any closest-surface source.
//
// Contract (see ./README.md):
//   createCachedShell(source, options = {}) ->
//     { update(), closest(point, maxDistance, out), dispose(), stats, info(), clear() }
//
// `source` is any object exposing closest(point, maxDistance, out) and,
// optionally, update()/dispose() — for example the exact BVH shell from
// surface.mjs, the polar shell from garment-shell.mjs, or the depth envelope.
// The wrapper is a drop-in replacement: it answers the same query shape
// (out.point/out.normal are THREE.Vector3, out.distance unsigned,
// out.signedDistance positive on the exterior, out.meshName) and its update()
// stays in lock-step with the source's update().
//
// Why this exists
// ---------------
// The contact solver queries the nearest surface for every hair vertex, and
// again for triangle centres and edge midpoints, every frame (tens of
// thousands of queries, many of them landing in the same few-millimetre
// region). Each of those is a full BVH/shell traversal. This wrapper quantises
// space into small cells, evaluates the expensive source.closest() once per
// cell centre, and stores a local tangent-plane model of the surface there.
// A point query then costs one Map lookup and one dot product.
//
// Local surface model per cell
// ----------------------------
// At the cell centre c we ask the source for the exact nearest contact point q,
// the unit outward normal n and the signed distance s. The surface near c is
// represented by the plane through q with normal n. The signed distance of any
// point p in the cell is then the plane offset
//
//     signedDistance(p) ~= (p - q) . n = p.n - (q.n)
//
// which is a single dot product (we precompute q.n as `planeConst`). Because n
// is unit, this estimate can deviate from the centre's true distance by at most
// the point-to-centre offset (<= cell diagonal), so a cell whose centre is
// well clear of the body cannot report a point inside the clearance band, and
// a cell with no surface within the probe radius cannot invent contact at all.
// That is what keeps open-air / no-collision regions from being displaced.
//
// Safety choices
// --------------
//  * Cells are keyed strictly by the integer cell that contains the point, so a
//    cached plane never bleeds into a neighbouring empty cell.
//  * A cell whose centre found no surface within `probeDistance` is stored as
//    empty. For any query whose maxDistance <= probeDistance - cellDiagonal
//    that empty cell is answered with a clean miss (no displacement); larger
//    queries fall back to the authoritative source.
//  * A fitted plane is only trusted while |signedDistance| <= `validRadius`
//    (the axial depth bound / max effective distance). Points beyond it — the
//    far exterior, deep interior, or thin-feature ambiguity — fall back to the
//    source instead of being extrapolated.
//  * update() advances a generation counter, invalidating every cached plane,
//    so geometry that moved this frame is never queried against last frame's
//    surface. Entry storage is reused across generations to avoid per-frame
//    object churn; `retainStorage:false` forces a hard clear instead.
//
// Known limit
// -----------
// At a sharp concave edge (for example the inside of a hem or a cap rim) the
// nearest face can differ between a cell centre and a nearby point, so the
// single plane can carry the other face's normal for points within roughly one
// cell of that edge. Exterior surfaces and the contact band on smooth cloth
// test within a millimetre; where concave edges matter, use a smaller `cell`
// or a smaller `probeDistance` so fewer points share each plane.

import { Vector3 } from 'three';

const DEFAULTS = Object.freeze({
  // Cube cell edge in metres. 8 mm matches the requested local rule size.
  cell: 0.008,
  // Radius, in metres, the cell centre is probed with. Keep this at least
  // (expected maxDistance + cell diagonal) so that empty cells can answer
  // misses without a fallback. The default comfortably covers the demo solver
  // (clearance .008 + maxLift .10 + searchMargin .06 = .168 m).
  probeDistance: 0.2,
  // Axial depth bound for trusting a fitted plane, in metres. null -> probeDistance.
  validRadius: null,
  // Hard cap on retained cell-plane records; the storage is cleared on the next
  // update() once exceeded, bounding memory for long sessions.
  maxEntries: 300000,
  // Reuse entry objects across generations (true) or hard-clear on every update.
  retainStorage: true,
  // Also dispose the wrapped source when this wrapper is disposed.
  disposeSource: true,
});

// Pack three signed 17-bit cell coordinates into one exact Number (< 2^53) so
// the hot path uses numeric Map keys with no string allocation.
const PACK_OFFSET = 1 << 16; // 65536
const PACK_SPAN = 1 << 17; // 131072
const PACK_SPAN2 = PACK_SPAN * PACK_SPAN;

function packCell(ix, iy, iz) {
  const ox = ix + PACK_OFFSET;
  const oy = iy + PACK_OFFSET;
  const oz = iz + PACK_OFFSET;
  if (ox < 0 || ox >= PACK_SPAN || oy < 0 || oy >= PACK_SPAN || oz < 0 || oz >= PACK_SPAN) {
    return NaN;
  }
  return ox + oy * PACK_SPAN + oz * PACK_SPAN2;
}

function makeOut() {
  return {
    point: new Vector3(),
    normal: new Vector3(),
    distance: Infinity,
    signedDistance: Infinity,
    meshName: null,
    meshIndex: -1,
    faceIndex: -1,
  };
}

function setMiss(out) {
  out.distance = Infinity;
  out.signedDistance = Infinity;
  out.meshName = null;
  if ('meshIndex' in out) out.meshIndex = -1;
  if ('faceIndex' in out) out.faceIndex = -1;
  return false;
}

export function createCachedShell(source, options = {}) {
  if (!source || typeof source.closest !== 'function') {
    throw new TypeError('createCachedShell: a source with closest() is required');
  }

  const cell = options.cell > 0 ? options.cell : DEFAULTS.cell;
  const cellInv = 1 / cell;
  const cellDiagonal = Math.sqrt(3) * cell;
  const probeDistance =
    options.probeDistance > 0 ? options.probeDistance : DEFAULTS.probeDistance;
  const validRadius =
    options.validRadius > 0
      ? Math.min(options.validRadius, probeDistance)
      : probeDistance;
  // Max query radius that an empty cell may reject without a source fallback.
  const emptySafe = Math.max(0, probeDistance - cellDiagonal);
  const maxEntries = options.maxEntries > 0 ? options.maxEntries : DEFAULTS.maxEntries;
  const retainStorage = options.retainStorage !== false;
  const disposeSource = options.disposeSource !== false;

  const entries = new Map();
  let generation = 0;
  let ready = false;
  let disposed = false;

  // Reused across probes only (never allocated per point).
  const probeCenter = new Vector3();
  const probeOut = makeOut();

  const stats = {
    frames: 0,
    queries: 0,
    sourceCalls: 0,
    cellsProbed: 0,
    hitCells: 0,
    emptyCells: 0,
    planeHits: 0,
    emptyRejects: 0,
    distanceRejects: 0,
    fallbacks: 0,
  };

  function update() {
    if (disposed) return;
    if (typeof source.update === 'function') source.update();
    generation += 1;
    ready = true;
    stats.frames += 1;
    // Old planes are invalidated by the generation bump. Drop the whole table
    // if it grew past the cap or the caller asked not to reuse storage.
    if (!retainStorage || entries.size > maxEntries) entries.clear();
  }

  function clear() {
    entries.clear();
  }

  function probeCell(entry, ix, iy, iz) {
    entry.gen = generation;
    // Cell centre in world space.
    probeCenter.set((ix + 0.5) * cell, (iy + 0.5) * cell, (iz + 0.5) * cell);
    probeOut.point.set(0, 0, 0);
    probeOut.normal.set(0, 0, 1);
    probeOut.distance = Infinity;
    probeOut.signedDistance = Infinity;
    probeOut.meshName = null;
    probeOut.meshIndex = -1;
    probeOut.faceIndex = -1;

    stats.cellsProbed += 1;
    stats.sourceCalls += 1;
    const hit = source.closest(probeCenter, probeDistance, probeOut);
    if (!hit || !Number.isFinite(probeOut.signedDistance)) {
      entry.hasHit = false;
      stats.emptyCells += 1;
      return;
    }

    let nx = probeOut.normal.x;
    let ny = probeOut.normal.y;
    let nz = probeOut.normal.z;
    const length = Math.hypot(nx, ny, nz);
    if (length < 1e-9) {
      // Degenerate normal: treat the cell as empty rather than trust a bad plane.
      entry.hasHit = false;
      stats.emptyCells += 1;
      return;
    }
    nx /= length;
    ny /= length;
    nz /= length;

    entry.hasHit = true;
    entry.nx = nx;
    entry.ny = ny;
    entry.nz = nz;
    entry.planeConst =
      probeOut.point.x * nx + probeOut.point.y * ny + probeOut.point.z * nz;
    entry.depth = probeOut.signedDistance; // axial depth at the cell centre
    entry.meshName = probeOut.meshName;
    entry.meshIndex = probeOut.meshIndex ?? -1;
    entry.faceIndex = probeOut.faceIndex ?? -1;
    stats.hitCells += 1;
  }

  function closest(point, maxDistance = Infinity, out = makeOut()) {
    stats.queries += 1;
    if (disposed) return setMiss(out);
    if (!ready) update();

    if (!out.point) out.point = new Vector3();
    if (!out.normal) out.normal = new Vector3();

    const px = point.x;
    const py = point.y;
    const pz = point.z;
    const ix = Math.floor(px * cellInv);
    const iy = Math.floor(py * cellInv);
    const iz = Math.floor(pz * cellInv);
    const key = packCell(ix, iy, iz);

    // Out-of-range coordinates cannot be cached without risking key collisions;
    // delegate so correctness is preserved for extreme positions.
    if (Number.isNaN(key)) {
      stats.fallbacks += 1;
      stats.sourceCalls += 1;
      return source.closest(point, maxDistance, out);
    }

    let entry = entries.get(key);
    if (!entry) {
      entry = {
        gen: -1,
        hasHit: false,
        nx: 0,
        ny: 0,
        nz: 0,
        planeConst: 0,
        depth: 0,
        meshName: null,
        meshIndex: -1,
        faceIndex: -1,
      };
      entries.set(key, entry);
      probeCell(entry, ix, iy, iz);
    } else if (entry.gen !== generation) {
      probeCell(entry, ix, iy, iz);
    }

    if (!entry.hasHit) {
      // The cell centre found nothing within probeDistance. For a query radius
      // that fits inside that probe (minus the cell diagonal) no surface can be
      // in range, so a clean miss is exact and costs no source call.
      if (maxDistance <= emptySafe) {
        stats.emptyRejects += 1;
        return setMiss(out);
      }
      stats.fallbacks += 1;
      stats.sourceCalls += 1;
      return source.closest(point, maxDistance, out);
    }

    // One dot product reproduces the local signed-distance field.
    const signedDistance = px * entry.nx + py * entry.ny + pz * entry.nz - entry.planeConst;
    const absDistance = Math.abs(signedDistance);

    // Beyond the trusted axial depth: do not extrapolate; ask the source.
    if (absDistance > validRadius) {
      stats.fallbacks += 1;
      stats.sourceCalls += 1;
      return source.closest(point, maxDistance, out);
    }

    // Inside the fitted region but out of the caller's search range: exact miss.
    if (absDistance > maxDistance) {
      stats.distanceRejects += 1;
      return setMiss(out);
    }

    out.point.set(
      px - entry.nx * signedDistance,
      py - entry.ny * signedDistance,
      pz - entry.nz * signedDistance,
    );
    out.normal.set(entry.nx, entry.ny, entry.nz);
    out.distance = absDistance;
    out.signedDistance = signedDistance;
    out.meshName = entry.meshName;
    if ('meshIndex' in out) out.meshIndex = entry.meshIndex;
    if ('faceIndex' in out) out.faceIndex = entry.faceIndex;
    stats.planeHits += 1;
    return true;
  }

  function info() {
    return {
      cell,
      probeDistance,
      validRadius,
      emptySafe,
      cellDiagonal,
      generation,
      cacheSize: entries.size,
      retainStorage,
      stats: { ...stats },
    };
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    entries.clear();
    if (disposeSource && typeof source.dispose === 'function') source.dispose();
  }

  return { update, closest, dispose, clear, stats, info };
}

export default createCachedShell;
