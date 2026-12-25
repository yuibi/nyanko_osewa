import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { createToonGradientMap, setupCatMaterials } from './catShader.js';
import { createEnvironments } from './environment.js';
import { KURO_GLB_B64, MIKE_GLB_B64, base64ToArrayBuffer } from './embeddedModels.js';
import { I18N, LANG_ORDER } from './i18n.js';
import {
  isMuted,
  setMuted,
  unlockAudio,
  ensureBgmStarted,
  attachAutoplayFallback,
  setBgmMode,
  setBgmMuted,
  isBgmMuted,
  playMeow,
  playBell,
  playPurr,
  playEat,
  playDrink,
  playDig,
  playPop,
  playLullaby,
} from './sound.js';
import './style.css';

// ---- Renderer & Scene ----
const canvas = document.getElementById('scene');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();

function distScale() {
  const aspect = window.innerWidth / Math.max(1, window.innerHeight);
  return aspect < 1.0 ? Math.min(2.1, 1.08 / aspect) : 1.0;
}

const camera = new THREE.PerspectiveCamera(36, window.innerWidth / window.innerHeight, 0.05, 40);
camera.position.set(0, 0.44, 1.98 * distScale());

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.enablePan = false;
controls.minDistance = 0.52;
controls.maxDistance = 5.5;
controls.maxPolarAngle = Math.PI * 0.485;
controls.target.set(0, 0.28, 0);
controls.update();

// ---- Lighting ----
const hemi = new THREE.HemisphereLight(0xfff9f0, 0xe8cfb8, 1.25);
scene.add(hemi);

const keyLight = new THREE.DirectionalLight(0xfff4e2, 1.6);
keyLight.position.set(-1.5, 2.6, 2.1);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(1024, 1024);
keyLight.shadow.camera.near = 0.5;
keyLight.shadow.camera.far = 8;
keyLight.shadow.camera.left = -1.4;
keyLight.shadow.camera.right = 1.4;
keyLight.shadow.camera.top = 1.4;
keyLight.shadow.camera.bottom = -1.4;
keyLight.shadow.bias = -0.0002;
keyLight.shadow.normalBias = 0.025;
keyLight.shadow.radius = 4;
scene.add(keyLight);

const fillLight = new THREE.DirectionalLight(0xdcebff, 0.65);
fillLight.position.set(2.0, 1.2, 1.6);
scene.add(fillLight);

const rimLight = new THREE.DirectionalLight(0xffe8da, 0.92);
rimLight.position.set(0.2, 1.8, -2.0);
scene.add(rimLight);

const env = createEnvironments(scene);

// ---- Game State & i18n ----
const STORAGE_KEY = 'nyanko_osewa_v1';
const LANG_KEY = 'nyanko_osewa_lang';
const CAT_META = {
  kuro: { homeX: -0.29, headY: 0.50 },
  mike: { homeX: 0.28, headY: 0.57 },
};

let currentLang = 'kanji';
try {
  const savedLang = localStorage.getItem(LANG_KEY);
  if (savedLang && I18N[savedLang]) currentLang = savedLang;
} catch {
  // Ignore storage errors
}

function t() {
  return I18N[currentLang] || I18N.kanji;
}

function catName(key) {
  return key === 'kuro' ? t().nameKuro : t().nameMike;
}

const defaultStats = () => ({
  kuro: { hunger: 76, water: 74, mood: 82, energy: 86, toilet: 28 },
  mike: { hunger: 72, water: 78, mood: 84, energy: 88, toilet: 24 },
});

function loadStats() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaultStats();
    const parsed = JSON.parse(raw);
    return { ...defaultStats(), ...parsed };
  } catch {
    return defaultStats();
  }
}

function saveStats() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(stats));
  } catch {
    // Ignore storage quota errors in sandboxed contexts
  }
}

const stats = loadStats();
let selectedTarget = 'both'; // 'both' | 'kuro' | 'mike'
let currentStyle = 'plush';  // Default: ふわふわ調!
let sceneMode = 'home';      // 'home' | 'sleep' | 'walk' | 'toilet'
let activeMenu = null;       // null | 'food' | 'call' | 'pet'
let petMode = false;
let petTimer = 0;
let callTimer = 0;
let callCats = [];
let feedTimer = 0;
let feedType = null;
let toiletCat = null;
let toiletStage = 0;
let toiletTimer = 0;
let digSfxTimer = 0;
let zzzTimer = 0;
let toastTimeout = null;
let camGoal = null;

// ---- Load Embedded GLB Models (100% Offline Single-HTML!) ----
const loader = new GLTFLoader();
const gradientMap = createToonGradientMap();
const cats = {};
const shaderControllers = [];

