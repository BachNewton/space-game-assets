// Shows shared/sky and shared/nebulae/volumes the way a game would: stars as points, the galaxy's band, a nebula to fly through, a ship for scale.
// Serve the repo's root (python -m http.server 8123 --bind 127.0.0.1) and open /tools/sky_view/. Drag to look, W A S D Q E to fly, Shift for speed.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const S = '../../shared/', ask = new URLSearchParams(location.search), say = document.querySelector('#say'), form = document.forms[0];
if (ask.has('bare')) document.body.classList.add('bare');
const json = u => fetch(u).then(r => r.json()), bytes = u => fetch(u).then(r => r.arrayBuffer()).then(b => new Uint8Array(b)), text = u => fetch(u).then(r => r.text());
const renderer = new THREE.WebGLRenderer({ canvas: document.querySelector('canvas'), antialias: false, powerPreference: 'high-performance' });
const gl = renderer.getContext(), clock = gl.getExtension('EXT_disjoint_timer_query_webgl2');
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1;
renderer.autoClear = false;
const [glsl, notes, map, starData] = await Promise.all([text(S + 'sky/nebula.glsl'), json(S + 'nebulae/volumes/volumes.json'), json(S + 'sky/stars.json'), bytes(S + 'sky/stars.bin')]);
const SIZE = +(ask.get('km') ?? notes.size_m / 1000) * 1000, LARGE = SIZE > 1e5 ? { NEBULA_LARGE: 1 } : {};       // ?km=1000 for a larger one
const scene = new THREE.Scene(), far = new THREE.Scene(), camera = new THREE.PerspectiveCamera(50, 1, 1, Math.max(4e5, SIZE * 6));

// ---------------------------------------------------------------- the galaxy's band
const bandMap = await new THREE.TextureLoader().loadAsync(S + 'sky/galaxy_band.png');
bandMap.colorSpace = THREE.SRGBColorSpace; bandMap.wrapS = THREE.RepeatWrapping; bandMap.generateMipmaps = false; bandMap.minFilter = THREE.LinearFilter;
// star-map.json has z up, the scene has y up: (x, y, z) of the map is (x, z, -y) here
const band = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), new THREE.ShaderMaterial({
  uniforms: { map: { value: bandMap }, gain: { value: 1 } }, side: THREE.BackSide, depthWrite: false, depthTest: false,
  vertexShader: 'out vec3 d; void main() { d = position; gl_Position = (projectionMatrix * mat4(mat3(modelViewMatrix)) * vec4(position, 1.)).xyww; }',
  fragmentShader: `in vec3 d; uniform sampler2D map; uniform float gain;
    void main() { vec3 n = normalize(d); vec2 uv = vec2(.5 + atan(n.z, n.x) / 6.28318531, .5 + asin(clamp(n.y, -1., 1.)) / 3.14159265);
      gl_FragColor = vec4(textureLod(map, uv, 0.).rgb * gain, 1.); }` }));
band.frustumCulled = false; band.renderOrder = -2; far.add(band);

