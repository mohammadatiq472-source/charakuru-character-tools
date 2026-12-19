import * as THREE from 'three';
import {smoothstep, detectSkirtMesh, buildSkirtProxyBinding, bindClothTransfer, updateRenderSkirt} from './proxy.mjs';
import {autoFitArmColliders, sampleBodyCapsules} from './colliders.mjs';
import {bindCompanionSkirtMeshes, updateCompanionSkirtMeshes, setCompanionSkirtMeshesEnabled, disposeCompanionSkirtMeshes} from './companions.mjs';

let cachedJoltPromise = null;

function clamp(x, lo, hi) {
  return Math.max(lo, Math.min(hi, x));
}

function pointToSegmentDistSq(px, py, pz, ax, ay, az, bx, by, bz) {
  const abx = bx - ax, aby = by - ay, abz = bz - az;
  const apx = px - ax, apy = py - ay, apz = pz - az;
  const lenSq = abx * abx + aby * aby + abz * abz;
  const t = lenSq > 1e-10 ? clamp((apx * abx + apy * aby + apz * abz) / lenSq, 0, 1) : 0;
  const dx = px - (ax + abx * t);
  const dy = py - (ay + aby * t);
  const dz = pz - (az + abz * t);
  return dx * dx + dy * dy + dz * dz;
}

async function resolveJolt(options) {
  if (options.jolt) return options.jolt;
  if (typeof options.initJolt === 'function') return options.initJolt();
  cachedJoltPromise ??= import('jolt-physics/wasm-compat').then(mod => (mod.default ? mod.default() : mod));
  return cachedJoltPromise;
}

/**
 * Real-time Jolt soft-body skirt controller (experimental v0.1).
 * The host supplies `jolt-physics` via `options.jolt`, `options.initJolt`, or
 * an import-map / bundler alias for `'jolt-physics/wasm-compat'`.
 */