function parseCatGlb(key, b64, posX) {
  return new Promise((resolve, reject) => {
    const buf = base64ToArrayBuffer(b64);
    loader.parse(
      buf,
      '',
      (gltf) => {
        const root = gltf.scene;
        root.position.set(posX, 0, 0);
        root.userData.catKey = key;
        root.traverse((o) => { o.userData.catKey = key; });
        scene.add(root);

        const ctrl = setupCatMaterials(root, gradientMap, currentStyle);
        shaderControllers.push(ctrl);

        const mixer = new THREE.AnimationMixer(root);
        const actions = {};
        for (const clip of gltf.animations) {
          actions[clip.name] = mixer.clipAction(clip);
        }

        cats[key] = {
          key,
          root,
          mixer,
          actions,
          activeAction: null,
          activeName: '',
          clipNames: Object.keys(actions),
        };
        resolve(cats[key]);
      },
      reject,
    );
  });
}

function playCatClip(catKey, clipName, loopOnce = false) {
  const cat = cats[catKey];
  if (!cat) return;
  const matchKey = cat.clipNames.find((n) => n === clipName) || cat.clipNames.find((n) => n.includes(clipName));
  if (!matchKey) return;
  const next = cat.actions[matchKey];
  if (cat.activeAction && cat.activeAction !== next) {
    cat.activeAction.fadeOut(0.22);
  }
  next.reset();
  next.setEffectiveTimeScale(1);
  next.setEffectiveWeight(1);
  next.setLoop(loopOnce ? THREE.LoopOnce : THREE.LoopRepeat, loopOnce ? 1 : Infinity);
  next.clampWhenFinished = loopOnce;
  next.fadeIn(0.22).play();
  cat.activeAction = next;
  cat.activeName = clipName;
}

function targetKeys() {
  return selectedTarget === 'both' ? ['kuro', 'mike'] : [selectedTarget];
}

// ---- UI Helpers ----
const toastEl = document.getElementById('toast');
const walkHintEl = document.getElementById('walk-hint');
const toiletAlertEl = document.getElementById('toilet-alert');
const bubbleKuro = document.getElementById('bubble-kuro');
const bubbleMike = document.getElementById('bubble-mike');
const subTray = document.getElementById('sub-tray');
const btnSleep = document.getElementById('btn-sleep');
const btnWalk = document.getElementById('btn-walk');
const LOW_THRESHOLD = 35;

function isCatLow(k) {
  const s = stats[k];
  return s.hunger < LOW_THRESHOLD || s.water < LOW_THRESHOLD || s.mood < LOW_THRESHOLD || s.energy < LOW_THRESHOLD;
}

function syncIdleExpressions() {
  if (sceneMode !== 'home' || callTimer > 0 || feedTimer > 0) return;
  ['kuro', 'mike'].forEach((k) => {
    const c = cats[k];
    if (!c || c.activeName === 'happy_pet') return;
    const desired = isCatLow(k) ? 'idle_sad' : 'idle_sit';
    if (c.activeName !== desired) {
      playCatClip(k, desired, false);
    }
  });
}

function showToast(msg, ms = 2400) {
  toastEl.textContent = msg;
  toastEl.classList.remove('hidden');
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => toastEl.classList.add('hidden'), ms);
}

function clampStat(v) {
  return Math.max(0, Math.min(100, v));
}

function updateStatsUI() {
  const keys = targetKeys();
  const avg = (k) => keys.reduce((s, ck) => s + stats[ck][k], 0) / keys.length;
  document.getElementById('bar-hunger').style.width = `${clampStat(avg('hunger'))}%`;
  document.getElementById('bar-water').style.width = `${clampStat(avg('water'))}%`;
  document.getElementById('bar-mood').style.width = `${clampStat(avg('mood'))}%`;
  document.getElementById('bar-energy').style.width = `${clampStat(avg('energy'))}%`;

  const hungerLow = keys.some((ck) => stats[ck].hunger < LOW_THRESHOLD);
  const waterLow = keys.some((ck) => stats[ck].water < LOW_THRESHOLD);
  const moodLow = keys.some((ck) => stats[ck].mood < LOW_THRESHOLD);
  const energyLow = keys.some((ck) => stats[ck].energy < LOW_THRESHOLD);

  document.getElementById('item-hunger').classList.toggle('low', hungerLow);
  document.getElementById('item-water').classList.toggle('low', waterLow);
  document.getElementById('item-mood').classList.toggle('low', moodLow);
  document.getElementById('item-energy').classList.toggle('low', energyLow);

  document.querySelector('.dock-btn[data-menu="food"]').classList.toggle('alert-pulse', hungerLow || waterLow);
  document.querySelector('.dock-btn[data-menu="pet"]').classList.toggle('alert-pulse', moodLow);
  document.querySelector('.dock-btn[data-menu="call"]').classList.toggle('alert-pulse', moodLow);
  btnSleep.classList.toggle('alert-pulse', energyLow && sceneMode !== 'sleep');

  const fishBtn = subTray.querySelector('[data-food="fish"]');
  const waterBtn = subTray.querySelector('[data-food="water"]');
  if (fishBtn) fishBtn.classList.toggle('alert-pulse', hungerLow);
  if (waterBtn) waterBtn.classList.toggle('alert-pulse', waterLow);

  const urgentCat = stats.kuro.toilet >= 90 ? 'kuro' : (stats.mike.toilet >= 90 ? 'mike' : null);
  if (urgentCat && sceneMode === 'home') {
    toiletAlertEl.textContent = t().toiletAlert(catName(urgentCat));
    toiletAlertEl.classList.remove('hidden');
  } else {
    toiletAlertEl.classList.add('hidden');
  }
}

