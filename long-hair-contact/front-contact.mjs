// Front shoulder / chest garment *actual-surface* constraint.
//
// The polar garment shell (garment-shell.mjs) samples the trunk as a radial
// depth image anchored on the hips-neck axis. Around the shoulder cap and the
// upper chest several garment panels stack and curve (blouse body, sleeve tops,
// trim), so the single-radius polar grid leaves empty cells and under-reports
// the outermost cloth. Hair that visibly hangs on the front shoulder can then
// slip through those gaps and keep intersecting the real triangles.
//
// This module adds a complementary, front-only constraint built on a real
// triangle BVH of the garment. It answers queries with a *front ray per point*
// (and the caller also probes triangle centres), so it reads the true outermost
// cloth regardless of polar-cell gaps. It is limited to the front side of the
// body within the shoulder/chest band, so back hair keeps its existing
// behaviour.
//
// It also derives, once at the rest pose, a per-vertex "exposed" mask: a hair
// vertex is exposed if no garment sits in front of it. That mask is what keeps
// the intentionally buried centre placket hidden while still allowing the
// exposed near-centre chest-top tips to be corrected. A candidate may supply an
// explicit author mask (options.exposed) to override the geometric guess; other
// characters fall back to the geometric recognition and stay safe by default.
//
// World space, meters, Y up. Imports only three + the bundled BVH + skinning.

import * as THREE from 'three';
import * as BVHVendor from 'three-mesh-bvh';
import { bakeWorldPositions } from './skinning.mjs';
import { createFrontDepth } from './front-depth.mjs';

const MeshBVH =
  BVHVendor.MeshBVH ?? BVHVendor.default?.MeshBVH ?? BVHVendor.default ?? BVHVendor.BVH;

if (typeof MeshBVH !== 'function') {
  throw new Error('front-contact.mjs: three-mesh-bvh must export MeshBVH');
}

const DEFAULTS = {
  clearance: 0.008,      // keep hair this far in front of the cloth (m)
  reach: 0.6,            // front-ray launch distance in front of a point (m)
  exposureMargin: 0.002, // garment this far in front => covered/buried (m)
  minExposure: 0.35,     // exposure weight below which a vertex is not moved
  bandBelow: 0.125,       // fraction of height the band extends below the chest
  bandAbove: 0.05,       // fraction of height the band extends above the neck
  widthFactor: 2.9,      // shoulder half-width multiplier for the lateral band
  depthMin: -0.045,      // front extent behind the chest bone counted as "front"
  smoothExposure: 2,     // neighbour averaging passes on the exposure mask
  // Gentle, bounded per-vertex correction. The generic front push must not drag
  // single vertices far forward (that produced neck-side triangular spikes and
  // squared-off locks); the candidate's front-depth floor handles deep cases.
  frontClearance: 0.0015,// minimum gap held off the cloth for a generic push (m)
  pushScale: 0.70,       // fraction of the measured penetration pushed per vertex
  frontMaxLift: 0.012,   // hard cap on a single generic front push (m)
  collarFade: 0.055,     // fraction of height over which the push fades near the collar
  bottomFade: 0.05,      // fraction of height for the fade at the band bottom
  sideFadeFrac: 0.18,    // fraction of half-width for the lateral fade
  front: null,           // 'z+', 'z-', [x,y,z] or THREE.Vector3; auto if null
};

const _v = new THREE.Vector3();
const _rel = new THREE.Vector3();
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _c = new THREE.Vector3();
const _e1 = new THREE.Vector3();
const _e2 = new THREE.Vector3();
const _n = new THREE.Vector3();
const _rayOrigin = new THREE.Vector3();
const _ray = new THREE.Ray();

