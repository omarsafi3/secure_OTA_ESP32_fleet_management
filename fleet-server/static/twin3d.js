import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

/** Correspondance exacte avec firmware/main/hardware_ui.c (GPIO4=Rouge, GPIO5=Bleu, GPIO6=Vert) */
const LED_STATE_MAP = {
  healthy:        { r: false, b: false, g: true,  pwr: true,  label: 'Vert · Sain',          tone: 'ok' },
  booting:        { r: false, b: true,  g: false, pwr: true,  label: 'Bleu · Démarrage',     tone: 'info' },
  ota_progress:   { r: false, b: true,  g: true,  pwr: true,  label: 'Bleu+Vert · OTA',      tone: 'info' },
  security_alert: { r: true,  b: false, g: false, pwr: true,  label: 'Rouge · Rejet sécu',   tone: 'crit' },
  rollback:       { r: true,  b: true,  g: false, pwr: true,  label: 'Rouge+Bleu · Rollback',tone: 'crit' },
  off:            { r: false, b: false, g: false, pwr: false, label: 'Éteint · Hors ligne',  tone: 'muted' },
};

const LED_PALETTES = {
  r: { off: 0x3b0909, on: 0xff2b2b, glow: '#ff3b30' },
  b: { off: 0x091d42, on: 0x268cff, glow: '#0a84ff' },
  g: { off: 0x093518, on: 0x28eb62, glow: '#30d158' },
};

const STATION_SPACING = 3.55;
const CAD_SCALE = 0.05; // 1 unité scène = 20 mm (modèles STEP/KiCad en mm à l'échelle 1:1)

const stage = document.getElementById('twin3dStage');
if (stage) initTwin3D(stage);

function makeGlowTexture(hex) {
  const c = document.createElement('canvas');
  c.width = 64;
  c.height = 64;
  const ctx = c.getContext('2d');
  const grad = ctx.createRadialGradient(32, 32, 2, 32, 32, 31);
  grad.addColorStop(0, '#ffffff');
  grad.addColorStop(0.28, hex);
  grad.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeWire(points, colorHex, radius = 0.022) {
  const curve = new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)));
  const geom = new THREE.TubeGeometry(curve, 24, radius, 8, false);
  const mat = new THREE.MeshStandardMaterial({ color: colorHex, roughness: 0.55, metalness: 0.05 });
  const m = new THREE.Mesh(geom, mat);
  m.castShadow = true;
  return m;
}

function buildBreadboard() {
  const group = new THREE.Group();
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(2.25, 0.30, 4.45),
    new THREE.MeshStandardMaterial({ color: 0xf0f1f4, roughness: 0.42, metalness: 0.03 }),
  );
  body.position.set(0, 0.23, 0.26);
  body.castShadow = true;
  body.receiveShadow = true;
  group.add(body);

  // Rainure centrale & rails +/-
  const groove = new THREE.Mesh(
    new THREE.BoxGeometry(0.18, 0.02, 4.25),
    new THREE.MeshStandardMaterial({ color: 0xd9dce2, roughness: 0.7 }),
  );
  groove.position.set(0, 0.382, 0.26);
  group.add(groove);

  for (const [x, col] of [[-0.98, 0xd72638], [-0.88, 0x1d6fe8], [0.88, 0xd72638], [0.98, 0x1d6fe8]]) {
    const rail = new THREE.Mesh(
      new THREE.BoxGeometry(0.028, 0.006, 4.15),
      new THREE.MeshBasicMaterial({ color: col }),
    );
    rail.position.set(x, 0.382, 0.26);
    group.add(rail);
  }

  // Picots de connexion (InstancedMesh léger)
  const cols = [-0.62, -0.50, -0.38, -0.26, -0.14, 0.14, 0.26, 0.38, 0.50, 0.62];
  const rows = 28;
  const holeGeom = new THREE.BoxGeometry(0.05, 0.008, 0.05);
  const holeMat = new THREE.MeshBasicMaterial({ color: 0x262930 });
  const holes = new THREE.InstancedMesh(holeGeom, holeMat, cols.length * rows);
  const dummy = new THREE.Object3D();
  let idx = 0;
  for (let r = 0; r < rows; r++) {
    const z = -1.72 + r * 0.145;
    for (const x of cols) {
      dummy.position.set(x, 0.381, z);
      dummy.updateMatrix();
      holes.setMatrixAt(idx++, dummy.matrix);
    }
  }
  holes.instanceMatrix.needsUpdate = true;
  group.add(holes);
  return group;
}

