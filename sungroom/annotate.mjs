import fs from 'node:fs'
import {createHash} from 'node:crypto'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'

/** Adds private, per-export surface selections and optional movement presets.
 * Never reorders indices, edits a binary chunk, or overwrites an existing VRM. */
export function annotate(bytes,profile){
 const input=Buffer.from(bytes)
 if(input.toString('ascii',0,4)!=='glTF'||input.readUInt32LE(4)!==2||
    input.readUInt32LE(8)!==input.length||input.toString('ascii',16,20)!=='JSON')
  throw Error('Expected GLB 2')
 const digest=createHash('sha256').update(input).digest('hex')
 if(profile.sha256!==digest)throw Error('Profile belongs to another export')
 const n=input.readUInt32LE(12), doc=JSON.parse(new TextDecoder('utf8',{fatal:true}).decode(input.subarray(20,n+20)))
 const surfaces=new Set(profile.surfaces)
 if(!Array.isArray(profile.surfaces)||!surfaces.size||surfaces.size!==profile.surfaces.length)
  throw Error('Supply distinct target names')
 const configs=new Map(Object.entries(profile.motion??{}))
 const seen=new Set()
 let hair=0
 for(const node of doc.nodes){
  if(node.mesh==null)continue
  const key=node.name, data=node.extras??={}
  if(!surfaces.has(key)&&!configs.has(key)&&!data.charakuruContactRegions)continue
  if(!key||seen.has(key)||doc.meshes[node.mesh]?.primitives?.length!==1)throw Error('Use unique, single-primitive nodes')
  seen.add(key)
  if(data.charakuruContactRegions)hair++
  if(surfaces.has(key)){
   if(data.charakuruContactRegions||configs.has(key))throw Error('Hair cannot be its own contact surface')
   data.sunGroomSurface=true
  }
  if(configs.has(key)){
   const motion=configs.get(key)
   if(!data.charakuruContactRegions||Object.keys(motion).some(k=>!Object.hasOwn(data.charakuruContactRegions,k)))
    throw Error('Unknown region')
   data.sunGroomMotion=motion
  }
 }
 if(!hair||[...surfaces,...configs.keys()].some(k=>!seen.has(k)))throw Error('Missing contact targets')
 const json=Buffer.from(JSON.stringify(doc)), pad=Buffer.alloc((4-json.length%4)%4,32)
 const out=Buffer.concat([input.subarray(0,20),json,pad,input.subarray(n+20)])
 out.writeUInt32LE(out.length,8);out.writeUInt32LE(json.length+pad.length,12)
 return out
}

if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
 const [src,config,dest]=process.argv.slice(2)
 if(!dest)throw Error('Usage: node annotate.mjs INPUT.vrm PROFILE.json NEW.vrm')
 const out=annotate(fs.readFileSync(src),JSON.parse(fs.readFileSync(config,'utf8')))
 fs.writeFileSync(dest,out,{flag:'wx'})
 if(!fs.readFileSync(dest).equals(out))throw Error('Export mismatch')
 console.log(createHash('sha256').update(out).digest('hex'))
}
