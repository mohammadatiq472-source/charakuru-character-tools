import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { auditSkirtWeights } from '../skirt-diagnostics/weights.mjs';

// Build a minimal leg rig: hips -> upperLeg -> lowerLeg for each side.
// bone order matches the skinIndex values used below.
function makeRig() {
  const hips = new THREE.Bone();
  hips.name = 'hips';
  const upperL = new THREE.Bone();
  upperL.name = 'upperLeg.L';
  const lowerL = new THREE.Bone();
  lowerL.name = 'lowerLeg.L';
  const upperR = new THREE.Bone();
  upperR.name = 'upperLeg.R';
  const lowerR = new THREE.Bone();
  lowerR.name = 'lowerLeg.R';
  hips.add(upperL);
  upperL.add(lowerL);
  hips.add(upperR);
  upperR.add(lowerR);
  // 0 hips, 1 upperLegL, 2 lowerLegL, 3 upperLegR, 4 lowerLegR
  return { bones: [hips, upperL, lowerL, upperR, lowerR], legRoots: [upperL, upperR] };
}

// influences: array of [boneIndex, weight] pairs, padded with [0, 0].
function buildSkirt(entries, bones) {
  const vertexTotal = entries.length;
  const positions = new Float32Array(vertexTotal * 3);
  const skinIndex = new Uint16Array(vertexTotal * 4);
  const skinWeight = new Float32Array(vertexTotal * 4);
  entries.forEach((influences, vertex) => {
    positions[vertex * 3 + 1] = -vertex * 0.1;
    for (let slot = 0; slot < 4; slot += 1) {
      const [boneIndex, weight] = influences[slot] || [0, 0];
      skinIndex[vertex * 4 + slot] = boneIndex;
      skinWeight[vertex * 4 + slot] = weight;
    }
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(skinIndex, 4));
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(skinWeight, 4));
  const mesh = new THREE.SkinnedMesh(geometry, new THREE.MeshBasicMaterial());
  mesh.bind(new THREE.Skeleton(bones));
  return mesh;
}

function makeAuditMesh() {
  const rig = makeRig();
  // 0 direct upperLegL; 1 inherited lowerLegL; 2 unweighted; 3 hips only;
  // 4 non-normalized direct (0.5); 5 direct + hips; 6 inherited lowerLegR;
  // 7 direct upperLegL + inherited lowerLegL (direct must win).
  const entries = [
    [[1, 1]],
    [[2, 1]],
    [],
    [[0, 1]],
    [[1, 0.5]],
    [[1, 0.6], [0, 0.4]],
    [[4, 0.7], [0, 0.3]],
    [[1, 0.5], [2, 0.5]],
  ];
  return { mesh: buildSkirt(entries, rig.bones), ...rig };
}

test('classifies direct, inherited, unweighted, non-normalized and affected vertices', () => {
  const { mesh, legRoots } = makeAuditMesh();
  const before = {
    skinIndex: mesh.geometry.attributes.skinIndex.array.slice(),
    skinWeight: mesh.geometry.attributes.skinWeight.array.slice(),
  };

  const result = auditSkirtWeights(mesh, {
    vertexIndices: [0, 1, 2, 3, 4, 5, 6, 7],
    legRoots,
  });

  assert.deepEqual(result, {
    vertexCount: 8,
    directCount: 4, // 0, 4, 5, 7
    inheritedOnlyCount: 2, // 1, 6
    affectedCount: 6,
    unweightedCount: 1, // 2
    nonNormalizedCount: 1, // 4
    affectedIndices: [0, 1, 4, 5, 6, 7],
  });

  // Read-only: the audit must not touch the source attributes.
  assert.deepEqual(mesh.geometry.attributes.skinIndex.array, before.skinIndex);
  assert.deepEqual(mesh.geometry.attributes.skinWeight.array, before.skinWeight);
});

test('honours an explicit vertex subset and de-duplicates repeated indices', () => {
  const { mesh, legRoots } = makeAuditMesh();

  const subset = auditSkirtWeights(mesh, { vertexIndices: [0, 2, 4], legRoots });
  assert.deepEqual(subset, {
    vertexCount: 3,
    directCount: 2,
    inheritedOnlyCount: 0,
    affectedCount: 2,
    unweightedCount: 1,
    nonNormalizedCount: 1,
    affectedIndices: [0, 4],
  });

  const deduped = auditSkirtWeights(mesh, { vertexIndices: [1, 1, 6], legRoots });
  assert.equal(deduped.vertexCount, 2);
  assert.equal(deduped.inheritedOnlyCount, 2);
  assert.deepEqual(deduped.affectedIndices, [1, 6]);
});

