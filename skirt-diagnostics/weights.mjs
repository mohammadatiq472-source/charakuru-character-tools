/**
 * skirt-diagnostics / weights.mjs
 *
 * Read-only audit of skirt-panel skin weights against a rig's leg bones.
 *
 * Leg influence may be intentional. Use matched poses and collider checks
 * before interpreting it as a defect.
 *
 * Classification per inspected vertex (effective weight = weight > threshold):
 *   direct        an effective influence is a leg root bone itself.
 *   inheritedOnly no direct influence, but an effective influence is a descendant
 *                 of a leg root, so leg motion still reaches the vertex through
 *                 the bone hierarchy.
 *   affected      direct or inheritedOnly. These indices are returned in
 *                 affectedIndices.
 *   unweighted    the four skin weights sum to <= threshold (no usable weight).
 *   nonNormalized a weighted vertex whose weight sum differs from 1 by more than
 *                 threshold. Unweighted vertices are reported separately and are
 *                 not double-counted here.
 *
 * A bone is a leg root's descendant by walking bone.parent up the chain and
 * matching strictly deeper than each root, so an ancestor of a leg root (for
 * example the hips that drive the legs) is never marked as affected.
 *
 * Public API:
 *   auditSkirtWeights(mesh, { vertexIndices, legRoots, threshold = 1e-6 })
 *     -> { vertexCount, directCount, inheritedOnlyCount, affectedCount,
 *          unweightedCount, nonNormalizedCount, affectedIndices }
 */

export const SKIRT_WEIGHTS_VERSION = '1.0.0';

const DEFAULT_THRESHOLD = 1e-6;
const INFLUENCES_PER_VERTEX = 4;

function validateMesh(mesh) {
  if (!mesh || mesh.isSkinnedMesh !== true) {
    throw new TypeError('auditSkirtWeights: mesh must be a THREE.SkinnedMesh');
  }
  const geometry = mesh.geometry;
  const attributes = geometry && geometry.attributes;
  if (!attributes || !attributes.position) {
    throw new TypeError('auditSkirtWeights: mesh.geometry needs a position attribute');
  }
  const skinIndex = attributes.skinIndex;
  const skinWeight = attributes.skinWeight;
  if (!skinIndex || !skinWeight) {
    throw new TypeError('auditSkirtWeights: mesh.geometry needs skinIndex and skinWeight attributes');
  }
  if (skinIndex.itemSize !== INFLUENCES_PER_VERTEX || skinWeight.itemSize !== INFLUENCES_PER_VERTEX) {
    throw new TypeError('auditSkirtWeights: skinIndex and skinWeight must have itemSize 4');
  }
  const vertexTotal = attributes.position.count;
  if (skinIndex.count !== vertexTotal || skinWeight.count !== vertexTotal) {
    throw new RangeError('auditSkirtWeights: skinIndex and skinWeight counts must match position count');
  }
  const skeleton = mesh.skeleton;
  if (!skeleton || !Array.isArray(skeleton.bones)) {
    throw new TypeError('auditSkirtWeights: mesh.skeleton with a bones array is required');
  }
  return { position: attributes.position, skinIndex, skinWeight, bones: skeleton.bones };
}

function validateVertexIndices(vertexIndices, vertexTotal) {
  const isArrayLike = Array.isArray(vertexIndices) || ArrayBuffer.isView(vertexIndices);
  if (!isArrayLike) {
    throw new TypeError('auditSkirtWeights: vertexIndices must be an array of integer vertex indices');
  }
  const seen = new Set();
  const unique = [];
  for (const raw of vertexIndices) {
    if (!Number.isInteger(raw)) {
      throw new TypeError(`auditSkirtWeights: vertexIndices must be integers (got ${String(raw)})`);
    }
    if (raw < 0 || raw >= vertexTotal) {
      throw new RangeError(`auditSkirtWeights: vertex index ${raw} is outside [0, ${vertexTotal})`);
    }
    if (!seen.has(raw)) {
      seen.add(raw);
      unique.push(raw);
    }
  }
  return unique;
}

function validateLegRoots(legRoots) {
  if (!Array.isArray(legRoots) || legRoots.length === 0) {
    throw new TypeError('auditSkirtWeights: legRoots must be a non-empty array of THREE.Bone');
  }
  for (const bone of legRoots) {
    if (!bone || bone.isBone !== true) {
      throw new TypeError('auditSkirtWeights: every legRoots entry must be a THREE.Bone');
    }
  }
  return legRoots;
}

