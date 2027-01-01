// The flight: every step moves the camera from one home star to the next, past every culture's ship. The star chart is the same space seen from far outside, to turn and zoom.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { steer } from './steer.js';
import { LIST, HIDE, NO3D, load, dispose } from '../viewer/load.js';

const FAR = 5;                                                                   // units per light year
const stops = [...document.querySelectorAll('.stop')].map((el, i) => {
  const [x, y, z] = el.dataset.at.split(',').map(Number), a = .6 + Math.sin(i * 2.4) * .2;
  return { el, name: el.dataset.set, pose: a + .75, at: new THREE.Vector3(x, z, -y).multiplyScalar(FAR), eye: new THREE.Vector3(Math.sin(a), .34, Math.cos(a)).normalize(),
    reach: +el.dataset.reach * FAR, light: new THREE.Color(el.dataset.light), sky: el.dataset.sky.split(',').map(c => new THREE.Color(c)) };
});
const views = [...document.querySelectorAll('.stop, .port')], launch = document.querySelector('.launch'), helm = document.querySelector('.helm');
const canvas = document.querySelector('#sky'), chart = document.querySelector('#chart'), names = document.querySelector('#names');
const phone = matchMedia('(pointer: coarse)').matches;
let renderer;
try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' }); } catch (e) {       // no 3D here: the same page, to scroll through
  document.body.classList.add('flat'); document.documentElement.classList.add('flat');
  const p = document.createElement('p'); p.className = 'lack'; p.textContent = NO3D; launch.querySelector('.cue').before(p);
  throw e;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, phone ? 1.5 : 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.shadowMap.enabled = true;
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(32, 1, .05, 6000);
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .04).texture;
scene.environmentIntensity = .28;
const sun = new THREE.DirectionalLight('#fff', 3.4), rim = new THREE.DirectionalLight('#fff', 2.4);
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.normalBias = .003; sun.shadow.bias = -.0003;
Object.assign(sun.shadow.camera, { left: -1.1, right: 1.1, top: 1.1, bottom: -1.1, near: .5, far: 6 });
scene.add(sun, sun.target, rim, rim.target);

