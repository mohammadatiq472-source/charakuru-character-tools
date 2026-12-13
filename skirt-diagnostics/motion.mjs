// World-space skirt motion diagnostics. Positions are flat XYZ arrays in metres.

const METRES_TO_MILLIMETRES = 1000

function validateBuffer(xyz, vertexCount, label) {
  if (xyz == null || typeof xyz.length !== 'number') {
    throw new TypeError(`${label} must be an array-like interleaved XYZ buffer`)
  }
  if (!Number.isInteger(vertexCount) || vertexCount < 1) {
    throw new RangeError(`${label} must contain at least one XYZ vertex`)
  }
  if (xyz.length !== vertexCount * 3) {
    throw new RangeError(`${label} length must equal vertexCount * 3`)
  }
  for (let i = 0; i < xyz.length; i += 1) {
    if (!Number.isFinite(xyz[i])) {
      throw new RangeError(`${label} contains a non-finite coordinate at index ${i}`)
    }
  }
  return vertexCount
}

function validateRegions(regions, vertexCount) {
  if (regions == null || typeof regions !== 'object' || Array.isArray(regions)) {
    throw new TypeError('regions must be an object mapping names to vertex indices')
  }

  const entries = Object.entries(regions)
  if (entries.length === 0) {
    throw new RangeError('regions must contain at least one region')
  }

  for (const [name, indices] of entries) {
    if (!Array.isArray(indices) || indices.length === 0) {
      throw new RangeError(`region "${name}" must be a non-empty array of vertex indices`)
    }

    const seen = new Set()
    for (const index of indices) {
      if (!Number.isInteger(index) || index < 0 || index >= vertexCount) {
        throw new RangeError(`region "${name}" contains an invalid vertex index`)
      }
      if (seen.has(index)) {
        throw new RangeError(`region "${name}" contains duplicate vertex index ${index}`)
      }
      seen.add(index)
    }
  }

  return entries
}

function quantile(sorted, probability) {
  const position = (sorted.length - 1) * probability
  const lower = Math.floor(position)
  const upper = Math.ceil(position)
  if (lower === upper) return sorted[lower]
  return sorted[lower] + (sorted[upper] - sorted[lower]) * (position - lower)
}

// The interpolation rule is the R-7 (linear) quantile definition.
function displacementMm(restXYZ, poseXYZ, indices) {
  const distances = new Float64Array(indices.length)
  let peakDistance = -1
  let peakVertex = indices[0]

  for (let slot = 0; slot < indices.length; slot += 1) {
    const index = indices[slot]
    const offset = index * 3
    const dx = poseXYZ[offset] - restXYZ[offset]
    const dy = poseXYZ[offset + 1] - restXYZ[offset + 1]
    const dz = poseXYZ[offset + 2] - restXYZ[offset + 2]
    const distance = Math.hypot(dx, dy, dz) * METRES_TO_MILLIMETRES
    distances[slot] = distance
    if (distance > peakDistance) {
      peakDistance = distance
      peakVertex = index
    }
  }

  distances.sort()
  return {
    peakDistance,
    peakVertex,
    medianMm: quantile(distances, 0.5),
    p95Mm: quantile(distances, 0.95),
  }
}

function measureRegions(restXYZ, poseXYZ, regionEntries) {
  const result = {}

  for (const [name, indices] of regionEntries) {
    const stats = displacementMm(restXYZ, poseXYZ, indices)
    const row = {
      count: indices.length,
      medianMm: stats.medianMm,
      p95Mm: stats.p95Mm,
      maxMm: stats.peakDistance,
      peakVertex: stats.peakVertex,
    }
    Object.defineProperty(result, name, { value: row, enumerable: true, writable: true, configurable: true })
  }

  return result
}

export function measureSkirtMotion(restXYZ, poseXYZ, regions) {
  const vertexCount = validateBuffer(restXYZ, restXYZ?.length / 3, 'restXYZ')
  validateBuffer(poseXYZ, vertexCount, 'poseXYZ')
  const regionEntries = validateRegions(regions, vertexCount)
  return measureRegions(restXYZ, poseXYZ, regionEntries)
}

export function compareSkirtMotion(
  baselineRest,
  baselinePose,
  candidateRest,
  candidatePose,
  regions,
) {
  const vertexCount = validateBuffer(baselineRest, baselineRest?.length / 3, 'baselineRest')
  validateBuffer(baselinePose, vertexCount, 'baselinePose')
  validateBuffer(candidateRest, vertexCount, 'candidateRest')
  validateBuffer(candidatePose, vertexCount, 'candidatePose')
  const regionEntries = validateRegions(regions, vertexCount)

  return {
    baseline: measureRegions(baselineRest, baselinePose, regionEntries),
    candidate: measureRegions(candidateRest, candidatePose, regionEntries),
    restDrift: measureRegions(baselineRest, candidateRest, regionEntries),
    poseDrift: measureRegions(baselinePose, candidatePose, regionEntries),
  }
}