function buildUsbCable() {
  const g = new THREE.Group();
  const dark = new THREE.MeshStandardMaterial({ color: 0x1c1e24, roughness: 0.6, metalness: 0.15 });
  const metal = new THREE.MeshStandardMaterial({ color: 0xcfd5dc, roughness: 0.25, metalness: 0.9 });
  const plug = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.16, 0.56), dark);
  plug.position.set(-0.22, 0.60, -1.70);
  plug.castShadow = true;
  const collar = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.11, 0.18), metal);
  collar.position.set(-0.22, 0.60, -1.42);
  g.add(plug, collar);
  g.add(makeWire([[-0.22, 0.60, -1.96], [-0.24, 0.54, -2.30], [-0.18, 0.16, -2.65], [-0.10, 0.06, -3.10]], 0x1e2128, 0.048));
  return g;
}

function buildResistor(x, z0, z1) {
  const g = new THREE.Group();
  const leadMat = new THREE.MeshStandardMaterial({ color: 0xbcc2ca, metalness: 0.85, roughness: 0.25 });
  const body = new THREE.Mesh(
    new THREE.CylinderGeometry(0.055, 0.055, 0.22, 12),
    new THREE.MeshStandardMaterial({ color: 0xc9a87c, roughness: 0.55 }),
  );
  body.rotation.x = Math.PI / 2;
  body.position.set(x, 0.44, (z0 + z1) / 2);
  g.add(body);
  g.add(makeWire([[x, 0.37, z0], [x, 0.44, z0], [x, 0.44, z1], [x, 0.37, z1]], 0xb8bec6, 0.013));
  return g;
}

