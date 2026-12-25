import * as THREE from 'three';

/**
 * Build Indoor Cozy Room (NO litter box inside — cats use neighbors' gardens!),
 * Sunny Outdoor Neighborhood & Neighbor's Garden Toilet patch, 3D Food Props,
 * Butterflies, and Reusable 3D Particle System.
 */
export function createEnvironments(scene) {
  // ---------------- INDOOR ROOM (home) ----------------
  const homeGroup = new THREE.Group();
  scene.add(homeGroup);

  // Warm wooden floor disc
  const floorGeo = new THREE.CircleGeometry(6, 48);
  floorGeo.rotateX(-Math.PI / 2);
  const floorMat = new THREE.MeshStandardMaterial({ color: 0xefd0ae, roughness: 0.92 });
  const floor = new THREE.Mesh(floorGeo, floorMat);
  floor.position.y = -0.025;
  floor.receiveShadow = true;
  homeGroup.add(floor);

  // Soft pastel circular woven rug
  const rug = new THREE.Mesh(
    new THREE.CylinderGeometry(0.92, 0.96, 0.022, 48),
    new THREE.MeshStandardMaterial({ color: 0xfce9d2, roughness: 0.96 }),
  );
  rug.position.y = -0.012;
  rug.receiveShadow = true;
  homeGroup.add(rug);

  const rugRimGeo = new THREE.TorusGeometry(0.90, 0.022, 12, 64);
  rugRimGeo.rotateX(Math.PI / 2);
  const rugRim = new THREE.Mesh(
    rugRimGeo,
    new THREE.MeshStandardMaterial({ color: 0xf2b591, roughness: 0.9 }),
  );
  rugRim.position.y = -0.002;
  homeGroup.add(rugRim);

  // Cozy sleeping cushions (wider & deeper so lying-down sleeping cats fit snugly!)
  const cushionGroup = new THREE.Group();
  const cKuroMat = new THREE.MeshStandardMaterial({ color: 0xaed4e6, roughness: 0.95 });
  const cKuro = new THREE.Mesh(
    new THREE.CylinderGeometry(0.29, 0.32, 0.044, 28),
    cKuroMat,
  );
  cKuro.scale.set(1.0, 1.0, 1.24);
  cKuro.position.set(-0.29, 0.01, -0.02);
  cKuro.receiveShadow = true;
  cushionGroup.add(cKuro);

  const cMikeMat = new THREE.MeshStandardMaterial({ color: 0xffd0da, roughness: 0.95 });
  const cMike = new THREE.Mesh(
    new THREE.CylinderGeometry(0.32, 0.35, 0.046, 28),
    cMikeMat,
  );
  cMike.scale.set(1.0, 1.0, 1.24);
  cMike.position.set(0.28, 0.01, -0.02);
  cMike.receiveShadow = true;
  cushionGroup.add(cMike);
  cushionGroup.visible = false;
  homeGroup.add(cushionGroup);

  // Simple cozy backdrop wall + sunlit window + potted plant (NO litter box!)
  const backWall = new THREE.Mesh(
    new THREE.PlaneGeometry(8, 3.2),
    new THREE.MeshStandardMaterial({ color: 0xfff3e2, roughness: 0.96 }),
  );
  backWall.position.set(0, 1.35, -1.9);
  backWall.receiveShadow = true;
  homeGroup.add(backWall);

  const baseboard = new THREE.Mesh(
    new THREE.BoxGeometry(8, 0.14, 0.06),
    new THREE.MeshStandardMaterial({ color: 0xd9b08c, roughness: 0.85 }),
  );
  baseboard.position.set(0, 0.04, -1.87);
  homeGroup.add(baseboard);

  // Window frame + sky pane (changes between sunny day & starry night!)
  const winFrame = new THREE.Mesh(
    new THREE.BoxGeometry(1.42, 1.12, 0.06),
    new THREE.MeshStandardMaterial({ color: 0xc9966b, roughness: 0.78 }),
  );
  winFrame.position.set(0.0, 0.96, -1.87);
  homeGroup.add(winFrame);

  const winSkyMat = new THREE.MeshBasicMaterial({ color: 0xaee3ff });
  const winSky = new THREE.Mesh(new THREE.PlaneGeometry(1.26, 0.96), winSkyMat);
  winSky.position.set(0.0, 0.96, -1.835);
  homeGroup.add(winSky);

  // Window mullions
  const mMat = new THREE.MeshStandardMaterial({ color: 0xc9966b, roughness: 0.78 });
  const mVert = new THREE.Mesh(new THREE.BoxGeometry(0.035, 1.0, 0.03), mMat);
  mVert.position.set(0.0, 0.96, -1.825);
  homeGroup.add(mVert);
  const mHoriz = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.035, 0.03), mMat);
  mHoriz.position.set(0.0, 0.96, -1.825);
  homeGroup.add(mHoriz);

  // Night stars inside window (visible in sleep mode)
  const starsGroup = new THREE.Group();
  const moonMesh = new THREE.Mesh(
    new THREE.CircleGeometry(0.11, 24),
    new THREE.MeshBasicMaterial({ color: 0xfff3b0 }),
  );
  moonMesh.position.set(0.32, 1.22, -1.82);
  starsGroup.add(moonMesh);
  for (let i = 0; i < 8; i++) {
    const st = new THREE.Mesh(
      new THREE.CircleGeometry(0.018, 8),
      new THREE.MeshBasicMaterial({ color: 0xffffff }),
    );
    st.position.set(-0.48 + (i % 4) * 0.25 + (i > 3 ? 0.08 : 0), 0.72 + Math.floor(i / 4) * 0.42, -1.82);
    starsGroup.add(st);
  }
  starsGroup.visible = false;
  homeGroup.add(starsGroup);

  // Cute potted plant on the left
  const potGroup = new THREE.Group();
  potGroup.position.set(-0.98, 0, -1.35);
  const pot = new THREE.Mesh(
    new THREE.CylinderGeometry(0.12, 0.09, 0.2, 16),
    new THREE.MeshStandardMaterial({ color: 0xd97b52, roughness: 0.8 }),
  );
  pot.position.y = 0.1;
  pot.castShadow = true;
  potGroup.add(pot);
  const leafMat = new THREE.MeshStandardMaterial({ color: 0x6cb868, roughness: 0.75 });
  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * Math.PI * 2 + 0.3;
    const leaf = new THREE.Mesh(new THREE.SphereGeometry(0.1, 10, 8), leafMat);
    leaf.scale.set(0.7, 1.35, 0.38);
    leaf.position.set(Math.cos(a) * 0.06, 0.28 + (i % 2) * 0.05, Math.sin(a) * 0.06);
    leaf.rotation.set(Math.sin(a) * 0.4, 0, -Math.cos(a) * 0.4);
    leaf.castShadow = true;
    potGroup.add(leaf);
  }
  homeGroup.add(potGroup);

  // ---------------- OUTDOOR WALKING LANE (walkGroup — seamless -Z scrolling!) ----------------
  const walkGroup = new THREE.Group();
  walkGroup.visible = false;
  scene.add(walkGroup);

  const walkGrass = new THREE.Mesh(
    new THREE.CircleGeometry(24, 48).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: 0x8ad16e, roughness: 0.96 }),
  );
  walkGrass.position.y = -0.012;
  walkGrass.receiveShadow = true;
  walkGroup.add(walkGrass);

  // Soft warm cobblestone/dirt lane running straight along Z axis (extends past horizon fog)
  const laneMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(1.18, 46).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: 0xe6d3b3, roughness: 0.95 }),
  );
  laneMesh.position.y = -0.004;
  laneMesh.receiveShadow = true;
  walkGroup.add(laneMesh);

  // Soft grassy shoulder strips flanking the lane
  const edgeMat = new THREE.MeshStandardMaterial({ color: 0x7bc260, roughness: 0.95 });
  for (const sx of [-0.62, 0.62]) {
    const strip = new THREE.Mesh(new THREE.PlaneGeometry(0.12, 46).rotateX(-Math.PI / 2), edgeMat);
    strip.position.set(sx, -0.001, 0);
    strip.receiveShadow = true;
    walkGroup.add(strip);
  }

  // Helper: cute multi-petal flower tuft
  const flowerCols = [0xff8fab, 0xffd166, 0xffffff, 0xffb3c6, 0x90e0ef];
  const stemMat = new THREE.MeshStandardMaterial({ color: 0x4c9e47, roughness: 0.9 });
  const centerMat = new THREE.MeshStandardMaterial({ color: 0xffd43b, roughness: 0.7 });
  function makeFlower(colorHex) {
    const fg = new THREE.Group();
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.008, 0.10, 6), stemMat);
    stem.position.y = 0.05;
    fg.add(stem);
    const pMat = new THREE.MeshStandardMaterial({ color: colorHex, roughness: 0.72 });
    for (let k = 0; k < 5; k++) {
      const a = (k / 5) * Math.PI * 2;
      const pet = new THREE.Mesh(new THREE.SphereGeometry(0.018, 7, 6), pMat);
      pet.scale.set(1.0, 0.35, 1.3);
      pet.position.set(Math.cos(a) * 0.022, 0.102, Math.sin(a) * 0.022);
      pet.rotation.y = -a;
      fg.add(pet);
    }
    const c = new THREE.Mesh(new THREE.SphereGeometry(0.013, 6, 5), centerMat);
    c.position.y = 0.106;
    fg.add(c);
    return fg;
  }

  // Seamless repeating roadside tiles extending FAR past fog horizon (no popping trees!)
  const TILE_LEN = 2.4;
  const TILE_COUNT = 10;
  const WALK_Z_MIN = -15.6;
  const walkTiles = [];
  const fenceWoodMat = new THREE.MeshStandardMaterial({ color: 0xc99a6e, roughness: 0.88 });
  const bushMat = new THREE.MeshStandardMaterial({ color: 0x5fb054, roughness: 0.9 });
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x8d6346, roughness: 0.92 });
  const stoneMat = new THREE.MeshStandardMaterial({ color: 0xd9ccb8, roughness: 0.92 });
  const houseWallsCols = [0xfff0dc, 0xffe4df, 0xe4f1ff];
  const houseRoofCols = [0xd96c52, 0xc97b63, 0x6f96b8];

  for (let i = 0; i < TILE_COUNT; i++) {
    const tile = new THREE.Group();
    tile.position.z = WALK_Z_MIN + i * TILE_LEN;

    // 3 stepping stones spaced naturally along path (matches cat stride!)
    for (let s = 0; s < 3; s++) {
      const sz = -0.8 + s * 0.8;
      const st = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.16, 0.014, 14), stoneMat);
      st.position.set(Math.sin((i * 3 + s) * 1.1) * 0.18, 0.002, sz);
      st.receiveShadow = true;
      tile.add(st);
    }

    // Roadside PARALLEL wooden picket fence on RIGHT side (+X = 1.18) scrolling backward!
    const rRail1 = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, TILE_LEN), fenceWoodMat);
    rRail1.position.set(1.18, 0.22, 0);
    const rRail2 = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, TILE_LEN), fenceWoodMat);
    rRail2.position.set(1.18, 0.44, 0);
    tile.add(rRail1, rRail2);
    for (let p = 0; p < 4; p++) {
      const pz = -0.9 + p * 0.6;
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.56, 0.09), fenceWoodMat);
      post.position.set(1.18, 0.28, pz);
      post.castShadow = true;
      tile.add(post);
    }

    // Soft rounded hedge bushes along LEFT roadside (-X = -1.16)
    for (let b = 0; b < 2; b++) {
      const bg = new THREE.Group();
      const bs1 = new THREE.Mesh(new THREE.SphereGeometry(0.24, 10, 8), bushMat);
      const bs2 = new THREE.Mesh(new THREE.SphereGeometry(0.18, 10, 8), bushMat);
      bs2.position.set(0.06, -0.04, 0.20);
      bg.add(bs1, bs2);
      bg.position.set(-1.18, 0.18, -0.6 + b * 1.2);
      bg.castShadow = true;
      tile.add(bg);
    }

    // Cute flower clusters on BOTH grass verges
    for (let f = 0; f < 4; f++) {
      const side = f % 2 === 0 ? -1 : 1;
      const fx = side * (0.78 + ((i * 19 + f * 37) % 24) / 100);
      const fz = -0.95 + f * 0.62;
      const fl = makeFlower(flowerCols[(i + f) % flowerCols.length]);
      fl.position.set(fx, 0, fz);
      tile.add(fl);
    }

    // Every other tile: small leafy tree OR charming distant house scrolling cleanly past!
    if (i % 2 === 0) {
      const tg = new THREE.Group();
      tg.position.set(2.05, 0, 0.2);
      const tr = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.10, 0.55, 8), trunkMat);
      tr.position.y = 0.275;
      const fol = new THREE.Mesh(new THREE.SphereGeometry(0.42, 12, 10), bushMat);
      fol.position.y = 0.78;
      tg.add(tr, fol);
      tile.add(tg);
    } else {
      const hg = new THREE.Group();
      hg.position.set(2.75, 0, -0.2);
      const w = new THREE.Mesh(
        new THREE.BoxGeometry(1.4, 1.05, 1.25),
        new THREE.MeshStandardMaterial({ color: houseWallsCols[i % houseWallsCols.length], roughness: 0.92 }),
      );
      w.position.y = 0.525;
      const rf = new THREE.Mesh(
        new THREE.ConeGeometry(1.18, 0.65, 4),
        new THREE.MeshStandardMaterial({ color: houseRoofCols[i % houseRoofCols.length], roughness: 0.85 }),
      );
      rf.rotation.y = Math.PI / 4;
      rf.position.y = 1.36;
      const win = new THREE.Mesh(
        new THREE.PlaneGeometry(0.32, 0.30),
        new THREE.MeshBasicMaterial({ color: 0xffeaa7 }),
      );
      win.rotation.y = -Math.PI / 2;
      win.position.set(-0.71, 0.62, 0);
      hg.add(w, rf, win);
      tile.add(hg);
    }

    walkGroup.add(tile);
    walkTiles.push(tile);
  }

  // Fluffy distant clouds
  const cloudMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const clouds = [];
  for (let i = 0; i < 3; i++) {
    const cg = new THREE.Group();
    const s1 = new THREE.Mesh(new THREE.SphereGeometry(0.30, 12, 10), cloudMat);
    const s2 = new THREE.Mesh(new THREE.SphereGeometry(0.22, 12, 10), cloudMat);
    s2.position.set(0.24, -0.04, 0);
    const s3 = new THREE.Mesh(new THREE.SphereGeometry(0.20, 12, 10), cloudMat);
    s3.position.set(-0.24, -0.05, 0);
    cg.add(s1, s2, s3);
    cg.scale.set(1.2, 0.72, 0.5);
    cg.position.set(-2.0 + i * 2.0, 1.9 + (i % 2) * 0.25, -4.8);
    walkGroup.add(cg);
    clouds.push(cg);
  }

  // Dainty, realistically-shaped 3D Butterflies (THREE.Shape forewing + hindwing + slender body + antennae!)
  function createButterflyWingGeometry() {
    const shape = new THREE.Shape();
    shape.moveTo(0, 0);
    // Upper rounded forewing
    shape.bezierCurveTo(0.012, 0.018, 0.036, 0.030, 0.038, 0.012);
    shape.bezierCurveTo(0.039, 0.002, 0.024, -0.003, 0.012, -0.002);
    // Smaller graceful lower hindwing
    shape.bezierCurveTo(0.026, -0.008, 0.025, -0.026, 0.011, -0.024);
    shape.bezierCurveTo(0.003, -0.022, 0.001, -0.010, 0, 0);
    return new THREE.ShapeGeometry(shape, 10);
  }

  const butterflies = [];
  const bfDefs = [
    { outer: 0xffe066, inner: 0xffffff, pos: [0.76, 0.36, -0.22] },  // モンキチョウ (lemon yellow)
    { outer: 0xffffff, inner: 0xfff0f5, pos: [-0.74, 0.44, -0.45] }, // モンシロチョウ (soft white)
    { outer: 0x74c0fc, inner: 0xd0ebff, pos: [0.68, 0.48, 0.22] },   // ルリシジミ (sky blue)
  ];
  const bfWingGeo = createButterflyWingGeometry();
  const bfHitGeo = new THREE.SphereGeometry(0.085, 8, 6);
  const bfHitMat = new THREE.MeshBasicMaterial({ visible: false });

  bfDefs.forEach((def, i) => {
    // Cute wing-only stylized anime butterflies (no bug body or antennae!)
    const bf = new THREE.Group();
    const wMat = new THREE.MeshBasicMaterial({ color: def.outer, side: THREE.DoubleSide });
    const rightPivot = new THREE.Group();
    const wR = new THREE.Mesh(bfWingGeo, wMat);
    wR.rotation.x = -Math.PI / 2;
    rightPivot.add(wR);

    const leftPivot = new THREE.Group();
    const wL = new THREE.Mesh(bfWingGeo, wMat);
    wL.rotation.x = -Math.PI / 2;
    wL.scale.x = -1;
    leftPivot.add(wL);

    bf.add(rightPivot, leftPivot);
    // Generous invisible tap target so 3rd graders can easily tap butterflies
    bf.add(new THREE.Mesh(bfHitGeo, bfHitMat));

    bf.position.set(...def.pos);
    bf.rotation.y = Math.PI * 0.15 * (i - 1);
    bf.userData = {
      base: new THREE.Vector3(...def.pos),
      phase: i * 2.2,
      leftPivot,
      rightPivot,
      isButterfly: true,
    };
    walkGroup.add(bf);
    butterflies.push(bf);
  });

  // ---------------- NEIGHBOR'S GARDEN (gardenGroup — static lawn for お庭 toilet!) ----------------
  const gardenGroup = new THREE.Group();
  gardenGroup.visible = false;
  scene.add(gardenGroup);

  const gGrass = new THREE.Mesh(
    new THREE.CircleGeometry(10, 48).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: 0x8fd174, roughness: 0.96 }),
  );
  gGrass.position.y = -0.01;
  gGrass.receiveShadow = true;
  gardenGroup.add(gGrass);

  // Back fence + cozy neighbor house behind the garden
  const gFence = new THREE.Group();
  gFence.position.set(0, 0, -1.75);
  const gr1 = new THREE.Mesh(new THREE.BoxGeometry(7.2, 0.06, 0.05), fenceWoodMat);
  gr1.position.y = 0.25;
  const gr2 = new THREE.Mesh(new THREE.BoxGeometry(7.2, 0.06, 0.05), fenceWoodMat);
  gr2.position.y = 0.52;
  gFence.add(gr1, gr2);
  for (let x = -3.2; x <= 3.2; x += 0.45) {
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.68, 0.06), fenceWoodMat);
    post.position.set(x, 0.34, 0);
    post.castShadow = true;
    gFence.add(post);
  }
  gardenGroup.add(gFence);

  const gHouse = new THREE.Group();
  gHouse.position.set(0.85, 0, -3.2);
  const gWalls = new THREE.Mesh(
    new THREE.BoxGeometry(2.1, 1.35, 1.4),
    new THREE.MeshStandardMaterial({ color: 0xfff0dc, roughness: 0.92 }),
  );
  gWalls.position.y = 0.68;
  const gRoof = new THREE.Mesh(
    new THREE.ConeGeometry(1.65, 0.85, 4),
    new THREE.MeshStandardMaterial({ color: 0xd96c52, roughness: 0.82 }),
  );
  gRoof.rotation.y = Math.PI / 4;
  gRoof.position.y = 1.78;
  const gWin = new THREE.Mesh(
    new THREE.PlaneGeometry(0.45, 0.42),
    new THREE.MeshBasicMaterial({ color: 0xffe8a3 }),
  );
  gWin.position.set(-0.35, 0.85, 0.71);
  gHouse.add(gWalls, gRoof, gWin);
  gardenGroup.add(gHouse);

  // Small cute flowers along garden edges
  for (let i = 0; i < 6; i++) {
    const fl = makeFlower(flowerCols[i % flowerCols.length]);
    fl.position.set(i < 3 ? -0.95 - i * 0.18 : 0.95 + (i - 3) * 0.18, 0, -0.5 + (i % 3) * 0.48);
    gardenGroup.add(fl);
  }

  // Dedicated Neighbor's Garden Dirt Hole & Mound (お庭トイレ!)
  const digHoleGroup = new THREE.Group();
  digHoleGroup.position.set(0, 0.004, 0.24);
  const dirtPatch = new THREE.Mesh(
    new THREE.CylinderGeometry(0.36, 0.40, 0.014, 24),
    new THREE.MeshStandardMaterial({ color: 0x9e714c, roughness: 0.98 }),
  );
  digHoleGroup.add(dirtPatch);

  const holeMesh = new THREE.Mesh(
    new THREE.CylinderGeometry(0.18, 0.14, 0.02, 20),
    new THREE.MeshStandardMaterial({ color: 0x4b301c, roughness: 1.0 }),
  );
  holeMesh.position.y = 0.004;
  holeMesh.scale.set(0.01, 1, 0.01);
  digHoleGroup.add(holeMesh);

  const moundMesh = new THREE.Mesh(
    new THREE.SphereGeometry(0.19, 16, 10),
    new THREE.MeshStandardMaterial({ color: 0x855a36, roughness: 0.98 }),
  );
  moundMesh.scale.set(1.15, 0.01, 1.0);
  moundMesh.position.y = 0.005;
  digHoleGroup.add(moundMesh);
  gardenGroup.add(digHoleGroup);

  // Cute 3D Wooden Signboard (立て札) making it crystal clear this is a neighbor's yard!
  const signCanvas = document.createElement('canvas');
  signCanvas.width = 512;
  signCanvas.height = 300;
  const signCtx = signCanvas.getContext('2d');
  const signTex = new THREE.CanvasTexture(signCanvas);
  signTex.colorSpace = THREE.SRGBColorSpace;

  const SIGN_FONT = '"Hiragino Maru Gothic ProN", "BIZ UDPGothic", "Yu Gothic UI", "Meiryo", sans-serif';
  function fitSignFont(text, maxPx, minPx, maxWidth) {
    let px = maxPx;
    while (px > minPx) {
      signCtx.font = `bold ${px}px ${SIGN_FONT}`;
      if (signCtx.measureText(text).width <= maxWidth) break;
      px -= 2;
    }
    return `bold ${px}px ${SIGN_FONT}`;
  }

  function setSignText(line1, line2) {
    signCtx.fillStyle = '#fff5e0';
    signCtx.fillRect(0, 0, 512, 300);
    signCtx.strokeStyle = '#9c6638';
    signCtx.lineWidth = 20;
    signCtx.strokeRect(10, 10, 492, 280);
    signCtx.textAlign = 'center';
    signCtx.textBaseline = 'middle';
    signCtx.fillStyle = '#c4322b';
    signCtx.font = fitSignFont(line1, 56, 26, 432);
    signCtx.fillText(line1, 256, 118, 432);
    signCtx.fillStyle = '#5c3c24';
    signCtx.font = fitSignFont(line2, 38, 22, 432);
    signCtx.fillText(line2, 256, 204, 432);
    signTex.needsUpdate = true;
  }
  setSignText('※他人の庭です', '（ご近所の庭）');

  const signGroup = new THREE.Group();
  signGroup.position.set(0.58, 0, -0.28);
  signGroup.rotation.y = -0.38;
  signGroup.scale.setScalar(0.72);
  const signPost = new THREE.Mesh(
    new THREE.BoxGeometry(0.05, 0.56, 0.05),
    new THREE.MeshStandardMaterial({ color: 0x8f6139, roughness: 0.92 }),
  );
  signPost.position.y = 0.28;
  signPost.castShadow = true;
  signGroup.add(signPost);
  const signBoardBack = new THREE.Mesh(
    new THREE.BoxGeometry(0.56, 0.34, 0.04),
    new THREE.MeshStandardMaterial({ color: 0xa67346, roughness: 0.88 }),
  );
  signBoardBack.position.set(0, 0.50, 0.01);
  signBoardBack.castShadow = true;
  signGroup.add(signBoardBack);
  const signFace = new THREE.Mesh(
    new THREE.PlaneGeometry(0.52, 0.30),
    new THREE.MeshBasicMaterial({ map: signTex }),
  );
  signFace.position.set(0, 0.50, 0.032);
  signGroup.add(signFace);
  gardenGroup.add(signGroup);

  // ---------------- 3D FOOD / WATER / CHURU PROPS (TWO FULL SETS FOR 二匹!) ----------------
  function createFoodSet(bowlColorHex, churuColorHex, churuY) {
    const group = new THREE.Group();
    group.visible = false;
    scene.add(group);

    // Fish on plate (お魚)
    const fishProp = new THREE.Group();
    const plate = new THREE.Mesh(
      new THREE.CylinderGeometry(0.115, 0.085, 0.020, 24),
      new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.35 }),
    );
    plate.position.y = 0.010;
    plate.castShadow = true;
    fishProp.add(plate);
    const fishBody = new THREE.Mesh(
      new THREE.SphereGeometry(0.052, 14, 10),
      new THREE.MeshStandardMaterial({ color: 0x5c96c7, roughness: 0.45 }),
    );
    fishBody.scale.set(1.48, 0.55, 0.72);
    fishBody.position.y = 0.040;
    fishBody.castShadow = true;
    fishProp.add(fishBody);
    const fishTail = new THREE.Mesh(
      new THREE.ConeGeometry(0.036, 0.055, 4),
      new THREE.MeshStandardMaterial({ color: 0x487ea8, roughness: 0.45 }),
    );
    fishTail.rotation.z = -Math.PI / 2;
    fishTail.position.set(0.082, 0.040, 0);
    fishTail.scale.set(1, 1, 0.35);
    fishProp.add(fishTail);
    fishProp.visible = false;
    group.add(fishProp);

    // Water bowl (お水)
    const waterProp = new THREE.Group();
    const bowl = new THREE.Mesh(
      new THREE.CylinderGeometry(0.098, 0.076, 0.058, 24),
      new THREE.MeshStandardMaterial({ color: bowlColorHex, roughness: 0.25 }),
    );
    bowl.position.y = 0.029;
    bowl.castShadow = true;
    waterProp.add(bowl);
    const waterSurface = new THREE.Mesh(
      new THREE.CylinderGeometry(0.086, 0.086, 0.01, 20),
      new THREE.MeshStandardMaterial({ color: 0xd0f4ff, roughness: 0.08, metalness: 0.1, transparent: true, opacity: 0.9 }),
    );
    waterSurface.position.y = 0.057;
    waterProp.add(waterSurface);
    waterProp.visible = false;
    group.add(waterProp);

    // Squeeze treat tube (チュール) held angled right near mouth!
    const churuProp = new THREE.Group();
    const tube = new THREE.Mesh(
      new THREE.CylinderGeometry(0.018, 0.022, 0.16, 14),
      new THREE.MeshStandardMaterial({ color: churuColorHex, roughness: 0.42 }),
    );
    tube.rotation.set(Math.PI / 2.2, 0, 0.22);
    tube.position.set(0.02, churuY, 0.06);
    tube.castShadow = true;
    churuProp.add(tube);
    const puree = new THREE.Mesh(
      new THREE.SphereGeometry(0.021, 12, 10),
      new THREE.MeshStandardMaterial({ color: 0xffe0b8, roughness: 0.25 }),
    );
    puree.scale.set(1.2, 0.72, 1.1);
    puree.position.set(0.005, churuY - 0.012, -0.022);
    churuProp.add(puree);
    churuProp.visible = false;
    group.add(churuProp);

    return { group, fishProp, waterProp, churuProp };
  }

  const foodSets = {
    kuro: createFoodSet(0x7ac5f0, 0xff6b8b, 0.125),
    mike: createFoodSet(0xff9ebb, 0xff9e64, 0.145),
  };
  foodSets.kuro.group.position.set(-0.29, 0, 0.28);
  foodSets.mike.group.position.set(0.28, 0, 0.28);

  // ---------------- REUSABLE 3D PARTICLE SYSTEM (Real 3D Hearts for petting!) ----------------
  const particles = [];
  const pGeo = new THREE.SphereGeometry(0.026, 8, 6);

  const heartShape = new THREE.Shape();
  heartShape.moveTo(0, -0.022);
  heartShape.bezierCurveTo(-0.028, -0.004, -0.036, 0.020, -0.018, 0.032);
  heartShape.bezierCurveTo(-0.007, 0.039, 0, 0.028, 0, 0.020);
  heartShape.bezierCurveTo(0, 0.028, 0.007, 0.039, 0.018, 0.032);
  heartShape.bezierCurveTo(0.036, 0.020, 0.028, -0.004, 0, -0.022);
  const heartGeo = new THREE.ExtrudeGeometry(heartShape, {
    depth: 0.010,
    bevelEnabled: true,
    bevelThickness: 0.004,
    bevelSize: 0.003,
    bevelSegments: 2,
  });
  heartGeo.center();

  function spawnBurst(type, origin, count = 8) {
    for (let i = 0; i < count; i++) {
      let color = 0xff7ca3;
      let scale = 1.0;
      let geo = pGeo;
      if (type === 'heart') {
        color = i % 2 === 0 ? 0xff5c97 : 0xff9ec2;
        scale = 1.25 + Math.random() * 0.45;
        geo = heartGeo;
      } else if (type === 'dirt') { color = i % 2 === 0 ? 0x8a5b36 : 0x5c3c22; scale = 0.85; }
      else if (type === 'water') { color = 0x7ce0ff; scale = 0.7; }
      else if (type === 'sparkle') { color = i % 2 === 0 ? 0xffe066 : 0xffffff; scale = 0.8; }
      else if (type === 'food') { color = 0xffb76b; scale = 0.65; }

      const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 1 }));
      mesh.scale.setScalar(scale);
      mesh.position.copy(origin);
      mesh.position.x += (Math.random() - 0.5) * 0.18;
      mesh.position.z += (Math.random() - 0.5) * 0.12;
      if (type === 'heart') {
        mesh.rotation.z = (Math.random() - 0.5) * 0.4;
      }
      scene.add(mesh);

      const angle = Math.random() * Math.PI * 2;
      const spd = type === 'dirt' ? 0.55 + Math.random() * 0.5 : (type === 'heart' ? 0.14 + Math.random() * 0.18 : 0.25 + Math.random() * 0.3);
      particles.push({
        mesh,
        type,
        vel: new THREE.Vector3(
          Math.cos(angle) * spd,
          type === 'dirt' ? 0.9 + Math.random() * 0.5 : (type === 'heart' ? 0.42 + Math.random() * 0.26 : 0.6 + Math.random() * 0.45),
          type === 'heart' ? 0.08 + Math.random() * 0.08 : Math.sin(angle) * spd,
        ),
        life: 0,
        maxLife: type === 'heart' ? 1.05 + Math.random() * 0.45 : 0.75 + Math.random() * 0.45,
        gravity: type === 'dirt' || type === 'water' || type === 'food' ? 2.4 : (type === 'heart' ? -0.10 : 0.15),
      });
    }
  }

  function updateParticles(dt) {
    for (let i = particles.length - 1; i >= 0; i--) {
      const p = particles[i];
      p.life += dt;
      if (p.life >= p.maxLife) {
        scene.remove(p.mesh);
        p.mesh.material.dispose();
        particles.splice(i, 1);
        continue;
      }
      p.vel.y -= p.gravity * dt;
      p.mesh.position.addScaledVector(p.vel, dt);
      p.mesh.material.opacity = 1 - p.life / p.maxLife;
      const s = (1 - 0.35 * (p.life / p.maxLife));
      p.mesh.scale.multiplyScalar(0.992 + 0.008 * s);
    }
  }

  function setFoodProps(type, catKeys = []) {
    ['kuro', 'mike'].forEach((ck) => {
      const s = foodSets[ck];
      const active = Boolean(type) && catKeys.includes(ck);
      s.group.visible = active;
      s.fishProp.visible = active && type === 'fish';
      s.waterProp.visible = active && type === 'water';
      s.churuProp.visible = active && type === 'churu';
    });
  }

  function setMode(modeName, isNight = false) {
    const isWalk = modeName === 'walk';
    const isToilet = modeName === 'toilet';
    homeGroup.visible = !isWalk && !isToilet;
    walkGroup.visible = isWalk;
    gardenGroup.visible = isToilet;
    cushionGroup.visible = !isWalk && !isToilet && isNight;
    starsGroup.visible = !isWalk && !isToilet && isNight;
    winSkyMat.color.setHex(isNight ? 0x18234a : 0xaee3ff);
    backWall.material.color.setHex(isNight ? 0x645e7a : 0xfff3e2);
    floorMat.color.setHex(isNight ? 0x756470 : 0xefd0ae);
    rug.material.color.setHex(isNight ? 0x8c7f96 : 0xfce9d2);
    rugRim.material.color.setHex(isNight ? 0x9e7d82 : 0xf2b591);
    cKuroMat.color.setHex(isNight ? 0x769bb5 : 0xaed4e6);
    cMikeMat.color.setHex(isNight ? 0xb88698 : 0xffd0da);
  }

  function updateOutdoor(elapsed, dt, isWalking, walkAnimTime = 0) {
    if (isWalking && walkGroup.visible) {
      // Gentle footstep-synced speed moving BACKWARD (-Z) so cats visibly walk FORWARD (+Z)!
      const cyclePhase = (walkAnimTime / 1.067) * Math.PI * 2;
      const speed = 0.30 + 0.08 * Math.abs(Math.sin(cyclePhase));
      const wrapMin = WALK_Z_MIN - TILE_LEN * 0.5;
      const totalLen = TILE_COUNT * TILE_LEN;
      for (const tile of walkTiles) {
        tile.position.z -= dt * speed;
        if (tile.position.z < wrapMin) {
          tile.position.z += totalLen;
        }
      }
    }
    if (walkGroup.visible) {
      for (const c of clouds) {
        c.position.x += dt * 0.07;
        if (c.position.x > 3.6) c.position.x = -3.6;
      }
      for (const bf of butterflies) {
        const d = bf.userData;
        // Natural crisp wing flap around thorax center!
        const flap = Math.sin(elapsed * 18 + d.phase) * 0.95;
        d.rightPivot.rotation.z = flap;
        d.leftPivot.rotation.z = -flap;
        bf.position.x = d.base.x + Math.sin(elapsed * 1.1 + d.phase) * 0.14;
        bf.position.y = d.base.y + Math.sin(elapsed * 2.1 + d.phase) * 0.06;
        bf.position.z = d.base.z + Math.cos(elapsed * 0.8 + d.phase) * 0.12;
        bf.rotation.y = Math.cos(elapsed * 1.1 + d.phase) * 0.45;
      }
    }
  }

  function setDigProgress(holeScale, moundScale) {
    holeMesh.scale.set(Math.max(0.01, holeScale), 1, Math.max(0.01, holeScale));
    moundMesh.scale.set(1.15 * Math.max(0.01, moundScale), 0.38 * Math.max(0.01, moundScale), 1.0 * Math.max(0.01, moundScale));
  }

  return {
    homeGroup,
    walkGroup,
    gardenGroup,
    butterflies,
    setMode,
    setSignText,
    setFoodProps,
    setDigProgress,
    spawnBurst,
    updateParticles,
    updateOutdoor,
  };
}