function resolveFront(option, garmentMeshes) {
  if (option instanceof THREE.Vector3) return option.clone().normalize();
  if (Array.isArray(option)) return new THREE.Vector3(option[0], option[1], option[2]).normalize();
  if (option === 'z-') return new THREE.Vector3(0, 0, -1);
  if (option === 'z+') return new THREE.Vector3(0, 0, 1);
  // Auto: the character back (whale tail / skirt back / back panel) sits behind
  // the body centre, so front is the opposite sign along Z. Default +Z, which is
  // this stage's convention (see INTERFACES.md / demo camera at yaw 0).
  const front = new THREE.Vector3(0, 0, 1);
  for (const mesh of garmentMeshes) {
    const id = [mesh.name, mesh.parent?.name].filter(Boolean).join(' ');
    if (/whale|tail|back|裙后|背/i.test(id)) {
      const pos = mesh.geometry?.attributes?.position;
      if (!pos) continue;
      let z = 0;
      const step = Math.max(1, Math.floor(pos.count / 64));
      let n = 0;
      for (let i = 0; i < pos.count; i += step) { z += pos.getZ(i); n++; }
      z /= Math.max(1, n);
      front.set(0, 0, z > 0 ? -1 : 1);
      break;
    }
  }
  return front;
}

export function createFrontContact(garmentMeshes, hairMeshes, options = {}) {
  const opts = { ...DEFAULTS, ...options };
  const garments = (Array.isArray(garmentMeshes) ? garmentMeshes : [garmentMeshes]).filter(Boolean);
  const hairs = (Array.isArray(hairMeshes) ? hairMeshes : [hairMeshes]).filter(Boolean);
  const front = resolveFront(opts.front, garments);

  const records = [];
  for (const mesh of garments) {
    const geometry = mesh.geometry;
    const position = geometry?.attributes?.position;
    if (!mesh.isMesh || !position) continue;
    const count = position.count;
    const worldPositions = new Float32Array(count * 3);
    const indexAttr = geometry.index;
    const index = indexAttr ? Uint32Array.from(indexAttr.array)
      : (() => { const a = new Uint32Array(count); for (let i = 0; i < count; i++) a[i] = i; return a; })();
    if (index.length < 3) continue;
    const surfaceGeometry = new THREE.BufferGeometry();
    const positionAttribute = new THREE.BufferAttribute(worldPositions, 3);
    positionAttribute.setUsage(THREE.DynamicDrawUsage);
    surfaceGeometry.setAttribute('position', positionAttribute);
    surfaceGeometry.setIndex(new THREE.BufferAttribute(index, 1));
    records.push({
      mesh,
      name: mesh.name || `garment${records.length}`,
      worldPositions,
      index,
      surfaceGeometry,
      bvh: null,
      built: false,
    });
  }

  if (!records.length) throw new Error('createFrontContact: no garment meshes');

  // Bone-anchored band, refreshed each update.
  const band = { center: new THREE.Vector3(), across: new THREE.Vector3(1, 0, 0),
    yLo: -Infinity, yHi: Infinity, halfWidth: Infinity, depthMin: opts.depthMin, ready: false };
  const humanoid = options.humanoid || null;
  const head=humanoid?.getRawBoneNode('head');
  const bindHead=head?.getWorldQuaternion(new THREE.Quaternion()).invert();
  const headRotation=new THREE.Quaternion(), hairForward=new THREE.Vector3();
  band.hairAcross=new THREE.Vector3();
  const depthField=createFrontDepth(records,band,front,opts.height||1.7);

  function refreshBand() {
    if (!humanoid) return;
    const raw = (n) => humanoid.getRawBoneNode(n);
    const chest = raw('chest'), left = raw('leftUpperArm'), right = raw('rightUpperArm'), neck = raw('neck');
    const height = opts.height || 1.7;
    if (chest) chest.getWorldPosition(band.center);
    else if (neck) neck.getWorldPosition(band.center);
    if (left && right) {
      left.getWorldPosition(_a); right.getWorldPosition(_b);
      band.across.subVectors(_a, _b); band.across.y = 0;
      const dist = band.across.length();
      if (dist > 1e-4) band.across.multiplyScalar(1 / dist); else band.across.set(1, 0, 0);
      band.halfWidth = dist * 0.5 * opts.widthFactor;
    }
    const chestY = chest ? band.center.y : (neck ? band.center.y : 1.2);
    const neckY = neck ? neck.getWorldPosition(_v).y : chestY + 0.2;
    band.yLo = chestY - opts.bandBelow * height;
    band.yHi = neckY + opts.bandAbove * height;
    band.depthMin = opts.depthMin;
    if(head){
      head.getWorldQuaternion(headRotation).multiply(bindHead);
      hairForward.copy(front).applyQuaternion(headRotation);
      hairForward.y=0;
      if(hairForward.lengthSq()>1e-5){
        hairForward.normalize().lerp(new THREE.Vector3(-band.across.z,0,band.across.x),.58).normalize();
        band.hairAcross.set(hairForward.z,0,-hairForward.x);
        band.hairForward=hairForward;
      } else band.hairAcross.copy(band.across);
    }else band.hairAcross.copy(band.across);
    band.ready = true;
  }

  function fillWorld(record) {
    bakeWorldPositions(record.mesh, record.worldPositions);
  }

  function update() {
    for (const record of records) {
      record.mesh.updateWorldMatrix(true, false);
      fillWorld(record);
      if (record.built) record.bvh.refit();
      else { record.bvh = new MeshBVH(record.surfaceGeometry, { maxLeafTris: 10, indirect: true }); record.built = true; }
    }
    refreshBand();
    depthField.invalidate();
  }

  function faceNormal(record, faceIndex, out) {
    const i0 = record.index[faceIndex * 3], i1 = record.index[faceIndex * 3 + 1], i2 = record.index[faceIndex * 3 + 2];
    const p = record.worldPositions;
    _a.set(p[i0 * 3], p[i0 * 3 + 1], p[i0 * 3 + 2]);
    _b.set(p[i1 * 3], p[i1 * 3 + 1], p[i1 * 3 + 2]);
    _c.set(p[i2 * 3], p[i2 * 3 + 1], p[i2 * 3 + 2]);
    _e1.subVectors(_b, _a); _e2.subVectors(_c, _a);
    out.crossVectors(_e1, _e2);
    const len = out.length();
    if (len < 1e-12) { out.copy(front); return out; }
    out.multiplyScalar(1 / len);
    if (out.dot(front) < 0) out.negate();
    return out;
  }

  // Nearest garment hit along the front axis through `point`. Returns the
  // frontmost cloth point/normal and the gap by which `point` sits behind it
  // (positive gap => point is behind the cloth surface).
  function frontCast(point, out) {
    _rayOrigin.copy(point).addScaledVector(front, opts.reach);
    _ray.origin.copy(_rayOrigin);
    _ray.direction.copy(front).negate();
    let best = Infinity, bestRecord = null, bestFace = -1, bestPoint = null;
    for (const record of records) {
      if (!record.bvh) continue;
      const hit = record.bvh.raycastFirst(_ray, THREE.DoubleSide, 0, opts.reach + 0.5);
      if (hit && hit.distance < best) {
        best = hit.distance; bestRecord = record; bestFace = hit.faceIndex;
        bestPoint = hit.point;
      }
    }
    if (!bestRecord) return false;
    out.point.copy(bestPoint);
    faceNormal(bestRecord, bestFace, out.normal);
    out.meshName = bestRecord.name;
    out.gap = opts.reach - best; // >0: point is behind the frontmost cloth
    return true;
  }

  function region(point) {
    if (!band.ready) return false;
    if (point.y < band.yLo || point.y > band.yHi) return false;
    // Never mutate the caller's point: rebuild the relative vector on a private
    // scratch (_rel), so a caller that passed a shared vector (e.g. _v) keeps
    // its coordinates intact for the following frontCast().
    _rel.subVectors(point, band.center);
    if (Math.abs(_rel.dot(band.across)) > band.halfWidth) return false;
    return _rel.dot(front) >= band.depthMin;
  }

  const _hit = { point: new THREE.Vector3(), normal: new THREE.Vector3(), meshName: '', gap: 0 };

  // Soft 0..1 weight that fades the generic push out near the collar (top),
  // the band bottom and the lateral edges, so a root tucked under the collar or
  // a lone thread at the boundary is not shoved forward.
  function clamp01(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  function ease(x) { x = clamp01(x); return x * x * (3 - 2 * x); }
  function bandFade(point) {
    if (!band.ready) return 0;
    const height = opts.height || 1.7;
    _rel.subVectors(point, band.center);
    const topFade = ease((band.yHi - point.y) / (opts.collarFade * height));
    const bottomFade = ease((point.y - band.yLo) / (opts.bottomFade * height));
    const lateral = Math.abs(_rel.dot(band.across));
    const sideFade = ease((band.halfWidth - lateral) / (band.halfWidth * opts.sideFadeFrac + 1e-6));
    return topFade * bottomFade * sideFade;
  }

  function closest(point, maxDistance, out) {
    if (!region(point)) return false;
    if (!frontCast(point, _hit)) return false;
    if (_hit.gap <= 0) return false; // point already in front of the cloth
    if (_hit.gap > (maxDistance ?? Infinity) + opts.clearance) return false;
    const fade = bandFade(point);
    if (fade <= 0.02) return false;
    const lift = Math.min(opts.frontClearance + _hit.gap * opts.pushScale, opts.frontMaxLift) * fade;
    if (lift <= 1e-4) return false;
    out.point.copy(_hit.point);
    out.normal.copy(_hit.normal);
    out.distance = _hit.gap;
    out.signedDistance = -_hit.gap;
    out.targetLift = lift;
    out.meshName = _hit.meshName;
    return true;
  }

  // Per-vertex "exposed at rest" mask: 1 = no garment in front, 0 = buried.
  // Explicit author mask (options.exposed) overrides the geometric guess.
  const exposure = new Map();
  const authorLocked = new Set();
  let builtExposure = false;
  // Read the candidate's built-in author label (VRM node extras => userData).
  function readRuns(mesh) {
    const ud = mesh.userData || {};
    const pud = (mesh.parent && mesh.parent.userData) || {};
    const runs = ud.charakuruOverGarmentTriangleRuns || pud.charakuruOverGarmentTriangleRuns ||
      ud.extras?.charakuruOverGarmentTriangleRuns || pud.extras?.charakuruOverGarmentTriangleRuns;
    return Array.isArray(runs) && runs.length ? runs : null;
  }

  // One-off rest-pose BVH of a hair mesh, used only by the generic path to tell
  // whether a hair vertex is on the outermost hair sheet (indirect:true keeps
  // geometry.index unmodified so triangle/vertex mapping stays stable).
  function buildHairTree(mesh, world) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(Float32Array.from(world), 3));
    const geometryIndex = mesh.geometry.index;
    if (geometryIndex) geo.setIndex(new THREE.BufferAttribute(Uint32Array.from(geometryIndex.array), 1));
    return new MeshBVH(geo, { indirect: true });
  }

  function hairOuterTest(tree, point) {
    _rayOrigin.copy(point).addScaledVector(front, opts.reach);
    _ray.origin.copy(_rayOrigin);
    _ray.direction.copy(front).negate();
    const hit = tree.raycastFirst(_ray, THREE.DoubleSide, 0, opts.reach + 0.5);
    if (!hit) return true;
    return (opts.reach - hit.distance) <= opts.exposureMargin;
  }

  function buildExposure(override) {
    for (const mesh of hairs) {
      const position = mesh.geometry?.attributes?.position;
      if (!position) continue;
      const count = position.count;
      const world = bakeWorldPositions(mesh, new Float32Array(count * 3));
      const mask = new Float32Array(count);
      const supplied = override && (override.get ? override.get(mesh.name) : override[mesh.name]);
      const runs = readRuns(mesh);
      if (supplied && supplied.length === count) {
        mask.set(supplied);
      } else if (runs) {
        authorLocked.add(mesh.name);
        // Authoritative built-in labelling: triangle runs are the explicit
        // over-garment outer locks. Map to vertices, then intersect with the
        // current shoulder/chest region so only in-band vertices are "outer".
        const geoIndex = mesh.geometry.index;
        const triCount = geoIndex ? (geoIndex.count / 3) | 0 : (count / 3) | 0;
        for (const run of runs) {
          const start = Math.max(0, run[0] | 0);
          const end = Math.min(triCount, start + Math.max(0, run[1] | 0));
          for (let t = start; t < end; t++) {
            for (let k = 0; k < 3; k++) {
              const vi = geoIndex ? geoIndex.getX(t * 3 + k) : (t * 3 + k);
              if (vi < count) mask[vi] = 1;
            }
          }
        }
        for (let i = 0; i < count; i++) {
          if (!mask[i]) continue;
          _v.set(world[i * 3], world[i * 3 + 1], world[i * 3 + 2]);
          if (!region(_v)) mask[i] = 0;
        }
      } else {
        // Generic recognition: exposed = no garment in front AND on the
        // outermost hair sheet in front. Symmetric by geometry, so both
        // ear-side main locks are treated as outer on any character.
        const tree = buildHairTree(mesh, world);
        for (let i = 0; i < count; i++) {
          _v.set(world[i * 3], world[i * 3 + 1], world[i * 3 + 2]);
          if (!region(_v)) { mask[i] = 0; continue; }
          if (frontCast(_v, _hit) && _hit.gap > opts.exposureMargin) { mask[i] = 0; continue; }
          mask[i] = hairOuterTest(tree, _v) ? 1 : 0;
        }
        tree.geometry?.dispose?.();
        tree.dispose?.();
        smoothMask(mesh, mask, opts.smoothExposure);
      }
      exposure.set(mesh.name, mask);
    }
    builtExposure = true;
    if (stats) { stats.exposureBuilt = true; stats.authorLocked = Array.from(authorLocked); }
  }

  const neighbourCache = new WeakMap();
  function neighboursOf(mesh) {
    let n = neighbourCache.get(mesh);
    if (n) return n;
    const geo = mesh.geometry, pos = geo.attributes.position;
    const count = pos.count;
    const index = geo.index ? geo.index.array : null;
    const sets = new Array(count);
    for (let i = 0; i < count; i++) sets[i] = new Set();
    const tris = index ? index.length : count;
    for (let t = 0; t + 2 < tris; t += 3) {
      const a = index ? index[t] : t, b = index ? index[t + 1] : t + 1, c = index ? index[t + 2] : t + 2;
      if (a < count && b < count) { sets[a].add(b); sets[b].add(a); }
      if (b < count && c < count) { sets[b].add(c); sets[c].add(b); }
      if (c < count && a < count) { sets[c].add(a); sets[a].add(c); }
    }
    n = sets.map((s) => Array.from(s));
    neighbourCache.set(mesh, n);
    return n;
  }
  function smoothMask(mesh, mask, passes) {
    if (passes <= 0) return;
    const neigh = neighboursOf(mesh);
    let src = Float32Array.from(mask), dst = new Float32Array(mask.length);
    for (let p = 0; p < passes; p++) {
      for (let i = 0; i < src.length; i++) {
        const list = neigh[i];
        if (!list || !list.length) { dst[i] = src[i]; continue; }
        let sum = src[i];
        for (const j of list) sum += src[j];
        dst[i] = sum / (list.length + 1);
      }
      const swap = src; src = dst; dst = swap;
    }
    mask.set(src);
  }

  function exposureFor(name) { return exposure.get(name); }

  const stats = { front: [front.x, front.y, front.z], garments: records.length,
    hairMeshes: hairs.length, exposureBuilt: false, genericPush: opts.genericPush === true,
    authorLocked: [], band: null };

  return {
    update,
    closest,
    region,
    frontCast,
    buildExposure,
    exposureFor,
    constrain:depthField.constrain,
    stats,
    hasAuthor: (name) => authorLocked.has(name),
    genericEnabled: () => opts.genericPush === true,
    authorNames: () => Array.from(authorLocked),
    get exposure() { return exposure; },
    ensureExposure() { if (!builtExposure) { update(); buildExposure(opts.exposed); } return exposure; },
    dispose() {
      for (const r of records) { r.bvh?.dispose?.(); r.surfaceGeometry.dispose(); }
      records.length = 0; exposure.clear();
    },
  };
}

export default createFrontContact;
