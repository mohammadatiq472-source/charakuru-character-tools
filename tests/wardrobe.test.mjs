import {test} from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import {createWardrobe,makePiece,maskBody} from '../wardrobe/index.mjs'
import {createContactStack} from '../contact/index.mjs'

function fixture(){
  const scene=new T.Scene(), bone=new T.Bone()
  bone.name='anchor'
  const original=new T.SkinnedMesh(new T.PlaneGeometry(1,1))
  original.add(bone);original.bind(new T.Skeleton([bone]))
  scene.add(original)
  const data={p:[0,0,0,1,0,0,1,1,0,0,1,0],f:[0,1,2,0,2,3],m:[0,0],
    j:new Array(16).fill(0),w:Array(4).fill([1,0,0,0]).flat()}
  const piece=(name,bones=['anchor'])=>makePiece({source:original,name,data,bones,materials:[new T.MeshBasicMaterial()]})
  const body=piece('body'),a=piece('a'),b=piece('b'),cuff=piece('cuff')
  const stack=createContactStack()
  let fail=false
  const wardrobe=createWardrobe({profile:'rev1',original:[original],body,stack,pieces:{
    a:{slot:'shirt',mesh:a,profile:'rev1',hide:[0]},
    b:{slot:'shirt',mesh:b,profile:'rev1',hide:[1]},
    cuff:{slot:'wrist',mesh:cuff,profile:'rev1',requires:['shirt']},
  },contacts:(_,ids)=>({hair:ids.map(id=>({profile:'long',create(){
    if(id==='b'&&fail)throw new Error('fixture failure')
    return {dispose(){},step(){},setEnabled(){}}
  }}))})})
  return {wardrobe,stack,body,original,a,b,cuff,piece,fail:()=>{fail=true}}
}

test('alternate fits share skeleton and immutable skin data, switch back to original',()=>{
  const {wardrobe,body,original,a,b,stack}=fixture()
  const geo=body.geometry
  wardrobe.wear()
  stack.setEnabled('short',false)
  wardrobe.wear(['a','cuff'])
  assert.equal(stack.stats().hair,2)
  assert.equal(a.skeleton,original.skeleton)
  assert.deepEqual([...body.geometry.index.array],[0,2,3])
  wardrobe.wear(['b'])
  assert.equal(stack.stats().hair,1)
  assert.equal(stack.isEnabled('short'),false)
  assert.deepEqual([...body.geometry.index.array],[0,1,2])
  assert.equal(a.visible,false)
  assert.equal(b.visible,true)
  assert.equal(original.visible,false)
  assert.deepEqual([...geo.index.array],[0,1,2,0,2,3])
  wardrobe.wear()
  assert.equal(body.geometry,geo)
  assert.equal(original.visible,true)
  wardrobe.dispose()
  assert.equal(body.visible,false)
})
test('rollback on a contact failure and invalid slot combinations',()=>{
  const {wardrobe,fail,stack,a,b}=fixture()
  wardrobe.wear(['a'])
  for (const ids of [['cuff'],['a','b'],['missing']]) assert.throws(()=>wardrobe.wear(ids))
  fail()
  assert.throws(()=>wardrobe.wear(['b']))
  assert.deepEqual(wardrobe.state().items,['a'])
  assert.equal(stack.stats().long,1)
  assert.ok(a.visible && !b.visible)
  wardrobe.dispose()
})
test('incompatible binding and stale mask indices are rejected',()=>{
  const {piece,body}=fixture()
  assert.throws(()=>piece('unknown',['other']),/joint/)
  assert.throws(()=>maskBody(body,[2]),RangeError)
})
