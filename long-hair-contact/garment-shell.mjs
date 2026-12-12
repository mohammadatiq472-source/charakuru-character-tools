import {Vector3} from 'three';
import {bakeWorldPositions} from './skinning.mjs';

// A polar depth image for the trunk and for each articulated sleeve segment.
// Keep the outermost cloth radius per cell so seams, reversed faces and hidden
// skin cannot attract a lock to an inner layer. Empty angular/axial cells are open.
const tau = Math.PI*2, cols = 80;
const vec = () => new Vector3();
function makePart(a,b,cell) {
  return {a,b,cell,o:vec(),ax:vec(),u:vec(),v:vec(),end:vec(),grid:null,rows:0};
}
function putTriangle(part,i,j,k,data){
  const grid=part.grid,rows=part.rows;
  let a=data[3*i],b=data[3*j],c=data[3*k];
  if(b-a>cols/2)b-=cols; if(a-b>cols/2)b+=cols;
  if(c-a>cols/2)c-=cols; if(a-c>cols/2)c+=cols;
  const y=data[3*i+1], v=data[3*j+1]-y,w=data[3*k+1]-y;
  const dx=b-a,ex=c-a,det=dx*w-ex*v;
  if(Math.abs(det)<1e-9)return;
  const h=data[3*i+2],dh=data[3*j+2]-h,eh=data[3*k+2]-h;
  const minY=Math.max(0,Math.ceil(Math.min(y,y+v,y+w)));
  const maxY=Math.min(rows-1,Math.floor(Math.max(y,y+v,y+w)));
  const lo=Math.ceil(Math.min(a,b,c)),hi=Math.floor(Math.max(a,b,c));
  for(let Y=minY;Y<=maxY;Y++)for(let X=lo;X<=hi;X++){
    const s=((X-a)*w-(Y-y)*ex)/det,t=(dx*(Y-y)-v*(X-a))/det;
    if(s<-.001||t<-.001||s+t>1.001)continue;
    const index=Y*cols+((X+cols)%cols),r=h+s*dh+t*eh;
    if(r>grid[index])grid[index]=r;
  }
}
export function createGarmentShell(meshes,humanoid,{cell=.0075,minY=-Infinity}={}){
  const bone=n=>humanoid.getRawBoneNode(n);
  const parts=[makePart(bone('hips'),bone('neck')||bone('head'),cell)];
  const bonePart=new Map();
  for(const side of ['left','right']){
    const chain=['UpperArm','LowerArm','Hand'].map(n=>bone(side+n));
    for(let i=0;i<2;i++)if(chain[i]&&chain[i+1]){
      bonePart.set(chain[i],parts.length);parts.push(makePart(chain[i],chain[i+1],cell));
      if(i===1)bonePart.set(chain[2],parts.length-1);
    }
  }
  const records=meshes.map(mesh=>{
    const g=mesh.geometry,n=g.attributes.position.count;
    const si=g.attributes.skinIndex,sw=g.attributes.skinWeight;
    const groups=parts.map(()=>[]),scores=new Float32Array(parts.length),ix=g.index;
    const world=bakeWorldPositions(mesh,new Float32Array(n*3));
    const bones=new Set();
    const representative=new Uint32Array(n),lookup=new Map();
    const snap=cell*.8;
    for(let i=0;i<n;i++){
      const grid=[0,1,2].map(j=>Math.round(world[3*i+j]/snap)).join('/');
      const key=grid+'/'+(si?si.getX(i):0);
      if(!lookup.has(key))lookup.set(key,i);
      representative[i]=lookup.get(key);
    }
    const categories=mesh.skeleton?.bones.map(b=>{
      for(let p=b;p;p=p.parent)if(bonePart.has(p))return bonePart.get(p);
      return 0;
    });
    for(let t=0;t<(ix?ix.count:n);t+=3){
      const tri=[0,1,2].map(q=>ix?ix.getX(t+q):t+q);
      if(tri.every(id=>world[id*3+1]<minY))continue;
      for(let i=0;i<3;i++)tri[i]=representative[tri[i]];
      if(tri[0]===tri[1]||tri[0]===tri[2]||tri[1]===tri[2])continue;
      scores.fill(0);
      if(si&&sw)for(const id of tri)for(let j=0;j<4;j++){
        const w=sw.getComponent(id,j);if(!w)continue;
        const bi=si.getComponent(id,j);scores[categories[bi]]+=w;bones.add(mesh.skeleton.bones[bi]);
      }
      let best=0;for(let j=1;j<parts.length;j++)if(scores[j]>scores[best])best=j;
      groups[best].push(...tri);
    }
    return {mesh,bones,world,polar:new Float32Array(n*3),
      groups:groups.map(tris=>({tris,verts:[...new Set(tris)]}))};
  });
  const tmp=vec(),rvec=vec(),helper=vec(),candidate=vec(),delta=vec(),direction=vec();
  const hit={point:vec(),normal:vec()};
  const transforms=[...new Set([...records.flatMap(r=>[r.mesh,...r.bones]),...parts.flatMap(p=>[p.a,p.b])])];
  const matrices=new Float64Array(transforms.length*16);
  let built=false;
  function update(){
    let dirty=!built || records.some(r=>r.mesh.morphTargetInfluences?.some(w=>w!==0));
    for(let i=0;i<transforms.length;i++){
      const m=transforms[i].matrixWorld.elements;
      for(let j=0;j<16;j++)if(Math.abs(m[j]-matrices[i*16+j])>.0001){dirty=true;break;}
    }
    if(!dirty)return;
    transforms.forEach((b,i)=>matrices.set(b.matrixWorld.elements,i*16));
    for(let i=0;i<parts.length;i++){
      const p=parts[i];p.a.getWorldPosition(p.o);p.b.getWorldPosition(p.end);
      p.ax.subVectors(p.end,p.o);const length=p.ax.length();p.ax.normalize();
      // Anchor the meridian to the bone's current frame for stable sampling.
      p.u.setFromMatrixColumn(p.a.matrixWorld,2);
      p.u.addScaledVector(p.ax,-p.ax.dot(p.u));
      if(p.u.lengthSq()<.01){p.u.setFromMatrixColumn(p.a.matrixWorld,0);p.u.addScaledVector(p.ax,-p.ax.dot(p.u));}
      p.u.normalize();p.v.crossVectors(p.ax,p.u);
      p.min=i===0? -length*1.65:-length*.32;
      const rows=Math.ceil((length*(i===0?1.4:1.35)-p.min)/cell)+1;
      if(rows!==p.rows){p.rows=rows;p.grid=new Float32Array(rows*cols);}
      p.grid.fill(0);
    }
    for(const rec of records){
      bakeWorldPositions(rec.mesh,rec.world);
      for(let pi=0;pi<parts.length;pi++){
        const p=parts[pi],g=rec.groups[pi];
        for(const id of g.verts){
          tmp.fromArray(rec.world,id*3).sub(p.o);
          const a=tmp.dot(p.u),b=tmp.dot(p.v);
          rec.polar[3*id]=(Math.atan2(b,a)/tau+.5)*cols;
          rec.polar[3*id+1]=(tmp.dot(p.ax)-p.min)/cell;
          rec.polar[3*id+2]=Math.hypot(a,b);
        }
        for(let t=0;t<g.tris.length;t+=3)putTriangle(p,g.tris[t],g.tris[t+1],g.tris[t+2],rec.polar);
      }
    }
    // Close sub-cell holes along sleeve rims, with a slope limit to avoid
    // expanding a raised trim across several rows of otherwise flat fabric.
    for(const p of parts) {
      p.padded ??= new Float32Array(p.grid.length);
      if(p.padded.length!==p.grid.length)p.padded=new Float32Array(p.grid.length);
      const g=p.grid,d=p.padded; d.set(g);
      for(let row=1;row<p.rows-1;row++)for(let col=0;col<cols;col++){
        const i=row*cols+col,r=g[i];
        let max=r,occupied=0;
        for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
          const n=g[(row+dy)*cols+(col+cols+dx)%cols];
          if(n>0)occupied++;
          if(n>max)max=n;
        }
        if(r)d[i]=Math.min(max,r+cell*1.5);
        else if(occupied>=5)d[i]=max;
      }
      p.grid=d;p.padded=g;
    }
    built=true;
  }
  function query(point,maxDistance,out){
    let best=Infinity;
    for(const p of parts){
      tmp.subVectors(point,p.o);const y=(tmp.dot(p.ax)-p.min)/cell;
      if(y<0 || y>=p.rows-1)continue;
      const a=tmp.dot(p.u),b=tmp.dot(p.v),x=(Math.atan2(b,a)/tau+.5)*cols;
      const X=Math.floor(x)%cols,Y=Math.floor(y),fy=y-Y,fx=x-Math.floor(x);
      let radius=0,sum=0;
      for(let iy=0;iy<2;iy++)for(let ix=0;ix<2;ix++){
        const v=p.grid[(Y+iy)*cols+(X+ix)%cols];
        if(!v)continue;
        const w=(iy?fy:1-fy)*(ix?fx:1-fx);sum+=w;radius+=w*v;
      }
      if(sum<.25)continue;
      radius/=sum;
      const radial=Math.hypot(a,b),distance=radial-radius;
      if(distance>maxDistance||distance>=best||radial<.0001)continue;
      best=distance;rvec.copy(p.u).multiplyScalar(a/radial).addScaledVector(p.v,b/radial);
      helper.copy(point).addScaledVector(rvec,-distance);
      out.point.copy(helper);out.normal.copy(rvec);out.meshName=p.a.name;
    }
    out.signedDistance=best;out.distance=Math.abs(best);
    return built&&Number.isFinite(best);
  }
  function closest(point,maxDistance,out){
    if(!query(point,maxDistance,out))return false;
    if(out.signedDistance>=0)return true;
    // A sleeve may overlap the trunk. Resolve the contact against the union
    // before giving the hair a target to prevent cycling between two surfaces.
    candidate.copy(out.point);direction.copy(out.normal);
    for(let i=0;i<3;i++){
      if(!query(candidate,.002,hit)||hit.signedDistance>=-.0005)break;
      if(hit.normal.dot(direction)<-.5)break;
      candidate.copy(hit.point);
    }
    delta.subVectors(candidate,point);
    const distance=delta.length();
    if(distance>1e-6){out.normal.copy(delta).multiplyScalar(1/distance);out.point.copy(candidate);out.signedDistance=-distance;out.distance=distance;}
    return true;
  }
  return {update,closest,dispose(){records.length=0;parts.length=0;}};
}