export async function createJoltSkirtController(vrm, scene, options = {}) {
  const J = await resolveJolt(options);

  vrm.scene.updateMatrixWorld(true);
  const origSkirt = detectSkirtMesh(vrm, options);
  const h = vrm.humanoid;
  const hipsNode = h.getRawBoneNode('hips');
  if (!hipsNode) throw new Error('Missing hips bone');

  const hipsY = hipsNode.getWorldPosition(new THREE.Vector3()).y;
  const proxy = buildSkirtProxyBinding(origSkirt, {hipsY, ...options});
  const applyTransfer = bindClothTransfer(proxy.binding);

  const renderGeo = origSkirt.geometry.clone();
  const origPosAttr = origSkirt.geometry.attributes.position;
  renderGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(origPosAttr.count * 3), 3));
  renderGeo.deleteAttribute('skinIndex');
  renderGeo.deleteAttribute('skinWeight');
  const renderMesh = new THREE.Mesh(renderGeo, origSkirt.material);
  renderMesh.name = `${origSkirt.name}_JoltRender`;
  renderMesh.frustumCulled = false;
  renderMesh.visible = false;
  scene.add(renderMesh);

  const proxyCount = proxy.proxyVertices.length;
  const refProxyXYZ = new Float32Array(proxyCount * 3);
  for (let i = 0; i < proxyCount; i++) {
    refProxyXYZ[i * 3] = proxy.proxyVertices[i][0];
    refProxyXYZ[i * 3 + 1] = proxy.proxyVertices[i][1];
    refProxyXYZ[i * 3 + 2] = proxy.proxyVertices[i][2];
  }
  const solvedProxyXYZ = new Float32Array(proxyCount * 3);
  const baseRenderXYZ = new Float32Array(origPosAttr.count * 3);
  const refMovedXYZ = new Float32Array(proxyCount * 3);
  const hipsRestInv = hipsNode.matrixWorld.clone().invert();

  const settings = new J.JoltSettings();
  const layers = new J.ObjectLayerPairFilterTable(2);
  layers.EnableCollision(0, 1);
  const broad = new J.BroadPhaseLayerInterfaceTable(2, 2);
  for (let i = 0; i < 2; i++) {
    const bl = new J.BroadPhaseLayer(i);
    broad.MapObjectToBroadPhaseLayer(i, bl);
    J.destroy(bl);
  }
  settings.mObjectLayerPairFilter = layers;
  settings.mBroadPhaseLayerInterface = broad;
  settings.mObjectVsBroadPhaseLayerFilter = new J.ObjectVsBroadPhaseLayerFilterTable(broad, 2, layers, 2);
  const world = new J.JoltInterface(settings);
  J.destroy(settings);
  const bodies = world.GetPhysicsSystem().GetBodyInterface();
  const identityQ = J.Quat.prototype.sIdentity();
  const matFactory = new J.Mat44();
  const posesArr = new J.ArrayMat44();

  const shared = new J.SoftBodySharedSettings();
  shared.AddRef();
  const vtx = new J.SoftBodySharedSettingsVertex();
  for (let i = 0; i < proxyCount; i++) {
    const [x, y, z] = proxy.proxyVertices[i];
    const f3 = new J.Float3(x, y, z);
    vtx.mPosition = f3;
    vtx.mInvMass = proxy.proxyPinWeights[i] >= 0.999 ? 0 : 1;
    shared.mVertices.push_back(vtx);
    J.destroy(f3);
  }
  J.destroy(vtx);

  const face = new J.SoftBodySharedSettingsFace(0, 0, 0, 0);
  for (const [a, b, c] of proxy.proxyTriangles) {
    face.set_mVertex(0, a);
    face.set_mVertex(1, b);
    face.set_mVertex(2, c);
    shared.AddFace(face);
  }
  J.destroy(face);

  const attr = new J.SoftBodySharedSettingsVertexAttributes();
  attr.mCompliance = options.compliance ?? 1.5e-6;
  attr.mShearCompliance = options.shearCompliance ?? 8e-6;
  attr.mBendCompliance = options.bendCompliance ?? 1.5e-4;
  shared.CreateConstraints(attr, 1);
  J.destroy(attr);

  shared.mInvBindMatrices.resize(1);
  shared.mInvBindMatrices.at(0).mJointIndex = 0;
  const idMat = matFactory.sIdentity();
  shared.mInvBindMatrices.at(0).mInvBind = idMat;
  J.destroy(idMat);

  const initMaxSkinDist = options.maxSkinDistance ?? 0.24;
  shared.mSkinnedConstraints.resize(proxyCount);
  for (let i = 0; i < proxyCount; i++) {
    const sc = shared.mSkinnedConstraints.at(i);
    sc.mVertex = i;
    sc.mMaxDistance = (1 - proxy.proxyPinWeights[i]) * initMaxSkinDist;
    sc.mBackStopDistance = 0;
    sc.mBackStopRadius = 0;
    for (let k = 0; k < 4; k++) {
      const w = sc.get_mWeights(k);
      w.mInvBindIndex = 0;
      w.mWeight = k === 0 ? 1 : 0;
    }
  }
  shared.CalculateSkinnedConstraintNormals();
  shared.Optimize();

  const useAutoFit = options.autoFitArms ?? true;
  const fittedRadii = useAutoFit ? autoFitArmColliders(vrm, origSkirt, options) : null;

  const cfg = {
    gravityFactor: options.gravityFactor ?? 0.02,
    damping: options.damping ?? 0.30,
    iterations: options.iterations ?? 6,
    maxSkinDistance: initMaxSkinDist,
    silhouetteStiffness: options.silhouetteStiffness ?? 8.0,
    silhouetteDamping: options.silhouetteDamping ?? 2.5,
    armYieldMargin: options.armYieldMargin ?? 0.06,
    compliance: options.compliance ?? 1.5e-6,
    shearCompliance: options.shearCompliance ?? 8e-6,
    bendCompliance: options.bendCompliance ?? 1.5e-4,
    autoFitArms: useAutoFit,
    bindCompanions: options.bindCompanions ?? true,
    recomputeNormals: options.recomputeNormals ?? true,
    forearmRadius: options.forearmRadius ?? (fittedRadii ? fittedRadii.forearmRadius : 0.082),
    upperArmRadius: options.upperArmRadius ?? (fittedRadii ? fittedRadii.upperArmRadius : 0.055),
    handRadius: options.handRadius ?? (fittedRadii ? fittedRadii.handRadius : 0.052),
    cuffRadius: options.cuffRadius ?? (fittedRadii ? fittedRadii.cuffRadius : 0),
    wristRadius: options.wristRadius ?? (fittedRadii ? fittedRadii.wristRadius : 0),
    useCuffCollider: options.useCuffCollider ?? (fittedRadii ? fittedRadii.useCuffCollider : false),
    useWristCollider: options.useWristCollider ?? (fittedRadii ? fittedRadii.useWristCollider : false),
  };

  const companions = cfg.bindCompanions
    ? bindCompanionSkirtMeshes(vrm, origSkirt, hipsNode, proxy, options)
    : [];
  const companionStats = companions.map(c => ({
    meshName: c.mesh.name,
    vertexCount: c.verts.length,
    maxRestDistMm: c.maxRestDistMm,
  }));

  const origin = new J.RVec3(0, 0, 0);
  const sbCfg = new J.SoftBodyCreationSettings(shared, origin, identityQ, 1);
  sbCfg.mNumIterations = cfg.iterations;
  sbCfg.mGravityFactor = cfg.gravityFactor;
  sbCfg.mLinearDamping = cfg.damping;
  sbCfg.mVertexRadius = options.vertexRadius ?? 0.008;
  sbCfg.mUpdatePosition = false;
  sbCfg.mAllowSleeping = false;
  const sbBody = bodies.CreateSoftBody(sbCfg);
  J.destroy(origin);
  J.destroy(sbCfg);
  shared.Release();
  bodies.AddBody(sbBody.GetID(), J.EActivation_Activate);
  const sbMotion = J.castObject(sbBody.GetMotionProperties(), J.SoftBodyMotionProperties);
  sbMotion.SetEnableSkinConstraints(true);

  const radii = {
    pelvis: options.pelvisRadius ?? 0.095,
    upperLeg: options.upperLegRadius ?? 0.070,
    lowerLeg: options.lowerLegRadius ?? 0.052,
    upperArm: cfg.upperArmRadius,
    forearm: cfg.forearmRadius,
    cuff: cfg.cuffRadius,
    wrist: cfg.wristRadius,
    hand: cfg.handRadius,
  };

  let armCollidersEnabled = true;
  const initSamples = sampleBodyCapsules(vrm, cfg, radii);
  const rigids = initSamples.map(s => {
    const shape = new J.CapsuleShape(s.halfH, s.radius, null);
    const posJ = new J.RVec3(s.center.x, s.center.y, s.center.z);
    const qJ = new J.Quat(s.quat.x, s.quat.y, s.quat.z, s.quat.w);
    const cs = new J.BodyCreationSettings(shape, posJ, qJ, J.EMotionType_Kinematic, 0);
    cs.mFriction = options.friction ?? 0.12;
    const body = bodies.CreateBody(cs);
    J.destroy(cs); J.destroy(posJ); J.destroy(qJ);
    bodies.AddBody(body.GetID(), J.EActivation_Activate);
    return {id: s.id, isArm: s.isArm, radius: s.radius, halfH: s.halfH, body, prevPos: s.center.clone(), prevQuat: s.quat.clone()};
  });

  const tmpScale = new THREE.Vector3();
  const curHipsMat = new THREE.Matrix4();
  const renderHipsMat = new THREE.Matrix4();
  const prevHipsPos = new THREE.Vector3();
  const prevHipsQuat = new THREE.Quaternion();
  const curHipsPos = new THREE.Vector3();
  const curHipsQuat = new THREE.Quaternion();
  const interpPos = new THREE.Vector3();
  const interpQuat = new THREE.Quaternion();
  const subHipsMat = new THREE.Matrix4();
  const unitScale = new THREE.Vector3(1, 1, 1);
  const tmpRVec3 = new J.RVec3(0, 0, 0);
  const tmpVec3 = new J.Vec3(0, 0, 0);
  const tmpQuat = new J.Quat(0, 0, 0, 1);
  const velJ = new J.Vec3(0, 0, 0);
  const segAxis = new THREE.Vector3();
  const armRigidCount = rigids.filter(r => r.isArm).length;
  const armSegBuf = new Float32Array(armRigidCount * 7);
  const armMaxReachSq = new Float32Array(armRigidCount);

  const freeList = [];
  for (let i = 0; i < proxyCount; i++) {
    if (proxy.proxyPinWeights[i] < 0.999) freeList.push(i);
  }
  const freeVertIndices = Int32Array.from(freeList);

  function applyHipsSkin(p3, q4, hard) {
    tmpVec3.Set(p3.x, p3.y, p3.z);
    tmpQuat.Set(q4.x, q4.y, q4.z, q4.w);
    const jm = matFactory.sRotationTranslation(tmpQuat, tmpVec3);
    posesArr.clear();
    posesArr.push_back(jm);
    sbMotion.SkinVertices(sbBody.GetCenterOfMassTransform(), posesArr.data(), 1, hard, world.GetTempAllocator());
    J.destroy(jm);
  }

  function writeRenderFromJolt() {
    let maxPinErr = 0;
    let maxDev = 0;
    renderHipsMat.compose(curHipsPos, curHipsQuat, unitScale);
    const m = renderHipsMat.elements;
    const m0 = m[0], m1 = m[1], m2 = m[2];
    const m4 = m[4], m5 = m[5], m6 = m[6];
    const m8 = m[8], m9 = m[9], m10 = m[10];
    const m12 = m[12], m13 = m[13], m14 = m[14];
    const pinWeights = proxy.proxyPinWeights;

    for (let i = 0; i < proxyCount; i++) {
      const bi = i * 3;
      const vp = sbMotion.GetVertex(i).mPosition;
      const x = vp.GetX(), y = vp.GetY(), z = vp.GetZ();
      solvedProxyXYZ[bi] = x;
      solvedProxyXYZ[bi + 1] = y;
      solvedProxyXYZ[bi + 2] = z;
      const rx = refProxyXYZ[bi], ry = refProxyXYZ[bi + 1], rz = refProxyXYZ[bi + 2];
      const tx = m0 * rx + m4 * ry + m8 * rz + m12;
      const ty = m1 * rx + m5 * ry + m9 * rz + m13;
      const tz = m2 * rx + m6 * ry + m10 * rz + m14;
      refMovedXYZ[bi] = tx;
      refMovedXYZ[bi + 1] = ty;
      refMovedXYZ[bi + 2] = tz;
      const d = Math.hypot(x - tx, y - ty, z - tz);
      if (pinWeights[i] >= 0.999 && d > maxPinErr) maxPinErr = d;
      if (d > maxDev) maxDev = d;
    }

    const wRest = proxy.worldRest;
    const rCount = origPosAttr.count;
    for (let i = 0; i < rCount; i++) {
      const bi = i * 3;
      const rx = wRest[bi], ry = wRest[bi + 1], rz = wRest[bi + 2];
      baseRenderXYZ[bi] = m0 * rx + m4 * ry + m8 * rz + m12;
      baseRenderXYZ[bi + 1] = m1 * rx + m5 * ry + m9 * rz + m13;
      baseRenderXYZ[bi + 2] = m2 * rx + m6 * ry + m10 * rz + m14;
    }

    updateRenderSkirt({
      mesh: renderMesh,
      base: baseRenderXYZ,
      reference: refMovedXYZ,
      solved: solvedProxyXYZ,
      apply: applyTransfer,
      recomputeNormals: cfg.recomputeNormals,
    });
    updateCompanionSkirtMeshes(companions, renderHipsMat, solvedProxyXYZ, refMovedXYZ);

    return {waistPinErrorMm: maxPinErr * 1000, maxSkinDeviationMm: maxDev * 1000};
  }

  let enabled = true;
  let disposed = false;
  let lastStats = {solveMs: 0, waistPinErrorMm: 0, maxSkinDeviationMm: 0, ...proxy.stats};

  function setEnabled(on) {
    if (disposed) return;
    enabled = !!on;
    origSkirt.visible = !enabled;
    renderMesh.visible = enabled;
    setCompanionSkirtMeshesEnabled(companions, enabled);
  }

  function resetToCurrentPose() {
    vrm.scene.updateMatrixWorld(true);
    curHipsMat.multiplyMatrices(hipsNode.matrixWorld, hipsRestInv);
    curHipsMat.decompose(curHipsPos, curHipsQuat, tmpScale);
    prevHipsPos.copy(curHipsPos);
    prevHipsQuat.copy(curHipsQuat);
    applyHipsSkin(curHipsPos, curHipsQuat, true);

    const samples = sampleBodyCapsules(vrm, cfg, radii);
    for (let i = 0; i < rigids.length; i++) {
      const r = rigids[i];
      const s = samples[i];
      const px = r.isArm && !armCollidersEnabled ? 0 : s.center.x;
      const py = r.isArm && !armCollidersEnabled ? -10 : s.center.y;
      const pz = r.isArm && !armCollidersEnabled ? 0 : s.center.z;
      tmpRVec3.Set(px, py, pz);
      tmpQuat.Set(s.quat.x, s.quat.y, s.quat.z, s.quat.w);
      bodies.SetPositionAndRotation(r.body.GetID(), tmpRVec3, tmpQuat, J.EActivation_Activate);
      r.prevPos.set(px, py, pz);
      r.prevQuat.copy(s.quat);
    }
    const diag = writeRenderFromJolt();
    lastStats = {...lastStats, ...diag, solveMs: 0};
  }

  function step(dt = 1 / 60, substeps = 2) {
    if (disposed) return lastStats;
    const t0 = performance.now();
    vrm.scene.updateMatrixWorld(true);

    curHipsMat.multiplyMatrices(hipsNode.matrixWorld, hipsRestInv);
    curHipsMat.decompose(curHipsPos, curHipsQuat, tmpScale);
    const samples = sampleBodyCapsules(vrm, cfg, radii);
    const clampedDt = Math.min(0.05, dt);
    const subDt = Math.max(1 / 480, clampedDt / substeps);
    const margin = cfg.armYieldMargin;

    for (let sub = 0; sub < substeps; sub++) {
      const alpha = (sub + 1) / substeps;
      let armSegIdx = 0;
      for (let i = 0; i < rigids.length; i++) {
        const r = rigids[i];
        const s = samples[i];
        const tx = r.isArm && !armCollidersEnabled ? 0 : s.center.x;
        const ty = r.isArm && !armCollidersEnabled ? -10 : s.center.y;
        const tz = r.isArm && !armCollidersEnabled ? 0 : s.center.z;
        interpPos.set(tx, ty, tz).lerp(r.prevPos, 1 - alpha);
        interpQuat.copy(r.prevQuat).slerp(s.quat, alpha);
        if (sub === 0 && r.isArm && armCollidersEnabled) {
          segAxis.set(0, 1, 0).applyQuaternion(interpQuat);
          const off = armSegIdx * 7;
          armSegBuf[off] = interpPos.x - segAxis.x * r.halfH;
          armSegBuf[off + 1] = interpPos.y - segAxis.y * r.halfH;
          armSegBuf[off + 2] = interpPos.z - segAxis.z * r.halfH;
          armSegBuf[off + 3] = interpPos.x + segAxis.x * r.halfH;
          armSegBuf[off + 4] = interpPos.y + segAxis.y * r.halfH;
          armSegBuf[off + 5] = interpPos.z + segAxis.z * r.halfH;
          armSegBuf[off + 6] = r.radius;
          const reach = r.radius + margin;
          armMaxReachSq[armSegIdx] = reach * reach;
          armSegIdx++;
        }
        tmpRVec3.Set(interpPos.x, interpPos.y, interpPos.z);
        tmpQuat.Set(interpQuat.x, interpQuat.y, interpQuat.z, interpQuat.w);
        bodies.MoveKinematic(r.body.GetID(), tmpRVec3, tmpQuat, subDt);
      }

      interpPos.copy(prevHipsPos).lerp(curHipsPos, alpha);
      interpQuat.copy(prevHipsQuat).slerp(curHipsQuat, alpha);
      applyHipsSkin(interpPos, interpQuat, false);

      // Apply elastic silhouette spring once per frame (sub === 0) with full step dt
      if (sub === 0 && cfg.silhouetteStiffness > 0) {
        subHipsMat.compose(interpPos, interpQuat, unitScale);
        const m = subHipsMat.elements;
        const m0 = m[0], m1 = m[1], m2 = m[2];
        const m4 = m[4], m5 = m[5], m6 = m[6];
        const m8 = m[8], m9 = m[9], m10 = m[10];
        const m12 = m[12], m13 = m[13], m14 = m[14];
        const kStiff = cfg.silhouetteStiffness;
        const kDamp = cfg.silhouetteDamping;
        const useMask = margin > 0 && armSegIdx > 0;
        const fCount = freeVertIndices.length;
        for (let fi = 0; fi < fCount; fi++) {
          const i = freeVertIndices[fi];
          const v = sbMotion.GetVertex(i);
          if (v.mInvMass <= 0) continue;
          const vp = v.mPosition;
          const vv = v.mVelocity;
          const px = vp.GetX(), py = vp.GetY(), pz = vp.GetZ();
          const vx = vv.GetX(), vy = vv.GetY(), vz = vv.GetZ();
          let mask = 1;
          if (useMask) {
            let minClr = 1e9;
            for (let k = 0; k < armSegIdx; k++) {
              const off = k * 7;
              const dSq = pointToSegmentDistSq(
                px, py, pz,
                armSegBuf[off], armSegBuf[off + 1], armSegBuf[off + 2],
                armSegBuf[off + 3], armSegBuf[off + 4], armSegBuf[off + 5]
              );
              if (dSq >= armMaxReachSq[k]) continue;
              const d = Math.sqrt(dSq) - armSegBuf[off + 6];
              if (d < minClr) minClr = d;
            }
            mask = minClr < margin ? smoothstep(minClr / margin) : 1;
          }
          const bi = i * 3;
          const rx = refProxyXYZ[bi], ry = refProxyXYZ[bi + 1], rz = refProxyXYZ[bi + 2];
          const dx = (m0 * rx + m4 * ry + m8 * rz + m12) - px;
          const dy = (m1 * rx + m5 * ry + m9 * rz + m13) - py;
          const dz = (m2 * rx + m6 * ry + m10 * rz + m14) - pz;
          const effK = kStiff * mask;
          const effD = kDamp * (0.35 + 0.65 * mask);
          velJ.Set(
            vx + (dx * effK - vx * effD) * clampedDt,
            vy + (dy * effK - vy * effD) * clampedDt,
            vz + (dz * effK - vz * effD) * clampedDt
          );
          v.set_mVelocity(velJ);
        }
      }

      world.Step(subDt, 1);
    }

    prevHipsPos.copy(curHipsPos);
    prevHipsQuat.copy(curHipsQuat);
    for (let i = 0; i < rigids.length; i++) {
      const r = rigids[i];
      const s = samples[i];
      r.prevPos.set(
        r.isArm && !armCollidersEnabled ? 0 : s.center.x,
        r.isArm && !armCollidersEnabled ? -10 : s.center.y,
        r.isArm && !armCollidersEnabled ? 0 : s.center.z
      );
      r.prevQuat.copy(s.quat);
    }

    const diag = writeRenderFromJolt();
    const solveMs = performance.now() - t0;
    lastStats = {...lastStats, ...diag, solveMs: +solveMs.toFixed(2)};
    return lastStats;
  }

  function setConfig(partial = {}) {
    if (disposed) return;
    if (partial.gravityFactor !== undefined) {
      cfg.gravityFactor = Number(partial.gravityFactor);
      sbMotion.SetGravityFactor(cfg.gravityFactor);
    }
    if (partial.damping !== undefined) {
      cfg.damping = Number(partial.damping);
      sbMotion.SetLinearDamping(cfg.damping);
    }
    if (partial.iterations !== undefined) {
      cfg.iterations = Number(partial.iterations);
      sbMotion.SetNumIterations(cfg.iterations);
    }
    if (partial.maxSkinDistance !== undefined) {
      cfg.maxSkinDistance = Number(partial.maxSkinDistance);
      if (initMaxSkinDist > 1e-6) {
        sbMotion.SetSkinnedMaxDistanceMultiplier(cfg.maxSkinDistance / initMaxSkinDist);
      }
    }
    if (partial.silhouetteStiffness !== undefined) cfg.silhouetteStiffness = Number(partial.silhouetteStiffness);
    if (partial.silhouetteDamping !== undefined) cfg.silhouetteDamping = Number(partial.silhouetteDamping);
    if (partial.armYieldMargin !== undefined) cfg.armYieldMargin = Number(partial.armYieldMargin);
  }

  resetToCurrentPose();
  setEnabled(true);

  return {
    origSkirt,
    renderMesh,
    proxyStats: proxy.stats,
    companionStats,
    fittedRadii,
    colliderCount: rigids.length,
    getRenderMesh: () => renderMesh,
    getProxyState: () => ({
      solvedProxyXYZ,
      refProxyXYZ,
      curHipsMat,
      proxyCount,
      fittedRadii,
      hipsNode,
      armRadii: {
        upperArm: cfg.upperArmRadius,
        forearm: cfg.forearmRadius,
        cuff: cfg.useCuffCollider ? cfg.cuffRadius : cfg.forearmRadius,
        hand: cfg.handRadius,
      },
    }),
    resetToCurrentPose,
    step,
    setEnabled,
    isEnabled: () => enabled,
    setArmCollidersEnabled: on => { armCollidersEnabled = !!on; },
    setConfig,
    getConfig: () => ({...cfg}),
    getStats: () => ({...lastStats}),
    dispose() {
      if (disposed) return;
      disposed = true;
      origSkirt.visible = true;
      disposeCompanionSkirtMeshes(companions);
      renderMesh.removeFromParent();
      renderGeo.dispose();
      const sbId = sbBody.GetID();
      bodies.RemoveBody(sbId);
      bodies.DestroyBody(sbId);
      for (const r of rigids.splice(0)) {
        const id = r.body.GetID();
        bodies.RemoveBody(id);
        bodies.DestroyBody(id);
      }
      J.destroy(tmpRVec3);
      J.destroy(tmpVec3);
      J.destroy(tmpQuat);
      J.destroy(velJ);
      J.destroy(identityQ);
      J.destroy(matFactory);
      J.destroy(posesArr);
      J.destroy(world);
    },
  };
}
