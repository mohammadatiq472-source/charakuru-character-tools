// Apply after animation mixing. This adapter expects Body12 and its bind frame.
export function createFoldDriver(T,m) {
 const d=m.userData.fold10M
 if(!d || m.morphTargetInfluences.length!==24) throw Error('Body12 required')
 const Q=a=>new T.Quaternion().fromArray(a)
 const arm=d.arms.map(i=>m.skeleton.bones[i])
 const rest=d.rest.map(Q),local=d.local.map(Q)
 const shoulder=arm.map(x=>x.parent.quaternion.clone())
 const angle=new T.Matrix4(),rad=Math.PI/180
 function span(a,x){
  x=Math.min(a.at(-1),Math.max(a[0],x))
  let i=0;while(i<a.length-2&&a[i+1]<x)i++
  return [i,(x-a[i])/(a[i+1]-a[i])]
 }
 function pose(a){
  for(let i=0;i<2;i++){
   const q=new T.Quaternion().setFromEuler(new T.Euler(-a[i*2+1]*rad,0,(i?-1:1)*a[2*i]*rad,'XYZ'))
   arm[i].quaternion.copy(local[i]).multiply(rest[i].clone().invert()).multiply(q).multiply(rest[i])
  }
 }
 function update(mode=2){
  const out=[]
  for(let i=0;i<2;i++){
   const q=rest[i].clone().multiply(local[i].clone().invert()).multiply(arm[i].quaternion).multiply(rest[i].clone().invert())
   if(mode===4||mode===5){
    const a=rest[i].clone().multiply(local[i].clone().invert())
    q.premultiply(a.clone().multiply(shoulder[i].clone().invert()).multiply(arm[i].parent.quaternion).multiply(a.invert()))
   }
   const e=angle.makeRotationFromQuaternion(q).elements
   let lift=Math.atan2(-e[4],e[0])/rad*(i?-1:1),reach=Math.atan2(e[9],e[10])/rad
   if(mode===3||mode===5){
    const t=Math.sign(e[1])||1
    const blend=T.MathUtils.smoothstep(Math.abs(e[1]),.06,.25)
    lift+=(Math.atan2(t*Math.hypot(e[1],e[2]),e[0])/rad*(i?-1:1)-lift)*blend
    reach+=(Math.atan2(-t*e[2],t*e[1])/rad-reach)*blend
   }
   out.push(lift,reach)
   const [u,t]=span(d.grid,lift),[v,h]=span(d.reach,mode===1?0:reach)
   const c=d.coeff[i]
   for(let k=0;k<6;k++){
    const a=c[u][v][k]*(1-h)+c[u][v+1][k]*h,b=c[u+1][v][k]*(1-h)+c[u+1][v+1][k]*h
    m.morphTargetInfluences[6*i+k]=mode===0?0:a*(1-t)+b*t
   }
  }
  d.legs.forEach(([idx,l,r],i)=>{
   const q=Q(r).multiply(Q(l).invert()).multiply(m.skeleton.bones[idx].quaternion).multiply(Q(r).invert())
   const a=mode>=2?Math.max(0,Math.min(95,-2*Math.asin(Math.max(-1,Math.min(1,q.x*Math.sign(q.w))))/rad)):0
   const v=m.morphTargetInfluences,k=12+3*i
   v[k]=Math.max(0,Math.min(a/48,(75-a)/27))
   v[k+1]=Math.max(0,Math.min((a-48)/27,(95-a)/20))
   v[k+2]=Math.max(0,(a-75)/20)
  })
  if(d.knees){
   const v=m.morphTargetInfluences
   const angleOf=([idx,l,r])=>Q(r).multiply(Q(l).invert()).multiply(m.skeleton.bones[idx].quaternion).multiply(Q(r).invert())
   const jointAngle=(entry,sign)=>{
    const vec=new T.Vector3(0,-1,0).applyQuaternion(angleOf(entry))
    return Math.max(0,Math.atan2(-sign*vec.z,-vec.y)/rad)
   }
   for(const [i,entry] of d.knees.entries()){
    const a=mode?Math.min(112,jointAngle(entry,1)):0
    const k=18+3*i,gain={A:.58,B:1,C:.89,D:.95}[d.variant]
    v[k]=gain*Math.max(0,Math.min(a/35,(72-a)/37))
    v[k+1]=gain*Math.max(0,Math.min((a-35)/37,(112-a)/40))
    v[k+2]=gain*Math.max(0,(a-72)/40)
   }
   const flex=Math.max(...d.legs.map(e=>jointAngle(e,-1)))
   const limb=d.legs.map(e=>new T.Vector3(0,-1,0).applyQuaternion(angleOf(e)))
   const spread=Math.max(0,limb[0].x-limb[1].x)
   const relax=T.MathUtils.smoothstep(flex,16,56)*(1-.55*T.MathUtils.smoothstep(spread,.18,.64))
   const amount=d.variant==='A'?.0:d.variant==='B'?relax:d.variant==='D'?T.MathUtils.smoothstep(flex,22,50)*(1-.26*T.MathUtils.smoothstep(spread,.25,.7)):relax*.87
   const {skinIndex,skinWeight}=m.geometry.attributes
   for(const [id,index,e,g]of d.adaptiveHip){
    for(let k=0;k<4;k++){
     skinIndex.array[4*id+k]=index[k]??0
     skinWeight.array[4*id+k]=(g[k]??0)*(1-amount)+(e[k]??0)*amount
    }
   }
   skinIndex.needsUpdate=true;skinWeight.needsUpdate=true
   m.userData.flex10R=[amount,flex]
  }
  return out
 }
 return {pose,update,arm}
}
