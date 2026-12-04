// HAkit - the page. Talks to app.py (the local server), which runs the generator.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { toCreasedNormals } from 'three/addons/utils/BufferGeometryUtils.js';
import { outline as faceOutline, outer as faceOuter, EDGE_T } from './face.js';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);
const SVGNS = 'http://www.w3.org/2000/svg';

// help tooltips are position: fixed (so the scrolling sidebar can't clip them): place each beside its "?"
document.addEventListener('mouseover', (e) => {
  const h = e.target.closest && e.target.closest('.help'); if (!h) return;
  const t = h.querySelector('.tip'); if (!t) return;
  const r = h.getBoundingClientRect();
  t.style.left = `${r.right + 8}px`;
  t.style.top = `${clamp(r.top - 6, 8, window.innerHeight - t.offsetHeight - 8)}px`;
});

const state = {
  schema: null,
  values: {},
  data: null,           // last good preview from the generator
  error: null,
  seq: 0,
  sectionTab: 'main',
  drag: null,
  xf: null,             // section transform, frozen while dragging
};

// ------------------------------------------------------------------ server
async function getJSON(url) {
  const r = await fetch(url);
  return r.json();
}
async function postJSON(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
  return r.json();
}

// ------------------------------------------------------------------ status + toast
function setStatus(kind, text) {
  const el = $('#status');
  el.className = 'status ' + (kind || '');
  $('.status-text', el).textContent = text;
  el.title = text;
}
let toastTimer = null;
function toast(html, ms = 0) {
  const t = $('#toast');
  t.innerHTML = html;
  t.hidden = false;
  clearTimeout(toastTimer);
  if (ms) toastTimer = setTimeout(() => (t.hidden = true), ms);
}
function hideToast() { $('#toast').hidden = true; }

// ------------------------------------------------------------------ icons
const ICONS = {
  profile: '<path d="M3 20c0-8 6-14 14-14h4"/><path d="M7 20c0-5.5 4-10 10-10h4" opacity=".5"/>',
  front: '<path d="M3 19a9 9 0 0 1 18 0"/><path d="M7 19a5 5 0 0 1 10 0" opacity=".5"/>',
  ends: '<path d="M3 17h6c4 0 6-6 12-6"/><path d="M3 21h18" opacity=".5"/>',
  lip: '<rect x="3" y="6" width="18" height="8" rx="2"/><path d="M4 18h16" />',
  rear: '<path d="M4 19V11l3-4h10l3 4v8"/><path d="M8 19a4 4 0 0 1 8 0"/>',
  mount: '<circle cx="12" cy="12" r="3"/><path d="M12 3v4M12 17v4M3 12h4M17 12h4"/>',
  wheel: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/><path d="M12 3v4.5M12 16.5V21M3 12h4.5M16.5 12H21" opacity=".6"/>',
  visor: '<path d="M3 9c5-3 13-3 18 0"/><path d="M5 9v6M19 9v6" opacity=".6"/><path d="M3 19h18" opacity=".5"/>',
  print: '<path d="M6 9V3h12v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/>',
};

// ------------------------------------------------------------------ sidebar controls
const controls = {};      // name -> {def, set(v)}
const ctlDefs = {};

function fmt(v, def) {
  const step = def.step || 1;
  const dec = step < 1 ? (String(step).split('.')[1] || '').length : 0;
  return Number(v).toFixed(dec);
}

let sectionCard = null;   // the cross-section editor: lives at the top of the Profile card
function buildSidebar() {
  const root = $('#groups');
  sectionCard = sectionCard || $('#section-card');
  root.innerHTML = '';
  for (const g of state.schema.groups) {
    const box = document.createElement('section');
    box.className = 'group' + (g.id === 'print' ? ' closed' : '');
    box.dataset.group = g.id;
    box.innerHTML = `
      <button class="group-head"><span class="gi"><svg viewBox="0 0 24 24">${ICONS[g.icon] || ''}</svg></span>
        <span class="gt">${g.title}</span><svg class="chev" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></svg></button>
      <div class="group-body">${g.note ? `<div class="group-note">${g.note}</div>` : ''}</div>`;
    $('.group-head', box).onclick = () => box.classList.toggle('closed');
    const body = $('.group-body', box);
    if (g.id === 'profile') body.appendChild(sectionCard);
    let master = null;
    for (const c of g.controls) {
      ctlDefs[c.name] = c;
      const el = document.createElement('div');
      el.className = 'ctl';
      const help = c.help ? `<span class="help">?<span class="tip">${c.help}</span></span>` : '';
      if (c.kind === 'slider') {
        el.innerHTML = `<div class="ctl-row"><span class="ctl-label">${c.label}${help}</span>
          <label class="val"><input type="text" inputmode="decimal"><span class="unit">${c.unit || ''}</span></label></div>
          <input type="range" min="${c.min}" max="${c.max}" step="${c.step}">`;
        const range = $('input[type=range]', el), num = $('.val input', el);
        const paint = (v) => {
          range.value = v; num.value = fmt(v, c);
          range.style.setProperty('--p', `${(100 * (v - c.min)) / (c.max - c.min)}%`);
        };
        range.oninput = () => { setValue(c.name, +range.value); };
        num.onchange = () => { const v = parseFloat(num.value); if (!isNaN(v)) setValue(c.name, v); else paint(state.values[c.name]); };
        num.onkeydown = (e) => { if (e.key === 'Enter') num.blur(); };
        controls[c.name] = { def: c, set: paint };
      } else if (c.kind === 'toggle') {
        el.innerHTML = `<div class="ctl-row"><span class="ctl-label">${c.label}${help}</span>
          <label class="switch"><input type="checkbox"><span></span></label></div>`;
        const cb = $('input', el);
        cb.onchange = () => setValue(c.name, cb.checked ? 1 : 0);
        controls[c.name] = { def: c, set: (v) => (cb.checked = !!v) };
        if (!master && (c.name === 'FRONT' || c.name === 'FRONT_LIP' || c.name === 'REAR' || c.name === 'VISOR')) { master = c.name; el.classList.add('master'); }
      } else if (c.kind === 'choice') {
        el.innerHTML = `<div class="ctl-row"><span class="ctl-label">${c.label}${help}</span></div>
          <div class="seg">${c.options.map((o) => `<button data-v="${o.value}">${o.label}</button>`).join('')}</div>`;
        $$('.seg button', el).forEach((b) => (b.onclick = () => setValue(c.name, +b.dataset.v)));
        controls[c.name] = { def: c, set: (v) => $$('.seg button', el).forEach((b) => b.classList.toggle('on', +b.dataset.v === +v)) };
      }
      body.appendChild(el);
    }
    if (g.id === 'wheels') { const f = document.createElement('div'); f.className = 'fit'; f.id = 'fit'; body.appendChild(f); }
    if (master) box.dataset.master = master;
    root.appendChild(box);
  }
  syncSidebar();
}