function updateDockLabels() {
  const tr = t();
  document.querySelector('.dock-btn[data-menu="food"]').innerHTML = `<span class="ico">🍽️</span><span>${tr.dockFood}</span>`;
  document.querySelector('.dock-btn[data-menu="call"]').innerHTML = `<span class="ico">📣</span><span>${tr.dockCall}</span>`;
  document.querySelector('.dock-btn[data-menu="pet"]').innerHTML = `<span class="ico">✋</span><span>${tr.dockPet}</span>`;
  btnSleep.innerHTML = sceneMode === 'sleep'
    ? `<span class="ico">☀️</span><span>${tr.dockWake}</span>`
    : `<span class="ico">🌙</span><span>${tr.dockSleep}</span>`;
  btnWalk.innerHTML = sceneMode === 'walk'
    ? `<span class="ico">🏠</span><span>${tr.dockHome}</span>`
    : `<span class="ico">🌳</span><span>${tr.dockWalk}</span>`;
  document.getElementById('btn-toilet').innerHTML = `<span class="ico">🏡</span><span>${tr.dockToilet}</span>`;
}

function applyLanguage() {
  const tr = t();
  document.documentElement.lang = currentLang === 'en' ? 'en' : 'ja';
  document.title = tr.title;
  document.getElementById('app-title').textContent = tr.title;
  document.getElementById('lang-toggle').textContent = tr.langBtn;
  document.getElementById('bgm-toggle').textContent = isBgmMuted() ? tr.bgmOff : tr.bgmOn;
  document.getElementById('sound-toggle').textContent = isMuted() ? tr.soundOff : tr.soundOn;
  document.getElementById('style-toggle').textContent = currentStyle === 'plush' ? tr.stylePlush : tr.styleAnime;
  document.getElementById('tab-both').textContent = tr.targetBoth;
  document.getElementById('tab-kuro').textContent = tr.nameKuro;
  document.getElementById('tab-mike').textContent = tr.nameMike;
  document.getElementById('lbl-hunger').textContent = tr.statHunger;
  document.getElementById('lbl-water').textContent = tr.statWater;
  document.getElementById('lbl-mood').textContent = tr.statMood;
  document.getElementById('lbl-energy').textContent = tr.statEnergy;
  walkHintEl.textContent = tr.walkHint;
  env.setSignText(tr.signLine1, tr.signLine2);
  updateDockLabels();
  updateStatsUI();
  if (activeMenu) {
    const prev = activeMenu;
    activeMenu = null;
    openMenu(prev);
  }
}

function focusCamera(pos, target) {
  const s = distScale();
  camGoal = {
    pos: new THREE.Vector3(pos[0] * (s > 1 ? 0.65 : 1), pos[1], pos[2] * s),
    target: new THREE.Vector3(...target),
  };
}

function resetHomeCamera() {
  if (selectedTarget === 'kuro') {
    focusCamera([-0.34, 0.36, 1.24], [-0.29, 0.26, 0]);
  } else if (selectedTarget === 'mike') {
    focusCamera([0.32, 0.39, 1.34], [0.28, 0.29, 0]);
  } else {
    focusCamera([0, 0.44, 1.98], [0, 0.28, 0]);
  }
}

function applyLightingMode(mode) {
  document.body.classList.toggle('night', mode === 'sleep');
  document.body.classList.toggle('outdoor', mode === 'walk' || mode === 'toilet');
  if (mode === 'sleep') {
    // Cozy balanced 360° nighttime lighting (soft night mood, bright enough to clearly see room & cats!)
    hemi.color.setHex(0x8899cc);
    hemi.groundColor.setHex(0x524866);
    hemi.intensity = 0.88;
    keyLight.color.setHex(0xc8d8ff);
    keyLight.intensity = 0.62;
    fillLight.intensity = 0.44;
    rimLight.intensity = 0.56;
    renderer.toneMappingExposure = 0.98;
  } else if (mode === 'walk' || mode === 'toilet') {
    hemi.color.setHex(0xd6f2ff);
    hemi.groundColor.setHex(0x9bd175);
    hemi.intensity = 1.45;
    keyLight.color.setHex(0xfff9e6);
    keyLight.intensity = 1.75;
    fillLight.intensity = 0.72;
    rimLight.intensity = 0.82;
    renderer.toneMappingExposure = 1.08;
  } else {
    hemi.color.setHex(0xfff9f0);
    hemi.groundColor.setHex(0xe8cfb8);
    hemi.intensity = 1.25;
    keyLight.color.setHex(0xfff4e2);
    keyLight.intensity = 1.6;
    fillLight.intensity = 0.65;
    rimLight.intensity = 0.92;
    renderer.toneMappingExposure = 1.08;
  }
  // Dreamy soft sky fog in お散歩 so distant trees & houses fade smoothly (no sudden pop-out!)
  scene.fog = mode === 'walk' ? new THREE.Fog(0xdff4ff, 6.2, 15.2) : null;
}

