/* ==========================================================================
   car3d.js — the 3D "grand taxi" scene (Three.js, runs 100 % locally)

   The car is the Moroccan grand taxi modelled in Blender BY CODE (blender/grand_taxi.py),
   exported as static/models/grand_taxi.glb (0.8 MB) and loaded here with GLTFLoader.
   If the model cannot load, a simpler car built directly in Three.js is shown instead.

   Usage (the page needs the import map for "three"):
     import { createCarScene } from "/moroccan-used-cars-ai/static/js/car3d.js";
     const scene = createCarScene(el, { variant: "hero" });   // "hero" (big, over the photo) or "compact" (cards)
     scene.setVerdict("good" | "fair" | "bad" | "neutral");    // colour of the glow under the car
     scene.pulse();                                            // expanding ring (when a result arrives)
     scene.dispose();

   Like car-brand configurators: drag (mouse or finger) to turn the car; it slowly turns by itself
   when nobody touches it. Lighting matches the hero photo: low sun BEHIND the car (warm rim light),
   soft cool light in front. Respects prefers-reduced-motion (live), pauses when off-screen / tab hidden,
   caps the pixel ratio, CSS fallback if WebGL is missing.
   ========================================================================== */
import * as THREE from "three";
import { RoomEnvironment } from "/moroccan-used-cars-ai/static/vendor/three/RoomEnvironment.js";
import { GLTFLoader } from "/moroccan-used-cars-ai/static/vendor/three/addons/loaders/GLTFLoader.js";

const MODEL_URL = "/moroccan-used-cars-ai/static/models/grand_taxi.glb";
// Camera of the home scene when it sits between the texts (phones, tablets): lower and tilted up, so that the
// whole minaret fits above the taxi. fov / pitch in degrees, side = part of the width the picture moves to the left.
const STACKED_CAM = { fov: 34, dist: 13, height: 2.1, pitch: 4.5, side: 0.02, angle: 0.08 };
const MOSQUE_SCALE = 19, MOSQUE_ROT = 0;   // size / orientation of the Hassan II model in the scene
const VERDICT_COLORS = { neutral: 0xf2b544, good: 0x34d399, fair: 0x60a5fa, bad: 0xf87171 };

/* ---------- small helpers ---------- */
function radialTexture(inner = "rgba(255,255,255,1)", outer = "rgba(255,255,255,0)") {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, inner);
  grd.addColorStop(1, outer);
  g.fillStyle = grd;
  g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}


/** Ground that fades out at the edges so the 3D floor melts into the photo behind it. */
function fadeTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  // an alphaMap is read in GREY levels (white = visible, black = invisible), not with transparency
  const grd = g.createRadialGradient(128, 128, 8, 128, 128, 128);
  grd.addColorStop(0, "rgb(255,255,255)");
  grd.addColorStop(0.35, "rgb(200,200,200)");
  grd.addColorStop(0.7, "rgb(70,70,70)");
  grd.addColorStop(1, "rgb(0,0,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, 256, 256);
  return new THREE.CanvasTexture(c);
}

/** Load the Blender model once and share it between scenes on the same page. */
let modelPromise = null;
function loadTaxi() {
  if (!modelPromise) {
    modelPromise = new GLTFLoader().loadAsync(MODEL_URL).then((gltf) => gltf.scene);
  }
  return modelPromise.then((scene) => scene.clone(true));
}

/** Tune the Blender materials for the web (reflections strength, glass, lights). */
function tuneMaterials(root) {
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      const n = (m.name || "").toLowerCase();
      if (n.includes("paint")) { m.envMapIntensity = 1.15; }
      else if (n.includes("chrome")) { m.envMapIntensity = 1.9; m.roughness = 0.08; }
      else if (n.includes("glass")) { m.envMapIntensity = 2.2; m.roughness = 0.02; m.color.set(0x0b1018); }
      else if (n.includes("headlight")) { m.emissiveIntensity = 1.6; }
      else if (n.includes("taillight")) { m.emissiveIntensity = 1.1; }
    }
  });
}