function syncSidebar() {
  for (const [n, c] of Object.entries(controls)) c.set(state.values[n]);
  for (const box of $$('.group')) {
    const m = box.dataset.master;
    box.classList.toggle('off', !!m && !state.values[m]);
  }
  $('#section-tabs [data-sec=rear]').hidden = !state.values.REAR;
  if (!state.values.REAR && state.sectionTab === 'rear') state.sectionTab = 'main';
  updateSummary();
}

function snap(name, v) {
  const c = ctlDefs[name];
  if (!c) return v;
  if (c.kind === 'slider') {
    v = clamp(v, c.min, c.max);
    v = Math.round(v / c.step) * c.step;
    return +v.toFixed(4);
  }
  return v;
}

function setValue(name, v, { quiet = false } = {}) {
  state.values[name] = snap(name, v);
  if (name === 'SHOW_SEAMS') {                 // only the view changes: no rebuild
    viewer.showSeams(state.values.SHOW_SEAMS);
    syncSidebar();
    postJSON('/api/save', { values: state.values }).catch(() => {});
    return;
  }
  if (!quiet) {
    syncSidebar();
    drawSection();
    schedule();
  }
}

// ------------------------------------------------------------------ preview pipeline
let refreshTimer = null, saveTimer = null;
function schedule(delay = 280) {
  clearTimeout(refreshTimer);
  refreshTimer = setTimeout(refresh, delay);
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => postJSON('/api/save', { values: state.values }).catch(() => {}), 900);
  setStatus('busy', 'Updating…');
}

async function refresh() {
  const my = ++state.seq;
  const values = { ...state.values };
  let p;
  try { p = await postJSON('/api/preview', { values }); } catch (e) { setStatus('err', 'Lost the connection to the app - is its window still open?'); return; }
  if (my !== state.seq || p.superseded) return;
  if (p.error) {
    state.error = p.error;
    setStatus('err', 'Not possible: ' + p.error);
    toast(`<b>Not possible with these settings.</b> ${escapeHTML(p.error)}`);
    drawSection();
    return;
  }
  state.error = null; hideToast();
  state.data = p.data;
  drawSection();
  updateFit();
  if (p.data.fit) viewer.setWheels(p.data.fit);
  setStatus('busy', 'Updating 3D…');
  let r;
  try { r = await fetch('/api/mesh', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ values }) }); }
  catch (e) { setStatus('err', 'Lost the connection to the app'); return; }
  if (my !== state.seq) return;
  if (!r.ok) {
    const j = await r.json().catch(() => ({}));
    if (j.superseded) return;
    setStatus('err', 'Could not build the 3D view: ' + (j.error || r.status));
    return;
  }
  const buf = await r.arrayBuffer();
  if (my !== state.seq) return;
  viewer.setFlares(parseMesh(buf), values);
  viewer.showSeams(state.values.SHOW_SEAMS);
  setStatus('ok', 'Up to date');
}

function parseMesh(buf) {
  const dv = new DataView(buf);
  const hl = dv.getUint32(0, true);
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, hl)));
  const base = 4 + hl, out = {};
  for (const p of head.parts) out[p.name] = new Float32Array(buf, base + p.offset, p.count);
  return out;
}

const escapeHTML = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// ------------------------------------------------------------------ wheel & tyre fitment readout
function updateFit() {
  const box = $('#fit'), f = state.data && state.data.fit, v = state.values;
  if (!box || !f) return;
  const sgn = (n) => (n > 0 ? '+' : n < 0 ? '−' : '±') + Math.abs(n).toFixed(0);
  const cov = (c) => c == null ? '' : c >= 5 ? `<b class="good">${c.toFixed(0)} mm inside</b>` :
    c >= 0 ? `<b class="warn">${c.toFixed(0)} mm inside</b>` : `<b class="bad">pokes out ${(-c).toFixed(0)} mm</b>`;
  const gap = (g, g0) => `<b class="${g >= 10 ? 'good' : g >= 0 ? 'warn' : 'bad'}">${g.toFixed(0)} mm</b> <span class="dim">(stock ${g0.toFixed(0)})</span>`;
  const size = `${v.TYRE_W}/${v.TYRE_AR}R${v.RIM_D} · ${v.RIM_D}×${v.RIM_W} ET${v.RIM_ET >= 0 ? '+' : ''}${v.RIM_ET}` + (v.SPACER ? ` · ${v.SPACER} mm spacers` : '');
  const minCov = Math.min(f.cover_front, f.cover_rear == null ? 1e9 : f.cover_rear);
  box.innerHTML = `<div class="fit-title">${size}</div>
    <div class="fit-row"><span>Tyre height</span><b>${f.dia.toFixed(0)} mm</b> <span class="dim">${sgn(f.dia - 2 * (f.radius - f.dr))} vs stock</span></div>
    <div class="fit-row"><span>Sidewall sits</span><b>${sgn(f.outer_x - f.stock_outer_x)} mm</b> <span class="dim">out vs stock</span></div>
    <div class="fit-row"><span>Front flare covers</span>${cov(f.cover_front)}</div>
    ${f.cover_rear == null ? '' : `<div class="fit-row"><span>Rear flare covers</span>${cov(f.cover_rear)}</div>`}
    <div class="fit-row"><span>Room above, front</span>${gap(f.top_gap_front, f.top_gap_front_stock)}</div>
    <div class="fit-row"><span>Room above, rear</span>${gap(f.top_gap_rear, f.top_gap_rear_stock)}</div>
    ${f.rear_flare_gap == null ? '' : `<div class="fit-row"><span>Under rear flare</span><b class="${f.rear_flare_gap >= 40 ? 'good' : f.rear_flare_gap >= 15 ? 'warn' : 'bad'}">${f.rear_flare_gap.toFixed(0)} mm</b> <span class="dim">tyre is outboard</span></div>`}
    <div class="fit-row"><span>Speedo reads</span><b>${Math.abs(f.speedo) < 0.5 ? 'as stock' : (f.speedo > 0 ? f.speedo.toFixed(1) + '% slow' : (-f.speedo).toFixed(1) + '% fast')}</b></div>
    ${minCov < 5 ? `<button class="btn small primary" id="btn-fit">Make the flares cover these tyres</button>` : ''}
    <div class="fit-note">Room above is at ride height (set Front / Rear ride height to match your truck) - allow for bump travel.</div>`;
  const b = $('#btn-fit');
  if (b) b.onclick = () => { setValue('FLARE_OUT', Math.ceil(v.FLARE_OUT - minCov + 6)); toast('Flares now stand out ' + state.values.FLARE_OUT + ' mm.', 2500); };
}

