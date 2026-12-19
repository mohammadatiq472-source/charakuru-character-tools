import * as THREE from 'three';

function clamp(x, lo, hi) {
  return Math.max(lo, Math.min(hi, x));
}

/**
 * Contact-driven, critically-damped two-way soft arm deflector (experimental).
 * Zero character hardcoding: reads only VRM humanoid bones and the live/rest
 * skirt proxy state exposed by `skirtSource.getProxyState()`.
 *
 * Includes a soft `deadzone` and tightened fore-aft scan window so slim skirts
 * only deflect arms gently while wide flared skirts smoothly part the arms.
 * When arms are clear of the skirt, deflection stays strictly 0.000 deg.
 */
export function createSoftArmDeflector(vrm, skirtSource, options = {}) {
  const cfg = {
    clothCompliance: options.clothCompliance ?? 0.45,
    armShare: options.armShare ?? 0.72,
    margin: options.margin ?? 0.006,
    deadzone: options.deadzone ?? 0.008,
    yPad: options.yPad ?? 0.048,
    zPad: options.zPad ?? 0.042,
    maxDeflectDeg: options.maxDeflectDeg ?? 13.0,
    omegaAttack: options.omegaAttack ?? 26.0,
    omegaRelease: options.omegaRelease ?? 12.0,
    maxSpeed: options.maxSpeed ?? 4.0,
    elbowFollow: options.elbowFollow ?? 0.16,
  };

  let enabled = true;
  let angleL = 0, velL = 0;
  let angleR = 0, velR = 0;
  let appliedL = 0, appliedR = 0;
  let lastTargetDegL = 0, lastTargetDegR = 0;
  let lastPenMmL = 0, lastPenMmR = 0;

  const h = vrm.humanoid;
  const raw = n => h.getRawBoneNode(n);
  const norm = n => h.getNormalizedBoneNode(n);

  const lSh = raw('leftUpperArm'), lEl = raw('leftLowerArm'), lHa = raw('leftHand'), lMid = raw('leftMiddleDistal');
  const rSh = raw('rightUpperArm'), rEl = raw('rightLowerArm'), rHa = raw('rightHand'), rMid = raw('rightMiddleDistal');
  const lUpperNorm = norm('leftUpperArm'), rUpperNorm = norm('rightUpperArm');
  const lLowerNorm = norm('leftLowerArm'), rLowerNorm = norm('rightLowerArm');

  const tmpPos = new THREE.Vector3();
  const tmpPosB = new THREE.Vector3();
  const hipsPos = new THREE.Vector3();
  const hipsQuat = new THREE.Quaternion();
  const hipsInvMat = new THREE.Matrix4();
  const hipsMat = new THREE.Matrix4();
  const unitScale = new THREE.Vector3(1, 1, 1);
  const pRest = new THREE.Vector3();
  const pLive = new THREE.Vector3();
  const pSh = new THREE.Vector3();
  const pSample = new THREE.Vector3();
  const pSampleW = new THREE.Vector3();

  function stepCriticallyDamped(x, v, target, omega, dt) {
    const f = 1 + 2 * dt * omega;
    const oo = omega * omega;
    const hoo = dt * oo;
    const hhoo = dt * hoo;
    const detInv = 1 / (f + hhoo);
    const nx = (f * x + dt * v + hhoo * target) * detInv;
    let nv = (v + hoo * (target - x)) * detInv;
    nv = clamp(nv, -cfg.maxSpeed, cfg.maxSpeed);
    return [nx, nv];
  }

  function computeSideTarget(side, shNode, elNode, haNode, midNode, proxyState) {
    if (!shNode || !elNode || !haNode) return {targetRad: 0, maxPenMm: 0};
    const r = proxyState.armRadii;
    const samples = [];

    elNode.getWorldPosition(tmpPos);
    haNode.getWorldPosition(tmpPosB);
    samples.push({
      pt: tmpPos.clone().lerp(tmpPosB, 0.45),
      radius: r.forearm + cfg.margin,
    });
    samples.push({
      pt: tmpPos.clone().lerp(tmpPosB, 0.82),
      radius: r.cuff + cfg.margin,
    });
    if (midNode) {
      midNode.getWorldPosition(tmpPos);
      samples.push({
        pt: tmpPosB.clone().lerp(tmpPos, 0.35),
        radius: r.hand + cfg.margin,
      });
    } else {
      samples.push({
        pt: tmpPosB.clone(),
        radius: r.hand + cfg.margin,
      });
    }

    shNode.getWorldPosition(pSh);
    const {solvedProxyXYZ, refProxyXYZ, curHipsMat, proxyCount} = proxyState;
    const comp = cfg.clothCompliance;

    let maxReqRad = 0;
    let maxPen = 0;

    for (const s of samples) {
      pSampleW.copy(s.pt);
      pSample.copy(s.pt).applyMatrix4(hipsInvMat);
      const sx = pSample.x * side;
      const sy = pSample.y;
      const sz = pSample.z;
      const yWin = s.radius + cfg.yPad;
      const zWin = s.radius + cfg.zPad;

      let maxSkirtOut = -1e9;
      for (let i = 0; i < proxyCount; i++) {
        const bi = i * 3;
        pRest.set(refProxyXYZ[bi], refProxyXYZ[bi + 1], refProxyXYZ[bi + 2]);
        pRest.applyMatrix4(curHipsMat).applyMatrix4(hipsInvMat);
        pLive.set(solvedProxyXYZ[bi], solvedProxyXYZ[bi + 1], solvedProxyXYZ[bi + 2]).applyMatrix4(hipsInvMat);
        const ex = (pRest.x + (pLive.x - pRest.x) * comp) * side;
        if (ex <= 0.01) continue;
        const ey = pRest.y + (pLive.y - pRest.y) * comp;
        const ez = pRest.z + (pLive.z - pRest.z) * comp;
        if (Math.abs(ey - sy) <= yWin && Math.abs(ez - sz) <= zWin) {
          if (ex > maxSkirtOut) maxSkirtOut = ex;
        }
      }
      if (maxSkirtOut <= 0.01) continue;
      const rawPen = (maxSkirtOut + s.radius) - sx;
      const pen = rawPen - cfg.deadzone;
      if (pen > 0) {
        if (pen > maxPen) maxPen = pen;
        const lever = Math.max(0.18, pSh.distanceTo(pSampleW));
        const req = (pen * cfg.armShare) / lever;
        if (req > maxReqRad) maxReqRad = req;
      }
    }

    const maxRad = THREE.MathUtils.degToRad(cfg.maxDeflectDeg);
    return {
      targetRad: clamp(maxReqRad, 0, maxRad),
      maxPenMm: maxPen * 1000,
    };
  }

  function apply(dt = 1 / 60) {
    if (!enabled) {
      lastTargetDegL = 0; lastTargetDegR = 0;
      lastPenMmL = 0; lastPenMmR = 0;
      appliedL = 0; appliedR = 0;
      return getStats();
    }

    vrm.humanoid.update();
    vrm.scene.updateMatrixWorld(true);
    const proxyState = skirtSource.getProxyState();
    proxyState.hipsNode.getWorldPosition(hipsPos);
    proxyState.hipsNode.getWorldQuaternion(hipsQuat);
    hipsMat.compose(hipsPos, hipsQuat, unitScale);
    hipsInvMat.copy(hipsMat).invert();

    const resL = computeSideTarget(1, lSh, lEl, lHa, lMid, proxyState);
    const resR = computeSideTarget(-1, rSh, rEl, rHa, rMid, proxyState);
    lastTargetDegL = THREE.MathUtils.radToDeg(resL.targetRad);
    lastTargetDegR = THREE.MathUtils.radToDeg(resR.targetRad);
    lastPenMmL = resL.maxPenMm;
    lastPenMmR = resR.maxPenMm;

    const omegaL = resL.targetRad > angleL ? cfg.omegaAttack : cfg.omegaRelease;
    const omegaR = resR.targetRad > angleR ? cfg.omegaAttack : cfg.omegaRelease;
    const stepDt = clamp(dt, 1 / 240, 0.05);
    [angleL, velL] = stepCriticallyDamped(angleL, velL, resL.targetRad, omegaL, stepDt);
    [angleR, velR] = stepCriticallyDamped(angleR, velR, resR.targetRad, omegaR, stepDt);

    if (resL.targetRad === 0 && angleL < 1e-5 && Math.abs(velL) < 1e-4) { angleL = 0; velL = 0; }
    if (resR.targetRad === 0 && angleR < 1e-5 && Math.abs(velR) < 1e-4) { angleR = 0; velR = 0; }

    if (lUpperNorm && angleL > 0) lUpperNorm.rotation.z += angleL;
    if (rUpperNorm && angleR > 0) rUpperNorm.rotation.z -= angleR;
    if (cfg.elbowFollow > 0) {
      if (lLowerNorm && angleL > 0) lLowerNorm.rotation.z += angleL * cfg.elbowFollow;
      if (rLowerNorm && angleR > 0) rLowerNorm.rotation.z -= angleR * cfg.elbowFollow;
    }
    appliedL = angleL;
    appliedR = angleR;
    return getStats();
  }

  function unapplyFromPose() {
    if (appliedL > 0) {
      if (lUpperNorm) lUpperNorm.rotation.z -= appliedL;
      if (lLowerNorm && cfg.elbowFollow > 0) lLowerNorm.rotation.z -= appliedL * cfg.elbowFollow;
    }
    if (appliedR > 0) {
      if (rUpperNorm) rUpperNorm.rotation.z += appliedR;
      if (rLowerNorm && cfg.elbowFollow > 0) rLowerNorm.rotation.z += appliedR * cfg.elbowFollow;
    }
    appliedL = 0;
    appliedR = 0;
  }

  function reset() {
    angleL = 0; velL = 0;
    angleR = 0; velR = 0;
    appliedL = 0; appliedR = 0;
    lastTargetDegL = 0; lastTargetDegR = 0;
    lastPenMmL = 0; lastPenMmR = 0;
  }

  function getStats() {
    return {
      degL: +THREE.MathUtils.radToDeg(angleL).toFixed(2),
      degR: +THREE.MathUtils.radToDeg(angleR).toFixed(2),
      targetDegL: +lastTargetDegL.toFixed(2),
      targetDegR: +lastTargetDegR.toFixed(2),
      maxPenMmL: +lastPenMmL.toFixed(1),
      maxPenMmR: +lastPenMmR.toFixed(1),
    };
  }

  return {
    apply,
    unapplyFromPose,
    reset,
    setEnabled(on) { enabled = !!on; },
    isEnabled: () => enabled,
    setConfig(partial = {}) { Object.assign(cfg, partial); },
    getConfig: () => ({...cfg}),
    getStats,
  };
}
