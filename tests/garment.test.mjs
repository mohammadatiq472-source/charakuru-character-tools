import {test} from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import {ExtendedTriangle} from 'three-mesh-bvh'
import {createLayerSolver} from '../garment-contact/solver.mjs'
import {bindGarmentLayers} from '../garment-contact/three.mjs'

const ids=[0,1,2]
const outer=new Float32Array([-.04,-.04,0, .04,-.04,0, 0,.04,0])
const inner=new Float32Array([-.01,-.01,-.003, .01,-.01,.003, 0,.01,.003])
function triangle(p) {
  const t=new ExtendedTriangle()
  t.set(...ids.map(i=>new T.Vector3().fromArray(p,3*i)))
  t.needsUpdate=true
  return t
}
const solve=(opts={})=>createLayerSolver({
  lining:ids,inner:ids,liningCount:3,innerCount:3,...opts
}).solve

test('crossing clears on either winding, remote cloth remains unchanged',()=>{
  const original=inner.slice()
  assert.ok(triangle(outer).intersectsTriangle(triangle(inner)))
  for (const options of [{},{lining:[0,2,1],side:-1}]) {
    const step=solve(options)
    const {positions}=step(outer,inner)
    assert.ok(!triangle(outer).intersectsTriangle(triangle(positions)))
    assert.ok(positions[2]>.001)
    assert.deepEqual(step(outer.map(x=>x+.5),inner).positions,inner)
  }
  assert.deepEqual(inner,original)
})
test('pins, UV splits, travel bound and malformed selections',()=>{
  const seam=new Float32Array([...inner,...inner.slice(0,3)])
  const step=solve({inner:[0,1,2,3,1,2],innerCount:4,weld:[7,1,2,7],limit:.002})
  const r=step(outer,seam)
  assert.ok(r.peak<=.002001 && r.peak>.001)
  assert.deepEqual(r.positions.slice(0,3),r.positions.slice(9))
  assert.equal(solve({weights:[0,1,1]})(outer,inner).positions[2],inner[2])
  assert.throws(()=>solve({inner:[0,1,3]}),RangeError)
  assert.throws(()=>solve({gap:.02}),RangeError)
  assert.throws(()=>solve()(outer,inner,inner),RangeError)
})
test('small lining spans the middle of a larger moving triangle',()=>{
  const lining=outer.map(v=>v*.1)
  const p=new Float32Array([-.1,-.1,-.003, .1,-.1,.003, 0,.1,0])
  const t=triangle(lining)
  assert.ok(t.intersectsTriangle(triangle(p)))
  const r=solve()(lining,p)
  assert.ok(!t.intersectsTriangle(triangle(r.positions)))
})
function geometry(points){
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(points.slice(),3))
  return g
}
test('separate animated garments under rotation and scale, no accumulated drift',()=>{
  const group=new T.Group(), lining=new T.Mesh(geometry(outer))
  group.scale.set(1.15,.9,1.3)
  group.rotation.y=.33
  const g=geometry(inner)
  g.setAttribute('skinIndex',new T.Uint16BufferAttribute(new Uint16Array(12),4))
  g.setAttribute('skinWeight',new T.Float32BufferAttribute([1,0,0,0,1,0,0,0,1,0,0,0],4))
  const shirt=new T.SkinnedMesh(g),bone=new T.Bone()
  shirt.add(bone);shirt.bind(new T.Skeleton([bone]))
  group.add(lining,shirt)
  bone.position.z=.0001;group.updateMatrixWorld(true)
  const c=bindGarmentLayers({outerMesh:lining,innerMesh:shirt})
  for(let frame=0;frame<5;frame++){
    lining.position.z=frame*.0001
    group.updateMatrixWorld(true)
    const first=c.update().positions.slice()
    assert.ok(first[2]>c.before[2])
    assert.deepEqual(c.update().positions,first)
    for(const i of ids) {
      const actual=shirt.getVertexPosition(i,new T.Vector3()).applyMatrix4(shirt.matrixWorld)
      assert.ok(actual.distanceTo(new T.Vector3().fromArray(first,3*i))<1e-6)
    }
    c.setEnabled(false);assert.equal(shirt.geometry,g)
    c.setEnabled(true)
  }
  c.dispose()
  assert.equal(shirt.geometry,g)
  assert.deepEqual(g.attributes.position.array,inner)
})
test('fused mesh, external face IDs and shared seam protection',()=>{
  const g=geometry(new Float32Array([...outer,...inner]))
  g.setIndex([0,1,2,3,4,5])
  const m=new T.Mesh(g)
  const config={outerMesh:m,innerMesh:m,liningFaces:[0],innerFaces:[1]}
  assert.throws(()=>bindGarmentLayers({...config,innerFaces:[0]}),/Pin/)
  assert.throws(()=>bindGarmentLayers({...config,innerFaces:[2]}),RangeError)
  const b=bindGarmentLayers(config)
  b.update()
  assert.deepEqual(b.after.slice(0,9),outer)
  assert.ok(!triangle(outer).intersectsTriangle(triangle(b.after.slice(9))))
  b.dispose()
})
