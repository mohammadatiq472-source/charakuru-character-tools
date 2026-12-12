import { Matrix4, Vector3 } from 'three';

// Bake the same positions as getVertexPosition(...).applyMatrix4(matrixWorld).
// Precompose the skin transforms once per bone instead of once per influence.
const caches = new WeakMap();
const fallback = new Vector3();
export function bakeWorldPositions(mesh, out) {
  const geo = mesh.geometry, pos = geo.attributes.position;
  const si = geo.attributes.skinIndex, sw = geo.attributes.skinWeight;
  if (!mesh.isSkinnedMesh || !si || !sw || mesh.morphTargetInfluences?.some(w=>w !== 0) ||
      pos.isInterleavedBufferAttribute || sw.isInterleavedBufferAttribute || si.isInterleavedBufferAttribute ||
      pos.normalized || sw.normalized || si.normalized || pos.itemSize !== 3 || si.itemSize !== 4 || sw.itemSize !== 4) {
    for (let i=0;i<pos.count;i++) mesh.getVertexPosition(i,fallback).applyMatrix4(mesh.matrixWorld).toArray(out,i*3);
    return out;
  }
  const {bones,boneInverses} = mesh.skeleton;
  let c = caches.get(mesh);
  if (!c || c.palette.length !== 16*bones.length) {
    c = {palette:new Float64Array(16*bones.length), world:new Matrix4(),tmp:new Matrix4()};
    caches.set(mesh,c);
  }
  c.world.multiplyMatrices(mesh.matrixWorld,mesh.bindMatrixInverse);
  const m = c.palette, p=pos.array, indices=si.array, weights=sw.array;
  for(let i=0;i<bones.length;i++) {
    c.tmp.multiplyMatrices(c.world,bones[i].matrixWorld).multiply(boneInverses[i]).multiply(mesh.bindMatrix).toArray(m,16*i);
  }
  for(let i=0;i<pos.count;i++) {
    const k=3*i, x=p[k],y=p[k+1],z=p[k+2];
    let X=0,Y=0,Z=0,sum=0;
    for(let j=i*4;j<i*4+4;j++) {
      const w=weights[j];
      if (!w) continue;
      const b=16*indices[j]; sum+=w;
      X+=w*(m[b]*x+m[b+4]*y+m[b+8]*z+m[b+12]);
      Y+=w*(m[b+1]*x+m[b+5]*y+m[b+9]*z+m[b+13]);
      Z+=w*(m[b+2]*x+m[b+6]*y+m[b+10]*z+m[b+14]);
    }
    const t=c.world.elements;
    out[k]=X+(1-sum)*t[12]; out[k+1]=Y+(1-sum)*t[13]; out[k+2]=Z+(1-sum)*t[14];
  }
  return out;
}