/* ---------- fallback car, built from shapes (used only if the Blender model cannot load) ---------- */
function buildCar(paintColor) {
  const car = new THREE.Group();

  const paint = new THREE.MeshPhysicalMaterial({
    color: paintColor, metalness: 0.8, roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.08,
  });
  const glass = new THREE.MeshPhysicalMaterial({
    color: 0x0a1222, metalness: 0.1, roughness: 0.04, clearcoat: 1, envMapIntensity: 1.6,
  });
  const dark = new THREE.MeshStandardMaterial({ color: 0x0d0f14, roughness: 0.85, metalness: 0.1 });
  const chrome = new THREE.MeshStandardMaterial({ color: 0xd9dee7, metalness: 1, roughness: 0.18 });

  // 1) Body: side profile (x = length, y = height), wheel arches cut in the bottom edge
  const s = new THREE.Shape();
  s.moveTo(-2.18, 0.34);
  s.lineTo(-1.8, 0.34);
  s.absarc(-1.35, 0.38, 0.45, Math.PI, 0, true);   // rear wheel arch
  s.lineTo(0.9, 0.34);
  s.absarc(1.35, 0.38, 0.45, Math.PI, 0, true);    // front wheel arch
  s.lineTo(2.12, 0.34);
  s.quadraticCurveTo(2.3, 0.36, 2.27, 0.58);       // front bumper
  s.quadraticCurveTo(2.24, 0.76, 2.04, 0.8);       // nose
  s.quadraticCurveTo(1.4, 0.92, 0.85, 0.98);       // hood
  s.lineTo(-1.55, 1.0);                            // belt line
  s.quadraticCurveTo(-2.05, 0.98, -2.2, 0.86);     // trunk
  s.quadraticCurveTo(-2.32, 0.6, -2.18, 0.34);     // rear bumper
  const bodyDepth = 1.72;
  const bodyGeo = new THREE.ExtrudeGeometry(s, {
    depth: bodyDepth, bevelEnabled: true, bevelThickness: 0.09, bevelSize: 0.08, bevelSegments: 5, curveSegments: 28,
  });
  bodyGeo.translate(0, 0, -bodyDepth / 2);
  const body = new THREE.Mesh(bodyGeo, paint);
  body.castShadow = true;
  car.add(body);

  // 2) Glass "greenhouse" (cabin), slightly narrower than the body
  const g = new THREE.Shape();
  g.moveTo(0.92, 0.96);
  g.lineTo(0.08, 1.4);
  g.quadraticCurveTo(-0.45, 1.5, -0.98, 1.43);
  g.lineTo(-1.62, 0.99);
  g.lineTo(0.92, 0.96);
  const glassDepth = 1.46;
  const glassGeo = new THREE.ExtrudeGeometry(g, {
    depth: glassDepth, bevelEnabled: true, bevelThickness: 0.05, bevelSize: 0.05, bevelSegments: 3, curveSegments: 20,
  });
  glassGeo.translate(0, 0, -glassDepth / 2);
  car.add(new THREE.Mesh(glassGeo, glass));

  // 3) Body-coloured roof on top of the glass ("floating roof" look)
  const r = new THREE.Shape();
  r.moveTo(0.02, 1.43);
  r.quadraticCurveTo(-0.45, 1.555, -1.02, 1.47);
  r.lineTo(-0.98, 1.42);
  r.quadraticCurveTo(-0.45, 1.5, 0.06, 1.39);
  r.lineTo(0.02, 1.43);
  const roofDepth = 1.4;
  const roofGeo = new THREE.ExtrudeGeometry(r, {
    depth: roofDepth, bevelEnabled: true, bevelThickness: 0.06, bevelSize: 0.05, bevelSegments: 3, curveSegments: 20,
  });
  roofGeo.translate(0, 0, -roofDepth / 2);
  car.add(new THREE.Mesh(roofGeo, paint));

  // 4) Lights: emissive boxes + soft glow sprites (fake bloom, cheap)
  const headMat = new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xfff3d6, emissiveIntensity: 1.6 });
  const tailMat = new THREE.MeshStandardMaterial({ color: 0x330000, emissive: 0xff2a2a, emissiveIntensity: 2.6 });
  const glowTex = radialTexture();
  const lights = [];
  for (const z of [-0.6, 0.6]) {
    const head = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.09, 0.46), headMat);
    head.position.set(2.24, 0.69, z);
    head.rotation.z = -0.35;
    car.add(head);
    const hg = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xffe9b8, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0.9 }));
    hg.position.set(2.34, 0.69, z); hg.scale.set(0.55, 0.32, 1);
    hg.material.opacity = 0.65;
    car.add(hg); lights.push(hg);
  }
  const tailBar = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.07, 1.7), tailMat);   // full-width light bar
  tailBar.position.set(-2.27, 0.8, 0);
  car.add(tailBar);
  for (const z of [-0.65, 0.65]) {
    const tg = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xff3b3b, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0.75 }));
    tg.position.set(-2.34, 0.8, z); tg.scale.set(0.5, 0.3, 1);
    car.add(tg); lights.push(tg);
  }
  // details that break up the body: grille, lower air intake, side skirts, mirrors, door handles
  const grille = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.1, 0.9), dark);
  grille.position.set(2.3, 0.6, 0);
  car.add(grille);
  const intake = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.12, 1.3), dark);
  intake.position.set(2.31, 0.42, 0);
  car.add(intake);
  const diffuser = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.1, 1.2), dark);
  diffuser.position.set(-2.33, 0.42, 0);
  car.add(diffuser);
  for (const side of [-1, 1]) {
    const skirt = new THREE.Mesh(new THREE.BoxGeometry(1.72, 0.1, 0.05), dark);
    skirt.position.set(0, 0.4, side * 0.955);
    car.add(skirt);
    const mirror = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.11, 0.16), paint);
    mirror.position.set(0.7, 1.05, side * 0.98);
    car.add(mirror);
    for (const x of [0.15, -0.85]) {
      const handle = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.03, 0.03), chrome);
      handle.position.set(x, 0.9, side * 0.955);
      car.add(handle);
    }
  }

  // 5) Wheels: tyre + metal rim + 5 spokes. Axis along Z so they roll when rotating around Z.
  const wheels = [];
  const tyreGeo = new THREE.CylinderGeometry(0.37, 0.37, 0.27, 40).rotateX(Math.PI / 2);
  const rimGeo = new THREE.CylinderGeometry(0.25, 0.25, 0.28, 32).rotateX(Math.PI / 2);
  const spokeGeo = new THREE.BoxGeometry(0.05, 0.42, 0.03);
  for (const x of [-1.35, 1.35]) {
    for (const side of [-1, 1]) {
      const w = new THREE.Group();
      const tyre = new THREE.Mesh(tyreGeo, dark); tyre.castShadow = true;
      w.add(tyre);
      w.add(new THREE.Mesh(rimGeo, chrome));
      for (let i = 0; i < 5; i++) {
        const sp = new THREE.Mesh(spokeGeo, chrome);
        sp.rotation.z = (i / 5) * Math.PI;
        sp.position.z = side * 0.145;
        w.add(sp);
      }
      w.position.set(x, 0.38, side * 0.8);
      car.add(w);
      wheels.push(w);
    }
  }
  return { car, wheels, paint, lights };
}