// ------------------------------------------------------------------ 3D viewer
const PAINT_DEFAULT = '#ebe5d5';   // a slight cream, like Honda NH-528
const FINISHES = {
  satin: { color: '#1b1d20', roughness: 0.48, metalness: 0.0, clearcoat: 0.25 },
  raw: { color: '#e0a46c', roughness: 0.72, metalness: 0.0, clearcoat: 0 },
  grey: { color: '#6d7178', roughness: 0.82, metalness: 0.0, clearcoat: 0 },
  white: { color: '#efe9da', roughness: 0.36, metalness: 0.0, clearcoat: 0.5 },
  paint: { color: null, roughness: 0.32, metalness: 0.05, clearcoat: 0.6 },
};
const VIEWS = {
  front34: { pos: [3900, -5050, 1750], target: [60, -560, 470] },
  side: { pos: [7800, -90, 700], target: [0, -90, 470] },
  front: { pos: [0, -6600, 820], target: [0, -1300, 560] },
  rear34: { pos: [4100, 5500, 1950], target: [60, 600, 470] },
  wheel: { pos: [2350, -2350, 850], target: [600, -1000, 380] },
  roof: { pos: [2300, -3300, 2350], target: [0, -1050, 1500] },
};

const viewer = (() => {
  const canvas = $('#view');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(renderer), 0.04).texture;

  const camera = new THREE.PerspectiveCamera(28, 1, 30, 60000);
  camera.up.set(0, 0, 1);
  camera.position.set(...VIEWS.front34.pos);
  const controls = new OrbitControls(camera, canvas);
  controls.target.set(...VIEWS.front34.target);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 500;
  controls.maxDistance = 16000;
  controls.maxPolarAngle = Math.PI * 0.53;
  controls.zoomSpeed = 1.1;

  const hemi = new THREE.HemisphereLight(0xdfe8ff, 0x23262b, 0.55);
  hemi.position.set(0, 0, 1);
  scene.add(hemi);
  const key = new THREE.DirectionalLight(0xffffff, 2.4);
  key.position.set(2600, -2200, 4200);
  key.castShadow = true;
  key.shadow.mapSize.set(4096, 4096);
  Object.assign(key.shadow.camera, { left: -2300, right: 2300, top: 2300, bottom: -2300, near: 100, far: 12000 });
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 2.5;
  scene.add(key, key.target);
  const rim = new THREE.DirectionalLight(0xb9d1ff, 0.7);
  rim.position.set(-3000, 3000, 1600);
  scene.add(rim);

  // studio floor: soft spot of light + contact shadow
  const floorTex = (() => {
    const c = document.createElement('canvas'); c.width = c.height = 512;
    const g = c.getContext('2d');
    const grd = g.createRadialGradient(256, 256, 0, 256, 256, 256);
    grd.addColorStop(0, 'rgba(70,80,96,0.55)'); grd.addColorStop(0.55, 'rgba(40,46,56,0.25)'); grd.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = grd; g.fillRect(0, 0, 512, 512);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  })();
  const floor = new THREE.Mesh(new THREE.CircleGeometry(4200, 96), new THREE.MeshBasicMaterial({ map: floorTex, transparent: true, depthWrite: false }));
  floor.position.z = -0.5;
  scene.add(floor);
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(14000, 14000), new THREE.ShadowMaterial({ opacity: 0.42 }));
  shadow.receiveShadow = true;
  shadow.position.z = 0;
  scene.add(shadow);

  const bodyMat = new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.34, metalness: 0.05, clearcoat: 0.55, clearcoatRoughness: 0.25, side: THREE.DoubleSide, envMapIntensity: 0.9 });
  const flareMat = new THREE.MeshPhysicalMaterial({ color: FINISHES.satin.color, roughness: 0.48, metalness: 0, clearcoat: 0.25, side: THREE.DoubleSide, envMapIntensity: 1.0 });
  let body = null, bodyRegion = null;
  let paint = PAINT_DEFAULT, finish = 'satin';
  const flareGroup = new THREE.Group();
  scene.add(flareGroup);
  const seamGroup = new THREE.Group();          // where the printed pieces join (Print card: Show seams)
  scene.add(seamGroup);
  const seamMat = new THREE.LineBasicMaterial({ color: 0xff5a1f });
  function showSeams(on) { seamGroup.visible = !!on; }

  // The scan's windows and side mirrors (measured from body.npy; x is the distance out from the middle), drawn glossy
  // black per pixel in the body's shader, so the edges are clean lines however the scan's triangles run.
  bodyMat.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vScan;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvScan = position;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