function isWalkPaused() {
  return sceneMode === 'walk' && (callTimer > 0 || petTimer > 0 || isDraggingPet);
}

function setSceneMode(mode) {
  sceneMode = mode;
  petMode = false;
  petTimer = 0;
  isDraggingPet = false;
  controls.enabled = true;
  feedTimer = 0;
  env.setFoodProps(null, []);
  env.setMode(mode, mode === 'sleep');
  applyLightingMode(mode);
  setBgmMode(mode === 'walk' ? 'walk' : (mode === 'sleep' ? 'sleep' : 'home'));

  // Restore home positions
  if (cats.kuro) {
    cats.kuro.root.visible = true;
    cats.kuro.root.position.set(CAT_META.kuro.homeX, 0, 0);
    cats.kuro.root.rotation.y = 0;
  }
  if (cats.mike) {
    cats.mike.root.visible = true;
    cats.mike.root.position.set(CAT_META.mike.homeX, 0, 0);
    cats.mike.root.rotation.y = 0;
  }

  updateDockLabels();

  document.querySelectorAll('.dock-btn').forEach((b) => b.classList.remove('active'));
  if (mode === 'sleep') btnSleep.classList.add('active');
  if (mode === 'walk') btnWalk.classList.add('active');
  if (mode === 'toilet') document.getElementById('btn-toilet').classList.add('active');

  if (mode !== 'home') {
    hideBubbles();
    callTimer = 0;
  }
  walkHintEl.classList.toggle('hidden', mode !== 'walk');
  updateStatsUI();
}

function hideBubbles() {
  bubbleKuro.classList.add('hidden');
  bubbleMike.classList.add('hidden');
}

function closeSubTray() {
  activeMenu = null;
  subTray.classList.add('hidden');
  subTray.innerHTML = '';
  if (!petMode && sceneMode === 'home') {
    document.querySelectorAll('.dock-btn').forEach((b) => b.classList.remove('active'));
  }
}

// ---- Core Care Actions ----
function callCatByName(target) {
  unlockAudio();
  if (sceneMode === 'sleep') wakeUp();
  if (sceneMode === 'toilet') return;

  const keys = target === 'both' ? ['kuro', 'mike'] : [target];
  callCats = keys;
  callTimer = 2.0;

  keys.forEach((k, idx) => {
    stats[k].mood = clampStat(stats[k].mood + 10);
    playCatClip(k, 'show_paw_meow', false);
    setTimeout(() => {
      playMeow(k === 'kuro');
      playBell();
    }, idx * 140);
    const origin = new THREE.Vector3(cats[k].root.position.x, CAT_META[k].headY, 0.1);
    env.spawnBurst('sparkle', origin, 6);
  });
  if (sceneMode === 'walk') {
    ['kuro', 'mike'].forEach((ck) => {
      if (!keys.includes(ck) && cats[ck] && cats[ck].activeName === 'walk') {
        playCatClip(ck, 'idle_sit', false);
      }
    });
  }

  if (keys.length === 1) {
    const k = keys[0];
    showToast(t().toastCallOne(catName(k)));
    focusCamera([cats[k].root.position.x, 0.36, 1.18], [cats[k].root.position.x, 0.29, 0.04]);
  } else {
    showToast(t().toastCallBoth);
    focusCamera([0, 0.42, 1.88], [0, 0.29, 0.04]);
  }

  saveStats();
  updateStatsUI();
}

function giveFood(type) {
  unlockAudio();
  if (sceneMode !== 'home') setSceneMode('home');
  closeSubTray();

  const keys = targetKeys();
  const propX = keys.length === 1 ? cats[keys[0]].root.position.x : 0;
  env.setFoodProps(type, keys);
  feedType = type;
  feedTimer = 2.8;

  if (type === 'fish') {
    playEat();
    showToast(keys.length === 1 ? t().toastFishOne(catName(keys[0])) : t().toastFishBoth);
  } else if (type === 'water') {
    playDrink();
    showToast(keys.length === 1 ? t().toastWaterOne(catName(keys[0])) : t().toastWaterBoth);
  } else {
    playEat();
    playBell();
    showToast(keys.length === 1 ? t().toastChuruOne(catName(keys[0])) : t().toastChuruBoth);
  }

  let autoToilet = null;
  keys.forEach((k) => {
    if (type === 'fish') {
      stats[k].hunger = clampStat(stats[k].hunger + 26);
      stats[k].mood = clampStat(stats[k].mood + 10);
      stats[k].toilet = clampStat(stats[k].toilet + 34);
    } else if (type === 'water') {
      stats[k].water = clampStat(stats[k].water + 30);
      stats[k].toilet = clampStat(stats[k].toilet + 28);
    } else {
      stats[k].hunger = clampStat(stats[k].hunger + 14);
      stats[k].mood = clampStat(stats[k].mood + 26);
      stats[k].toilet = clampStat(stats[k].toilet + 22);
    }
    playCatClip(k, 'eat', false);
    env.spawnBurst(type === 'water' ? 'water' : (type === 'churu' ? 'heart' : 'food'), new THREE.Vector3(cats[k].root.position.x, 0.24, 0.26), 8);
    if (stats[k].toilet >= 100 && !autoToilet) autoToilet = k;
  });

  focusCamera([propX, 0.42, 1.38], [propX, 0.20, 0.10]);
  saveStats();
  updateStatsUI();

  if (autoToilet) {
    setTimeout(() => {
      if (sceneMode === 'home') startGardenToilet(autoToilet);
    }, 3100);
  }
}