async function initTwin3D(container) {
  const overlayLayer = document.getElementById('twin3dLabels');
  const statusBanner = document.getElementById('twin3dLoading');
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  } catch {
    if (statusBanner) statusBanner.textContent = 'WebGL indisponible dans ce navigateur.';
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  container.prepend(renderer.domElement);

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.65;

  const BENCH_POS = [0, 5.1, 8.3];
  const BENCH_TARGET = [0, 0.36, 0.56];
  const camera = new THREE.PerspectiveCamera(36, 16 / 9, 0.1, 80);
  camera.position.set(...BENCH_POS);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(...BENCH_TARGET);
  controls.update();
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.minDistance = 2.6;
  controls.maxDistance = 18.0;
  controls.maxPolarAngle = Math.PI * 0.47;

  const hemi = new THREE.HemisphereLight(0xf6f9ff, 0x3a404c, 0.75);
  scene.add(hemi);
  const key = new THREE.DirectionalLight(0xffffff, 1.35);
  key.position.set(4.5, 9.0, 5.5);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.near = 1;
  key.shadow.camera.far = 25;
  key.shadow.camera.left = -8;
  key.shadow.camera.right = 8;
  key.shadow.camera.top = 6;
  key.shadow.camera.bottom = -6;
  key.shadow.bias = -0.0005;
  scene.add(key);

  // Plan de travail ESD sous les cartes
  const deskMat = new THREE.MeshStandardMaterial({ color: 0x1d232b, roughness: 0.72, metalness: 0.08 });
  const desk = new THREE.Mesh(new THREE.BoxGeometry(16, 0.16, 8.2), deskMat);
  desk.position.set(0, -0.08, 0.1);
  desk.receiveShadow = true;
  scene.add(desk);

  const gridMat = new THREE.GridHelper(16, 32, 0x8d99a8, 0x9aa5b4);
  gridMat.position.set(0, 0.002, 0.1);
  gridMat.material.transparent = true;
  gridMat.material.opacity = 0.22;
  scene.add(gridMat);

  function syncTheme() {
    const dark = document.documentElement.getAttribute('data-theme') === 'dark';
    scene.background = new THREE.Color(dark ? 0x101319 : 0xe9edf3);
    deskMat.color.setHex(dark ? 0x171c23 : 0xdde3ec);
    gridMat.material.opacity = dark ? 0.16 : 0.24;
    key.intensity = dark ? 1.1 : 1.45;
    scene.environmentIntensity = dark ? 0.52 : 0.75;
  }
  syncTheme();
  new MutationObserver(syncTheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

  // Charger les vrais modèles CAD GLB (YD-ESP32-S3 + KiCad 5mm LED)
  const loader = new GLTFLoader();
  let boardTemplate, ledTemplate;
  try {
    const [boardGltf, ledGltf] = await Promise.all([
      loader.loadAsync('/assets/yd-esp32-s3.glb'),
      loader.loadAsync('/assets/led-5mm.glb'),
    ]);
    boardTemplate = boardGltf.scene;
    ledTemplate = ledGltf.scene;
    if (statusBanner) statusBanner.classList.add('hidden');
  } catch (err) {
    console.error('Erreur chargement GLB 3D:', err);
    if (statusBanner) statusBanner.textContent = 'Erreur chargement modèles 3D CAD.';
    return;
  }

  const glowTextures = {
    r: makeGlowTexture(LED_PALETTES.r.glow),
    b: makeGlowTexture(LED_PALETTES.b.glow),
    g: makeGlowTexture(LED_PALETTES.g.glow),
  };

  const stations = new Map();
  const rootGroup = new THREE.Group();
  scene.add(rootGroup);

  function createStation(deviceId, index, total) {
    const station = new THREE.Group();
    const xOffset = (index - (total - 1) / 2) * STATION_SPACING;
    station.position.set(xOffset, 0, 0);
    station.userData.deviceId = deviceId;

    // Socle ESD + Breadboard 400 pts
    const tray = new THREE.Mesh(
      new THREE.BoxGeometry(2.75, 0.08, 5.15),
      new THREE.MeshStandardMaterial({ color: 0x272d37, roughness: 0.5, metalness: 0.25 }),
    );
    tray.position.set(0, 0.04, 0.26);
    tray.castShadow = true;
    tray.receiveShadow = true;
    station.add(tray);
    station.add(buildBreadboard());
    station.add(buildUsbCable());

    // Carte réelle YD-ESP32-S3 N8R2 (USB-C vers l'arrière -Z, antenne vers l'avant +Z)
    const board = boardTemplate.clone(true);
    board.scale.setScalar(CAD_SCALE);
    board.rotation.y = Math.PI / 2;
    board.position.set(0, 0.52, -0.05);
    let pwrMat = null;
    board.traverse((obj) => {
      if (!obj.isMesh) return;
      obj.castShadow = true;
      obj.receiveShadow = true;
      obj.userData.deviceId = deviceId;
      if (obj.material) {
        obj.material = obj.material.clone();
        if (obj.material.name === '#FD1400') {
          pwrMat = obj.material;
          pwrMat.emissive = new THREE.Color(0xff2b1f);
          pwrMat.emissiveIntensity = 0;
        }
      }
    });
    station.add(board);

    // 3 LEDs discrètes 5mm KiCad sur la partie avant du breadboard : Rouge (IO4), Bleu (IO5), Vert (IO6)
    const leds = {};
    const ledX = { r: -0.58, b: 0.0, g: 0.58 };
    const wireOffsets = { r: -0.62, b: -0.46, g: 0.62 };
    const ledPinsZ = 1.98;
    const headerY = 0.53;
    const headerPinZ = { r: 0.80, b: 0.67, g: 0.54 };

    for (const ch of ['r', 'b', 'g']) {
      const pal = LED_PALETTES[ch];
      const ledRoot = ledTemplate.clone(true);
      ledRoot.scale.setScalar(CAD_SCALE);
      // Centrer l'optique de la LED KiCad (centre du dôme à X=+1.27 mm)
      ledRoot.position.set(ledX[ch] - 0.0635, 0.32, ledPinsZ);
      let domeMat = null;
      ledRoot.traverse((obj) => {
        if (!obj.isMesh) return;
        obj.castShadow = true;
        obj.userData.deviceId = deviceId;
        if (obj.material) {
          obj.material = obj.material.clone();
          if (obj.material.name === '#720301') {
            domeMat = obj.material;
            domeMat.color.setHex(pal.off);
            domeMat.emissive = new THREE.Color(pal.on);
            domeMat.emissiveIntensity = 0;
            domeMat.roughness = 0.22;
            domeMat.metalness = 0.02;
            domeMat.transparent = true;
            domeMat.opacity = 0.88;
          }
        }
      });
      station.add(ledRoot);

      const glow = new THREE.Sprite(
        new THREE.SpriteMaterial({
          map: glowTextures[ch],
          color: pal.on,
          transparent: true,
          opacity: 0,
          blending: THREE.AdditiveBlending,
          depthWrite: false,
        }),
      );
      glow.position.set(ledX[ch], 0.72, ledPinsZ);
      glow.scale.set(0.75, 0.75, 0.75);
      station.add(glow);

      const light = new THREE.PointLight(pal.on, 0, 2.1, 2.0);
      light.position.set(ledX[ch], 0.84, ledPinsZ);
      station.add(light);

      // Résistance 1/4W + fil Dupont coloré depuis le rail header GPIO4/5/6
      station.add(buildResistor(ledX[ch], 1.72, 1.94));
      const wireColor = ch === 'r' ? 0xe03131 : ch === 'b' ? 0x1971c2 : 0x2f9e44;
      station.add(makeWire([
        [0.64, headerY, headerPinZ[ch]],
        [0.82, 0.62, headerPinZ[ch] + 0.15],
        [wireOffsets[ch] > 0 ? 0.78 : -0.78, 0.56, 1.48],
        [ledX[ch], 0.39, 1.72],
      ], wireColor, 0.019));

      leds[ch] = { domeMat, glow, light, palette: pal };
    }

    // Fil noir GND commun vers le rail négatif
    station.add(makeWire([[0.64, headerY, -0.78], [0.92, 0.54, 0.45], [0.94, 0.39, 1.98]], 0x1e2024, 0.019));

    // Étiquette HTML projetée en temps réel sous la carte
    const badge = document.createElement('button');
    badge.type = 'button';
    badge.className = 'twin-badge';
    badge.innerHTML = `<span class="twin-id"></span><span class="twin-meta"></span><span class="twin-led-pill"></span>`;
    badge.addEventListener('click', () => window.openDeviceInspector?.(deviceId));
    overlayLayer?.appendChild(badge);

    rootGroup.add(station);
    return { station, pwrMat, leds, badge, anchor: new THREE.Vector3(0, 0.14, 2.52) };
  }

  function applyDevices(devices) {
    // Aligner la disposition 3D avec le banc physique réel (esp32s3-ce12ec à gauche)
    const ordered = [...devices].sort((a, b) => b.device_id.localeCompare(a.device_id));
    const ids = ordered.map((d) => d.device_id);
    for (const [id, st] of stations) {
      if (!ids.includes(id)) {
        rootGroup.remove(st.station);
        st.badge.remove();
        stations.delete(id);
      }
    }

    ordered.forEach((d, i) => {
      let st = stations.get(d.device_id);
      if (!st) {
        st = createStation(d.device_id, i, ordered.length);
        stations.set(d.device_id, st);
      }
      const xOffset = (i - (ordered.length - 1) / 2) * STATION_SPACING;
      st.station.position.x = xOffset;

      const ledKey = LED_STATE_MAP[d.led_state] ? d.led_state : (d.status === 'online' ? 'healthy' : 'off');
      const spec = LED_STATE_MAP[ledKey];

      if (st.pwrMat) {
        st.pwrMat.emissiveIntensity = spec.pwr ? 2.4 : 0.0;
      }

      for (const ch of ['r', 'b', 'g']) {
        const on = spec[ch];
        const l = st.leds[ch];
        if (l.domeMat) {
          l.domeMat.color.setHex(on ? l.palette.on : l.palette.off);
          l.domeMat.emissiveIntensity = on ? 3.2 : 0.0;
          l.domeMat.opacity = on ? 0.98 : 0.85;
        }
        l.glow.material.opacity = on ? 0.82 : 0.0;
        l.light.intensity = on ? 1.6 : 0.0;
      }
      st.blinkingRed = ledKey === 'security_alert';

      st.badge.querySelector('.twin-id').textContent = `${d.device_id}${d.is_canary ? ' · CANARY' : ''}`;
      st.badge.querySelector('.twin-meta').textContent = `v${d.version} · ${d.partition} · ${d.temp_c.toFixed(1)}°C`;
      const pill = st.badge.querySelector('.twin-led-pill');
      pill.className = `twin-led-pill tone-${spec.tone}`;
      pill.textContent = spec.label;
    });
  }

  window.addEventListener('fleet:update', (ev) => applyDevices(ev.detail || []));
  if (Array.isArray(window.__latestFleetDevices)) applyDevices(window.__latestFleetDevices);

  // Présets caméra + raycasting clic 3D
  let camAnim = null;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function moveCamera(pos, tgt) {
    if (reducedMotion) {
      camera.position.set(...pos);
      controls.target.set(...tgt);
      controls.update();
      return;
    }
    camAnim = {
      t0: performance.now(),
      p0: camera.position.clone(),
      p1: new THREE.Vector3(...pos),
      t0v: controls.target.clone(),
      t1v: new THREE.Vector3(...tgt),
    };
  }

  controls.addEventListener('start', () => { camAnim = null; });
  document.querySelectorAll('[data-cam-preset]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const p = btn.dataset.camPreset;
      if (p === 'bench') moveCamera(BENCH_POS, BENCH_TARGET);
      else if (p === 'leds') moveCamera([0, 3.8, 3.8], [0, 0.42, 1.48]);
      else if (p === 'canary') {
        const first = Array.from(stations.values())[0];
        const x = first ? first.station.position.x : 0;
        moveCamera([x + 1.1, 2.8, 4.2], [x, 0.45, 0.65]);
      }
    });
  });

  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let downPt = null;
  renderer.domElement.addEventListener('pointerdown', (e) => { downPt = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!downPt || Math.hypot(e.clientX - downPt[0], e.clientY - downPt[1]) > 5) return;
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(rootGroup.children, true);
    const hit = hits.find((h) => h.object?.userData?.deviceId);
    if (hit) window.openDeviceInspector?.(hit.object.userData.deviceId);
  });

  const ro = new ResizeObserver(() => {
    const w = container.clientWidth || 640;
    const h = container.clientHeight || 390;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
  });
  ro.observe(container);

  const projVec = new THREE.Vector3();
  function animate(now) {
    requestAnimationFrame(animate);
    if (camAnim) {
      const u = Math.min(1, (now - camAnim.t0) / 420);
      const ease = 1 - Math.pow(1 - u, 3);
      camera.position.lerpVectors(camAnim.p0, camAnim.p1, ease);
      controls.target.lerpVectors(camAnim.t0v, camAnim.t1v, ease);
      if (u >= 1) camAnim = null;
    }
    controls.update();
    renderer.render(scene, camera);

    const w = container.clientWidth;
    const h = container.clientHeight;
    const blinkOn = Math.floor(now / 250) % 2 === 0;
    for (const st of stations.values()) {
      if (st.blinkingRed && !reducedMotion) {
        const l = st.leds.r;
        if (l.domeMat) {
          l.domeMat.color.setHex(blinkOn ? l.palette.on : l.palette.off);
          l.domeMat.emissiveIntensity = blinkOn ? 3.2 : 0.0;
          l.domeMat.opacity = blinkOn ? 0.98 : 0.85;
        }
        l.glow.material.opacity = blinkOn ? 0.82 : 0.0;
        l.light.intensity = blinkOn ? 1.6 : 0.0;
      }
      projVec.copy(st.anchor).applyMatrix4(st.station.matrixWorld).project(camera);
      const visible = projVec.z > -1 && projVec.z < 1;
      st.badge.style.display = visible ? 'flex' : 'none';
      if (visible) {
        const x = (projVec.x * 0.5 + 0.5) * w;
        const y = (-projVec.y * 0.5 + 0.5) * h;
        st.badge.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) translate(-50%, 0)`;
      }
    }
  }
  requestAnimationFrame(animate);
}
