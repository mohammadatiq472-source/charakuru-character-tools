// Transfer adjacent contact displacements to a coarse deformation lattice and
// sample it continuously over the whole card. Shared control points carry
// creases and UV-split vertices together across a lock's width.
export function smoothContactField(xyz,field,movable,cell,state) {
  let xmin=Infinity,ymin=Infinity,zmin=Infinity,xmax=-Infinity,ymax=-Infinity,zmax=-Infinity;
  for(let i=0;i<xyz.length;i+=3){
    xmin=Math.min(xmin,xyz[i]);xmax=Math.max(xmax,xyz[i]);
    ymin=Math.min(ymin,xyz[i+1]);ymax=Math.max(ymax,xyz[i+1]);
    zmin=Math.min(zmin,xyz[i+2]);zmax=Math.max(zmax,xyz[i+2]);
  }
  // Anchor the grid to the card's own bounds as the head moves.
  const nx=Math.ceil((xmax-xmin)/cell)+2,ny=Math.ceil((ymax-ymin)/cell)+2,nz=Math.ceil((zmax-zmin)/cell)+2;
  const cells=nx*ny*nz;
  if(!Number.isSafeInteger(cells)||cells>2000000)return;
  if(!state.controlGrid||state.controlGrid.length<cells*4)state.controlGrid=new Float32Array(Math.ceil(cells*1.35)*4);
  const grid=state.controlGrid;grid.fill(0,0,cells*4);
  for(let pass=0;pass<2;pass++)for(let i=0,j=0;i<xyz.length;i+=3,j++){
    if(movable[j]<=.002)continue;
    const x=(xyz[i]-xmin)/cell,y=(xyz[i+1]-ymin)/cell,z=(xyz[i+2]-zmin)/cell;
    const X=Math.floor(x),Y=Math.floor(y),Z=Math.floor(z),fx=x-X,fy=y-Y,fz=z-Z;
    const vx=field[i],vy=field[i+1],vz=field[i+2];
    const magnitude=Math.hypot(vx,vy,vz);
    // A contact-side corner exerts support over the shared section. Vertices
    // already outside contribute weakly, so a single rim cannot kink a card.
    const importance=.04+Math.min(2,magnitude/cell)*1.8;
    let sx=0,sy=0,sz=0;
    for(let dz=0;dz<2;dz++)for(let dy=0;dy<2;dy++)for(let dx=0;dx<2;dx++){
      const w=(dx?fx:1-fx)*(dy?fy:1-fy)*(dz?fz:1-fz);
      const id=4*(X+dx+nx*(Y+dy+ny*(Z+dz)));
      if(pass===0){
        const sw=w*importance;grid[id]+=sw*vx;grid[id+1]+=sw*vy;grid[id+2]+=sw*vz;grid[id+3]+=sw;
      }else if(grid[id+3]>1e-7){
        const sw=w/grid[id+3];sx+=sw*grid[id];sy+=sw*grid[id+1];sz+=sw*grid[id+2];
      }
    }
    if(pass===1){const k=Math.min(1,movable[j]*3);field[i]=sx*k;field[i+1]=sy*k;field[i+2]=sz*k;}
  }
}
