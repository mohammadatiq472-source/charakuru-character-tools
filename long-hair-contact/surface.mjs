// Animatable world-space surface query for hair/garment contact.
//
// Builds one BVH per supplied base mesh over the mesh's real world-space
// triangles (skinned deformation included), refits it each update() and answers
// closest-surface queries with a unit, outward-oriented normal. Multiple meshes
// (and therefore stacked garment layers) are queried as one union.
//
// Contract: see ./README.md. Import BVH from three-mesh-bvh.
//
// Caller must refresh world matrices (Scene.updateMatrixWorld / humanoid update)
// and call update() once per frame after simulation; closest() lazily performs
// the initial fill+build on first use if update() has not been called yet.

import * as THREE from 'three';
import * as BVHVendor from 'three-mesh-bvh';
import { bakeWorldPositions } from './skinning.mjs';

const MeshBVH =
  BVHVendor.MeshBVH ??
  BVHVendor.default?.MeshBVH ??
  BVHVendor.default ??
  BVHVendor.BVH;

if (typeof MeshBVH !== 'function') {
  throw new Error(
    "surface.mjs: 'three-mesh-bvh' must export MeshBVH (named, default or BVH)",
  );
}

const _va = new THREE.Vector3();
const _vb = new THREE.Vector3();
const _vc = new THREE.Vector3();
const _edge1 = new THREE.Vector3();
const _edge2 = new THREE.Vector3();
const _faceNormal = new THREE.Vector3();
const _vertexNormal = new THREE.Vector3();
const _cornerNormal = new THREE.Vector3();
const _offset = new THREE.Vector3();
const _bestPoint = new THREE.Vector3();
const _normalMatrix = new THREE.Matrix3();
const _hit = { point: new THREE.Vector3(), distance: Infinity, faceIndex: -1 };

