import {BufferAttribute,BufferGeometry,DoubleSide,Ray,Vector3,MathUtils} from 'three';
import {MeshBVH} from 'three-mesh-bvh';
import {bakeWorldPositions} from './skinning.mjs';

// Infer tucked front sections once from the dressed rest pose. A hidden
// mass below the collar should not emerge through the placket as a new lock.
export function garmentLayerWeights(garments,hair,humanoid,height) {
  const node=n=>humanoid.getRawBoneNode(n);
  const left=node('leftUpperArm').getWorldPosition(new Vector3());
  const right=node('rightUpperArm').getWorldPosition(new Vector3());
  const center=left.clone().lerp(right,.5),across=left.clone().sub(right);
  const width=across.length();across.y=0;across.normalize();
  const front=across.clone().cross(new Vector3(0,1,0)).normalize();
  const ray=new Ray(new Vector3(),front.clone().negate());
  const trees=garments.map(mesh=>{
    const g=new BufferGeometry();
    g.setAttribute('position',new BufferAttribute(bakeWorldPositions(mesh,new Float32Array(3*mesh.geometry.attributes.position.count)),3));
    if(mesh.geometry.index)g.setIndex(mesh.geometry.index);
    return new MeshBVH(g,{indirect:true});
  });
  const temp=new Vector3();
  const hidden=new Set(),cell=width*.075;
  const key=(x,y)=>x*4096+y;
  function coords(x,y,z){
    temp.set(x,y,z).sub(center);
    return temp.dot(across);
  }
  function mark(x,y,z){
    const horizontal=coords(x,y,z);
    if(Math.abs(horizontal)>width*.62||temp.dot(front)<-width*.10)return;
    ray.origin.set(x,y,z).addScaledVector(front,height);
    for(const tree of trees){
      if(tree.raycastFirst(ray,DoubleSide,0,height-.002)){
        hidden.add(key(Math.floor(horizontal/cell),Math.floor(y/cell)));break;
      }
    }
  }
  for(const mesh of hair){
    const p=bakeWorldPositions(mesh,new Float32Array(3*mesh.geometry.attributes.position.count));
    for(let i=0;i<p.length;i+=3)mark(p[i],p[i+1],p[i+2]);
  }
  function weight(x,y,z){
    const horizontal=coords(x,y,z),side=Math.abs(horizontal)/width,depth=temp.dot(front);
    const cover=(1-MathUtils.smoothstep(side,.44,.66))*MathUtils.smoothstep(depth,-width*.22,-width*.02);
    if(cover<=0)return 1;
    const gx=horizontal/cell,gy=y/cell,X=Math.floor(gx),Y=Math.floor(gy);
    let near=16;
    for(let dy=-3;dy<=3;dy++)for(let dx=-3;dx<=3;dx++)
      if(hidden.has(key(X+dx,Y+dy)))near=Math.min(near,(gx-X-dx-.5)**2+(gy-Y-dy-.5)**2);
    return 1-cover*(1-MathUtils.smoothstep(near,2.25,9));
  }
  return {weight,dispose(){trees.forEach(t=>t.geometry.dispose());trees.length=0;}};
}