function petCat(k) {
  unlockAudio();
  if (sceneMode === 'sleep') wakeUp();
  if (sceneMode === 'toilet') return;

  stats[k].mood = clampStat(stats[k].mood + 8);
  petTimer = 1.8;
  if (cats[k] && cats[k].activeName !== 'happy_pet') {
    playCatClip(k, 'happy_pet', false);
  }
  if (sceneMode === 'walk') {
    const other = k === 'kuro' ? 'mike' : 'kuro';
    if (cats[other] && cats[other].activeName === 'walk') {
      playCatClip(other, 'idle_sit', false);
    }
  }
  playPurr();
  env.spawnBurst('heart', new THREE.Vector3(cats[k].root.position.x, CAT_META[k].headY, 0.08), 5);
  showToast(t().toastPet(catName(k)), 1800);
  saveStats();
  updateStatsUI();
}

function goSleep() {
  unlockAudio();
  closeSubTray();
  setSceneMode('sleep');
  playLullaby();
  ['kuro', 'mike'].forEach((k) => {
    cats[k].root.position.y = -0.018; // Seat flat lying belly right onto cushion top (no floating gap!)
    playCatClip(k, 'sleep', false);
  });
  focusCamera([0, 0.44, 1.96], [0, 0.26, 0]);
  showToast(t().toastSleep, 2800);
}

function wakeUp() {
  setSceneMode('home');
  ['kuro', 'mike'].forEach((k) => {
    cats[k].root.position.y = 0;
    playCatClip(k, isCatLow(k) ? 'idle_sad' : 'idle_sit', false);
  });
  resetHomeCamera();
  playBell();
  showToast(t().toastWake, 2200);
}

function toggleWalk() {
  unlockAudio();
  closeSubTray();
  if (sceneMode === 'walk') {
    setSceneMode('home');
    ['kuro', 'mike'].forEach((k) => playCatClip(k, isCatLow(k) ? 'idle_sad' : 'idle_sit', false));
    resetHomeCamera();
    showToast(t().toastWalkHome, 2000);
    return;
  }
  setSceneMode('walk');
  ['kuro', 'mike'].forEach((k) => {
    cats[k].root.position.set(CAT_META[k].homeX, 0, 0);
    cats[k].root.rotation.y = 0; // Face straight down the scrolling walking lane (+Z)
    playCatClip(k, 'walk', false);
  });
  focusCamera([-1.08, 0.44, 1.48], [0, 0.22, -0.05]);
  playBell();
  showToast(t().toastWalkStart, 2800);
}

function startGardenToilet(forcedKey = null) {
  unlockAudio();
  closeSubTray();
  const key = forcedKey || (selectedTarget !== 'both' ? selectedTarget : (stats.kuro.toilet >= stats.mike.toilet ? 'kuro' : 'mike'));
  const other = key === 'kuro' ? 'mike' : 'kuro';

  setSceneMode('toilet');
  toiletCat = key;
  toiletStage = 1; // 1 = digging hole, 2 = doing business, 3 = burying mound, 4 = happy return
  toiletTimer = 0;
  digSfxTimer = 0;

  cats[key].root.visible = true;
  cats[key].root.position.set(0, 0, -0.02);
  cats[key].root.rotation.y = 0;
  cats[other].root.visible = false;

  env.setDigProgress(0.05, 0.01);
  playCatClip(key, 'dig_toilet', false);
  focusCamera([-0.82, 0.52, 1.62], [0.12, 0.20, 0.02]);
  showToast(t().toastToiletDig(catName(key)), 2600);
}

