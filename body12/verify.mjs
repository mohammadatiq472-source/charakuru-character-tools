// Run from any directory with the repository dependencies installed.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import * as THREE from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {createFoldDriver} from './driver.mjs'

const bytes=readFileSync(new URL('./Body12.glb',import.meta.url))
const hash=createHash('sha256').update(bytes).digest('hex')
assert.equal(hash,'d1ce983fa97c7dc9634f6ecd53c7e12124a741958c38524e561aea3c290af8fe')
const json=JSON.parse(bytes.subarray(20,20+bytes.readUInt32LE(12)))
assert.equal(json.meshes.length,1)
assert(!json.images && !json.animations && !json.buffers.some(b=>b.uri))
const {scene}=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'')
const body=scene.getObjectByName('Body12')
assert(body.isSkinnedMesh)
const bones=body.skeleton.bones
assert.equal(bones.length,52)
assert(!bones.some(b=>/head|eye|hair|skirt/i.test(b.name)))
assert.equal(body.skeleton.getBoneByName('neck').parent.name,'upperChest')
const g=body.geometry
assert.equal(g.attributes.uv.count,17018)
assert.equal(g.index.count,82968)
assert.equal(body.morphTargetInfluences.length,24)
const neck=JSON.parse(readFileSync(new URL('./neck.json',import.meta.url),'utf8'))
assert.equal(neck.glbSha256,hash)
assert.equal(neck.ring.length,74)
for (const {indices,point} of neck.ring) for (const i of indices) {
 const v=new THREE.Vector3().fromBufferAttribute(g.attributes.position,i)
 assert(v.distanceTo(new THREE.Vector3(...point))<1e-6)
}
const driver=createFoldDriver(THREE,body)
const hand=body.skeleton.getBoneByName('handL')
scene.updateMatrixWorld(true)
const rest=hand.getWorldPosition(new THREE.Vector3())
for(const angle of [-65,30,55]){
 driver.pose([angle,10,-42,15])
 driver.update(5)
 scene.updateMatrixWorld(true)
 assert(rest.distanceTo(hand.getWorldPosition(new THREE.Vector3()))>.1)
 assert(body.morphTargetInfluences.every(Number.isFinite))
 const p=new THREE.Vector3()
 for(let i=0;i<g.attributes.position.count;i++){
  body.getVertexPosition(i,p)
  assert(Number.isFinite(p.lengthSq()))
  let sum=0
  for(let j=0;j<4;j++){
   const index=g.attributes.skinIndex.getComponent(i,j)
   assert(index>=0 && index<bones.length)
   sum+=g.attributes.skinWeight.getComponent(i,j)
  }
  assert(Math.abs(sum-1)<1e-5)
 }
}
console.log('PASS Body12 GLB • 52 bones, UV, 24 corrective targets, 3 poses',hash)
