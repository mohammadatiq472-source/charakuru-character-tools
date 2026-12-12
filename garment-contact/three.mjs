import { Matrix3, Vector3 } from 'three'
import { bakeWorldPositions } from '../long-hair-contact/skinning.mjs'
import { createLayerSolver } from './solver.mjs'

function select(mesh, ids) {
  const geo=mesh.geometry, index=geo.index, count=geo.attributes.position.count
  const n=(index ? index.count : count)/3
  if(!Number.isInteger(n)) throw new RangeError('Expected triangle geometry')
  const chosen=ids ?? Array.from({length:n},(_,i)=>i)
  const out=[]
  for(const t of chosen) {
    if(!Number.isInteger(t) || t<0 || t>=n) throw new RangeError('Invalid triangle ID')
    for(let k=0;k<3;k++) out.push(index ? index.getX(t*3+k) : t*3+k)
  }
  return out
}

// Per-vertex inverse linear skinning transforms a displacement, not a point.
// Computing the columns from unit samples also handles non-uniform scale.
function inverseSkin(mesh,i,matrix,axes,origin) {
  const transform=v=>{
    if(mesh.isSkinnedMesh) mesh.applyBoneTransform(i,v)
    return v.applyMatrix4(mesh.matrixWorld)
  }
  transform(origin.setScalar(0))
  for(let j=0;j<3;j++) transform(axes[j].setScalar(0).setComponent(j,1)).sub(origin)
  const [a,b,c]=axes
  matrix.set(a.x,b.x,c.x, a.y,b.y,c.y, a.z,b.z,c.z)
  if(Math.abs(matrix.determinant())<1e-12) throw new Error('Singular garment transform')
  return matrix.invert()
}

// One owner per mutable geometry. Supply separate face lists for a fused
// garment. The original geometry, shading normals and UVs remain untouched.
export function bindGarmentLayers({outerMesh, innerMesh, liningFaces, innerFaces, ...params}) {
  if(!outerMesh?.isMesh || !innerMesh?.isMesh || outerMesh.isInstancedMesh || innerMesh.isInstancedMesh)
    throw new TypeError('Expected Mesh or SkinnedMesh')
  const src=innerMesh.geometry, attr=src.attributes.position
  if(attr.isInterleavedBufferAttribute || attr.normalized || !(attr.array instanceof Float32Array)
    || src.morphAttributes.position?.length)
    throw new Error('Use unpacked Float32 inner positions without position morphs')
  const lining=select(outerMesh,liningFaces),inner=select(innerMesh,innerFaces)
  const movable=new Set(inner)
  if(outerMesh===innerMesh && lining.some(i=>movable.has(i) && (params.weights?.[i]??1)>0))
    throw new Error('Pin shared vertices or split the seam')
  const liningCount=outerMesh.geometry.attributes.position.count,innerCount=attr.count
  const solver=createLayerSolver({...params,lining,inner,liningCount,innerCount})
  const before=new Float32Array(3*innerCount), after=new Float32Array(before.length)
  const shell=outerMesh===innerMesh ? before : new Float32Array(3*liningCount)
  const copy=src.clone(), pos=copy.attributes.position
  const axes=[new Vector3(),new Vector3(),new Vector3()]
  const origin=new Vector3(),matrix=new Matrix3(),delta=new Vector3()
  let active=true, disposed=false
  function update() {
    if(disposed) throw new Error('Binding disposed')
    innerMesh.geometry=src
    bakeWorldPositions(innerMesh,before)
    if(shell!==before) bakeWorldPositions(outerMesh,shell)
    const result=solver.solve(shell,before,after)
    pos.array.set(attr.array)
    for(const i of movable) {
      const j=i*3
      delta.set(after[j]-before[j],after[j+1]-before[j+1],after[j+2]-before[j+2])
      if(!delta.lengthSq()) continue
      delta.applyMatrix3(inverseSkin(innerMesh,i,matrix,axes,origin))
      pos.setXYZ(i,attr.getX(i)+delta.x,attr.getY(i)+delta.y,attr.getZ(i)+delta.z)
    }
    pos.needsUpdate=true
    if(active) innerMesh.geometry=copy
    return result
  }
  function setEnabled(value) {
    if(disposed) throw new Error('Binding disposed')
    active=!!value
    innerMesh.geometry=active ? copy : src
  }
  function dispose() {
    if(disposed) return
    innerMesh.geometry=src
    copy.dispose()
    disposed=true
  }
  return {update,setEnabled,dispose,before,after}
}