// the clouds of the region you are in: their shape is drawn once at full detail, then only tinted
const clouds = new THREE.WebGLCubeRenderTarget(phone ? 512 : 1024, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
{
  const once = new THREE.Scene(), ball = new THREE.Mesh(new THREE.BoxGeometry(10, 10, 10), new THREE.ShaderMaterial({ side: THREE.BackSide,
    vertexShader: 'varying vec3 d; void main(){ d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `varying vec3 d;
      vec3 h(vec3 p){ p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.xxy + p.yxx) * p.zyx) * 2. - 1.; }
      float n(vec3 x){ vec3 i = floor(x), f = fract(x), u = f * f * f * (f * (f * 6. - 15.) + 10.); vec2 e = vec2(0, 1);
        #define G(o) dot(h(i + o + 61.), f - o)
        return mix(mix(mix(G(e.xxx), G(e.yxx), u.x), mix(G(e.xyx), G(e.yyx), u.x), u.y), mix(mix(G(e.xxy), G(e.yxy), u.x), mix(G(e.xyy), G(e.yyy), u.x), u.y), u.z); }
      const mat3 R = mat3(0., .8, .6, -.8, .36, -.48, -.6, -.48, .64);
      float fbm(vec3 p, int k){ float v = 0., s = .5; for (int i = 0; i < k; i++) { v += s * n(p); p = R * p * 2.03 + 3.1; s *= .52; } return v; }
      void main(){ vec3 p = normalize(d) * 1.7 + 5.; vec3 w = vec3(fbm(p, 6), fbm(p + 9.2, 6), fbm(p + 17.7, 6));
        float body = fbm(p + w * 1.9, 9), lanes = 1. - abs(fbm(p * 1.8 + w * 2.6, 9)) * 3.2;
        gl_FragColor = vec4(smoothstep(-.22, .42, body), smoothstep(.55, 1., lanes), smoothstep(.12, .5, body + fbm(p * 4., 6) * .35), 1.); }` }));
  once.add(ball); const six = new THREE.CubeCamera(.1, 20, clouds); six.update(renderer, once); ball.geometry.dispose(); ball.material.dispose();
}
const sky = new THREE.Mesh(new THREE.SphereGeometry(4000, 32, 20), new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, uniforms: { a: { value: new THREE.Color() }, b: { value: new THREE.Color() }, map: { value: clouds.texture } },
  vertexShader: 'varying vec3 d; void main(){ d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
  fragmentShader: `varying vec3 d; uniform vec3 a, b; uniform samplerCube map;
    void main(){ vec3 c = textureCube(map, d).rgb; vec3 col = mix(b * .10, b * .8, smoothstep(0., .5, c.r)); col = mix(col, a * .62, smoothstep(.35, 1., c.r)); col += (a * .55 + .10) * c.b * c.b * c.r; col *= 1. - .62 * c.g * (1. - c.b);
      gl_FragColor = vec4(col, 1.);
      #include <colorspace_fragment>
    }` }));
sky.renderOrder = -3; scene.add(sky);
{
  const n = phone ? 2500 : 5000, at = new Float32Array(n * 3), tint = new Float32Array(n * 3), p = new THREE.Vector3(), hue = new THREE.Color();   // the stars that are too far away to move
  for (let i = 0; i < n; i++) { p.randomDirection().multiplyScalar(3500).toArray(at, i * 3); hue.setHSL(Math.random() < .3 ? .07 : .6, .5, .85).multiplyScalar(.12 + .88 * Math.random() ** 5).toArray(tint, i * 3); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(at, 3)); g.setAttribute('color', new THREE.BufferAttribute(tint, 3));
  const far = new THREE.Points(g, new THREE.PointsMaterial({ size: 1.7 * renderer.getPixelRatio(), sizeAttenuation: false, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending })); far.renderOrder = -2; sky.add(far);
}

// stars that never run out: they wrap around the camera, and stretch when it moves fast
const COUNT = phone ? 2500 : 5000, BOX = 160, seed = new Float32Array(COUNT * 6), end = new Float32Array(COUNT * 2);
for (let i = 0; i < COUNT; i++) { const p = [Math.random(), Math.random(), Math.random()]; seed.set([...p, ...p], i * 6); end[i * 2 + 1] = 1; }
const dust = new THREE.BufferGeometry();
dust.setAttribute('position', new THREE.BufferAttribute(seed, 3)); dust.setAttribute('end', new THREE.BufferAttribute(end, 1));
const speed = { eye: { value: new THREE.Vector3() }, go: { value: new THREE.Vector3() }, tint: { value: new THREE.Color() }, size: { value: 1 } };
const starry = streak => new THREE.ShaderMaterial({ uniforms: speed, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  vertexShader: `attribute float end; uniform vec3 eye, go; uniform float size; varying float v;
    void main(){ vec3 p = mod(position * ${BOX}. - eye, ${BOX}.) - ${BOX / 2}.; float far = length(p), g = length(go);
      p -= go * end * ${streak ? '1.' : '0.'}; v = smoothstep(${BOX / 2}., ${BOX / 4}., far) * smoothstep(1.5, 5., far) * (.35 + .65 * fract(position.x * 91.7)) ${streak ? '* (1. - end) * smoothstep(.02, .6, g)' : ''};
      gl_Position = projectionMatrix * viewMatrix * vec4(p + cameraPosition, 1.); gl_PointSize = size * (1. + 1.8 * pow(fract(position.y * 57.3), 9.)); }`,
  fragmentShader: `uniform vec3 tint; varying float v; void main(){ float r = 1.; ${streak ? '' : 'r = smoothstep(.5, .1, length(gl_PointCoord - .5));'} gl_FragColor = vec4(mix(vec3(1.), tint, .35), v * r); }` });
const points = new THREE.Points(dust, starry(false)), lines = new THREE.LineSegments(dust, starry(true));
points.frustumCulled = lines.frustumCulled = false; points.renderOrder = lines.renderOrder = -2; scene.add(points, lines);

// each home star: a small hard disk with a thin halo
const c = document.createElement('canvas'); c.width = c.height = 256;
const g = c.getContext('2d'), fall = g.createRadialGradient(128, 128, 0, 128, 128, 128);
[[0, 1], [.13, 1], [.16, .42], [.3, .13], [.6, .03], [1, 0]].forEach(([k, v]) => fall.addColorStop(k, `rgba(255,255,255,${v})`));
g.fillStyle = fall; g.fillRect(0, 0, 256, 256);
const disk = new THREE.CanvasTexture(c);
for (const s of stops) {
  const right = new THREE.Vector3(0, 1, 0).cross(s.eye).normalize();
  s.sunAt = s.at.clone().addScaledVector(s.eye, -26).addScaledVector(right, 7).add(new THREE.Vector3(0, 7.5, 0));
  s.star = new THREE.Sprite(new THREE.SpriteMaterial({ map: disk, color: s.light.clone().lerp(new THREE.Color('#fff'), .72), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  s.star.position.copy(s.sunAt); s.star.scale.setScalar(9); s.star.renderOrder = -1; scene.add(s.star);
}

// the chart: how they get along, drawn between the stars, each star's reach as a shell, and a line down to the galactic plane to show its height
const ties = new THREE.Group(), INK = { ally: '#6fe0a4', trade: '#f2cf78', rival: '#ff9a52', conflict: '#ff4d5e' };
for (const t of JSON.parse(document.querySelector('#ties').textContent)) {
  const [a, b] = t.between.map(n => stops.find(s => s.name === n));
  if (!a || !b) continue;
  const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints([a.at, b.at]), t.kind === 'trade' || t.kind === 'rival' ? new THREE.LineDashedMaterial({ color: INK[t.kind], dashSize: t.kind === 'trade' ? 1.4 : 5, gapSize: 3.4, transparent: true }) : new THREE.LineBasicMaterial({ color: INK[t.kind], transparent: true }));
  l.computeLineDistances(); ties.add(l);
}
const shell = new THREE.SphereGeometry(1, 48, 32), PLANE = 0;
for (const s of stops) {
  const m = new THREE.Mesh(shell, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { tint: { value: s.light }, show: { value: 0 } },
    vertexShader: 'varying float e; void main(){ vec4 p = modelViewMatrix * vec4(position, 1.); e = 1. - abs(dot(normalize(normalMatrix * normal), normalize(-p.xyz))); gl_Position = projectionMatrix * p; }',
    fragmentShader: 'uniform vec3 tint; uniform float show; varying float e; void main(){ gl_FragColor = vec4(tint, show * (.025 + .3 * pow(e, 3.5))); }' }));
  m.position.copy(s.at); m.scale.setScalar(s.reach); ties.add(m);
  const foot = new THREE.Vector3(s.at.x, PLANE, s.at.z), ring = new THREE.EllipseCurve(0, 0, 5, 5).getPoints(40).map(p => new THREE.Vector3(foot.x + p.x, PLANE, foot.z + p.y));
  for (const pts of [[s.at, foot], ring]) { const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: s.light, transparent: true })); l.userData.soft = .6; ties.add(l); }
}
for (let r = 100; r <= 500; r += 100) {
  const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(new THREE.EllipseCurve(0, 0, r, r).getPoints(160).map(p => new THREE.Vector3(p.x, PLANE, p.y))), new THREE.LineBasicMaterial({ color: '#8fa3c8', transparent: true }));
  l.userData.soft = .22; ties.add(l);
}
scene.add(ties);
const middle = new THREE.Box3().setFromPoints(stops.map(s => s.at)), hub = middle.getCenter(new THREE.Vector3()), reach = middle.getSize(new THREE.Vector3());

for (const [i, s] of stops.entries()) {
  s.tag = document.createElement('button'); s.tag.type = 'button'; s.tag.innerHTML = `<i></i><b>${s.el.dataset.species}</b>`; s.tag.style.setProperty('--light', s.el.dataset.light);
  s.tag.onclick = () => { open(false); fly(i); }; names.append(s.tag);
}
const away = new THREE.PerspectiveCamera(32, 1, 1, 9000), turn = new OrbitControls(away, canvas);
turn.enableDamping = true; turn.enabled = false; turn.autoRotateSpeed = .35; turn.minDistance = 60; turn.maxDistance = 3200; turn.target.copy(hub);
turn.addEventListener('start', () => { turn.autoRotate = false; });
const timer = new THREE.Timer();
let map = 0, wantMap = false;
function open(v) {
  if (v && !wantMap) { const tallScreen = camera.aspect < 1, way = tallScreen ? new THREE.Vector3(1, 1.3, .1) : new THREE.Vector3(.25, .5, 1);           // the long side of the chart follows the long side of the screen
    away.position.copy(hub).add(way.normalize().multiplyScalar(tallScreen ? Math.max(reach.z / camera.aspect, reach.x) * 2.5 : Math.max(reach.x / camera.aspect, reach.z) * 2.75)); turn.target.copy(hub); turn.autoRotate = true; }
  wantMap = turn.enabled = v;
  document.body.classList.toggle('charted', v); chart.setAttribute('aria-pressed', v); chart.textContent = v ? 'Back to the flight' : 'Star chart'; }
const dots = document.querySelector('.dots');
stops.forEach((s, i) => { const b = document.createElement('button'); b.type = 'button'; b.title = s.el.dataset.species; b.setAttribute('aria-label', s.el.dataset.species); b.style.setProperty('--light', s.el.dataset.light); b.onclick = () => { open(false); fly(i); }; dots.append(b); });
let to = -1, t = -1, leg = { from: -1, start: -99, long: 1 };                  // -1 is the opening, then one number per ship, then the views after them
function fly(i, atOnce) {
  i = Math.max(-1, Math.min(views.length - 1, i));
  const last = stops.length - 1, goal = Math.min(i, last);
  if (Math.abs(goal - t) > 1.5) t = goal - Math.sign(goal - t);                  // a long way off: arrive from the star next door
  if (atOnce) t = goal;
  leg = { from: t, start: timer.getElapsed(), long: 1.1 + 1.3 * Math.min(1, Math.abs(goal - t)) };
  to = i;
  document.body.classList.toggle('ported', i > last);
  views.forEach((v, k) => { const port = k > last; if (port) { v.classList.toggle('before', k < i); v.classList.toggle('after', k > i); } });
  [...dots.children].forEach((b, k) => k === i ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'));
  helm.querySelector('.back').disabled = i < 0; helm.querySelector('.on').disabled = i === views.length - 1;
  history.replaceState(null, '', i < 0 ? location.pathname : '#' + views[i].id);
}
chart.onclick = () => open(!wantMap);
addEventListener('keydown', e => { if (e.key === 'Escape') open(false); });
const named = atOnce => fly(views.findIndex(v => '#' + v.id === location.hash), atOnce);
addEventListener('hashchange', () => named(false));
steer(d => { if (!wantMap) fly(to + d); });

// ships come aboard one stop ahead and leave two behind
LIST.then(all => { for (const s of stops) s.model = all.find(m => m.set === s.name && m.name === 'Ship'); }).catch(console.error);
let busy = false;
async function fetchShips(at) {
  if (busy) return;
  const near = [...stops.keys()].filter(i => Math.abs(i - at) < 1.6).sort((a, b) => Math.abs(a - at) - Math.abs(b - at));
  for (const [i, s] of stops.entries()) if (s.ship && Math.abs(i - at) > 2.6) { scene.remove(s.ship); dispose(s.ship); s.mixer.stopAllAction(); s.ship = s.mixer = null; }
  const s = stops[near.find(i => stops[i].model && !stops[i].ship && !stops[i].failed)];
  if (!s) return;
  busy = true;
  try {
    const { scene: root, animations } = await load(s.model, p => { s.el.style.setProperty('--come', p); });
    root.traverse(o => { if (HIDE.test(o.name) || o.isLight) o.visible = false; if (o.isMesh) { o.castShadow = o.receiveShadow = !/^Soot|Glow|Field/.test(o.name); } });
    root.updateMatrixWorld(true);
    const box = new THREE.Box3(); root.traverseVisible(o => { if (o.isMesh) box.expandByObject(o); });
    const k = 1 / (box.getSize(new THREE.Vector3()).length() / 2), hold = new THREE.Group();
    root.position.copy(box.getCenter(new THREE.Vector3())).multiplyScalar(-k); root.scale.setScalar(k); hold.add(root);
    hold.position.copy(s.at); s.ship = hold; s.mixer = new THREE.AnimationMixer(root); s.clips = {};
    for (const a of animations) { const act = s.clips[a.name] = s.mixer.clipAction(a); if (a.name !== 'Idle') { act.setLoop(THREE.LoopOnce); act.clampWhenFinished = true; } }
    s.clips.Idle?.play(); s.clips.Drive_Ignite?.play();
    await renderer.compileAsync(hold, camera, scene); scene.add(hold); s.el.classList.add('aboard');
  } catch (e) { console.error(e); s.failed = true; }
  busy = false;
}

const eye = new THREE.Vector3(), aim = new THREE.Vector3(), last = new THREE.Vector3(), v = new THREE.Vector3();
const smooth = t => t * t * t * (t * (6 * t - 15) + 10);
let shown = -3, wide = 1, tall = 1;

// drag a ship to turn it. A mouse may start anywhere on the sky; a finger has to start on the ship, because swipes elsewhere fly on
for (const s of stops) { s.turned = new THREE.Quaternion(); s.sway = 0; }
const spin = new THREE.Vector2(), step = new THREE.Quaternion(), ray = new THREE.Raycaster(), ball = new THREE.Sphere();
let held = null;
function turnShip(s, x, y) {
  const m = camera.matrixWorld;
  s.turned.premultiply(step.setFromAxisAngle(v.setFromMatrixColumn(m, 1), x)).premultiply(step.setFromAxisAngle(v.setFromMatrixColumn(m, 0), y)).normalize();
}
canvas.addEventListener('pointerdown', e => {
  const s = stops[Math.max(0, to)];
  if (wantMap || map || held || e.button || to >= stops.length || !s.ship) return;
  if (e.pointerType !== 'mouse') {
    ray.setFromCamera(new THREE.Vector2(e.clientX / wide * 2 - 1, 1 - e.clientY / tall * 2), camera);
    if (!ray.ray.intersectsSphere(ball.set(s.at, .62))) return;
  }
  held = { s, id: e.pointerId, x: e.clientX, y: e.clientY, at: e.timeStamp }; s.touched = true; spin.set(0, 0);
  canvas.setPointerCapture(e.pointerId); document.body.classList.add('turning');
});
canvas.addEventListener('pointermove', e => {
  if (held?.id !== e.pointerId) return;
  const k = 5 / Math.min(wide, tall), x = (e.clientX - held.x) * k, y = (e.clientY - held.y) * k, gap = Math.max(4, e.timeStamp - held.at) / 1000;
  turnShip(held.s, x, y); spin.lerp(v.set(x / gap, y / gap, 0), .4); held.x = e.clientX; held.y = e.clientY; held.at = e.timeStamp;
});
const letGo = e => { if (held?.id !== e.pointerId) return; if (e.timeStamp - held.at > 80) spin.set(0, 0); spin.clampLength(0, 8); held.s.rolling = true; held = null; setTimeout(() => document.body.classList.remove('turning')); };
canvas.addEventListener('pointerup', letGo); canvas.addEventListener('pointercancel', letGo);
function fit() { wide = canvas.clientWidth; tall = canvas.clientHeight; renderer.setSize(wide, tall, false); camera.aspect = wide / tall; speed.size.value = renderer.getPixelRatio() * 1.5; }
new ResizeObserver(fit).observe(canvas); fit();

// the camera faces almost the same way at every ship, so flying on is a glide and never a swing
function stand(s, time, out, look) {
  const turn = Math.sin(time * .06) * .22, far = camera.aspect < 1 ? 3.9 / camera.aspect : Math.max(3.3, 5 / camera.aspect);
  out.copy(s.eye).applyAxisAngle(v.set(0, 1, 0), turn).multiplyScalar(far).add(s.at); look.copy(s.at);
}
const d2 = new THREE.Vector3(), e2 = new THREE.Vector3(), a2 = new THREE.Vector3();
renderer.setAnimationLoop(now => {
  timer.update(now); const dt = Math.min(timer.getDelta(), .1), time = timer.getElapsed();
  const goal = Math.min(to, stops.length - 1);
  t = THREE.MathUtils.lerp(leg.from, goal, smooth(THREE.MathUtils.clamp((time - leg.start) / leg.long, 0, 1)));
  map = THREE.MathUtils.damp(map, wantMap ? 1 : 0, 3.2, dt); if (map < .001) map = 0;
  const free = stops.find(s => s.rolling);
  if (free && !held) { turnShip(free, spin.x * dt, spin.y * dt); spin.multiplyScalar(Math.exp(-3.5 * dt)); if (spin.length() < .01) free.rolling = false; }
  if (to >= stops.length && Math.abs(t - goal) < .01 && !wantMap && !map) { launch.classList.remove('here'); return; }     // a picture covers the sky
  const i = Math.max(0, Math.min(stops.length - 1, Math.floor(t))), n = Math.min(stops.length - 1, i + 1), f = t < 0 ? 0 : t - i;
  stand(stops[i], time, eye, aim);
  if (f > 0) {
    stand(stops[n], time, e2, a2);
    const way = v.copy(e2).sub(eye), long = way.length(), clear = d2.copy(eye).sub(aim).addScaledVector(way, -d2.dot(way) / (long * long)).normalize().multiplyScalar(Math.sin(f * Math.PI) * long * .14);   // bows out around the ships
    aim.lerp(a2, f).add(clear); eye.lerp(e2, f).add(clear);
  } else if (t < 0) { eye.sub(aim).multiplyScalar(1 - t * .3).add(aim); eye.y -= t * .5; }
  const flat = v.copy(eye).sub(last); if (last.lengthSq() && dt) speed.go.value.lerp(flat.length() > 200 ? flat.set(0, 0, 0) : flat.multiplyScalar(.045 / Math.max(dt, .008)), 1 - Math.exp(-9 * dt)); last.copy(eye);
  if (map > 0) {
    const m = smooth(Math.min(1, map * 1.02));
    turn.update(dt); eye.lerp(away.position, m); aim.lerp(turn.target, m);
  }
  camera.position.copy(eye); camera.lookAt(aim);
  const side = (wide > tall ? .19 : 0) * (1 - map) * (t < 0 ? 1 - t * .25 : 1), up = (wide > tall ? (t < 0 ? .07 + t * .07 : .07) : .17) * (1 - map);
  camera.setViewOffset(wide, tall, -side * wide, up * tall, wide, tall);
  camera.near = map > .02 ? 1 : .05; camera.updateProjectionMatrix(); camera.updateMatrixWorld(); sky.position.copy(eye); speed.eye.value.copy(eye);
  const A = stops[i], B = stops[n], k = smooth(f);
  sky.material.uniforms.a.value.copy(A.sky[0]).lerp(B.sky[0], k); sky.material.uniforms.b.value.copy(A.sky[1]).lerp(B.sky[1], k); sky.rotation.y = t * .35 + 2;
  sky.material.uniforms.a.value.multiplyScalar(1 - .6 * map); sky.material.uniforms.b.value.multiplyScalar(1 - .6 * map);
  speed.tint.value.copy(A.light).lerp(B.light, k);
  const near = f < .5 ? i : n, S = stops[near];
  sun.target.position.copy(S.at); sun.position.copy(S.eye).multiplyScalar(1.1).add(v.set(0, 1, 0).cross(S.eye).multiplyScalar(2)).add(v.set(0, 1.6, 0)).setLength(3).add(S.at);
  rim.target.position.copy(S.at); rim.position.copy(S.sunAt); rim.color.copy(S.light);
  const put = [];
  for (const [q, s] of stops.entries()) {
    s.star.scale.setScalar(THREE.MathUtils.lerp(9, camera.position.distanceTo(s.at) * .045, map));
    if (s.ship) {
      s.ship.visible = Math.abs(q - t) < 1.01 && map < .4; s.mixer.update(s.ship.visible ? dt : 0);
      if (!s.touched) s.sway += dt;                                                                    // it drifts gently until someone takes hold of it
      s.ship.rotation.set(0, s.pose + Math.sin(s.sway * .11 + q) * .3, Math.sin(s.sway * .23 + q) * .03); s.ship.quaternion.premultiply(s.turned);
      const go = q === i && t - q > .02 && to > q, ftl = s.clips.FTL_Charge;                              // the drive charges as you leave
      if (ftl && go !== !!s.away) { s.away = go; ftl.paused = false; ftl.enabled = true; ftl.timeScale = go ? 1.6 : -2; ftl.play(); }
    }
    if (map > .3) { v.copy(s.at).project(camera); s.tag.style.zIndex = Math.round((1 - v.z) * 1e5); s.tag.style.transform = `translate(${(v.x * .5 + .5) * wide}px,${(-v.y * .5 + .5) * tall}px)`;
      const x = (v.x * .5 + .5) * wide, y = (-v.y * .5 + .5) * tall, w = s.tag.offsetWidth, free = l => l > 0 && l + w < wide && !put.some(b => Math.abs(b[1] - y) < 24 && b[0] < l + w && b[0] + b[2] > l), right = free(x - 15), left = !right && free(x - w + 15);
      s.tag.classList.toggle('left', left); s.tag.classList.toggle('bare', !right && !left); if (right || left) put.push([right ? x - 15 : x - w + 15, y, w - 14]); }
    s.star.position.lerpVectors(s.sunAt, s.at, map);
  }
  ties.visible = map > .1; for (const l of ties.children) { const o = Math.max(0, map - .3) * 1.4 * (l.userData.soft ?? 1); l.material.uniforms ? l.material.uniforms.show.value = o : l.material.opacity = o; }
  const here = Math.abs(t - to) < .1 ? to : -2;                                   // words wait until the ship is there
  if (here !== shown) {
    shown = here; stops.forEach((s, q) => s.el.classList.toggle('here', q === here)); launch.classList.toggle('here', here === -1);
    if (here >= 0) document.body.style.setProperty('--light', stops[here].el.dataset.light);
  }
  fetchShips(Math.max(0, to));
  renderer.render(scene, camera);
});
document.body.classList.add('live3d'); named(true);
document.querySelector('.launch .go').onclick = e => { e.preventDefault(); fly(0); };
document.querySelector('.bridge .all').onclick = e => { e.preventDefault(); open(false); fly(stops.length); };
document.querySelector('.bridge a').onclick = e => { e.preventDefault(); open(false); fly(-1); };
window.flight = { fly, open, stops, scene, camera, get where() { return t; } };