// ---- Sub-Tray Menus ----
function openMenu(menuName) {
  unlockAudio();
  if (menuName === 'sleep') {
    if (sceneMode === 'sleep') wakeUp(); else goSleep();
    return;
  }
  if (menuName === 'walk') {
    toggleWalk();
    return;
  }
  if (menuName === 'toilet') {
    startGardenToilet();
    return;
  }

  if (activeMenu === menuName) {
    closeSubTray();
    petMode = false;
    return;
  }

  closeSubTray();
  activeMenu = menuName;
  petMode = menuName === 'pet';
  document.querySelectorAll('.dock-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.menu === menuName);
  });

  if (menuName === 'food') {
    subTray.innerHTML = `
      <button class="sub-btn" data-food="fish" type="button">${t().subFish}</button>
      <button class="sub-btn" data-food="water" type="button">${t().subWater}</button>
      <button class="sub-btn pink" data-food="churu" type="button">${t().subChuru}</button>
    `;
    subTray.querySelectorAll('[data-food]').forEach((btn) => {
      btn.addEventListener('click', () => giveFood(btn.dataset.food));
    });
  } else if (menuName === 'call') {
    subTray.innerHTML = `
      <button class="sub-btn pink" data-call="kuro" type="button">${t().subCallKuro}</button>
      <button class="sub-btn pink" data-call="mike" type="button">${t().subCallMike}</button>
      <button class="sub-btn pink" data-call="both" type="button">${t().subCallBoth}</button>
    `;
    subTray.querySelectorAll('[data-call]').forEach((btn) => {
      btn.addEventListener('click', () => {
        callCatByName(btn.dataset.call);
      });
    });
  } else if (menuName === 'pet') {
    subTray.innerHTML = `
      <button class="sub-btn pink" data-pet="both" type="button">${t().subPetNow}</button>
    `;
    subTray.querySelector('[data-pet]').addEventListener('click', () => {
      targetKeys().forEach((k) => petCat(k));
    });
  }
  subTray.classList.remove('hidden');
  updateStatsUI();
}

// ---- Wire Controls ----
document.querySelectorAll('.dock-btn').forEach((btn) => {
  btn.addEventListener('click', () => openMenu(btn.dataset.menu));
});

document.querySelectorAll('.target-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.target-btn').forEach((b) => b.classList.remove('active'));
    btn.classList.add('active');
    selectedTarget = btn.dataset.target;
    updateStatsUI();
    if (sceneMode === 'home') resetHomeCamera();
  });
});

toiletAlertEl.addEventListener('click', () => {
  const urgentCat = stats.kuro.toilet >= 90 ? 'kuro' : 'mike';
  startGardenToilet(urgentCat);
});

const langBtn = document.getElementById('lang-toggle');
langBtn.addEventListener('click', () => {
  const idx = LANG_ORDER.indexOf(currentLang);
  currentLang = LANG_ORDER[(idx + 1) % LANG_ORDER.length];
  try { localStorage.setItem(LANG_KEY, currentLang); } catch { /* ignore */ }
  applyLanguage();
  playPop();
});

const styleBtn = document.getElementById('style-toggle');
styleBtn.addEventListener('click', () => {
  currentStyle = currentStyle === 'plush' ? 'anime' : 'plush';
  styleBtn.textContent = currentStyle === 'plush' ? t().stylePlush : t().styleAnime;
  shaderControllers.forEach((c) => c.setMode(currentStyle));
});

const bgmBtn = document.getElementById('bgm-toggle');
bgmBtn.addEventListener('click', () => {
  setBgmMuted(!isBgmMuted());
  bgmBtn.textContent = isBgmMuted() ? t().bgmOff : t().bgmOn;
});

const soundBtn = document.getElementById('sound-toggle');
soundBtn.addEventListener('click', () => {
  setMuted(!isMuted());
  soundBtn.textContent = isMuted() ? t().soundOff : t().soundOn;
  if (!isMuted()) playPop();
});

// ---- Direct Touch / Tap / Rub Raycasting ----
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let isDraggingPet = false;
let lastPetSfx = 0;
let downPos = { x: 0, y: 0 };

function getHit(clientX, clientY) {
  pointer.x = (clientX / window.innerWidth) * 2 - 1;
  pointer.y = -(clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);

  // Butterflies during walk
  if (sceneMode === 'walk') {
    const bfHits = raycaster.intersectObjects(env.butterflies, true);
    if (bfHits.length > 0) return { type: 'butterfly', obj: bfHits[0].object };
  }

  const roots = Object.values(cats).filter((c) => c.root.visible).map((c) => c.root);
  const hits = raycaster.intersectObjects(roots, true);
  if (hits.length > 0) {
    const ck = hits[0].object.userData.catKey;
    if (ck) return { type: 'cat', catKey: ck };
  }
  return null;
}

canvas.addEventListener('pointerdown', (e) => {
  unlockAudio();
  downPos = { x: e.clientX, y: e.clientY };
  if (petMode) {
    const hit = getHit(e.clientX, e.clientY);
    if (hit && hit.type === 'cat') {
      isDraggingPet = true;
      controls.enabled = false;
      petCat(hit.catKey);
      lastPetSfx = performance.now();
    }
  }
});

canvas.addEventListener('pointermove', (e) => {
  if (!isDraggingPet || !petMode) return;
  const now = performance.now();
  if (now - lastPetSfx < 380) return;
  const hit = getHit(e.clientX, e.clientY);
  if (hit && hit.type === 'cat') {
    petCat(hit.catKey);
    lastPetSfx = now;
  }
});