varying vec3 vScan;
float scanGlass(vec3 p) {
  float x = abs(p.x), y = p.y, z = p.z;
  // windscreen: one leaning surface from y -1120 at the top (z 1575) to -1475 at the bottom (z 1100), inside the pillars
  if (x < 545.0 && z > 1095.0 && z < 1568.0 && abs(y - (-1120.0 - (1575.0 - z) * 0.747)) < 22.0) return 1.0;
  // door windows: inset from the door skin, leaning in towards the top (x 642 at z 1162 to 560 at z 1512)
  if (y < -555.0 && z > 1110.0 && z < 1550.0 && abs(x - (560.0 + (1512.0 - z) * 0.234)) < 10.0
      && y > -1145.0 - (1500.0 - z) * 0.55) return 1.0;   // ... and behind the A-pillar
  // rear window: recessed into the back of the cab
  if (y > -382.0 && y < -318.0) {
    vec2 q = abs(vec2(x, z - 1365.0)) - vec2(460.0 - 45.0, 155.0 - 45.0);
    if (length(max(q, 0.0)) < 45.0) return 1.0;               // rounded rectangle, corners r 45
  }
  // side mirror heads: out past the door skin (~680) at mirror height
  if (x > 690.0 && z > 1015.0 && z < 1260.0 && y > -1335.0 && y < -1180.0) return 1.0;
  return 0.0;
}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
float glassHere = scanGlass(vScan);
diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.012, 0.014, 0.018), glassHere);`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
roughnessFactor = mix(roughnessFactor, 0.06, glassHere);`);
  };

  function setBody(buf) {
    const dv = new DataView(buf);
    const nv = dv.getUint32(0, true), ni = dv.getUint32(4, true);
    const pos = new Float32Array(buf, 8, nv * 3);
    const idx = new Uint32Array(buf, 8 + nv * 12, ni);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    g.computeVertexNormals();
    // colour regions: tyres, wheels, underneath, paint
    bodyRegion = new Uint8Array(nv);
    const W = [[-805, 257], [1100, 258]];
    for (let i = 0; i < nv; i++) {
      const x = Math.abs(pos[3 * i]), y = pos[3 * i + 1], z = pos[3 * i + 2];
      let reg = 0;
      for (const [wy, wz] of W) {
        const r = Math.hypot(y - wy, z - wz);
        if (r < 262 && x > 470) { reg = r < 168 && x > 560 ? 2 : 1; break; }
      }
      if (!reg && z < 236) reg = 3;
      bodyRegion[i] = reg;
    }
    const keepIdx = [];
    for (let t = 0; t < ni; t += 3) {
      const ia = idx[t], ib = idx[t + 1], ic = idx[t + 2];
      const a = bodyRegion[ia], b = bodyRegion[ib], c = bodyRegion[ic];
      if ((a === 1 || a === 2) && (b === 1 || b === 2) && (c === 1 || c === 2)) continue;
      keepIdx.push(ia, ib, ic);
    }
    g.setIndex(new THREE.BufferAttribute(new Uint32Array(keepIdx), 1));
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(nv * 3), 3));
    body = new THREE.Mesh(g, bodyMat);
    body.castShadow = true; body.receiveShadow = true;
    scene.add(body);
    applyPaint();
  }

  function applyPaint() {
    if (!body) return;
    const col = body.geometry.attributes.color;
    const P = new THREE.Color(paint), TY = new THREE.Color('#151618'), RIM = new THREE.Color('#b8bcc2'), UN = new THREE.Color('#26282c');
    const C = [P, TY, RIM, UN];
    for (let i = 0; i < bodyRegion.length; i++) { const c = C[bodyRegion[i]]; col.setXYZ(i, c.r, c.g, c.b); }
    col.needsUpdate = true;
    if (finish === 'paint') flareMat.color.set(paint);
  }

  function setPaint(hex) { paint = hex; applyPaint(); }
  function setFinish(name) {
    finish = name;
    const f = FINISHES[name];
    flareMat.color.set(f.color || paint);
    flareMat.roughness = f.roughness; flareMat.metalness = f.metalness; flareMat.clearcoat = f.clearcoat;
  }

  // wheels and tyres, built from the fitment numbers
  // two-sided, so no face of the tyres and wheels can be seen through from either side
  const tyreMat = new THREE.MeshStandardMaterial({ color: 0x18191b, roughness: 0.92, metalness: 0, side: THREE.DoubleSide });
  const rimMat = new THREE.MeshPhysicalMaterial({ color: 0xc9ccd1, roughness: 0.28, metalness: 0.85, clearcoat: 0.3, side: THREE.DoubleSide });
  const hubMat = new THREE.MeshStandardMaterial({ color: 0x2a2c30, roughness: 0.6, metalness: 0.4, side: THREE.DoubleSide });
  const wheelGroup = new THREE.Group();
  scene.add(wheelGroup);
  let wheelKey = '';
  function tyreGeometry(R, rIn, W) {
    const c = Math.min(W * 0.16, (R - rIn) * 0.3), pts = [], hw = W / 2;
    const bulge = Math.min(W * 0.04, 6);
    pts.push(new THREE.Vector2(rIn, -hw * 0.86));
    for (let i = 1; i <= 8; i++) { const t = i / 8; pts.push(new THREE.Vector2(rIn + (R - c - rIn) * t, -hw - bulge * Math.sin(Math.PI * t))); }
    for (let i = 1; i <= 6; i++) { const q = Math.PI / 2 * (1 - i / 6); pts.push(new THREE.Vector2(R - c + c * Math.cos(q), -hw + c - c * Math.sin(q))); }
    const grooves = [-0.25, 0, 0.25];
    for (const gx of grooves) {
      const x = gx * W;
      pts.push(new THREE.Vector2(R, x - 4), new THREE.Vector2(R - 5, x - 3), new THREE.Vector2(R - 5, x + 3), new THREE.Vector2(R, x + 4));
    }
    for (let i = 0; i <= 6; i++) { const q = Math.PI / 2 * (i / 6); pts.push(new THREE.Vector2(R - c + c * Math.cos(q), hw - c + c * Math.sin(q))); }
    for (let i = 1; i <= 8; i++) { const t = i / 8; pts.push(new THREE.Vector2(R - c - (R - c - rIn) * t, hw + bulge * Math.sin(Math.PI * t))); }
    pts.push(new THREE.Vector2(rIn, hw * 0.86));
    const g = new THREE.LatheGeometry(pts, 96);
    g.rotateZ(-Math.PI / 2);          // lathe axis (y) -> truck x
    return g;
  }
  function rimGroup(rimR, rimW, faceX) {
    const grp = new THREE.Group();
    const barrel = new THREE.CylinderGeometry(rimR, rimR, rimW, 64, 1, true);
    barrel.rotateZ(Math.PI / 2);
    grp.add(new THREE.Mesh(barrel, rimMat));
    for (const sx of [-1, 1]) {        // flanges
      const fl = new THREE.TorusGeometry(rimR + 2, 4, 10, 64);
      fl.rotateY(Math.PI / 2); fl.translate(sx * rimW / 2, 0, 0);
      grp.add(new THREE.Mesh(fl, rimMat));
    }
    const face = new THREE.Shape(); face.absarc(0, 0, rimR - 1, 0, Math.PI * 2, false);
    const nWin = 6;
    for (let i = 0; i < nWin; i++) {
      const a = (i / nWin) * Math.PI * 2, h = new THREE.Path();
      h.absellipse(Math.cos(a) * rimR * 0.62, Math.sin(a) * rimR * 0.62, rimR * 0.2, rimR * 0.24, 0, Math.PI * 2, true, a);
      face.holes.push(h);
    }
    const ch = new THREE.Path(); ch.absarc(0, 0, 28, 0, Math.PI * 2, true); face.holes.push(ch);
    const fg = new THREE.ExtrudeGeometry(face, { depth: 5, bevelEnabled: true, bevelThickness: 2, bevelSize: 2, bevelSegments: 2, curveSegments: 48 });
    fg.rotateY(Math.PI / 2); fg.translate(faceX, 0, 0);
    grp.add(new THREE.Mesh(fg, rimMat));
    const cap = new THREE.CylinderGeometry(30, 34, 14, 32); cap.rotateZ(Math.PI / 2); cap.translate(faceX + 4, 0, 0);
    grp.add(new THREE.Mesh(cap, hubMat));
    return grp;
  }
  function setWheels(fit) {
    const key = JSON.stringify([fit.radius, fit.section, fit.centre_x, fit.rim_r, fit.rim_w, fit.face_x, fit.dr, fit.front_wheel, fit.rear_wheel]);
    if (key === wheelKey) return;
    wheelKey = key;
    for (const m of [...wheelGroup.children]) { m.traverse((o) => o.geometry && o.geometry.dispose()); wheelGroup.remove(m); }
    const beadR = fit.rim_r - 12;
    const tg = tyreGeometry(fit.radius, beadR, fit.section);
    const faceX = fit.face_x - fit.centre_x + 4;   // spoke face, just outside the hub mounting face
    for (const [wy, wz] of [fit.front_wheel, fit.rear_wheel]) {
      for (const side of [1, -1]) {
        const w = new THREE.Group();
        const t = new THREE.Mesh(tg, tyreMat); t.castShadow = true; t.receiveShadow = true;
        w.add(t);
        const r = rimGroup(beadR, fit.rim_w, Math.min(faceX, fit.rim_w / 2 - 6));
        r.traverse((o) => { if (o.isMesh) o.castShadow = true; });
        w.add(r);
        w.position.set(fit.centre_x, wy, wz);
        const p = new THREE.Group(); p.add(w); p.scale.x = side;
        wheelGroup.add(p);
      }
    }
    // the truck sits higher (or lower) on different tyres and ride heights: move the floor instead of the
    // truck, tilted to touch both axles' tyres when the front and rear ride heights differ
    const [gF, gR] = fit.ground || [fit.front_wheel[1] - fit.radius + 3, fit.rear_wheel[1] - fit.radius + 3];
    const yF = fit.front_wheel[0], yR = fit.rear_wheel[0];
    const tilt = Math.atan2(gR - gF, yR - yF);
    const z0 = gF - yF * Math.tan(tilt);            // floor height under y = 0, where the floor is centred
    floor.rotation.x = tilt; floor.position.z = z0 - 0.5 / Math.cos(tilt);
    shadow.rotation.x = tilt; shadow.position.z = z0;
  }

  function setFlares(parts, values) {
    for (const m of [...flareGroup.children]) { m.geometry.dispose(); flareGroup.remove(m); }
    for (const m of [...seamGroup.children]) { m.geometry.dispose(); seamGroup.remove(m); }
    for (const [name, arr] of Object.entries(parts)) {
      if (name === 'seams') {
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.BufferAttribute(arr, 3));
        for (const side of [1, -1]) { const l = new THREE.LineSegments(g, seamMat); l.scale.x = side; seamGroup.add(l); }
        continue;
      }
      let g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(arr, 3));
      g = toCreasedNormals(g, (32 * Math.PI) / 180);
      for (const side of name.startsWith('one_') ? [1] : [1, -1]) {   // one_*: shown as it is (not mirrored)
        const m = new THREE.Mesh(g, flareMat);
        m.scale.x = side;
        m.castShadow = true; m.receiveShadow = true;
        m.name = name;
        flareGroup.add(m);
      }
    }
  }

  // camera moves
  let anim = null;
  function go(name) {
    const v = VIEWS[name]; if (!v) return;
    anim = { t0: performance.now(), dur: 750, p0: camera.position.clone(), t0v: controls.target.clone(),
             p1: new THREE.Vector3(...v.pos), t1: new THREE.Vector3(...v.target) };
  }
  const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

  function resize() {
    const r = canvas.parentElement.getBoundingClientRect();
    renderer.setSize(r.width, r.height, false);
    camera.aspect = r.width / Math.max(r.height, 1);
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(canvas.parentElement);
  resize();

  function frame(now) {
    if (anim) {
      const t = Math.min(1, (now - anim.t0) / anim.dur), k = ease(t);
      camera.position.lerpVectors(anim.p0, anim.p1, k);
      controls.target.lerpVectors(anim.t0v, anim.t1, k);
      if (t >= 1) anim = null;
    }
    controls.update();
    renderer.render(scene, camera);
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  controls.addEventListener('start', () => { anim = null; $$('#views button').forEach((b) => b.classList.remove('on')); });

  function snapshot() {
    // pictures get the app's backdrop instead of a transparent background
    const bg = scene.background; scene.background = new THREE.Color('#0e1115');
    renderer.render(scene, camera);
    const url = canvas.toDataURL('image/png');
    scene.background = bg; return url;
  }
  return { showSeams, setBody, setFlares, setWheels, setPaint, setFinish, go, snapshot, camera, controls, scene };
})();