// ---------------------------------------------------------------- stars
const n = map.count, where = new Float32Array(n * 3), light = new Float32Array(n), tint = new Float32Array(n * 3), look = new DataView(starData.buffer);
for (let i = 0; i < n; i++) {
  const o = i * map.bytes_per_star;
  where.set([look.getFloat32(o, true), look.getFloat32(o + 8, true), -look.getFloat32(o + 4, true)], i * 3); light[i] = look.getFloat32(o + 12, true);
  for (let k = 0; k < 3; k++) tint[i * 3 + k] = look.getUint8(o + 20 + k) / 255;
}
const sg = new THREE.BufferGeometry();
sg.setAttribute('position', new THREE.BufferAttribute(where, 3)); sg.setAttribute('light', new THREE.BufferAttribute(light, 1)); sg.setAttribute('tint', new THREE.BufferAttribute(tint, 3));
const stars = new THREE.Points(sg, new THREE.ShaderMaterial({
  uniforms: { eye: { value: new THREE.Vector3() }, here: { value: 0 }, gain: { value: 1 }, px: { value: 1 } }, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, depthTest: false,
  vertexShader: `in float light; in vec3 tint; uniform vec3 eye; uniform int here; uniform float gain, px; out vec3 c; out float R;
    void main() { vec3 v = position - eye; float d2 = dot(v, v), m = light / d2 * 1063.8;             // 1 = a star of magnitude 0
      float b = gain * m;                                                               // true to nature: 2.5 magnitudes are a factor of ten
      R = max(.8, .85 * px); float k = 2. * b * px * px / (R * R); R *= pow(max(k / 1.2, 1.), .35);   // a brighter star is first brighter, then wider
      c = max(mix(vec3(dot(tint, vec3(.33))), tint, 1.25), 0.) * min(k, 1.2);
      gl_Position = (projectionMatrix * mat4(mat3(viewMatrix)) * vec4(v, 1.)).xyww; gl_PointSize = 2. * R + 2.; if (gl_VertexID == here || d2 < 1e-4) gl_Position = vec4(2., 2., 2., 1.); }`,
  fragmentShader: 'in vec3 c; in float R; void main() { gl_FragColor = vec4(c * clamp(R + .5 - length(gl_PointCoord - .5) * (2. * R + 2.), 0., 1.), 1.); }' }));   // a disk with one soft pixel at its edge
stars.frustumCulled = false; stars.renderOrder = -1; far.add(stars);

// ---------------------------------------------------------------- the nebula
const solid3 = (data, n, format, wrap) => { const t = new THREE.Data3DTexture(data, n, n, n); t.format = format; t.type = THREE.UnsignedByteType; t.minFilter = wrap ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter; t.magFilter = THREE.LinearFilter;
  t.wrapS = t.wrapT = t.wrapR = wrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping; t.generateMipmaps = !!wrap; t.unpackAlignment = 1; t.needsUpdate = true; return t; };
const N = {                                                                     // one set of uniforms for every shader that looks into the nebula
  uDensity: { value: null }, uLight: { value: null }, uDetail: { value: solid3(await bytes(S + 'nebulae/volumes/detail.raw'), 128, THREE.RGFormat, true) },
  uScale: { value: new THREE.Vector3() }, uKey: { value: new THREE.Vector4() }, uNearDetail: { value: +(ask.get('detail') ?? 1) },
  depth: { value: null }, lens: { value: new THREE.Matrix4() }, turn: { value: new THREE.Matrix3() }, eye: { value: new THREE.Vector3() }, size: { value: SIZE }, pixel: { value: new THREE.Vector2() }, near: { value: 1 }, farz: { value: 1 }, px: { value: 1 }, uPixel: { value: .001 } };