canvas.addEventListener('pointerup', (e) => {
  if (isDraggingPet) {
    isDraggingPet = false;
    controls.enabled = true;
    return;
  }
  const dist = Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y);
  if (dist > 10) return; // User orbited camera

  const hit = getHit(e.clientX, e.clientY);
  if (!hit) return;
  if (hit.type === 'butterfly') {
    playPop();
    env.spawnBurst('sparkle', hit.obj.getWorldPosition(new THREE.Vector3()), 10);
    ['kuro', 'mike'].forEach((k) => {
      stats[k].hunger = clampStat(stats[k].hunger + 4);
      stats[k].water = clampStat(stats[k].water + 4);
      stats[k].mood = clampStat(stats[k].mood + 6);
      stats[k].energy = clampStat(stats[k].energy + 4);
    });
    saveStats();
    showToast(t().toastButterfly, 1800);
    updateStatsUI();
  } else if (hit.type === 'cat') {
    if (petMode) petCat(hit.catKey);
    else callCatByName(hit.catKey);
  }
});

canvas.addEventListener('pointercancel', () => {
  isDraggingPet = false;
  controls.enabled = true;
});

controls.addEventListener('start', () => {
  camGoal = null;
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  if (sceneMode === 'home') resetHomeCamera();
});

// ---- Project Speech Bubbles ----
const tmpVec = new THREE.Vector3();
function placeBubble(el, worldPos, text) {
  if (text) el.textContent = text;
  tmpVec.copy(worldPos).project(camera);
  if (tmpVec.z > 1) return;
  el.style.left = `${(tmpVec.x * 0.5 + 0.5) * window.innerWidth}px`;
  el.style.top = `${(-tmpVec.y * 0.5 + 0.5) * window.innerHeight}px`;
}

// ---- Boot ----
applyLanguage();
// Start BGM immediately upon page load (with gesture fallback if browser autoplay policy suspends)
ensureBgmStarted();
attachAutoplayFallback();

Promise.all([
  parseCatGlb('kuro', KURO_GLB_B64, CAT_META.kuro.homeX),
  parseCatGlb('mike', MIKE_GLB_B64, CAT_META.mike.homeX),
])
  .then(() => {
    setSceneMode('home');
    ['kuro', 'mike'].forEach((k) => playCatClip(k, isCatLow(k) ? 'idle_sad' : 'idle_sit', false));
    updateStatsUI();
    document.getElementById('loading').classList.add('done');
  })
  .catch((err) => {
    console.error('Failed to load embedded cat models:', err);
    document.querySelector('#loading p').textContent = t().loadError;
  });

// ---- Gentle stat decay (keeps game cozy; sleep restores energy 4x faster!) ----
setInterval(() => {
  ['kuro', 'mike'].forEach((k) => {
    if (sceneMode === 'sleep') {
      stats[k].energy = clampStat(stats[k].energy + 11.2);
    } else if (sceneMode === 'walk') {
      stats[k].mood = clampStat(stats[k].mood + 1.4);
      stats[k].energy = clampStat(stats[k].energy - 0.8);
      stats[k].water = clampStat(stats[k].water - 0.7);
      stats[k].hunger = clampStat(stats[k].hunger - 0.5);
    } else {
      stats[k].hunger = clampStat(stats[k].hunger - 0.45);
      stats[k].water = clampStat(stats[k].water - 0.55);
      stats[k].mood = clampStat(stats[k].mood - 0.35);
      stats[k].energy = clampStat(stats[k].energy - 0.3);
    }
  });
  saveStats();
  updateStatsUI();
  syncIdleExpressions();
}, 2500);

