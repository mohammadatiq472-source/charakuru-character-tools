import { Box3, Triangle, Vector3 } from 'three'

// Clip a moving triangle against the three sides of a prism extruded
// normal to the lining. A linear gap reaches its minimum at a polygon
// vertex. This also catches edge crossings missed by vertex-only tests.
function overlap(face, normal, tri, scratch) {
  let {p, q, edge, plane} = scratch
  p[0].copy(tri.a); p[1].copy(tri.b); p[2].copy(tri.c)
  let size = 3
  for (let i=0; i<3; i++) {
    const a = face[i]
    plane.crossVectors(normal, edge.subVectors(face[(i+1)%3], a))
    const d = plane.dot(a)
    let n=0, last=p[size-1], u=plane.dot(last)-d
    for (let j=0; j<size; j++) {
      const next=p[j], v=plane.dot(next)-d
      if ((u<0)!==(v<0)) q[n++].lerpVectors(last,next,u/(u-v))
      if (v>=0) q[n++].copy(next)
      last=next; u=v
    }
    if (!n) return 0
    size=n; const temp=p; p=q; q=temp
  }
  scratch.p=p; scratch.q=q
  return size
}

function validate(indices,count) {
  if (!Number.isInteger(count) || count<1 || !indices.length || indices.length%3)
    throw new RangeError('Expected XYZ buffers and a non-empty triangle list')
  for (const i of indices)
    if (!Number.isInteger(i) || i<0 || i>=count) throw new RangeError('Invalid vertex index')
}

// Positions are world-space after skinning, in metres. Each call starts
// from fresh native positions. Indices are vertex triples, not face IDs.
export function createLayerSolver({
  lining, inner, liningCount, innerCount, weld, weights,
  side=1, gap=.0015, reach=.012, limit=.012, iterations=6, smoothing=.28
}) {
  validate(lining,liningCount); validate(inner,innerCount)
  if (![1,-1].includes(side) || ![gap,reach,limit,smoothing].every(Number.isFinite) ||
      gap<0 || reach<=gap || limit<=0 || smoothing<0 || smoothing>1 ||
      !Number.isInteger(iterations) || iterations<1 || iterations>32)
    throw new RangeError('Invalid contact parameters')
  const ids = new Map(), nodes=[], faces=[], shell=[]
  if ((weld && weld.length!==innerCount) || (weights && weights.length!==innerCount))
    throw new RangeError('Expected one group or weight per inner vertex')
  function node(i) {
    const id=weld ? weld[i] : i
    if (!Number.isInteger(id)) throw new RangeError('Invalid weld group')
    if (!ids.has(id)) {
      const n={members:new Set(), edges:new Set(), w:1, d:new Vector3(), avg:new Vector3()}
      nodes.push(n); ids.set(id,n)
    }
    const n=ids.get(id), w=weights ? weights[i] : 1
    if (!Number.isFinite(w) || w<0 || w>1) throw new RangeError('Invalid mobility')
    n.members.add(i); n.w=Math.min(n.w,w)
    return n
  }
  for (let i=0; i<inner.length; i+=3) {
    const idx=[inner[i],inner[i+1],inner[i+2]], ns=idx.map(node)
    for (const n of ns) for (const m of ns) if (n!==m) n.edges.add(m)
    faces.push({idx,ns,box:new Box3(),near:[]})
  }
  const vectors=n=>Array.from({length:n},()=>new Vector3())
  for (let i=0; i<lining.length; i+=3)
    shell.push({i, points:vectors(3), box:new Box3(), normal:new Vector3()})
  const tri=new Triangle(), verts=[tri.a,tri.b,tri.c], bary=new Vector3()
  const scratch={p:vectors(8),q:vectors(8),edge:new Vector3(),plane:new Vector3()}
  const total=new Box3(), tmp=new Vector3()
  function solve(outerXYZ, innerXYZ, out=new Float32Array(innerXYZ.length)) {
    if (outerXYZ.length!==3*liningCount || innerXYZ.length!==3*innerCount ||
        out.length!==innerXYZ.length || out===innerXYZ || out===outerXYZ)
      throw new RangeError('Provide matching buffers and separate output')
    total.makeEmpty()
    for (const s of shell) {
      for (let j=0;j<3;j++) s.points[j].fromArray(outerXYZ,3*lining[s.i+j])
      Triangle.getNormal(...s.points,s.normal)
      s.box.setFromPoints(s.points).expandByScalar(reach+limit)
      total.union(s.box)
    }
    for (const n of nodes) n.d.setScalar(0)
    const active=[]
    for (const f of faces) {
      for(let j=0;j<3;j++) verts[j].fromArray(innerXYZ,3*f.idx[j])
      f.box.setFromPoints(verts)
      if (!f.box.intersectsBox(total)) continue
      f.near.length=0
      for(const s of shell) if(s.box.intersectsBox(f.box)) f.near.push(s)
      if (f.near.length) active.push(f)
    }
    let corrections=0
    for (let pass=0; pass<iterations; pass++) {
      for (const {idx,ns,near} of active) for (const s of near) {
        const a=s.points[0], dir=s.normal
        if (!dir.lengthSq()) continue
        for(let j=0;j<3;j++) verts[j].fromArray(innerXYZ,3*idx[j]).add(ns[j].d)
        const d=dir.dot(a)
        const u=side*(dir.dot(tri.a)-d),v=side*(dir.dot(tri.b)-d),w=side*(dir.dot(tri.c)-d)
        if(Math.min(u,v,w)>=gap || Math.max(u,v,w)<-reach) continue
        const count=overlap(s.points,dir,tri,scratch)
        let min=gap, worst=null
        for(let i=0;i<count;i++) {
          const p=scratch.p[i], x=side*(dir.dot(p)-d)
          if(x<min) { min=x; worst=p }
        }
        if(!worst || min < -reach || !tri.getBarycoord(worst,bary)) continue
        let den=0
        for(let j=0;j<3;j++) den+=ns[j].w*bary.getComponent(j)**2
        if(den<1e-8) continue
        const lambda=(gap-min)*side/den
        for(let j=0;j<3;j++) {
          const n=ns[j]
          n.d.addScaledVector(dir,lambda*n.w*bary.getComponent(j)).clampLength(0,limit*n.w)
        }
        corrections++
      }
      if (smoothing && pass+1<iterations) {
        for(const n of nodes) {
          n.avg.setScalar(0)
          for(const m of n.edges) n.avg.add(m.d)
          n.avg.divideScalar(n.edges.size || 1)
        }
        for(const n of nodes) n.d.lerp(n.avg,smoothing).clampLength(0,limit*n.w)
      }
    }
    out.set(innerXYZ)
    let peak=0, moved=0
    for(const n of nodes) {
      const len=n.d.length()
      if (len<1e-9) continue
      peak=Math.max(peak,len)
      for(const i of n.members) {
        tmp.fromArray(innerXYZ,i*3).add(n.d).toArray(out,i*3)
        moved++
      }
    }
    return {positions:out, peak, moved, corrections}
  }
  return {solve}
}