// ------------------------------------------------------------------ cross-section editor
const sec = $('#section');
function el(tag, attrs = {}, parent = sec) {
  const e = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  parent.appendChild(e);
  return e;
}

function drawSection() {
  const d = state.data, v = state.values;
  if (!state.schema || v.FLARE_OUT == null) return;   // nothing to draw until the settings have loaded
  const W = sec.clientWidth || 400, H = sec.clientHeight || 300;
  sec.setAttribute('viewBox', `0 0 ${W} ${H}`);
  sec.innerHTML = '';
  const defs = el('defs');
  defs.innerHTML = `<pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="8" height="8" fill="#1a1f26"/><line x1="0" y1="0" x2="0" y2="8" stroke="#2a313b" stroke-width="3"/></pattern>
    <marker id="arr" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M0 1 L9 5 L0 9z" fill="#9aa3b1"/></marker>`;
  const rearTab = state.sectionTab === 'rear' && d && d.rear_profile;
  $$('#section-tabs button').forEach((b) => b.classList.toggle('on', b.dataset.sec === (rearTab ? 'rear' : 'main')));
  const live = faceOutline(v);
  const prof = d ? (rearTab ? d.rear_profile : d.front_profile) : live.pts;
  const editable = !rearTab;
  // frame: keep it steady while dragging
  if (!state.drag || !state.xf) {
    const ss = prof.map((p) => p[0]).concat(live.pts.map((p) => p[0]));
    const ws = prof.map((p) => p[1]).concat(live.pts.map((p) => p[1]));
    const smin = Math.min(...ss, -35) - 4, smax = Math.max(...ss, 65) + 8;
    const wmin = -30, wmax = Math.max(...ws, 60) + 16;
    const sc = Math.min((W - 40) / (wmax - wmin), (H - 46) / (smax - smin));
    const ox = 20 - wmin * sc + ((W - 40) - (wmax - wmin) * sc) / 2;
    const oy = 16 + smax * sc;
    state.xf = { ox, oy, sc, smin, smax, wmin, wmax };
  }
  const { ox, oy, sc, smin, smax, wmin, wmax } = state.xf;
  const X = (w) => ox + w * sc, Y = (s) => oy - s * sc;
  const P = (p) => `${X(p[1]).toFixed(1)},${Y(p[0]).toFixed(1)}`;
  // grid
  for (let w = Math.ceil(wmin / 10) * 10; w <= wmax; w += 10) el('line', { x1: X(w), y1: Y(smax + 20), x2: X(w), y2: Y(smin - 20), class: 'sec-grid' });
  for (let s = Math.ceil(smin / 10) * 10; s <= smax + 10; s += 10) el('line', { x1: X(wmin - 10), y1: Y(s), x2: X(wmax + 10), y2: Y(s), class: 'sec-grid' });
  // body
  el('rect', { x: X(wmin - 20), y: Y(smax + 30), width: X(0) - X(wmin - 20), height: Y(0) - Y(smax + 30), class: 'sec-body' });
  el('line', { x1: X(wmin - 20), y1: Y(0), x2: X(6), y2: Y(0), class: 'sec-bodyline' });
  el('text', { x: X(wmin) + 4, y: Y(smax) + 12, class: 'sec-text b' }).textContent = rearTab ? 'bed rail' : 'body';
  el('text', { x: X(wmin) + 4, y: Y(0) + 14, class: 'sec-text' }).textContent = rearTab ? 'edge of the opening' : 'edge of the opening';
  // profile
  el('polygon', { points: prof.map(P).join(' '), class: 'sec-prof' });
  if (state.drag) el('polygon', { points: live.pts.map(P).join(' '), class: 'sec-live' });
  // mounting detail
  if (d && !state.drag && !rearTab && v.HOLES_PER_SEG > 0) {
    if (d.foot) {
      const [s0, s1, thk, cs] = d.foot, r = v.HOLE_D / 2;
      el('line', { x1: X(0), y1: Y(s1), x2: X(0), y2: Y(s0), class: 'sec-tape' });
      el('rect', { x: X(-14), y: Y(cs + r * 0.7), width: X(thk + 0.5) - X(-14), height: Y(cs - r * 0.7) - Y(cs + r * 0.7), class: 'sec-clip' });
      el('rect', { x: X(thk), y: Y(cs + r * 1.7), width: X(thk + 2.5) - X(thk), height: Y(cs - r * 1.7) - Y(cs + r * 1.7), class: 'sec-clip' });
    }
  }
  // dimension: stands out
  const yb = Y(smin) - 6;
  el('line', { x1: X(0), y1: yb, x2: X(v.FLARE_OUT), y2: yb, class: 'sec-dim' });
  el('text', { x: (X(0) + X(v.FLARE_OUT)) / 2, y: yb - 6, class: 'sec-text', 'text-anchor': 'middle' }).textContent = `${fmt(v.FLARE_OUT, { step: 1 })} mm out`;
  const info = el('text', { x: W - 12, y: 20, class: 'sec-text', 'text-anchor': 'end' });
  info.textContent = rearTab ? 'steeper face to clear a folded-flat bed side' : `face ${fmt(v.FACE_ANGLE, { step: 1 })}° · curve ${v.FACE_C1 >= 0 ? '+' : ''}${v.FACE_C1} / ${v.FACE_C2 >= 0 ? '+' : ''}${v.FACE_C2} mm`;
  $('#section-hint').textContent = rearTab
    ? 'Along the top of the rear flare the face is steeper so it fits under a bed side folded out flat.'
    : (v.HOLES_PER_SEG > 0 ? 'Drag the handles to shape the face · red = tape on the mounting foot, yellow = trim clip' : 'Drag the handles to shape the face');
  if (!editable) return;
  // handles
  const sh = live.shape;
  el('line', { x1: X(sh.B[1]), y1: Y(sh.B[0]), x2: X(sh.C1[1]), y2: Y(sh.C1[0]), class: 'sec-guide' });
  el('line', { x1: X(sh.T[1]), y1: Y(sh.T[0]), x2: X(sh.C2[1]), y2: Y(sh.C2[0]), class: 'sec-guide' });
  const handles = { B: sh.B, C1: sh.C1, C2: sh.C2, lip: sh.lip };
  const tips = { B: 'face angle', C1: 'curve near body', C2: 'curve near lip', lip: 'stands out · overhang' };
  for (const [name, p] of Object.entries(handles)) {
    const g = el('g', { class: 'handle' + (state.drag === name ? ' drag' : ''), 'data-h': name, transform: `translate(${X(p[1])},${Y(p[0])})` });
    el('circle', { r: 15, class: 'hit' }, g);
    if (name === 'B') el('rect', { x: -6, y: -6, width: 12, height: 12, rx: 2, class: 'vis' }, g);
    else if (name === 'lip') el('path', { d: 'M0 -8 L8 0 L0 8 L-8 0Z', class: 'vis' }, g);
    else el('circle', { r: 6.5, class: 'vis' }, g);
    const t = el('title', {}, g); t.textContent = tips[name];
    if (state.drag === name) el('text', { x: 12, y: -12, class: 'sec-text b' }, g).textContent = tips[name];
  }
}

