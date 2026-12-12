import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import {createContactStack} from '../contact/index.mjs'

function fixture(){
  const root=new T.Scene()
  const plane=(z,n)=>{
    const mesh=new T.Mesh(new T.PlaneGeometry(.12,.12,2,4),new T.MeshBasicMaterial())
    mesh.position.z=z
    mesh.name=n
    root.add(mesh)
    return mesh
  }
  const long=plane(-.0005,'long'), short=plane(-.0005,'short')
  long.scale.set(.4,.5,1);short.scale.set(.3,.4,1)
  const outer=plane(0,'lining'),a=plane(-.002,'a'),b=plane(-.001,'b')
  root.updateMatrixWorld(true)
  const config=innerMesh=>({
    layers:[{innerMesh,outerMesh:outer,limit:.006,gap:.001}],
    hair:[{hair:[long],garments:[innerMesh],profile:'long'},
          {hair:[short],garments:[innerMesh],profile:'short'}]
  })
  return {root,long,short,outer,a,b,config,stack:createContactStack()}
}

test('layer runs before a custom hair factory and teardown restores the native mesh',()=>{
  const {stack,a,config}=fixture()
  const native=a.geometry
  const calls=[]
  const spec=config(a)
  spec.hair=[{profile:'long',create(){
    assert.notEqual(a.geometry,native)
    assert.ok(a.geometry.attributes.position.getZ(0)+a.position.z>0)
    calls.push('bind')
    return {step(){calls.push('step')},setEnabled(){},dispose(){calls.push('dispose')}}
  }}]
  stack.configure(spec)
  assert.equal(calls.length,0)
  const {layers}=stack.update(1/60)
  assert.ok(layers[0].peak>.0029)
  stack.dispose()
  assert.deepEqual(calls,['bind','step','dispose'])
  assert.equal(a.geometry,native)
})

for(const first of ['a','b'])test('swap and restore starting with '+first,()=>{
  const kit=fixture(), {stack,root,config}=kit
  const one=kit[first],two=first==='a'?kit.b:kit.a
  const g=one.geometry,other=two.geometry, n=root.children.length
  function trace(o){
    stack.configure(config(o))
    assert.equal(root.children.length,n)
    const values=[]
    for(let i=0;i<12;i++){
      kit.outer.position.z=i*.00015
      root.updateMatrixWorld(true)
      const result=stack.update(1/60)
      const samples=stack.samples()
      assert.equal(samples.length,2)
      assert.ok(samples.every(s=>s.after.at(-1)>s.before.at(-1)))
      values.push([result.layers[0].peak,...samples.map(s=>s.after.at(-1))])
    }
    assert.equal(root.children.length,n+2)
    assert.ok(values.at(-1)[0]>values[0][0])
    return values
  }
  const ref=trace(one)
  assert.notDeepEqual(ref,trace(two))
  assert.equal(one.geometry,g)
  assert.deepEqual(ref,trace(one))
  assert.equal(two.geometry,other)
  stack.dispose()
  assert.equal(root.children.length,n)
  assert.equal(one.geometry,g)
})

test('layer, long and short switches remain independent across outfits',()=>{
  const {stack,short,long,a,b,config}=fixture()
  const native=a.geometry
  stack.configure(config(a));stack.update(1/60)
  stack.setEnabled('layers',false)
  stack.setEnabled('long',false)
  assert.equal(a.geometry,native)
  assert.equal(long.visible,true)
  assert.equal(short.visible,false)
  stack.configure(config(b))
  assert.deepEqual(stack.update(1/60).layers,[null])
  assert.deepEqual(stack.stats().switches,{layers:false,long:false,short:true})
  stack.setEnabled('layers',true)
  stack.setEnabled('short',false)
  assert.ok(stack.update(1/60).layers[0].peak>0)
  assert.ok(short.visible)
  stack.dispose()
})

test('invalid profiles, failed second layer and failed hair creation release cleanly',()=>{
  const {stack,a,b,config}=fixture()
  const native=a.geometry
  assert.throws(()=>stack.update(1/60),/configure/)
  assert.throws(()=>stack.configure({hair:[{profile:'other'}]}),/profile/)
  assert.throws(()=>stack.setEnabled('missing',true),/kind/)
  assert.throws(()=>stack.configure({layers:[...config(a).layers,{...config(b).layers[0],innerFaces:[5000]}]}))
  assert.equal(a.geometry,native)
  stack.configure({...config(a),hair:[{create(){throw new Error('factory failed')}}]})
  assert.throws(()=>stack.update(1/60))
  assert.equal(a.geometry,native)
  assert.equal(stack.stats().layers,0)
  stack.configure(config(a));stack.update(1/60);stack.dispose()
})
