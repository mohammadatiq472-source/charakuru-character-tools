// Conservatively bound both triangles over the same garment texel. Vertex
// contacts alone miss a ruffle passing through the middle of a wide hair card.
export function createFrontDepth(records, band, forward, height) {
  // Each side slides around its own shoulder. A common parallel projection
  // sends the trailing lock through a sleeve when the head reverses direction.
  const sides=[-1,1].map(side=>createShoulderDepth(records,band,forward,height,side));
  return {invalidate(){sides.forEach(s=>s.invalidate());},
    constrain(state,offset){sides.forEach(s=>s.constrain(state,offset));}};
}

function createShoulderDepth(records, band, forward, height, side) {
  const cells=192, depth=new Float32Array(cells*cells);
  const buffers=new WeakMap();
  const lattice=52, field=new Float32Array(lattice*lattice);
  let stale=true, x0,y0,step,ux,uz,nx,nz;

  function project(world,offset,out) {
    for(let k=0;k<world.length;k+=3){
      const x=world[k]+(offset?offset[k]:0)-band.center.x;
      const y=world[k+1]+(offset?offset[k+1]:0);
      const z=world[k+2]+(offset?offset[k+2]:0)-band.center.z;
      out[k]=(x*ux+z*uz-x0)/step;
      out[k+1]=(y-y0)/step;
      out[k+2]=x*nx+z*nz;
    }
  }

  function footprint(p,a,b,c,garment) {
    const ax=p[a],ay=p[a+1],az=p[a+2],bx=p[b],by=p[b+1],bz=p[b+2],cx=p[c],cy=p[c+1],cz=p[c+2];
    const xMin=Math.max(0,Math.floor(Math.min(ax,bx,cx))), xMax=Math.min(cells-1,Math.floor(Math.max(ax,bx,cx)));
    const yMin=Math.max(0,Math.floor(Math.min(ay,by,cy))), yMax=Math.min(cells-1,Math.floor(Math.max(ay,by,cy)));
    if(xMin>xMax||yMin>yMax)return 0;
    const dx=bx-ax,dy=by-ay,ex=cx-ax,ey=cy-ay,det=dx*ey-dy*ex;
    const sign=det>=0?1:-1;
    const low=Math.min(az,bz,cz),high=Math.max(az,bz,cz);
    const edgeOn=Math.abs(det)<.00001;
    const zx=edgeOn?0:((bz-az)*ey-(cz-az)*dy)/det, zy=edgeOn?0:(dx*(cz-az)-ex*(bz-az))/det;
    const variation=.5*(Math.abs(zx)+Math.abs(zy));
    const e0=-.5*(Math.abs(dx)+Math.abs(dy));
    const e1=-.5*(Math.abs(cx-bx)+Math.abs(cy-by));
    const e2=-.5*(Math.abs(ex)+Math.abs(ey));
    let shift=0;
    for(let y=yMin;y<=yMax;y++)for(let x=xMin;x<=xMax;x++){
      const px=x+.5,py=y+.5;
      if(sign*(dx*(py-ay)-dy*(px-ax))<e0 ||
         sign*((cx-bx)*(py-by)-(cy-by)*(px-bx))<e1 ||
         sign*(ey*(px-ax)-ex*(py-ay))<e2)continue;
      const i=y*cells+x,z=az+zx*(px-ax)+zy*(py-ay);
      if(garment){
        const maxZ=edgeOn?high:Math.min(high,z+variation);
        if(maxZ>depth[i])depth[i]=maxZ;
      }else{
        const minZ=edgeOn?low:Math.max(low,z-variation);
        shift=Math.max(shift,depth[i]+.0012-minZ);
      }
    }
    return shift;
  }

  function build() {
    depth.fill(-Infinity);
    const across=band.hairAcross||band.across;
    const angle=side*Math.PI/18,co=Math.cos(angle),si=Math.sin(angle);
    ux=across.x*co+across.z*si;uz=across.z*co-across.x*si;nx=-uz;nz=ux;
    const facing=band.hairForward||forward;
    if(nx*facing.x+nz*facing.z<0){nx=-nx;nz=-nz;}
    const width=Math.max(.01,band.halfWidth*2.4);
    step=Math.max(width,band.yHi-band.yLo)/cells;
    x0=-step*cells/2;y0=band.yLo;
    for(const record of records){
      const world=record.worldPositions,indices=record.index;
      let p=buffers.get(record);
      if(!p){p=new Float32Array(world.length);buffers.set(record,p);}
      project(world,null,p);
      for(let j=0;j<indices.length;j+=3)footprint(p,3*indices[j],3*indices[j+1],3*indices[j+2],true);
    }
    stale=false;
  }

  function prepare(state,runs) {
    const mesh=state.mesh, pos=mesh.geometry.attributes.position,ix=state.indices;
    const weld=new Map(),links=new Int32Array(pos.count),tri=[];
    for(let i=0;i<pos.count;i++){
      const key=[pos.getX(i),pos.getY(i),pos.getZ(i)].map(v=>Math.round(v*1e6)).join('/');
      if(!weld.has(key))weld.set(key,weld.size);
      links[i]=weld.get(key);
    }
    for(const [start,count] of runs)
      if(Number.isInteger(start)&&Number.isInteger(count)&&start>=0&&count>0&&start+count<=ix.length/3)
        for(let t=start;t<start+count;t++){
          const a=ix[t*3],b=ix[t*3+1],c=ix[t*3+2],src=state.baseWorld;
          const dx=(src[3*a]+src[3*b]+src[3*c])/3-band.center.x;
          const dz=(src[3*a+2]+src[3*b+2]+src[3*c+2])/3-band.center.z;
          if((dx*band.across.x+dz*band.across.z>=0?1:-1)===side)tri.push(a,b,c);
        }
    const active=new Uint8Array(pos.count);
    for(const i of tri)active[i]=1;
    // Neighbours in the volume of the original lock share a correction. Across
    // a curved ribbon this keeps its inner and outer faces from collapsing onto
    // the same depth. Cache these weights, including coincident UV seams.
    const radius=height*.024,grid=new Map(),world=state.baseWorld;
    const key=(x,y,z)=>x+','+y+','+z;
    const cell=(i,k)=>Math.floor(world[3*i+k]/radius);
    for(let i=0;i<active.length;i++)if(active[i]){
      const id=key(cell(i,0),cell(i,1),cell(i,2));
      if(!grid.has(id))grid.set(id,[]);
      grid.get(id).push(i);
    }
    const heads=new Uint32Array(active.length+1),near=[],weights=[];
    for(let i=0;i<active.length;i++){
      heads[i]=near.length;
      if(!active[i])continue;
      const x=cell(i,0),y=cell(i,1),z=cell(i,2);
      for(let a=-1;a<=1;a++)for(let b=-1;b<=1;b++)for(let c=-1;c<=1;c++){
        const ns=grid.get(key(x+a,y+b,z+c));
        if(!ns)continue;
        for(const j of ns){
          const w=1-((world[i*3]-world[j*3])**2+(world[i*3+1]-world[j*3+1])**2+(world[i*3+2]-world[j*3+2])**2)/radius**2;
          if(w>0){near.push(j);weights.push(w*w);}
        }
      }
    }
    heads[active.length]=near.length;
    return {links,tri,active,heads,near:Uint32Array.from(near),weights:Float32Array.from(weights),
      desired:new Float32Array(active.length),delta:new Float32Array(weld.size),p:new Float32Array(pos.count*3)};
  }
  const objects=new WeakMap();
  function constrain(state,offset) {
    const runs=state.mesh.userData?.charakuruOverGarmentTriangleRuns ??
      state.mesh.parent?.userData?.charakuruOverGarmentTriangleRuns;
    if(!Array.isArray(runs)||!band.ready)return;
    let entry=objects.get(state);
    if(!entry){entry=prepare(state,runs);objects.set(state,entry);}
    if(stale)build();
    const {links,tri,active,delta,p}=entry;
    project(state.baseWorld,null,p);delta.fill(0);field.fill(-Infinity);
    for(let j=0;j<tri.length;j+=3){
      const a=tri[j],b=tri[j+1],c=tri[j+2];
      const z=(p[a*3+2]+p[b*3+2]+p[c*3+2])/3;

      const shift=footprint(p,3*a,3*b,3*c,false);
      if(shift>0){
        delta[links[a]]=Math.max(delta[links[a]],shift);
        delta[links[b]]=Math.max(delta[links[b]],shift);
        delta[links[c]]=Math.max(delta[links[c]],shift);
      }
    }
    // A shared smooth deformation for the entire width of a ribbon prevents a
    // hidden vertex at the collar dragging a single thin triangle into a spike.
    const ratio=(lattice-1)/cells;
    for(let i=0;i<links.length;i++)if(active[i]){
      const x=Math.round(p[i*3]*ratio),y=Math.round(p[i*3+1]*ratio);
      const gap=delta[links[i]];
      if(gap>0&&x>=0&&x<lattice&&y>=0&&y<lattice){
        const target=p[i*3+2]+Math.min(height*.033,gap);
        field[y*lattice+x]=Math.max(field[y*lattice+x],target);
      }
    }
    const decay=step/ratio*.98;
    for(const dir of [1,-1]){
      for(let j=0;j<field.length;j++){
        const k=dir===1?j:field.length-1-j,x=k%lattice,y=Math.floor(k/lattice);
        const ax=x-dir,ay=y-dir;
        if(ax>=0&&ax<lattice)field[k]=Math.max(field[k],field[k-dir]-decay);
        if(ay>=0&&ay<lattice){
          field[k]=Math.max(field[k],field[k-dir*lattice]-decay);
          if(ax>=0&&ax<lattice)field[k]=Math.max(field[k],field[k-dir*(lattice+1)]-1.414*decay);
        }
      }
    }
    for(let i=0;i<links.length;i++)if(active[i]){
      const u=Math.max(0,Math.min(lattice-1.0001,p[i*3]*ratio)),v=Math.max(0,Math.min(lattice-1.0001,p[i*3+1]*ratio));
      const x=Math.floor(u),y=Math.floor(v),k=y*lattice+x,fx=u-x,fy=v-y;
      const target=(field[k]*(1-fx)+field[k+1]*fx)*(1-fy)+(field[k+lattice]*(1-fx)+field[k+lattice+1]*fx)*fy;
      const d=Number.isFinite(target)?Math.max(0,Math.min(height*.036,target-p[i*3+2]+.002)):0;
      const wy=state.baseWorld[i*3+1];
      const fade=Math.max(0,Math.min(1,(band.yHi-height*.013-wy)/(height*.043)));
      const depthFade=Math.max(0,Math.min(1,(p[3*i+2]+height*.058)/(height*.028)));
      const blend=fade*fade*(3-2*fade)*depthFade;
      entry.desired[i]=d*blend;
    }
    for(let i=0;i<links.length;i++)if(active[i]){
      let total=0,sum=0;
      for(let j=entry.heads[i];j<entry.heads[i+1];j++){
        const w=entry.weights[j];total+=w;sum+=w*entry.desired[entry.near[j]];
      }
      const d=total?sum/total:0;
      offset[i*3]=d*nx;
      offset[i*3+1]=0;
      offset[i*3+2]=d*nz;
    }
    // Recheck the actual deformed cards; the volume average can leave a
    // collar edge crossing a small cluster. Distribute the remaining clearance
    // around that cluster instead of lifting the full lock a second time.
    for(let pass=0;pass<5;pass++){
      project(state.baseWorld,offset,p);delta.fill(0);
      let hit=false;
      for(let j=0;j<tri.length;j+=3){
        const a=tri[j],b=tri[j+1],c=tri[j+2];
        const y=(state.baseWorld[3*a+1]+state.baseWorld[3*b+1]+state.baseWorld[3*c+1])/3;
        if(y>band.yHi-height*.024 || y<band.yLo)continue;
        const baseZ=(nx*((state.baseWorld[3*a]+state.baseWorld[3*b]+state.baseWorld[3*c])/3-band.center.x)+
          nz*((state.baseWorld[3*a+2]+state.baseWorld[3*b+2]+state.baseWorld[3*c+2])/3-band.center.z));
        if(baseZ < -height*.14)continue;
        const amount=Math.min(height*.024,footprint(p,a*3,b*3,c*3,false));
        if(amount<.0001)continue;
        hit=true;
        for(const i of [a,b,c])delta[links[i]]=Math.max(amount,delta[links[i]]);
      }
      if(!hit)break;
      for(let i=0;i<links.length;i++)if(active[i]){
        let shift=0;
        for(let j=entry.heads[i];j<entry.heads[i+1];j++)
          shift=Math.max(shift,delta[links[entry.near[j]]]*Math.sqrt(entry.weights[j]));
        offset[3*i]+=shift*nx;offset[3*i+2]+=shift*nz;
      }
    }
  }
  return {invalidate(){stale=true;},constrain};
}