function sectionPoint(e) {
  const r = sec.getBoundingClientRect();
  const vb = sec.viewBox.baseVal;
  const x = ((e.clientX - r.left) / r.width) * vb.width, y = ((e.clientY - r.top) / r.height) * vb.height;
  const { ox, oy, sc } = state.xf;
  return { s: (oy - y) / sc, w: (x - ox) / sc };
}

sec.addEventListener('pointerdown', (e) => {
  const h = e.target.closest('.handle');
  if (!h) return;
  state.drag = h.dataset.h;
  sec.setPointerCapture(e.pointerId);
  drawSection();
});
sec.addEventListener('pointermove', (e) => {
  if (!state.drag) return;
  const { s, w } = sectionPoint(e);
  const v = state.values;
  if (state.drag === 'B') {
    const run = Math.max(s + v.REACH_IN, 1e-3);
    setValue('FACE_ANGLE', Math.round((Math.atan2(v.FLARE_OUT - EDGE_T, run) * 180) / Math.PI), { quiet: true });
  } else if (state.drag === 'lip') {
    setValue('FLARE_OUT', Math.round(w), { quiet: true });
    setValue('REACH_IN', Math.round(-s), { quiet: true });
  } else {
    const k = state.drag.slice(-1);
    const sh = faceOuter(v.FLARE_OUT, v.REACH_IN, v.FACE_ANGLE, v.THK, v.FACE_U1, v.FACE_C1, v.FACE_U2, v.FACE_C2);
    const dp = [s - sh.B[0], w - sh.B[1]];
    const u = (dp[0] * sh.chord[0] + dp[1] * sh.chord[1]) / (sh.L * sh.L);
    const o = dp[0] * sh.nrm[0] + dp[1] * sh.nrm[1];
    const def = ctlDefs['FACE_C' + k];
    const trial = { ...v, ['FACE_U' + k]: clamp(u, 0.05, 0.95), ['FACE_C' + k]: clamp(o, def.min, def.max) };
    const cl = faceOuter(trial.FLARE_OUT, trial.REACH_IN, trial.FACE_ANGLE, trial.THK, trial.FACE_U1, trial.FACE_C1, trial.FACE_U2, trial.FACE_C2);
    state.values['FACE_U' + k] = clamp(cl['u' + k], 0.05, 0.95);
    setValue('FACE_C' + k, Math.round(cl['o' + k] * 2) / 2, { quiet: true });
  }
  syncSidebar();
  drawSection();
  schedule(450);
});
const endDrag = () => {
  if (!state.drag) return;
  state.drag = null; state.xf = null;
  drawSection();
  schedule(0);
};
sec.addEventListener('pointerup', endDrag);
sec.addEventListener('pointercancel', endDrag);
$$('#section-tabs button').forEach((b) => (b.onclick = () => { state.sectionTab = b.dataset.sec; state.xf = null; drawSection(); }));
new ResizeObserver(() => { if (!state.drag) { state.xf = null; drawSection(); } }).observe(sec);