/* ---------- 3D Casablanca: Hassan II mosque, esplanade, road, palms, lamps, sunrise ---------- */
function gradientTexture(stops) {
  const c = document.createElement("canvas"); c.width = 4; c.height = 512;
  const g = c.getContext("2d"); const grd = g.createLinearGradient(0, 0, 0, 512);
  stops.forEach(([o, col]) => grd.addColorStop(o, col));
  g.fillStyle = grd; g.fillRect(0, 0, 4, 512);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
function roadTexture(day = false) {
  const c = document.createElement("canvas"); c.width = 512; c.height = 128;
  const g = c.getContext("2d");
  g.fillStyle = day ? "#77777c" : "#121214"; g.fillRect(0, 0, 512, 128);
  g.fillStyle = "rgba(244,241,234,0.55)"; for (let x = 0; x < 512; x += 128) g.fillRect(x, 61, 64, 6);
  g.fillStyle = "rgba(244,241,234,0.6)"; g.fillRect(0, 6, 512, 3); g.fillRect(0, 119, 512, 3);
  const t = new THREE.CanvasTexture(c); t.wrapS = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  return t;
}
function buildCasablanca(scene, onReady = () => {}) {
  const stone = new THREE.MeshStandardMaterial({ color: 0xb89a74, roughness: 0.85 });
  const stoneDark = new THREE.MeshStandardMaterial({ color: 0x7d6650, roughness: 0.9 });
  const green = new THREE.MeshStandardMaterial({ color: 0x2f6b55, roughness: 0.5, metalness: 0.2 });
  const gold = new THREE.MeshStandardMaterial({ color: 0xf2c260, metalness: 1, roughness: 0.25 });
  const add = (geo, mat, x, y, z, ry = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.rotation.y = ry; scene.add(m); return m; };

  // night: dark fog (the sky itself is the CSS gradient of the hero), dark ocean
  scene.fog = new THREE.Fog(0x0b0f18, 70, 300);
  const oceanMat = new THREE.MeshStandardMaterial({ color: 0x0a0e16, roughness: 0.12, metalness: 0.7 });
  add(new THREE.PlaneGeometry(600, 300), oceanMat, 0, -0.05, -160).rotation.x = -Math.PI / 2;

  // esplanade (dark marble), sidewalk, ground in front of the road
  const marbleMat = new THREE.MeshStandardMaterial({ color: 0x24221f, roughness: 0.6, metalness: 0.1 });
  add(new THREE.PlaneGeometry(260, 60), marbleMat, 0, 0, -38).rotation.x = -Math.PI / 2;
  add(new THREE.PlaneGeometry(260, 3), new THREE.MeshStandardMaterial({ color: 0x3a3936, roughness: 0.6 }), 0, 0.03, -5.5).rotation.x = -Math.PI / 2;
  const frontMat = new THREE.MeshStandardMaterial({ color: 0x08080a, roughness: 0.9 });
  add(new THREE.PlaneGeometry(260, 30), frontMat, 0, -0.01, 18).rotation.x = -Math.PI / 2;

  // wet road: low roughness + some metalness -> it reflects the lights (cinematic look)
  const roadTex = roadTexture(), roadTexDay = roadTexture(true);
  roadTex.repeat.set(40, 1); roadTexDay.repeat.set(40, 1);
  const roadMat = new THREE.MeshStandardMaterial({ map: roadTex, roughness: 0.55, metalness: 0.1 });
  add(new THREE.PlaneGeometry(260, 8), roadMat, 0, 0.01, 0).rotation.x = -Math.PI / 2;

  // red-and-white painted curbs, like on Moroccan streets
  const cc = document.createElement("canvas"); cc.width = 64; cc.height = 4;
  const cg = cc.getContext("2d"); cg.fillStyle = "#c8312a"; cg.fillRect(0, 0, 32, 4); cg.fillStyle = "#eeeeea"; cg.fillRect(32, 0, 32, 4);
  const curbTex = new THREE.CanvasTexture(cc); curbTex.wrapS = THREE.RepeatWrapping; curbTex.repeat.set(130, 1); curbTex.colorSpace = THREE.SRGBColorSpace;
  const curbMat = new THREE.MeshStandardMaterial({ map: curbTex, roughness: 0.7 });
  for (const z of [-4.15, 4.15]) add(new THREE.BoxGeometry(260, 0.16, 0.3), curbMat, 0, 0.08, z);

  // Casablanca skyline: blocks of flats with windows (lit at night)
  const wc = document.createElement("canvas"); wc.width = 64; wc.height = 128;
  const wg = wc.getContext("2d"); wg.fillStyle = "#000"; wg.fillRect(0, 0, 64, 128);
  for (let yy = 4; yy < 128; yy += 10) for (let xx = 4; xx < 64; xx += 10) {
    if (Math.random() < 0.45) { wg.fillStyle = Math.random() < 0.7 ? "#ffcf8a" : "#cfe3ff"; wg.fillRect(xx, yy, 5, 6); }
  }
  // daytime facade: light plaster with darker windows and balconies (Casablanca white buildings)
  const dc = document.createElement("canvas"); dc.width = 64; dc.height = 128;
  const dg = dc.getContext("2d"); dg.fillStyle = "#ece4d6"; dg.fillRect(0, 0, 64, 128);
  for (let yy = 4; yy < 128; yy += 10) for (let xx = 4; xx < 64; xx += 10) {
    dg.fillStyle = "#6f7884"; dg.fillRect(xx, yy, 5, 6); dg.fillStyle = "#d4cab8"; dg.fillRect(xx - 1, yy + 6, 7, 1);
  }
  const dayTex = new THREE.CanvasTexture(dc); dayTex.wrapS = dayTex.wrapT = THREE.RepeatWrapping; dayTex.colorSpace = THREE.SRGBColorSpace;
  const winTex = new THREE.CanvasTexture(wc); winTex.wrapS = winTex.wrapT = THREE.RepeatWrapping; winTex.colorSpace = THREE.SRGBColorSpace;
  const buildingMat = new THREE.MeshStandardMaterial({ color: 0x1a1c22, roughness: 0.9, emissive: 0xffffff, emissiveMap: winTex, emissiveIntensity: 1.2 });
  for (let i = 0; i < 30; i++) {
    const w = 8 + Math.random() * 10, hgt = 10 + Math.random() * 28, x = -150 + i * 10 + Math.random() * 4;
    if (x > -55 && x < -5) continue;                       // keep the view on the mosque free
    add(new THREE.BoxGeometry(w, hgt, 8), buildingMat, x, hgt / 2, -125 - Math.random() * 25);
  }

  // the mosque stands on the line camera -> taxi, so it appears right behind the taxi
  const mosque = new THREE.Group(); mosque.name = "mosque"; mosque.position.set(-30, 0, -70); mosque.rotation.y = 0.12; scene.add(mosque);
  mosque.visible = false;                              // simplified version: shown only if the real model cannot load
  const m = (geo, mat, x, y, z) => { const o = new THREE.Mesh(geo, mat); o.position.set(x, y, z); mosque.add(o); return o; };
  m(new THREE.BoxGeometry(46, 7, 14), stone, 6, 3.5, 0);
  for (let i = 0; i < 15; i++) m(new THREE.BoxGeometry(1.5, 3.6, 0.4), stoneDark, -15 + i * 3, 2.6, 7.05);   // arches
  for (let i = 0; i < 3; i++) m(new THREE.ConeGeometry(5.2, 3, 4), green, -6 + i * 12, 8.5, 0).rotation.y = Math.PI / 4;
  const H = 34;                                                    // minaret height in the scene
  m(new THREE.BoxGeometry(4.2, H, 4.2), stone, -21, H / 2, 2);
  for (const y of [H * 0.35, H * 0.62, H * 0.86]) m(new THREE.BoxGeometry(4.35, 1.1, 4.35), green, -21, y, 2);   // zellige bands
  for (const y of [H * 0.48, H * 0.74]) m(new THREE.BoxGeometry(4.3, 3.2, 4.3), stoneDark, -21, y, 2);
  m(new THREE.BoxGeometry(2.2, 4.2, 2.2), stone, -21, H + 2.1, 2);                                                  // lantern
  m(new THREE.ConeGeometry(1.7, 1.6, 4), green, -21, H + 5, 2).rotation.y = Math.PI / 4;
  m(new THREE.CylinderGeometry(0.08, 0.08, 3, 6), gold, -21, H + 7, 2);
  for (const [y, r] of [[H + 6.3, 0.45], [H + 7.2, 0.36], [H + 8.0, 0.27]]) m(new THREE.SphereGeometry(r, 12, 8), gold, -21, y, 2);

  const mosqueMats = [];
  let mode = "night";
  // Real 3D model of the Hassan II Mosque (static/models/hassan_ii.glb). When it is loaded it replaces
  // the simplified mosque built above (which stays as a fallback if the file cannot load).
  new GLTFLoader().loadAsync("/moroccan-used-cars-ai/static/models/hassan_ii.glb").then((gltf) => {
    const model = gltf.scene;
    model.scale.setScalar(MOSQUE_SCALE);
    model.traverse((o) => {                            // floodlit at night: the texture glows warm
      if (!o.isMesh) return;
      for (const m of [].concat(o.material)) { m.emissive = new THREE.Color(0xffd7a0); m.emissiveMap = m.map; mosqueMats.push(m); }
    });
    setTime(mode);
    const box = new THREE.Box3().setFromObject(model);
    model.position.y = -box.min.y;                     // stand on the ground
    const holder = new THREE.Group();
    holder.position.copy(mosque.position);
    holder.rotation.y = MOSQUE_ROT;
    holder.add(model);
    mosque.parent.add(holder);
    onReady();
  }).catch(() => { mosque.visible = true; onReady(); });

  // palms + street lamps along the road: they move to give the impression that the taxi drives
  const movers = [];
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x2a221b, roughness: 0.95 });
  const frondMat = new THREE.MeshStandardMaterial({ color: 0x12251a, roughness: 0.8, side: THREE.DoubleSide });
  const metal = new THREE.MeshStandardMaterial({ color: 0x1c1c20, metalness: 0.8, roughness: 0.35 });
  const lampMat = new THREE.MeshStandardMaterial({ color: 0xfff3d6, emissive: 0xffd9a0, emissiveIntensity: 3 });
  const haloTex = radialTexture("rgba(255,214,150,0.9)", "rgba(255,180,90,0)");

  // one palm frond: a long thin strip, tapered and bent downwards (instead of a cone)
  const frondGeo = new THREE.PlaneGeometry(0.6, 3.8, 1, 10);
  frondGeo.translate(0, 1.9, 0);
  const pos = frondGeo.attributes.position;
  for (let k = 0; k < pos.count; k++) {
    const y = pos.getY(k), t = y / 3.8;
    pos.setX(k, pos.getX(k) * (1 - t * 0.85));          // taper to a point
    pos.setZ(k, -t * t * 1.8);                           // droop
  }
  frondGeo.computeVertexNormals();

  function palm() {
    const g = new THREE.Group();
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.3, 8, 10, 6), trunkMat);
    const tp = trunk.geometry.attributes.position;
    for (let k = 0; k < tp.count; k++) { const y = tp.getY(k) + 4; tp.setX(k, tp.getX(k) + (y / 8) ** 2 * 0.5); }   // slight lean
    trunk.geometry.computeVertexNormals();
    trunk.position.y = 4; g.add(trunk);
    for (let k = 0; k < 11; k++) {
      const f = new THREE.Mesh(frondGeo, frondMat);
      f.position.set(0.5, 8, 0);
      f.rotation.set(-0.35 - (k % 3) * 0.18, (k / 11) * Math.PI * 2, 0, "YXZ");
      g.add(f);
    }
    return g;
  }
  function lamp() {
    const g = new THREE.Group();
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.09, 7, 8), metal); pole.position.y = 3.5; g.add(pole);
    const arm = new THREE.Mesh(new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(
      new THREE.Vector3(0, 6.9, 0), new THREE.Vector3(0, 7.5, 0.4), new THREE.Vector3(0, 7.3, 1.4)), 12, 0.035, 6), metal);
    g.add(arm);
    const head = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.12, 0.55), lampMat); head.position.set(0, 7.22, 1.45); g.add(head);
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTex, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
    halo.position.set(0, 7.1, 1.45); halo.scale.set(2.2, 2.2, 1); g.add(halo);
    return g;
  }
  for (let i = 0; i < 12; i++) {
    const g = i % 2 === 0 ? palm() : lamp();
    g.position.set(-10 + i * 7, 0, -7.5);              // only on the right side (the text is on the left)
    g.rotation.y = i % 2 === 0 ? i : 0;
    // palms of different heights; smaller on phones, where the picture is low and would cut their leaves
    if (i % 2 === 0) g.scale.setScalar((0.8 + (i % 3) * 0.18) * (window.innerWidth < 960 ? 0.62 : 1));
    scene.add(g); movers.push(g);
  }
  /** night (dark theme) or day (light theme): fog, sea, marble, mosque floodlights, street lamps */
  function setTime(m) {
    mode = m;
    const day = m === "day";
    scene.fog.color.set(day ? 0xdfe6ee : 0x0b0f18);
    scene.fog.near = day ? 90 : 70; scene.fog.far = day ? 420 : 300;
    oceanMat.color.set(day ? 0x4f7d9c : 0x0a0e16);
    marbleMat.color.set(day ? 0xd8c9b0 : 0x24221f);
    frontMat.color.set(day ? 0xc9c3b8 : 0x08080a);
    buildingMat.color.set(day ? 0xffffff : 0x1a1c22); buildingMat.emissiveIntensity = day ? 0 : 1.2;
    buildingMat.map = day ? dayTex : null; buildingMat.needsUpdate = true;
    roadMat.map = day ? roadTexDay : roadTex; roadMat.needsUpdate = true;
    for (const mm of mosqueMats) mm.emissiveIntensity = day ? 0 : 0.55;
    lampMat.emissiveIntensity = day ? 0 : 3;
    for (const g of movers) g.traverse((o) => { if (o.isSprite) o.visible = !day; });
  }
  return {
    setTime,
    update(dt, speed) {
      roadTex.offset.x += (speed / 6.5) * dt; roadTexDay.offset.x = roadTex.offset.x; curbTex.offset.x += (speed / 2) * dt;
      for (const g of movers) { g.position.x -= speed * dt; if (g.position.x < -10) g.position.x += 84; }
    },
  };
}