function resolveThreshold(threshold) {
  const value = threshold === undefined ? DEFAULT_THRESHOLD : threshold;
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) {
    throw new TypeError('auditSkirtWeights: threshold must be a finite number >= 0');
  }
  return value;
}

export function auditSkirtWeights(mesh, options = {}) {
  if (options === null || typeof options !== 'object') {
    throw new TypeError('auditSkirtWeights: options must be an object');
  }

  const threshold = resolveThreshold(options.threshold);
  const context = validateMesh(mesh);
  const legRoots = validateLegRoots(options.legRoots);
  const vertexIndices = validateVertexIndices(options.vertexIndices, context.position.count);

  const { skinIndex, skinWeight, bones } = context;
  const boneCount = bones.length;
  const legRootSet = new Set(legRoots);

  // Cache each skeleton bone's relation to the leg roots: 'direct', 'inherited'
  // or 'none'. A bone is shared by up to four influences per vertex, so this
  // keeps the ancestor walk off the inner loop.
  const relationByBone = new Map();
  const legRelation = (bone) => {
    const cached = relationByBone.get(bone);
    if (cached !== undefined) return cached;
    let relation = 'none';
    if (legRootSet.has(bone)) {
      relation = 'direct';
    } else {
      for (let parent = bone.parent; parent; parent = parent.parent) {
        if (legRootSet.has(parent)) {
          relation = 'inherited';
          break;
        }
      }
    }
    relationByBone.set(bone, relation);
    return relation;
  };

  let directCount = 0;
  let inheritedOnlyCount = 0;
  let unweightedCount = 0;
  let nonNormalizedCount = 0;
  const affectedIndices = [];

  for (const vertex of vertexIndices) {
    const weightX = skinWeight.getX(vertex);
    const weightY = skinWeight.getY(vertex);
    const weightZ = skinWeight.getZ(vertex);
    const weightW = skinWeight.getW(vertex);
    if (
      !Number.isFinite(weightX) ||
      !Number.isFinite(weightY) ||
      !Number.isFinite(weightZ) ||
      !Number.isFinite(weightW)
    ) {
      throw new RangeError(`auditSkirtWeights: non-finite skin weight at vertex ${vertex}`);
    }

    if (Math.min(weightX, weightY, weightZ, weightW) < 0) throw new RangeError('Negative skin weight');
    const weightSum = weightX + weightY + weightZ + weightW;

    let hasDirect = false;
    let hasInherited = false;
    for (let slot = 0; slot < INFLUENCES_PER_VERTEX; slot += 1) {
      let weight;
      if (slot === 0) weight = weightX;
      else if (slot === 1) weight = weightY;
      else if (slot === 2) weight = weightZ;
      else weight = weightW;
      if (!(weight > threshold)) continue;

      const boneIndex =
        slot === 0
          ? skinIndex.getX(vertex)
          : slot === 1
            ? skinIndex.getY(vertex)
            : slot === 2
              ? skinIndex.getZ(vertex)
              : skinIndex.getW(vertex);
      if (!Number.isInteger(boneIndex) || boneIndex < 0 || boneIndex >= boneCount) {
        throw new RangeError(
          `auditSkirtWeights: skin index ${String(boneIndex)} at vertex ${vertex} is outside the skeleton`,
        );
      }

      const relation = legRelation(bones[boneIndex]);
      if (relation === 'direct') hasDirect = true;
      else if (relation === 'inherited') hasInherited = true;
    }

    if (weightSum > threshold) {
      if (Math.abs(weightSum - 1) > threshold) nonNormalizedCount += 1;
    } else {
      unweightedCount += 1;
    }

    if (hasDirect) {
      directCount += 1;
      affectedIndices.push(vertex);
    } else if (hasInherited) {
      inheritedOnlyCount += 1;
      affectedIndices.push(vertex);
    }
  }

  return {
    vertexCount: vertexIndices.length,
    directCount,
    inheritedOnlyCount,
    affectedCount: affectedIndices.length,
    unweightedCount,
    nonNormalizedCount,
    affectedIndices,
  };
}