// ------------------------------------------------------------------ print files drawer
const drawer = $('#drawer');
function openDrawer() { drawer.classList.add('open'); drawer.setAttribute('aria-hidden', 'false'); updateSummary(); loadFiles(); }
$('#btn-generate').onclick = openDrawer;
$('#btn-files').onclick = openDrawer;
$('#btn-close-drawer').onclick = () => { drawer.classList.remove('open'); drawer.setAttribute('aria-hidden', 'true'); };

function updateSummary() {
  const v = state.values;
  if (!v || !$('#make-summary')) return;
  const items = [['WHEEL_FL', 'Front left', v.FRONT], ['WHEEL_FR', 'Front right', v.FRONT], ['WHEEL_RL', 'Rear left', v.REAR], ['WHEEL_RR', 'Rear right', v.REAR], ['WHEEL_LIP', 'Bumper lip', v.FRONT_LIP], ['WHEEL_VISOR', 'Roof visor', v.VISOR]];
  const printer = (ctlDefs.PRINTER?.options || []).find((o) => o.value === v.PRINTER)?.label || '';
  const mat = (ctlDefs.MATERIAL?.options || []).find((o) => o.value === v.MATERIAL)?.label || '';
  $('#make-summary').innerHTML = items.map(([k, label, ok]) => `<span class="chip ${v[k] && ok ? '' : 'off'}">${label}</span>`).join('') +
    `<span class="chip">${printer} · ${mat}</span>`;
}