const QUAD = 'out vec2 uv0; void main() { uv0 = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const DIST = `uniform sampler2D depth; uniform mat4 lens; uniform mat3 turn; uniform vec3 eye; uniform float size, near, farz;
  float ahead(float z) { z = z * 2. - 1.; return 2. * near * farz / (farz + near - z * (farz - near)); }`;
const march = cheap => new THREE.ShaderMaterial({ uniforms: N, vertexShader: QUAD, depthTest: false, depthWrite: false, defines: cheap ? { NEBULA_CHEAP: 1 } : ask.has('fine') ? { NEBULA_STEPS_MAX: 900, NEBULA_STEP_MIN: '(1. / 700.)' } : LARGE, fragmentShader: `${glsl}
  in vec2 uv0; ${DIST}
  void main() {
    vec3 v = (lens * vec4(uv0 * 2. - 1., 1., 1.)).xyz; v /= -v.z;
    float z = ahead(textureLod(depth, uv0, 0.).r), ray = length(v);
    gl_FragColor = nebula(eye / size + .5, turn * v / ray, z > farz * .98 ? 1e6 : z * ray / size, nebulaJitter(gl_FragCoord.xy)); }` });
const marches = { full: march(false), cheap: march(true) };
const quad = new FullScreenQuad(marches.full);
// puts the smaller nebula picture over the full one: each pixel takes the neighbors that lie at its own depth, so edges of solid things stay sharp
const join = new FullScreenQuad(new THREE.ShaderMaterial({ depthTest: false, depthWrite: false,
  uniforms: { ...N, scene: { value: null }, cloud: { value: null }, on: { value: 1 } }, vertexShader: QUAD, fragmentShader: `in vec2 uv0; ${DIST} uniform sampler2D scene, cloud; uniform vec2 pixel; uniform float on;
  void main() {
    vec4 back = textureLod(scene, uv0, 0.), sum = vec4(0.); float full = 0., z = ahead(textureLod(depth, uv0, 0.).r);
    if (on < .5) { gl_FragColor = vec4(back.rgb, 1.); return; }
    vec2 at = uv0 / pixel - .5, base = floor(at + .5), f = at - base;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
      vec2 o = vec2(x, y), t = (base + o + .5) * pixel; float far = ahead(textureLod(depth, t, 0.).r);
      vec2 r = o - f; float w = exp(-dot(r, r) * .85) / (.002 + abs(far - z) / z);
      sum += textureLod(cloud, t, 0.) * w; full += w; }
    sum /= full; gl_FragColor = vec4(sum.rgb + sum.a * back.rgb, 1.); }` }));
// the nebula's own stars, dimmed by the dust in front of them
const inner = new THREE.Points(new THREE.BufferGeometry(), new THREE.ShaderMaterial({ uniforms: N, blending: THREE.AdditiveBlending, transparent: true, depthTest: false, depthWrite: false,
  vertexShader: `${glsl} in vec3 tint; in float power; uniform float size, px; uniform vec3 eye; out vec3 c; out float z0, R; out vec2 mid;
    void main() { vec4 v = viewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * v; mid = gl_Position.xy / gl_Position.w * .5 + .5; z0 = -v.z;
      float d = length(v.xyz) / size, see = nebulaBetween(eye / size + .5, position / size + .5);
      R = clamp(1.6 * sqrt(power + .05) / d, 1.2, 9.) * px; c = mix(vec3(1.), tint, .7) * see * 1.6; gl_PointSize = 2. * R + 2.; }`,
  fragmentShader: `${DIST} in vec3 c; in float z0, R; in vec2 mid;
    void main() { if (ahead(textureLod(depth, mid, 0.).r) < z0) discard;
      gl_FragColor = vec4(c, 1.) * clamp(R + .5 - length(gl_PointCoord - .5) * (2. * R + 2.), 0., 1.); }` }));
inner.frustumCulled = false; const innerScene = new THREE.Scene(); innerScene.add(inner);

const shelf = {};
let sun = new THREE.DirectionalLight('#fff', 0), fill = new THREE.DirectionalLight('#fff3e2', .9), air = new THREE.HemisphereLight('#fff', '#fff', 1); scene.add(sun, sun.target, fill, fill.target, air);
async function fetchNebula(name) {
  if (shelf[name]) return shelf[name];
  const at = S + 'nebulae/volumes/' + name, [g, d, l] = await Promise.all(['_gas.raw', '_dust.raw', '_light.raw'].map(e => bytes(at + e)));
  const both = new Uint8Array(g.length * 2);
  for (let i = 0; i < g.length; i++) { both[i * 2] = g[i]; both[i * 2 + 1] = d[i]; }
  const k = notes.nebulae[name];
  return shelf[name] = { ...k, density: solid3(both, Math.round(Math.cbrt(g.length)), THREE.RGFormat), lamp: solid3(l, Math.round(Math.cbrt(l.length / 4)), THREE.RGBAFormat), raw: l };
}
// light on solid things inside the nebula, from the same file: the mean of the places around them
function glowAt(neb, p) {
  const n = Math.round(Math.cbrt(neb.raw.length / 4)), c = [0, 0, 0]; let full = 0;
  for (let i = 0; i < 300; i++) {
    const r = .02 + .2 * (i / 300), a = i * 2.39996, h = 1 - 2 * ((i * .618034) % 1), s = Math.sqrt(1 - h * h), q = [p.x / SIZE + .5 + r * s * Math.cos(a), p.y / SIZE + .5 + r * h, p.z / SIZE + .5 + r * s * Math.sin(a)].map(v => Math.floor(v * n));
    if (q.some(v => v < 0 || v >= n)) { full += 1; continue; }
    const o = ((q[2] * n + q[1]) * n + q[0]) * 4; for (let k = 0; k < 3; k++) c[k] += (neb.raw[o + k] / 255) ** 2 * neb.light_scale; full += 1;
  }
  return new THREE.Color(...c.map(v => v / full));
}

// ---------------------------------------------------------------- drawing
const target = o => new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, ...o });
const solidT = target({ samples: 4, depthTexture: new THREE.DepthTexture(4, 4, THREE.FloatType) }), cloudT = target({ depthBuffer: false });
const state = { nebula: 'emission', mode: 'full', share: +(ask.get('share') ?? .5) }, waiting = [], took = { nebula: [], join: [] };
function timed(name, draw) {
  if (!clock || !state.measure) return draw();
  const q = gl.createQuery(); gl.beginQuery(clock.TIME_ELAPSED_EXT, q); draw(); gl.endQuery(clock.TIME_ELAPSED_EXT); waiting.push([name, q]);
}
class Sky extends Pass {
  render(r, write) {
    r.setRenderTarget(solidT); r.clear(); r.render(far, camera); r.render(scene, camera);
    camera.updateMatrixWorld(); N.lens.value.copy(camera.projectionMatrixInverse); N.turn.value.setFromMatrix4(camera.matrixWorld); N.eye.value.copy(camera.position);
    N.uPixel.value = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / cloudT.height; N.near.value = camera.near; N.farz.value = camera.far; N.depth.value = solidT.depthTexture;
    const on = state.mode !== 'none';
    if (on) timed('nebula', () => { quad.material = marches[state.mode]; r.setRenderTarget(cloudT); quad.render(r); });
    const u = join.material.uniforms; u.scene.value = solidT.texture; u.cloud.value = cloudT.texture; u.on.value = +on;
    timed('join', () => { r.setRenderTarget(write); join.render(r); });
    if (on) { r.setRenderTarget(write); r.render(innerScene, camera); }
  }
}
const composer = new EffectComposer(renderer, target());
composer.addPass(new Sky()); composer.addPass(new OutputPass());
function fit() {
  const w = innerWidth, h = innerHeight, d = devicePixelRatio; renderer.setPixelRatio(d); renderer.setSize(w, h, false); composer.setPixelRatio(d); composer.setSize(w, h);
  solidT.setSize(w * d, h * d); cloudT.setSize(Math.round(w * d * state.share), Math.round(h * d * state.share)); N.pixel.value.set(1 / cloudT.width, 1 / cloudT.height);
  const px = h * d / 1080; N.px.value = stars.material.uniforms.px.value = px; camera.aspect = w / h; camera.updateProjectionMatrix();
}
addEventListener('resize', fit);

// ---------------------------------------------------------------- where to stand. Places are in cube space, 0 to 1; ship is where it flies and how it is turned
const V = (...a) => new THREE.Vector3(...a);
export const VIEWS = {
  far: { at: [1.15, 1.0, 5.2], to: [.5, .5, .5], ship: [1.125, .99, 5.13] },
  outside: { at: [.62, .60, 1.82], to: [.5, .5, .5], ship: [.633, .587, 1.783] },
  side: { at: [-.95, .25, -.10], to: [.5, .5, .5], ship: [-.915, .255, -.085] },
  edge: { at: [.72, .66, 1.02], to: [.45, .46, .4], ship: [.700, .640, .985] },
  inside: { at: [.60, .56, .74], to: [.44, .45, .3], ship: [.583, .548, .712] },
  sky: { at: [-4, .5, 30], to: [100, 6, 0], ship: [-3.93, .485, 30.004], fov: 62 },                                     // no nebula: the band toward the galaxy's core
  deep: { at: [.38, .36, .60], to: [.72, .60, .35], ship: [.408, .372, .586] } };
const DEEP = { emission: { at: [.44, .60, .585], to: [.62, .42, .47], ship: [.462, .588, .575] }, dark: { at: [.50, .80, .68], to: [.36, .62, .46], ship: [.485, .782, .655] } };                 // elsewhere this spot lies inside a pillar
let ship;
async function go(o) {
  Object.assign(state, o);
  const neb = await fetchNebula(state.nebula), v = { ...VIEWS[state.view || 'outside'], ...(state.view === 'deep' && DEEP[state.nebula]), ...(o.at ? o : {}) }, p = a => V(...a).subScalar(.5).multiplyScalar(SIZE);
  N.uDensity.value = neb.density; N.uLight.value = neb.lamp; N.uScale.value.set(neb.gas_scale, neb.dust_scale, neb.light_scale);
  const key = neb.stars[0]; N.uKey.value.set(...key.position, { dark: .55, reflection: .45 }[state.nebula] ?? .2);
  camera.position.copy(p(v.at)); camera.lookAt(p(v.to)); camera.fov = v.fov ?? 50; camera.updateProjectionMatrix();
  const g = inner.geometry, own = neb.stars.filter(s => s.inside);
  g.setAttribute('position', new THREE.Float32BufferAttribute(own.flatMap(s => p(s.position).toArray()), 3)); g.setAttribute('tint', new THREE.Float32BufferAttribute(own.flatMap(s => s.color_linear), 3)); g.setAttribute('power', new THREE.Float32BufferAttribute(own.map(s => s.light), 1));
  g.setDrawRange(0, own.length);
  const home = map.systems.find(s => s.name === state.system) ?? map.systems[0];
  stars.material.uniforms.eye.value.set(home.xyz[0], home.xyz[2], -home.xyz[1]); stars.material.uniforms.here.value = home.index;
  band.material.uniforms.gain.value = state.band ?? .7; stars.material.uniforms.gain.value = state.stars ?? .8;
  if (!ship) { ship = (await new GLTFLoader().loadAsync('../../common-resolve/common_resolve.glb')).scene; ship.traverse(x => { if (/^(Collision|Trigger)_/.test(x.name)) x.visible = false; }); scene.add(ship); }
  ship.visible = state.ship !== false; ship.position.copy(p(v.ship)); ship.position.sub(camera.position).setLength(ship.position.length() * (SIZE > 1e5 ? 24000 / SIZE : 1)).add(camera.position);       // in a larger nebula just as near ship.rotation.set(.12, state.heading ?? 2.45, -.10);
  const glow = glowAt(neb, ship.position), top = Math.max(glow.r, glow.g, glow.b, 1e-4), toKey = p(key.position).sub(ship.position), dist = toKey.length() / SIZE * 2;
  sun.position.copy(ship.position).add(toKey.normalize().multiplyScalar(1000)); sun.target.position.copy(ship.position); sun.color.setRGB(...key.color_linear); sun.intensity = Math.min(4.5, 1.2 + key.light * 1.1 / (dist * dist + .1));
  fill.target.position.copy(ship.position); fill.position.copy(V(-.7, .8, .55).applyQuaternion(camera.quaternion).multiplyScalar(1000).add(ship.position));         // a far sun behind the viewer, so the ship reads
  air.color.copy(glow).multiplyScalar(1 / top).lerp(new THREE.Color(1, 1, 1), .25); air.groundColor.copy(air.color).multiplyScalar(.5); air.intensity = .16 + Math.min(.8, top * 1.6);
  fit(); say.textContent = '';
}
for (const [k, list] of Object.entries({ nebula: Object.keys(notes.nebulae), view: Object.keys(VIEWS), system: map.systems.map(s => s.name) })) {
  for (const x of list) form[k].add(new Option(x)); if (ask.has(k)) form[k].value = ask.get(k); form[k].onchange = () => go({ [k]: form[k].value }); }
if (!ask.has('view')) form.view.value = 'outside';
const keys = new Set(); addEventListener('keydown', e => keys.add(e.code)); addEventListener('keyup', e => keys.delete(e.code));
renderer.domElement.onpointermove = e => { if (!e.buttons) return; const r = new THREE.Euler().setFromQuaternion(camera.quaternion, 'YXZ'); r.y += e.movementX * .002; r.x = Math.max(-1.5, Math.min(1.5, r.x + e.movementY * .002)); camera.quaternion.setFromEuler(r); };
await go({ nebula: form.nebula.value, view: form.view.value, system: form.system.value });
let before = performance.now();
function frame(now = performance.now()) {
  const dt = Math.min(.1, (now - before) / 1000), k = c => +keys.has(c); before = now;
  const m = V(k('KeyD') - k('KeyA'), k('KeyE') - k('KeyQ'), k('KeyS') - k('KeyW')); if (m.lengthSq()) camera.position.add(m.applyQuaternion(camera.quaternion).multiplyScalar(dt * SIZE * (k('ShiftLeft') ? .125 : .02)));
  camera.updateMatrixWorld(); composer.render();
}
renderer.setAnimationLoop(ask.has('bare') ? null : frame);

// for shoot.py
const gpu = gl.getExtension('WEBGL_debug_renderer_info');
window.sky = { go, frame, state, VIEWS, renderer, card: gpu ? gl.getParameter(gpu.UNMASKED_RENDERER_WEBGL) : '?',
  async measure(count = 40) {
    for (let i = 0; i < 6; i++) frame(); gl.finish(); state.measure = true; took.nebula = []; took.join = [];
    for (let i = 0; i < count; i++) { frame(); gl.flush(); await new Promise(r => setTimeout(r, 12)); }
    for (let i = 0; i < 100 && waiting.length; i++) { await new Promise(r => setTimeout(r, 20)); while (waiting.length && gl.getQueryParameter(waiting[0][1], gl.QUERY_RESULT_AVAILABLE)) { const [k, q] = waiting.shift(); took[k].push(gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6); } }
    state.measure = false; const mid = a => a.sort((x, y) => x - y)[a.length >> 1]; return { timer: !!clock, nebula: mid(took.nebula), join: mid(took.join), frames: took.nebula.length };
  },
  // the nebula alone as seen from far in front, as light and what still shows through: one strip of 128 rows, which shoot.py turns into a picture
  strip(px, row) {
    const t = this.sheet ??= new THREE.WebGLRenderTarget(px, 128, { type: THREE.FloatType, depthBuffer: false }), c = new THREE.PerspectiveCamera(14, 1, 1, 4e5);
    const empty = this.empty ??= new THREE.DataTexture(new Float32Array([1]), 1, 1, THREE.RedFormat, THREE.FloatType); empty.needsUpdate = true;
    c.setViewOffset(px, px, 0, px - 128 - row, px, 128); c.position.z = (1.02 / 2 / Math.tan(THREE.MathUtils.degToRad(7)) + .2) * SIZE; c.updateMatrixWorld();
    N.lens.value.copy(c.projectionMatrixInverse); N.turn.value.setFromMatrix4(c.matrixWorld); N.eye.value.copy(c.position); N.near.value = 1; N.farz.value = 4e5; N.depth.value = empty;
    N.uPixel.value = 2 * Math.tan(THREE.MathUtils.degToRad(7)) / px;
    quad.material = marches.full; renderer.setRenderTarget(t); quad.render(renderer);
    const out = new Float32Array(px * 128 * 4); renderer.readRenderTargetPixels(t, 0, 0, px, 128, out); return out;
  } };
document.body.dataset.ready = 1;
