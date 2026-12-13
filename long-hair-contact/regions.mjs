// Decode author groups against ONE final, indexed triangle primitive.
// The standard flat union remains available to older front-contact readers.
export function contactRegions(mesh) {
  const geometry = mesh.geometry
  const indices = geometry?.index?.array
  const count = geometry?.attributes?.position?.count
  if (!indices || !indices.length || indices.length % 3 || !Number.isSafeInteger(count) || count < 1)
    throw new TypeError('Expected an indexed triangle primitive with positions')
  const metadata = mesh.userData
  const regions = metadata?.charakuruContactRegions
  if (!regions || typeof regions !== 'object' || Array.isArray(regions) || !Object.keys(regions).length)
    throw new TypeError('Missing contact regions')
  const seen = new Uint8Array(indices.length / 3)
  const union = new Uint8Array(seen.length)
  function expand(runs, mask) {
    if (!Array.isArray(runs) || !runs.length) throw new TypeError('Expected nonempty runs')
    const out = []
    let end = 0
    for (const run of runs) {
      if (!Array.isArray(run) || run.length !== 2 || !run.every(Number.isSafeInteger))
        throw new TypeError('Invalid triangle run')
      const [start, size] = run
      if (start < end || size < 1 || start + size > mask.length) throw new RangeError('Invalid run range')
      end = start + size
      for (let i = start; i < end; i++) {
        if (mask[i]) throw new RangeError('Overlapping regions')
        mask[i] = 1
        for (let j = i * 3; j < i * 3 + 3; j++) {
          const id = indices[j]
          if (!Number.isSafeInteger(id) || id < 0 || id >= count) throw new RangeError('Invalid vertex index')
          out.push(id)
        }
      }
    }
    return Uint32Array.from(out)
  }
  const all = expand(metadata.charakuruOverGarmentTriangleRuns, union)
  const groups = new Map()
  const owners = new Int32Array(count)
  const shared = new Set()
  for (const [key, runs] of Object.entries(regions)) {
    if (!key.trim()) throw new TypeError('Empty region name')
    const triangles = expand(runs, seen)
    const vertices = Uint32Array.from(new Set(triangles))
    groups.set(key, {triangles, vertices})
    for (const i of vertices) {
      if (owners[i]) shared.add(i)
      owners[i] = groups.size
    }
  }
  if (seen.some((v, i) => v !== union[i])) throw new Error('Region union differs from author mask')
  return {groups, triangles: all, shared: Uint32Array.from(shared)}
}