function fmtSize(n) { return n > 1e6 ? (n / 1e6).toFixed(1) + ' MB' : Math.round(n / 1e3) + ' kB'; }
function ago(t) {
  const s = Date.now() / 1000 - t;
  if (s < 60) return 'just now';
  if (s < 3600) return Math.round(s / 60) + ' min ago';
  if (s < 86400) return Math.round(s / 3600) + ' h ago';
  return new Date(t * 1000).toLocaleDateString();
}
let freshSince = 0;
async function loadFiles() {
  const j = await getJSON('/api/files').catch(() => ({ files: [] }));
  const box = $('#files');
  if (!j.files.length) { box.innerHTML = '<div class="empty">No 3MF files yet - press “Make the 3MF files”.</div>'; return; }
  box.innerHTML = j.files.map((f) => `
    <div class="file ${f.mtime >= freshSince && freshSince ? 'fresh' : ''}">
      <div class="fi">3MF</div>
      <div style="min-width:0"><div class="fn" title="${escapeHTML(f.name)}">${escapeHTML(f.name.replace(/\.3mf$/i, '').replace(/_/g, ' '))}</div>
        <div class="fm">${fmtSize(f.size)} · ${ago(f.mtime)}</div></div>
      <div class="fa">
        <button class="btn small ghost" data-open="${escapeHTML(f.name)}" title="Open in Bambu Studio (or your default 3MF app)">Open</button>
        <a class="btn small" href="/3mf/${encodeURIComponent(f.name)}" download title="Download">Save</a>
      </div>
    </div>`).join('');
  $$('[data-open]', box).forEach((b) => (b.onclick = () => postJSON('/api/open', { file: b.dataset.open })));
}
$('#btn-folder').onclick = () => postJSON('/api/open', {});

let jobPoll = null;
$('#btn-make').onclick = async () => {
  const j = await postJSON('/api/generate', { values: state.values });
  if (j.error) { toast(escapeHTML(j.error), 4000); return; }
  freshSince = Date.now() / 1000 - 2;
  $('#log').hidden = false; $('#log').innerHTML = '';
  $('#progress').hidden = false;
  $('#btn-make').disabled = true; $('#btn-make').textContent = 'Making the files…';
  $('#btn-cancel').hidden = false;
  let since = 0;
  clearInterval(jobPoll);
  jobPoll = setInterval(async () => {
    const s = await getJSON('/api/job?since=' + since).catch(() => null);
    if (!s || !s.id) return;
    since = s.next;
    const log = $('#log');
    for (const line of s.log) {
      const d = document.createElement('div');
      d.textContent = line;
      if (/^[A-Z_ ]+:/.test(line)) d.className = 'hl';
      if (/^Done\./.test(line)) d.className = 'ok';
      if (/error|not possible|could not|traceback/i.test(line)) d.className = 'er';
      log.appendChild(d);
    }
    log.scrollTop = log.scrollHeight;
    $('#btn-make').textContent = `Making the files… ${Math.round(s.elapsed)} s`;
    if (s.done) {
      clearInterval(jobPoll);
      $('#progress').hidden = true;
      $('#btn-cancel').hidden = true;
      $('#btn-make').disabled = false; $('#btn-make').textContent = 'Make the 3MF files';
      if (s.ok) { setStatus('ok', 'Print files ready'); }
      else { toast(`<b>Could not make the files.</b> ${escapeHTML(s.error || '')}`, 8000); }
      loadFiles();
    }
  }, 600);
};
$('#btn-cancel').onclick = () => postJSON('/api/cancel', {});

// ------------------------------------------------------------------ settings import / export / reset
$('#btn-export').onclick = () => {
  const blob = new Blob([JSON.stringify({ app: 'acty-flare-studio', version: state.schema.version, values: state.values }, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'acty-flares-settings.json'; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
};
$('#btn-import').onclick = () => $('#file-import').click();
$('#file-import').onchange = async (e) => {
  const f = e.target.files[0]; if (!f) return;
  try {
    const j = JSON.parse(await f.text());
    const vals = j.values || j;
    for (const k of Object.keys(state.schema.defaults)) if (k in vals && isFinite(+vals[k])) state.values[k] = snap(k, +vals[k]);
    syncSidebar(); state.xf = null; drawSection(); schedule(0);
    toast('Settings loaded.', 2500);
  } catch (err) { toast('That file is not a settings file.', 4000); }
  e.target.value = '';
};
$('#btn-reset').onclick = () => {
  state.values = { ...state.schema.defaults };
  syncSidebar(); state.xf = null; drawSection(); schedule(0);
};

// ------------------------------------------------------------------ view buttons, colours, picture
$$('#views button').forEach((b) => (b.onclick = () => { viewer.go(b.dataset.view); $$('#views button').forEach((x) => x.classList.toggle('on', x === b)); }));
window.addEventListener('keydown', (e) => {
  if (e.target.matches('input')) return;
  const map = { 1: 'front34', 2: 'side', 3: 'front', 4: 'rear34', 5: 'wheel', 6: 'roof' };
  if (map[e.key]) $(`#views [data-view=${map[e.key]}]`).click();
});
function pickSwatch(attr, value) {
  $$(`[data-${attr}]`).forEach((s) => s.classList.toggle('on', s.dataset[attr] === value));
  try { localStorage.setItem('acty-' + attr, value); } catch (e) { /* private window */ }
}
$$('[data-paint]').forEach((s) => (s.onclick = () => { viewer.setPaint(s.dataset.paint); pickSwatch('paint', s.dataset.paint); }));
$$('[data-finish]').forEach((s) => (s.onclick = () => { viewer.setFinish(s.dataset.finish); pickSwatch('finish', s.dataset.finish); }));
$('#btn-shot').onclick = () => {
  const a = document.createElement('a');
  a.href = viewer.snapshot(); a.download = 'acty-flares.png'; a.click();
};
// for the README screenshots: __acty.save('name') writes docs/name.png through the local server
window.__acty = { save: (name) => postJSON('/api/save-image', { name, data: viewer.snapshot() }), viewer, state };

// ------------------------------------------------------------------ start
async function start() {
  setStatus('busy', 'Loading…');
  try {
    state.schema = await getJSON('/api/schema');
  } catch (e) {
    setStatus('err', 'Could not reach the app - start it with app.py');
    return;
  }
  state.values = { ...state.schema.defaults, ...state.schema.saved };
  buildSidebar();
  drawSection();
  let paint = PAINT_DEFAULT, finish = 'satin';
  try { paint = localStorage.getItem('acty-paint') || paint; finish = localStorage.getItem('acty-finish') || finish; } catch (e) { /* ignore */ }
  viewer.setPaint(paint); viewer.setFinish(finish);
  pickSwatch('paint', paint); pickSwatch('finish', finish);
  refresh();
  try {
    const r = await fetch('/api/body');
    viewer.setBody(await r.arrayBuffer());
  } catch (e) {
    toast('Could not load the truck scan.', 5000);
  }
  viewer.setPaint(paint);
  $('#loading').classList.add('gone');
}
start();
