import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import {createFrontContact} from '../long-hair-contact/index.mjs'
test('node extras select an authored triangle after final indexing',()=>{
  const garment=new T.Mesh(new T.PlaneGeometry(.4,.4))
  const hair=new T.Mesh(new T.PlaneGeometry(.03,.08,2,8))
  const parent=new T.Group()
  parent.add(hair)
  parent.userData.charakuruOverGarmentTriangleRuns=[[0,1]]
  hair.name='outer'
  hair.position.z=.008
  parent.updateMatrixWorld(true)
  const chest=new T.Object3D()
  const humanoid={getRawBoneNode(name){return name==='chest'?chest:null}}
  const front=createFrontContact([garment],[hair],{humanoid, height:1.6, smoothExposure:0})
  front.update()
  front.buildExposure()
  assert.ok(front.hasAuthor(hair.name))
  const mask=front.exposure.get(hair.name)
  assert.deepEqual([...mask].flatMap((x,i)=>x?[i]:[]), Array.from(hair.geometry.index.array.slice(0,3)).sort((a,b)=>a-b))
  front.dispose()
})
