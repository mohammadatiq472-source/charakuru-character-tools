import test from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import {bindContact, createContactAudit} from '../long-hair-contact/index.mjs'

function fixture(){
  const scene = new T.Scene()
  const garment = new T.Mesh(new T.PlaneGeometry(.2,.2),new T.MeshBasicMaterial())
  const hair = new T.Mesh(new T.PlaneGeometry(.03,.08,2,8),new T.MeshBasicMaterial())
  hair.name = 'strand'
  garment.name = 'collar'
  const pos = hair.geometry.attributes.position
  for(let i=0;i<pos.count;i++) pos.setZ(i, pos.getY(i)*.1)
  scene.add(garment,hair)
  scene.updateMatrixWorld(true)
  return {scene,garment,hair}
}

for(const profile of ['long','short']) test(profile+' tips clear moving collar and recover',()=>{
  const {scene,hair,garment}=fixture()
  const original=hair.geometry.attributes.position.array.slice()
  const contact=bindContact({hair:[hair], garments:[garment],profile})
  const audit=createContactAudit([garment])
  for (const offset of [0,.0004]){
    garment.position.z=offset
    scene.updateMatrixWorld(true)
    for(let i=0;i<30;i++) contact.step(1/60)
    const [s]=contact.samples()
    assert.equal(s.before[2],s.after[2])
    if(profile==='short') assert.equal(s.before[29],s.after[29])
    assert.ok(s.after.at(-1)>offset)
    audit.update()
    const {totals}=audit.measure([s])
    assert.ok(totals.rawPairs>0)
    assert.equal(totals.correctedPairs,0)
  }
  contact.setEnabled(false)
  assert.equal(hair.visible,true)
  contact.setEnabled(true)
  assert.equal(hair.visible,false)
  garment.position.z=-.2
  scene.updateMatrixWorld(true)
  for(let i=0;i<90;i++) contact.step(1/60)
  const [s]=contact.samples()
  assert.ok(Math.abs(s.after.at(-1)-s.before.at(-1))<.00001)
  audit.dispose()
  contact.dispose()
  assert.equal(hair.visible,true)
  assert.equal(scene.children.length,2)
  assert.deepEqual(hair.geometry.attributes.position.array,original)
})
test('reject ambiguous selectors',()=>{
  const {hair}=fixture()
  assert.throws(()=>bindContact({hair:[hair],garments:[hair]}),/only once/)
})