/* ---------- main entry ---------- */
export function createCarScene(container, opts = {}) {
  const isHero = (opts.variant || "hero") === "hero";
  const noop = { setVerdict() {}, pulse() {}, setDriving() {}, setPaint() {}, dispose() {} };

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  } catch (e) {
    container.classList.add("no-webgl");
    return noop;
  }
  container.classList.add("scene3d");
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isHero ? 1.75 : 1.5));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = isHero ? 0.92 : 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.setClearColor(0x000000, 0);                   // transparent: the photo / page shows through
  renderer.domElement.setAttribute("aria-hidden", "true");
  renderer.domElement.style.touchAction = "pan-y";       // vertical swipe still scrolls the page
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envRT = pmrem.fromScene(new RoomEnvironment(), 0.04);
  scene.environment = envRT.texture;
  scene.environmentIntensity = 0.55;

  const camera = new THREE.PerspectiveCamera(isHero ? 30 : 28, 1, 0.1, 100);

  /* Lights matched to the sunrise photo: sun low and behind, warm sky, cool fill in front */
  const hemi = new THREE.HemisphereLight(0xffd9a3, 0x1a130c, isHero ? 0.45 : 0.7);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xffbd6e, isHero ? 3.6 : 3.0);
  sun.position.set(-6, 3.2, -5);                         // behind the car -> gold edges (rim light)
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.radius = 4;
  // big enough to contain the long sunrise shadow (otherwise it is cut by a straight edge)
  Object.assign(sun.shadow.camera, { left: -10, right: 10, top: 10, bottom: -10, near: 0.5, far: 30 });
  scene.add(sun);
  const fill = new THREE.DirectionalLight(0xa9bfff, isHero ? 0.35 : 0.55);
  fill.position.set(5, 2.5, 6);
  scene.add(fill);
  const kick = new THREE.DirectionalLight(0xffe2b8, isHero ? 0.55 : 0.9); // soft key on the front 3/4
  kick.position.set(6, 4, -1);
  scene.add(kick);

  /* Ground: dark, slightly reflective, fading into the photo */
  const ground = new THREE.Mesh(new THREE.CircleGeometry(isHero ? 6.5 : 6, 64),
    new THREE.MeshStandardMaterial({ color: 0x0c0d10, roughness: 0.32, metalness: 0.5, alphaMap: fadeTexture(), opacity: isHero ? 0.85 : 1,
      transparent: true, depthWrite: false }));
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  scene.add(ground);
  const shadowCatcher = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), new THREE.ShadowMaterial({ opacity: 0.45 }));
  shadowCatcher.rotation.x = -Math.PI / 2;
  shadowCatcher.position.y = 0.002;
  shadowCatcher.receiveShadow = true;
  scene.add(shadowCatcher);
  const contact = new THREE.Mesh(new THREE.PlaneGeometry(5.6, 2.6), new THREE.MeshBasicMaterial({
    map: radialTexture("rgba(0,0,0,0.85)", "rgba(0,0,0,0)"), transparent: true, depthWrite: false }));
  contact.rotation.x = -Math.PI / 2;
  contact.position.y = 0.004;
  scene.add(contact);

  /* Verdict glow + pulse ring */
  const glowMat = new THREE.MeshBasicMaterial({ map: radialTexture(), color: VERDICT_COLORS.neutral, transparent: true,
    opacity: isHero ? 0.18 : 0.3, blending: THREE.AdditiveBlending, depthWrite: false });
  const glow = new THREE.Mesh(new THREE.PlaneGeometry(7.5, 4.2), glowMat);
  glow.rotation.x = -Math.PI / 2;
  glow.position.y = 0.006;
  scene.add(glow);
  const glowTarget = new THREE.Color(VERDICT_COLORS.neutral);
  const ringMat = new THREE.MeshBasicMaterial({ color: VERDICT_COLORS.neutral, transparent: true, opacity: 0,
    side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false });
  const ring = new THREE.Mesh(new THREE.RingGeometry(2.4, 2.48, 96), ringMat);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.01;
  scene.add(ring);
  let pulseT = -1;

  /* Turntable holding the car. In the hero ("world" mode) the taxi drives through 3D Casablanca. */
  const world = isHero && opts.world !== false;
  const stage = new THREE.Group();
  scene.add(stage);
  const turntable = new THREE.Group();
  stage.add(turntable);
  let city = null, themeObserver = null, oncoming = null;
  if (world) {
    stage.rotation.y = -0.42;                       // 3/4 view of the street
    const holder = new THREE.Scene();               // build into a temporary scene, then move into the stage
    city = buildCasablanca(holder, () => requestRender());
    scene.fog = holder.fog;                       // sky = CSS gradient of the hero (no seam with the text area)
    [...holder.children].forEach((o) => stage.add(o));
    ground.visible = false; glow.visible = false; contact.position.y = 0.02;
    // an oncoming taxi on the other lane (same Blender model)
    loadTaxi().then((t2) => {
      tuneMaterials(t2);
      const bb = new THREE.Box3().setFromObject(t2), cc2 = bb.getCenter(new THREE.Vector3());
      t2.position.set(-cc2.x, -bb.min.y, -cc2.z);
      oncoming = new THREE.Group(); oncoming.add(t2);
      oncoming.rotation.y = Math.PI; oncoming.position.set(22, 0, -2.6);   // far lane: passes behind our taxi
      stage.add(oncoming); requestRender();
    }).catch(() => {});
    const head = new THREE.SpotLight(0xfff1d6, 40, 30, 0.45, 0.6, 1.5);   // headlights on the road
    head.position.set(2.4, 0.7, 0); head.target.position.set(14, 0, 0);
    turntable.add(head); turntable.add(head.target);
    // NIGHT (dark theme): moonlight, dim sky, warm street light, headlights on.
    // DAY (light theme): Casablanca in the morning, low warm sun, bright sky, headlights off.
    const applyTime = () => {
      const day = document.documentElement.dataset.theme === "light";
      if (day) {
        sun.color.set(0xfff0d8); sun.intensity = 2.6; sun.position.set(25, 22, -18);
        hemi.color.set(0xcfe3ff); hemi.groundColor.set(0x6b5a45); hemi.intensity = 0.9;
        fill.intensity = 0.5; kick.color.set(0xffffff); kick.intensity = 0.6;
        scene.environmentIntensity = 0.6; head.intensity = 0;
      } else {
        sun.color.set(0x9fb6ff); sun.intensity = 0.7; sun.position.set(-20, 30, -30);   // high moon: no glare on the road
        hemi.color.set(0x8ea2c8); hemi.groundColor.set(0x0a0a0c); hemi.intensity = 0.35;
        fill.intensity = 0.25; kick.color.set(0xffd9a0); kick.intensity = 0.9; kick.position.set(4, 7, 3);
        scene.environmentIntensity = 0.12; head.intensity = 40;
      }
      city.setTime(day ? "day" : "night");
      requestRender();
    };
    // follow the theme toggle live
    themeObserver = new MutationObserver(applyTime);
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    setTimeout(applyTime);
  }
  let paintMaterial = null;
  loadTaxi().then((taxi) => {
    tuneMaterials(taxi);
    const box = new THREE.Box3().setFromObject(taxi);           // put the wheels on the ground, centred
    const c = box.getCenter(new THREE.Vector3());
    taxi.position.set(-c.x, -box.min.y, -c.z);
    taxi.traverse((o) => { if (o.isMesh) for (const m of [].concat(o.material)) if (/paint/i.test(m.name)) paintMaterial = m; });
    turntable.add(taxi);
    container.classList.add("scene-ready");
    requestRender();
  }).catch(() => {
    const { car, paint } = buildCar(0xd9c7a0);                 // fallback: code-built car
    paintMaterial = paint;
    turntable.add(car);
    container.classList.add("scene-ready");
    requestRender();
  });

  /* ---------- interaction: drag to turn (like a configurator) ---------- */
  const motionMQ = window.matchMedia("(prefers-reduced-motion: reduce)");
  let reduced = motionMQ.matches;
  const onMotion = (e) => { reduced = e.matches; requestRender(); };
  motionMQ.addEventListener("change", onMotion);

  let angle = world ? 0 : isHero ? -0.62 : -0.7;     // car rotation (radians); world: facing down the road
  let velocity = 0;
  let dragging = false, lastX = 0, lastMove = 0;
  const onDown = (e) => { if (world) return; dragging = true; lastX = e.clientX; velocity = 0; container.classList.add("dragging"); requestRender(); };
  const onMove = (e) => {
    pointer.tx = (e.clientX / window.innerWidth - 0.5) * 2;
    pointer.ty = (e.clientY / window.innerHeight - 0.5) * 2;
    if (!dragging) return;
    const dx = e.clientX - lastX;
    lastX = e.clientX;
    angle += dx * 0.008;
    velocity = dx * 0.008;
    lastMove = performance.now();
    requestRender();
  };
  const onUp = () => { dragging = false; container.classList.remove("dragging"); };
  const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
  renderer.domElement.addEventListener("pointerdown", onDown);
  window.addEventListener("pointermove", onMove, { passive: true });
  window.addEventListener("pointerup", onUp);
  // keyboard: the container can be focused and turned with the arrow keys
  const onKey = (e) => {
    if (e.key === "ArrowLeft") { angle -= 0.15; requestRender(); }
    if (e.key === "ArrowRight") { angle += 0.15; requestRender(); }
  };
  container.addEventListener("keydown", onKey);

  /* ---------- sizing: the hero car sits lower-right on wide screens ---------- */
  const resize = () => {
    const w = container.clientWidth || 1, h = container.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const narrow = camera.aspect < 1.0;
    // hero on desktop: camera far, looking left and high -> small car in the lower right (cinematic);
    // hero on a phone (canvas only ~300 px high, wide): camera close, car centred
    const phoneHero = isHero && camera.aspect >= 1.0 && w < 700;
    if (world) {   // street-level camera: taxi in front, mosque behind
      camera.userData.dist = phoneHero ? 11 : narrow ? 15 : 17;
      camera.userData.shift = 0;                                   // the canvas itself sits on the right (CSS)
      camera.userData.lookY = phoneHero ? 1.6 : 2.3;
      camera.userData.height = phoneHero ? 2.1 : 2.2;
      camera.far = 400;
      const stacked = window.innerWidth < 960;                     // same limit as the hero layout in page-home.css
      camera.fov = stacked ? STACKED_CAM.fov : 30;
      camera.userData.angle = stacked ? STACKED_CAM.angle : 0.18;
      if (stacked) {
        const c = STACKED_CAM;
        Object.assign(camera.userData, { dist: c.dist, height: c.height, lookY: c.height + Math.tan(c.pitch * Math.PI / 180) * c.dist });
        camera.setViewOffset(w, h, c.side * w, 0, w, h);
        camera.updateProjectionMatrix();
        requestRender();
        return;
      }
      // desktop: render as if this canvas were the LEFT part of a 1.5x wider frame -> the centred
      // composition (taxi + mosque behind it) moves to the right, perspective unchanged
      if (!phoneHero && !narrow) camera.setViewOffset(w * 1.5, h, 0, 0, w, h);
      else camera.clearViewOffset();
      camera.updateProjectionMatrix();
      requestRender();
      return;
    }
    camera.userData.dist = isHero ? (phoneHero ? 8.2 : narrow ? 14 : camera.aspect < 1.5 ? 15 : 13.5) : (narrow ? 9.5 : 8.4);
    camera.userData.shift = isHero && !narrow && !phoneHero ? -2.6 : 0;   // look left of the car -> car on the right
    camera.userData.lookY = isHero && !phoneHero ? 1.35 : 0.7;
    camera.updateProjectionMatrix();
    requestRender();
  };
  const ro = new ResizeObserver(resize);
  ro.observe(container);

  /* ---------- render loop (only while visible) ---------- */
  let visible = true, running = false, raf = 0, last = performance.now(), t = 0, needsFrame = true;
  const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; loop(); }, { threshold: 0.01 });
  io.observe(container);
  const onVis = () => loop();
  document.addEventListener("visibilitychange", onVis);
  function requestRender() { needsFrame = true; loop(); }

  function frame(now) {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    const animate = !reduced;
    if (animate) t += dt;

    // inertia after a drag, then slow auto-turn when idle
    if (world) {
      if (animate) {
        city.update(dt, 9); turntable.position.y = Math.sin(t * 11) * 0.012;
        if (oncoming) { oncoming.position.x -= 20 * dt; if (oncoming.position.x < -70) oncoming.position.x = 90; }
      }
    } else if (!dragging) {
      angle += velocity;
      velocity *= 0.92;
      if (animate && performance.now() - lastMove > 2500) angle += dt * 0.12;
    }
    turntable.rotation.y = angle;

    pointer.x += (pointer.tx - pointer.x) * 0.04;
    pointer.y += (pointer.ty - pointer.y) * 0.04;
    const dist = camera.userData.dist || 9.6;
    const camA = (camera.userData.angle ?? 0.18) + (animate ? pointer.x * 0.06 : 0);
    const height = (camera.userData.height ?? (isHero ? 2.1 : 1.8)) + (animate ? -pointer.y * 0.15 : 0);
    camera.position.set(Math.sin(camA) * dist, height, Math.cos(camA) * dist);
    const shift = camera.userData.shift || 0;
    camera.lookAt(shift * Math.cos(camA), camera.userData.lookY ?? 0.62, -shift * Math.sin(camA));

    glowMat.color.lerp(glowTarget, 0.06);
    if (pulseT >= 0) {
      pulseT += dt;
      const p = pulseT / 1.4;
      ring.scale.setScalar(1 + p * 1.2);
      ringMat.opacity = Math.max(0, 0.7 * (1 - p));
      if (p >= 1) { pulseT = -1; ringMat.opacity = 0; }
    }
    renderer.render(scene, camera);
    needsFrame = false;
  }

  function loop() {
    if (!visible || document.hidden) { running = false; cancelAnimationFrame(raf); return; }
    if (running) return;
    running = true;
    last = performance.now();
    const tick = (now) => {
      if (!visible || document.hidden) { running = false; return; }
      frame(now);
      const moving = dragging || Math.abs(velocity) > 1e-4 || pulseT >= 0 || !glowMat.color.equals(glowTarget);
      if (reduced && !needsFrame && !moving) { running = false; return; }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  }

  resize();
  loop();

  return {
    setVerdict(kind = "neutral") {
      const c = VERDICT_COLORS[kind] ?? VERDICT_COLORS.neutral;
      glowTarget.set(c);
      ringMat.color.set(c);
      glowMat.opacity = kind === "neutral" ? (isHero ? 0.18 : 0.3) : 0.42;
      requestRender();
    },
    pulse() { pulseT = 0; requestRender(); },
    setDriving() {},                                   // kept for compatibility (the taxi is shown on a turntable)
    setPaint(hex) { if (paintMaterial) { paintMaterial.color.set(hex); requestRender(); } },
    dispose() {
      cancelAnimationFrame(raf);
      ro.disconnect(); io.disconnect(); themeObserver?.disconnect();
      renderer.domElement.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      container.removeEventListener("keydown", onKey);
      document.removeEventListener("visibilitychange", onVis);
      motionMQ.removeEventListener("change", onMotion);
      scene.traverse((o) => { o.geometry?.dispose?.(); [].concat(o.material || []).forEach((m) => m?.dispose?.()); });
      envRT.dispose(); pmrem.dispose(); renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
