import * as THREE from 'three';

/**
 * Create a smooth 3-step pastel anime cel-shading gradient map.
 */
export function createToonGradientMap() {
  const colors = new Uint8Array([
    158, 152, 168, 255,
    218, 212, 218, 255,
    255, 255, 255, 255,
  ]);
  const tex = new THREE.DataTexture(colors, 3, 1, THREE.RGBAFormat);
  tex.minFilter = THREE.NearestFilter;
  tex.magFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Configure materials for BOTH modes, defaulting to 'plush' (ふわふわ調).
 * - plush: Silky velvety soft PBR (no broken normalMap, FrontSide, sparkling eyes, golden bell).
 * - anime: Crisp 3-step pastel cel-shading with soft warm-brown inverted-hull outlines.
 */
export function setupCatMaterials(root, gradientMap, initialMode = 'plush') {
  const records = [];
  const outlineMat = new THREE.MeshBasicMaterial({
    color: 0x3b2822,
    side: THREE.BackSide,
  });
  const outlines = [];

  root.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    obj.castShadow = true;
    obj.receiveShadow = true;

    const origMat = obj.material;
    origMat.normalMap = null;
    origMat.side = THREE.FrontSide;

    const matName = (origMat.name || '').toLowerCase();
    const meshName = (obj.name || '').toLowerCase();

    const isEye = matName.includes('eye') || meshName.includes('eye_l') || meshName.includes('eye_r');
    const isBell = matName.includes('bell_gold');
    const isLine = matName.includes('line') || matName.includes('whisker') || matName.includes('bell_slit');
    const isPad = matName.includes('paw_pad');
    const isFur = matName.includes('fur_') || matName.includes('ear_inner');

    // Enhance velvety plush PBR material for irresistibly soft look!
    if (isEye) {
      origMat.roughness = 0.06;
      origMat.metalness = 0.0;
      if (origMat.map) {
        origMat.emissive = new THREE.Color(0xffffff);
        origMat.emissiveMap = origMat.map;
        origMat.emissiveIntensity = 0.22;
      }
    } else if (isBell) {
      origMat.metalness = 0.88;
      origMat.roughness = 0.2;
    } else if (isPad) {
      origMat.roughness = 0.36;
      origMat.emissive = new THREE.Color(0xff9eb8);
      origMat.emissiveIntensity = 0.1;
    } else if (isFur) {
      origMat.roughness = 0.9;
      origMat.metalness = 0.0;
    }
    origMat.needsUpdate = true;

    let toonMat;
    if (isEye) {
      toonMat = origMat.clone();
      toonMat.side = THREE.FrontSide;
      if (toonMat.map) {
        toonMat.emissive = new THREE.Color(0xffffff);
        toonMat.emissiveMap = toonMat.map;
        toonMat.emissiveIntensity = 0.25;
      }
    } else if (isBell) {
      toonMat = origMat.clone();
      toonMat.side = THREE.FrontSide;
      toonMat.metalness = 0.85;
      toonMat.roughness = 0.22;
    } else if (isLine) {
      toonMat = origMat.clone();
      toonMat.side = THREE.FrontSide;
    } else {
      toonMat = new THREE.MeshToonMaterial({
        name: `${origMat.name}_toon`,
        color: origMat.color ? origMat.color.clone() : new THREE.Color(0xffffff),
        map: origMat.map || null,
        gradientMap,
        side: THREE.FrontSide,
        emissive: isPad ? new THREE.Color(0xff9bb5) : new THREE.Color(0x000000),
        emissiveIntensity: isPad ? 0.14 : 0.0,
      });
    }

    records.push({
      mesh: obj,
      pbrMat: origMat,
      toonMat,
    });

    const wantsOutline =
      (isFur || matName.includes('collar')) &&
      !meshName.includes('ear_inner') &&
      !meshName.includes('whisker') &&
      !meshName.includes('blink') &&
      !meshName.includes('happy') &&
      !meshName.includes('mouth');

    if (wantsOutline && obj.isSkinnedMesh) {
      const outline = new THREE.SkinnedMesh(obj.geometry, outlineMat);
      outline.name = `${obj.name}_outline`;
      outline.bind(obj.skeleton, obj.bindMatrix);
      outline.morphTargetInfluences = obj.morphTargetInfluences;
      outline.morphTargetDictionary = obj.morphTargetDictionary;
      outline.scale.set(1.018, 1.018, 1.018);
      outline.renderOrder = -1;
      outline.castShadow = false;
      outline.receiveShadow = false;
      outline.userData.isOutline = true;
      obj.parent.add(outline);
      outlines.push(outline);
    }
  });

  function setMode(mode) {
    const useToon = mode === 'anime';
    for (const r of records) {
      r.mesh.material = useToon ? r.toonMat : r.pbrMat;
    }
    for (const o of outlines) {
      o.visible = useToon;
    }
  }

  setMode(initialMode);
  return { setMode, outlines };
}