// Build a stable triangle index for the geometry, optionally restricted to
// selected material groups. Returns a fresh index array we own.
function buildSurfaceIndex(geometry, groupsFilter) {
  const indexAttr = geometry.index;
  const sourceCount = indexAttr ? indexAttr.count : geometry.attributes.position.count;
  const groups = geometry.groups;
  const useGroups = Array.isArray(groupsFilter) && groupsFilter.length > 0 && groups.length > 0;

  if (!useGroups) {
    if (indexAttr) return new Uint32Array(indexAttr.array);
    const sequential = new Uint32Array(sourceCount);
    for (let i = 0; i < sourceCount; i += 1) sequential[i] = i;
    return sequential;
  }

  // Reserve worst case, then trim with subarray.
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

// Decide, once, whether this mesh's triangle winding disagrees with its
// authored vertex normals. Rigid skinning preserves triangle winding, so a
// single global flag keeps normals outward-facing across the animated pose
// while still correcting meshes authored with inverted winding.
function detectWindingFlip(mesh, worldPositions, indexArray, sourceNormal) {
  if (!sourceNormal) return false;
  const triangleCount = Math.floor(indexArray.length / 3);
  if (triangleCount === 0) return false;

  _normalMatrix.getNormalMatrix(mesh.matrixWorld);
  const sample = Math.min(triangleCount, 256);
  const stride = Math.max(1, Math.floor(triangleCount / sample));
  let positive = 0;
  let negative = 0;

  for (let t = 0; t < triangleCount; t += stride) {
    const i0 = indexArray[t * 3];
    const i1 = indexArray[t * 3 + 1];
    const i2 = indexArray[t * 3 + 2];
    readWorldTriangle(worldPositions, i0, i1, i2, _va, _vb, _vc);
    _edge1.subVectors(_vb, _va);
    _edge2.subVectors(_vc, _va);
    _faceNormal.crossVectors(_edge1, _edge2);
    if (_faceNormal.lengthSq() < 1e-20) continue;

    _vertexNormal
      .fromBufferAttribute(sourceNormal, i0)
      .add(_cornerNormal.fromBufferAttribute(sourceNormal, i1))
      .add(_cornerNormal.fromBufferAttribute(sourceNormal, i2));
    if (_vertexNormal.lengthSq() < 1e-20) continue;
    _vertexNormal.applyMatrix3(_normalMatrix);

    const dot = _faceNormal.dot(_vertexNormal);
    if (dot > 0) positive += 1;
    else if (dot < 0) negative += 1;
  }
  return negative > positive;
}

function readWorldTriangle(worldPositions, i0, i1, i2, outA, outB, outC) {
  outA.set(
    worldPositions[i0 * 3],
    worldPositions[i0 * 3 + 1],
    worldPositions[i0 * 3 + 2],
  );
  outB.set(
    worldPositions[i1 * 3],
    worldPositions[i1 * 3 + 1],
    worldPositions[i1 * 3 + 2],
  );
  outC.set(
    worldPositions[i2 * 3],
    worldPositions[i2 * 3 + 1],
    worldPositions[i2 * 3 + 2],
  );
}

function isOutlineOnly(mesh) {
  const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  return materials.length > 0 && materials.every((m) => m && m.isOutline);
}

function matrixEquals(a, b) {
  for (let i = 0; i < 16; i += 1) {
    if (a[i] !== b[i]) return false;
  }
  return true;
}

function makeOut() {
  return {
    point: new THREE.Vector3(),
    normal: new THREE.Vector3(),
    distance: Infinity,
    signedDistance: Infinity,
    meshName: null,
    meshIndex: -1,
    faceIndex: -1,
  };
}

export function createSurface(meshes, options = {}) {
  const inputMeshes = Array.isArray(meshes) ? meshes : [meshes];
  const filter = typeof options.filter === 'function' ? options.filter : null;
  const groupsFilter = Array.isArray(options.groups) ? options.groups : null;
  const detectStatic = options.detectStatic !== false;
  const maxLeafTris = options.maxLeafTris ?? 10;

  const records = [];
  let initialized = false;

  for (const mesh of inputMeshes) {
    if (!mesh || !mesh.isMesh) continue;
    const geometry = mesh.geometry;
    if (!geometry || !geometry.attributes || !geometry.attributes.position) continue;
    if (filter && !filter(mesh)) continue;
    if (isOutlineOnly(mesh)) continue;

    const sourcePosition = geometry.attributes.position;
    const sourceNormal = geometry.attributes.normal || null;
    const indexArray = buildSurfaceIndex(geometry, groupsFilter);
    if (indexArray.length < 3) continue;

    const worldPositions = new Float32Array(sourcePosition.count * 3);
    const surfaceGeometry = new THREE.BufferGeometry();
    const positionAttribute = new THREE.BufferAttribute(worldPositions, 3);
    positionAttribute.setUsage(THREE.DynamicDrawUsage);
    surfaceGeometry.setAttribute('position', positionAttribute);
    surfaceGeometry.setIndex(new THREE.BufferAttribute(indexArray, 1));

    records.push({
      mesh,
      name: mesh.name || `mesh${records.length}`,
      sourcePosition,
      sourceNormal,
      indexArray,
      worldPositions,
      surfaceGeometry,
      bvh: null,
      flip: false,
      dynamic: mesh.isSkinnedMesh || !!mesh.morphTargetInfluences,
      lastMatrix: new Float32Array(mesh.matrixWorld.elements),
      built: false,
    });
  }

  // Write the mesh's current world-space vertex positions into our scratch
  // buffer via the shared skinning baker (one precomposed palette per bone).
  // This must run before the BVH is first built so the tree is built from real
  // geometry, not a degenerate all-zero buffer.
  function fillWorldPositions(record) {
    bakeWorldPositions(record.mesh, record.worldPositions);
  }

  function update() {
    for (const record of records) {
      record.mesh.updateWorldMatrix(true, false);

      if (detectStatic && !record.dynamic) {
        const current = record.mesh.matrixWorld.elements;
        if (record.built && matrixEquals(current, record.lastMatrix)) continue;
        record.lastMatrix.set(current);
      }

      fillWorldPositions(record);

      if (record.built) {
        record.bvh.refit();
      } else {
        record.flip = detectWindingFlip(
          record.mesh,
          record.worldPositions,
          record.indexArray,
          record.sourceNormal,
        );
        record.bvh = new MeshBVH(record.surfaceGeometry, { maxLeafTris });
        record.built = true;
      }
    }
    initialized = true;
  }

  function computeFaceNormal(record, faceIndex, target) {
    const { indexArray, worldPositions } = record;
    const i0 = indexArray[faceIndex * 3];
    const i1 = indexArray[faceIndex * 3 + 1];
    const i2 = indexArray[faceIndex * 3 + 2];
    readWorldTriangle(worldPositions, i0, i1, i2, _va, _vb, _vc);
    _edge1.subVectors(_vb, _va);
    _edge2.subVectors(_vc, _va);
    target.crossVectors(_edge1, _edge2);
    const lengthSq = target.lengthSq();
    if (lengthSq < 1e-20) {
      target.set(0, 1, 0);
    } else {
      target.multiplyScalar(1 / Math.sqrt(lengthSq));
    }
    if (record.flip) target.negate();
    return target;
  }

  function closest(point, maxDistance = Infinity, out = makeOut()) {
    if (!initialized) update();

    if (!out.point) out.point = new THREE.Vector3();
    if (!out.normal) out.normal = new THREE.Vector3();

    let found = false;
    let bestDistance = maxDistance;
    let bestRecord = null;
    let bestFace = -1;

    for (const record of records) {
      _hit.point.set(0, 0, 0);
      _hit.distance = Infinity;
      _hit.faceIndex = -1;
      const threshold = found ? bestDistance : maxDistance;
      const hit = record.bvh.closestPointToPoint(point, _hit, 0, threshold);
      const faceIndex = hit ? hit.faceIndex : _hit.faceIndex;
      if (!hit || faceIndex < 0) continue;
      if (!found || _hit.distance < bestDistance) {
        found = true;
        bestDistance = _hit.distance;
        bestRecord = record;
        bestFace = faceIndex;
        _bestPoint.copy(_hit.point);
      }
    }

    // Some three-mesh-bvh builds ignore maxThreshold and still return the
    // global nearest triangle, so enforce the distance bound explicitly.
    if (!found || bestDistance > maxDistance) {
      out.distance = Infinity;
      out.signedDistance = Infinity;
      out.meshName = null;
      out.meshIndex = -1;
      out.faceIndex = -1;
      return false;
    }

    out.point.copy(_bestPoint);
    computeFaceNormal(bestRecord, bestFace, out.normal);
    _offset.copy(point).sub(out.point);
    out.distance = bestDistance;
    out.signedDistance = out.normal.dot(_offset);
    out.meshName = bestRecord.name;
    out.meshIndex = records.indexOf(bestRecord);
    out.faceIndex = bestFace;
    return true;
  }

  function dispose() {
    for (const record of records) {
      record.bvh?.dispose?.();
      record.surfaceGeometry.dispose();
    }
    records.length = 0;
  }

  return { update, closest, dispose };
}

export default createSurface;
