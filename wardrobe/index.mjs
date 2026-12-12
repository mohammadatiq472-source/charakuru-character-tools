import { BufferGeometry, Float32BufferAttribute, Uint16BufferAttribute, SkinnedMesh } from 'three'

// Names are supplied by the host. Reject ambiguous aliases instead of
// silently attaching a garment to a different joint.
export function makePiece({source, name, data, bones, materials, alias=x=>x}) {
  const {p,f,j,w,m,uv}=data, n=p.length/3
  if (!source?.isSkinnedMesh || !name || !n || !Number.isInteger(n) || !f.length ||
      f.length!==3*m.length || w.length!==4*n || j.length!==w.length ||
      (uv && uv.length!==2*n) || !materials.length) throw new Error('Invalid garment layout')
  const lookup=new Map()
  source.skeleton.bones.forEach((b,i)=>{
    const id=alias(b.name)
    lookup.set(id,lookup.has(id)? -1:i)
  })
  const map=bones.map(b=>lookup.get(alias(b)))
  const joints=new Uint16Array(j.length)
  for(let i=0;i<n;i++){
    let sum=0
    for(let a=4*i;a<4*i+4;a++){
      const id=map[j[a]]
      if(!Number.isFinite(w[a]) || w[a]<0) throw new Error('Invalid skin weight')
      if(w[a]>0 && (!Number.isInteger(j[a]) || !(id>=0 && id<65536))) throw new Error('Missing or ambiguous joint')
      joints[a]=w[a]>0 ? id : 0
      sum+=w[a]
    }
    if(Math.abs(sum-1)>.0001) throw new Error('Non-unit skin weights')
  }
  if(p.some(x=>!Number.isFinite(x)) || f.some(i=>!Number.isInteger(i)||i<0||i>=n) ||
     m.some(i=>!Number.isInteger(i)||i<0||i>=materials.length)) throw new Error('Invalid garment buffers')
  const geo=new BufferGeometry()
  geo.setAttribute('position',new Float32BufferAttribute(p,3))
  geo.setAttribute('skinIndex',new Uint16BufferAttribute(joints,4))
  geo.setAttribute('skinWeight',new Float32BufferAttribute(w,4))
  geo.setAttribute('uv',new Float32BufferAttribute(uv || new Float32Array(2*n),2))
  geo.setIndex(f)
  geo.computeVertexNormals()
  // Preserve authored face order. Use consecutive material runs.
  for(let start=0,end;start<m.length;start=end){
    end=start+1
    while(end<m.length && m[end]===m[start])end++
    geo.addGroup(start*3,(end-start)*3,m[start])
  }
  const mesh=new SkinnedMesh(geo,materials)
  mesh.name=name;mesh.visible=false;mesh.frustumCulled=false
  mesh.position.copy(source.position);mesh.quaternion.copy(source.quaternion);mesh.scale.copy(source.scale)
  mesh.bindMode=source.bindMode
  mesh.bind(source.skeleton,source.bindMatrix)
  source.parent.add(mesh)
  return mesh
}

// Mask whole triangles without removing vertices, skinning or the source index.
export function maskBody(mesh,hidden){
  const src=mesh.geometry
  if (!src.index || (src.groups.length>1)) throw new Error('Use a single indexed skin material')
  const drop=new Set(hidden), count=src.index.count/3
  for (const i of drop) if (!Number.isInteger(i)||i<0||i>=count) throw new RangeError('Mask out of range')
  const idx=[]
  for(let i=0;i<count;i++) if (!drop.has(i))
    for(let k=0;k<3;k++)idx.push(src.index.getX(3*i+k))
  const geo=src.clone()
  geo.clearGroups();geo.setIndex(idx);geo.addGroup(0,idx.length,0)
  return geo
}

// A fit is valid for a specific body revision. This API switches already
// fitted items on one skeleton, with an explicit rollback to the last outfit.
export function createWardrobe({profile, body, pieces, original, fixed=[], stack, contacts}) {
  if(!profile || !body?.isSkinnedMesh || !original.length) throw new Error('Missing original or body profile')
  const entries=new Map(Object.entries(pieces))
  const all=[...fixed,...original,body,...Array.from(entries.values(),e=>e.mesh)]
  if(new Set(all).size!==all.length || all.some(x=>!x?.isSkinnedMesh || x.skeleton!==body.skeleton))
    throw new Error('Expected distinct meshes on a single skeleton')
  const base=body.geometry, visibility=all.map(m=>m.visible)
  let current=null, version=0, dead=false
  function plan(ids) {
    if(!Array.isArray(ids))throw new TypeError('Expected item IDs')
    const slots=new Set(), hidden=new Set(), meshes=[...fixed]
    for(const id of ids) {
      const item=entries.get(id)
      if (!item || item.profile!==profile) throw new Error('Unknown item or incompatible body profile')
      if (!item.slot || slots.has(item.slot)) throw new Error('Conflicting wardrobe slot')
      slots.add(item.slot)
      for(const f of item.hide || []) hidden.add(f)
      meshes.push(item.mesh)
    }
    if (ids.length) {
      for(const id of ids)for(const slot of entries.get(id).requires || [])
        if(!slots.has(slot)) throw new Error('Missing required slot')
      meshes.push(body)
    } else meshes.push(...original)
    return {ids:[...ids], meshes, skin:hidden.size?maskBody({geometry:base},hidden):base}
  }
  function mount(next) {
    stack.configure({layers:[],hair:[]})
    body.geometry=next.skin
    for(const mesh of all)mesh.visible=next.meshes.includes(mesh)
    body.parent.updateWorldMatrix(true,true)
    stack.configure(contacts(next.meshes.slice(),next.ids.slice()))
    stack.update(1/60) // Validate deferred hair bindings before committing the switch.
  }
  function release(x){if(x && x.skin!==base)x.skin.dispose()}
  function restore(){
    body.geometry=base
    all.forEach((m,i)=>{m.visible=visibility[i]})
  }
  function wear(ids=[]) {
    if(dead)throw new Error('Wardrobe disposed')
    const next=plan(ids)
    try { mount(next) } catch(err) {
      try {
        if(current)mount(current)
        else {stack.configure({layers:[],hair:[]});restore()}
      } finally {release(next)}
      throw err
    }
    release(current);current=next;version++
    return state()
  }
  function state(){return {profile,version,items:current?.ids.slice()??[],meshes:current?.meshes.slice()??[]}}
  function dispose(){
    if(dead)return
    stack.dispose();restore();release(current);current=null;dead=true
  }
  return {wear,state,dispose}
}