// ---- Main Loop ----
const clock = new THREE.Clock();
let elapsed = 0;

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  elapsed += dt;

  Object.values(cats).forEach((c) => c.mixer.update(dt));
  env.updateParticles(dt);
  const walkingNow = sceneMode === 'walk' && !isWalkPaused();
  const walkT = cats.mike && cats.mike.activeAction ? cats.mike.activeAction.time : elapsed;
  env.updateOutdoor(elapsed, dt, walkingNow, walkT);

  // Call-name & paw-meow timer
  if (callTimer > 0) {
    callTimer -= dt;
    const sample = cats[callCats[0]];
    const clipT = sample && sample.activeAction ? sample.activeAction.time % 2.0 : 0;
    const show = clipT >= 0.25 && clipT <= 1.65;
    if (callCats.includes('kuro')) {
      bubbleKuro.classList.toggle('hidden', !show);
      if (show) placeBubble(bubbleKuro, new THREE.Vector3(cats.kuro.root.position.x, CAT_META.kuro.headY, 0), t().bubbleMeow);
    } else {
      bubbleKuro.classList.add('hidden');
    }
    if (callCats.includes('mike')) {
      bubbleMike.classList.toggle('hidden', !show);
      if (show) placeBubble(bubbleMike, new THREE.Vector3(cats.mike.root.position.x, CAT_META.mike.headY, 0), t().bubbleMeow);
    } else {
      bubbleMike.classList.add('hidden');
    }
    if (callTimer <= 0) {
      hideBubbles();
      if (sceneMode === 'home') {
        callCats.forEach((k) => playCatClip(k, isCatLow(k) ? 'idle_sad' : 'idle_sit', false));
      } else if (sceneMode === 'walk' && petTimer <= 0 && !isDraggingPet) {
        ['kuro', 'mike'].forEach((k) => playCatClip(k, 'walk', false));
        focusCamera([-1.08, 0.44, 1.48], [0, 0.22, -0.05]);
      }
    }
  }

  // Petting pause timer (smoothly resumes walk or returns to idle once petting finishes)
  if (petTimer > 0 && !isDraggingPet) {
    petTimer -= dt;
    if (petTimer <= 0 && callTimer <= 0) {
      if (sceneMode === 'walk') {
        ['kuro', 'mike'].forEach((k) => playCatClip(k, 'walk', false));
      } else if (sceneMode === 'home') {
        ['kuro', 'mike'].forEach((k) => playCatClip(k, isCatLow(k) ? 'idle_sad' : 'idle_sit', false));
      }
    }
  }

  // Feeding timer
  if (feedTimer > 0) {
    feedTimer -= dt;
    if (feedTimer <= 0) {
      env.setFoodProps(null, []);
      if (sceneMode === 'home') {
        ['kuro', 'mike'].forEach((k) => playCatClip(k, isCatLow(k) ? 'idle_sad' : 'idle_sit', false));
        resetHomeCamera();
      }
    }
  }

  // Sleep Zzz bubbles
  if (sceneMode === 'sleep') {
    zzzTimer += dt;
    const showZ = Math.sin(zzzTimer * 2.2) > -0.2;
    bubbleKuro.classList.toggle('hidden', !showZ);
    bubbleMike.classList.toggle('hidden', !showZ);
    if (showZ) {
      placeBubble(bubbleKuro, new THREE.Vector3(cats.kuro.root.position.x, CAT_META.kuro.headY - 0.02 + Math.sin(zzzTimer * 2) * 0.02, 0), t().bubbleSleep);
      placeBubble(bubbleMike, new THREE.Vector3(cats.mike.root.position.x, CAT_META.mike.headY - 0.02 + Math.cos(zzzTimer * 2) * 0.02, 0), t().bubbleSleep);
    }
  }

  // Neighbor's Garden Autonomous Toilet Sequence!
  if (sceneMode === 'toilet' && toiletCat && cats[toiletCat]) {
    toiletTimer += dt;
    digSfxTimer += dt;
    const k = toiletCat;
    if (toiletStage === 1) {
      // Digging hole in dirt
      const p = Math.min(1, toiletTimer / 2.2);
      env.setDigProgress(p, 0.01);
      if (digSfxTimer > 0.34) {
        digSfxTimer = 0;
        playDig();
        env.spawnBurst('dirt', new THREE.Vector3(0, 0.04, 0.24), 5);
      }
      if (toiletTimer >= 2.2) {
        toiletStage = 2;
        toiletTimer = 0;
        playCatClip(k, 'idle_sit', false);
        playMeow(k === 'kuro');
        showToast(t().toastToiletPush(catName(k)), 1800);
      }
    } else if (toiletStage === 2) {
      placeBubble(k === 'kuro' ? bubbleKuro : bubbleMike, new THREE.Vector3(0, CAT_META[k].headY, 0), t().bubbleToilet);
      (k === 'kuro' ? bubbleKuro : bubbleMike).classList.remove('hidden');
      if (toiletTimer >= 1.8) {
        toiletStage = 3;
        toiletTimer = 0;
        hideBubbles();
        playCatClip(k, 'dig_toilet', false);
        showToast(t().toastToiletBury, 2000);
      }
    } else if (toiletStage === 3) {
      const p = Math.min(1, toiletTimer / 1.9);
      env.setDigProgress(1 - p * 0.9, p);
      if (digSfxTimer > 0.34) {
        digSfxTimer = 0;
        playDig();
        env.spawnBurst('dirt', new THREE.Vector3(0, 0.05, 0.24), 4);
      }
      if (toiletTimer >= 1.9) {
        toiletStage = 4;
        toiletTimer = 0;
        stats[k].toilet = 0;
        stats[k].mood = clampStat(stats[k].mood + 16);
        saveStats();
        updateStatsUI();
        playCatClip(k, 'happy_pet', false);
        playMeow(k === 'kuro');
        env.spawnBurst('sparkle', new THREE.Vector3(0, CAT_META[k].headY, 0.1), 10);
        showToast(t().toastToiletDone(catName(k)), 1800);
      }
    } else if (toiletStage === 4 && toiletTimer >= 1.6) {
      toiletCat = null;
      setSceneMode('home');
      ['kuro', 'mike'].forEach((ck) => playCatClip(ck, isCatLow(ck) ? 'idle_sad' : 'idle_sit', false));
      resetHomeCamera();
    }
  }

  if (camGoal) {
    camera.position.lerp(camGoal.pos, 0.08);
    controls.target.lerp(camGoal.target, 0.08);
    if (camera.position.distanceTo(camGoal.pos) < 0.008) camGoal = null;
  }

  controls.update();
  renderer.render(scene, camera);
}

animate();