test('a clean hips-only skirt reports no affected vertices', () => {
  const rig = makeRig();
  const mesh = buildSkirt([[[0, 1]], [[0, 0.7], [0, 0.3]], [[0, 1]]], rig.bones);
  const result = auditSkirtWeights(mesh, { vertexIndices: [0, 1, 2], legRoots: rig.legRoots });
  assert.deepEqual(result, {
    vertexCount: 3,
    directCount: 0,
    inheritedOnlyCount: 0,
    affectedCount: 0,
    unweightedCount: 0,
    nonNormalizedCount: 0,
    affectedIndices: [],
  });
});

test('threshold controls whether a tiny leg influence counts as affected', () => {
  const rig = makeRig();
  // upperLeg weight 1e-7 is below the default 1e-6 threshold for an influence.
  const mesh = buildSkirt([[[1, 1e-7], [0, 1 - 1e-7]]], rig.bones);
  const bones = rig.legRoots;

  const byDefault = auditSkirtWeights(mesh, { vertexIndices: [0], legRoots: bones });
  assert.equal(byDefault.directCount, 0);
  assert.equal(byDefault.affectedCount, 0);
  assert.equal(byDefault.nonNormalizedCount, 0);

  const tight = auditSkirtWeights(mesh, { vertexIndices: [0], legRoots: bones, threshold: 1e-9 });
  assert.equal(tight.directCount, 1);
  assert.deepEqual(tight.affectedIndices, [0]);
});

test('rejects invalid mesh, indices, leg roots and threshold', () => {
  const { mesh, legRoots } = makeAuditMesh();

  assert.throws(() => auditSkirtWeights(null, { vertexIndices: [0], legRoots }), TypeError);
  assert.throws(
    () => auditSkirtWeights(new THREE.Mesh(), { vertexIndices: [0], legRoots }),
    TypeError,
  );
  assert.throws(() => auditSkirtWeights(mesh, { vertexIndices: [0] }), TypeError);
  assert.throws(
    () => auditSkirtWeights(mesh, { vertexIndices: [0], legRoots: [] }),
    TypeError,
  );
  assert.throws(
    () => auditSkirtWeights(mesh, { vertexIndices: [0], legRoots: [{}] }),
    TypeError,
  );
  assert.throws(() => auditSkirtWeights(mesh, { vertexIndices: [0], legRoots, threshold: -1 }), TypeError);
  assert.throws(() => auditSkirtWeights(mesh, { vertexIndices: [0], legRoots, threshold: NaN }), TypeError);
  assert.throws(() => auditSkirtWeights(mesh, { vertexIndices: 'nope', legRoots }), TypeError);
  assert.throws(() => auditSkirtWeights(mesh, { vertexIndices: [1.5], legRoots }), TypeError);
  assert.throws(() => auditSkirtWeights(mesh, { vertexIndices: [99], legRoots }), RangeError);

  const missingSkin = new THREE.SkinnedMesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial());
  missingSkin.geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(3), 3));
  assert.throws(
    () => auditSkirtWeights(missingSkin, { vertexIndices: [0], legRoots }),
    TypeError,
  );
});

test('surfaces corrupt skin data as range errors', () => {
  const rig = makeRig();

  const badIndex = buildSkirt([[[9, 1]]], rig.bones);
  assert.throws(
    () => auditSkirtWeights(badIndex, { vertexIndices: [0], legRoots: rig.legRoots }),
    RangeError,
  );

  const nanWeight = buildSkirt([[[1, NaN]]], rig.bones);
  assert.throws(
    () => auditSkirtWeights(nanWeight, { vertexIndices: [0], legRoots: rig.legRoots }),
    RangeError,
  );
});

test('rejects negative weights even when the total is normalized', () => {
  const { bones, legRoots } = makeRig();
  const mesh = buildSkirt([[[0, 1.25], [1, -0.25]]], bones);
  assert.throws(() => auditSkirtWeights(mesh, { vertexIndices: [0], legRoots }), RangeError);
});
