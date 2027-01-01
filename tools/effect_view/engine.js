// Plays the effects of effects/ the way a game would, from the same shaders and JSON files. Used by this folder's page and by the showcase site.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import STAGES from './stages.js';
import damage from './damage.js';
import onfoot from './onfoot.js';
import mining from './mining.js';
import weather from './weather.js';
import surfaces from './surfaces.js';

const V = (...a) => new THREE.Vector3(...a), C = a => new THREE.Color(...a), clamp = THREE.MathUtils.clamp, ramp = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
// src says where things come from:
//   shaders, data   text of effects/shaders/*.glsl and contents of effects/*.json, by name
//   cat             entries of the catalog: ships, shuttles, ranged weapons, people
//   sky             { count, bytes_per_star, stars (bytes), home: { xyz, index }, band (texture), band_gain }
//   noise           shared/nebulae/volumes/detail as a repeating 3D texture, or a function that makes it from the renderer
//   file(path)      address of a picture of this repo;  model(path)  a loaded glb
// The rest are choices: lighter versions, the stages for scenes without and with a person, the human transporter room, the largest shadow map,
// shadows from lamps, samples per pixel.
export default async function effects(canvas, src, { lighter = false, stage = ['hallway', 'hallway'], transporterRoom = true, shadows = 4096, lampShadows = true, samples = 4, alone = false, tell = () => {} } = {}) {
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
const gl = renderer.getContext(), clock = gl.getExtension('EXT_disjoint_timer_query_webgl2');
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.autoClear = false; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const { shaders: G, data: D, cat, sky } = src, people = D.cultures.cultures, noise = typeof src.noise === 'function' ? src.noise(renderer) : src.noise;
const uNoise = { value: noise }, glsl = (...n) => ['common', ...n].map(x => G[x]).join('\n');

const scene = new THREE.Scene(), far = new THREE.Scene(), fog = new THREE.Scene(), camera = new THREE.PerspectiveCamera(40, 1, .1, 1e5);
const room = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .04).texture;
const orbit = new OrbitControls(camera, canvas);
const someone = c => c === 'human' ? 'common-resolve/crew/officer_slate.glb' : Object.values(cat).find(x => x.kind === 'person' && x.culture === c && x.files?.model).files.model;

// ---------------------------------------------------------------- the sky, which a jump can bend
const S = { uNoise, ahead: { value: V(0, 0, 1) }, fast: { value: 0 }, gain: { value: .75 }, px: { value: 1 }, eye: { value: V() }, here: { value: 0 }, wall: { value: 0 }, time: { value: 0 }, uLight: { value: C([1, 1, 1]) }, uCore: { value: C([1, 1, 1]) } };
const bandMap = sky.band;
Object.assign(bandMap, { colorSpace: THREE.SRGBColorSpace, wrapS: THREE.RepeatWrapping, generateMipmaps: false, minFilter: THREE.LinearFilter });
const SKYV = 'out vec3 d; void main() { d = position; gl_Position = (projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.)).xyww; }';
const dome = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 32), new THREE.ShaderMaterial({ uniforms: { ...S, map: { value: bandMap }, bandGain: { value: sky.band_gain ?? 1 } }, side: THREE.BackSide, depthWrite: false, depthTest: false, vertexShader: SKYV,
  fragmentShader: `${glsl('jump')} in vec3 d; uniform sampler2D map; uniform float gain, bandGain, fast, wall, time; uniform vec3 ahead, uLight, uCore;
    void main() { vec3 v = normalize(d); vec4 g = jumpGalaxy(v, ahead, fast); vec3 n = g.xyz; vec2 uv = vec2(.5 + atan(n.z, n.x) / 6.28318531, .5 + asin(clamp(n.y, -1., 1.)) / 3.14159265);
      vec3 c = textureLod(map, uv, 0.).rgb * gain * bandGain; if (fast > 0.) c = jumpShift(c, g.w); if (wall > 0.) c += jumpWall(v, ahead, time, uLight, uCore) * wall; gl_FragColor = vec4(c, 1.); }` }));
dome.frustumCulled = false; dome.renderOrder = -2; far.add(dome);
{ const n = sky.count, where = new Float32Array(n * 3), light = new Float32Array(n), tint = new Float32Array(n * 3), look = new DataView(sky.stars.buffer);
  for (let i = 0; i < n; i++) { const o = i * sky.bytes_per_star; where.set([look.getFloat32(o, true), look.getFloat32(o + 8, true), -look.getFloat32(o + 4, true)], i * 3); light[i] = look.getFloat32(o + 12, true); for (let k = 0; k < 3; k++) tint[i * 3 + k] = look.getUint8(o + 20 + k) / 255; }
  const g = new THREE.BufferGeometry(), A = (x, k) => new THREE.BufferAttribute(x, k); g.setAttribute('position', A(where, 3)); g.setAttribute('light', A(light, 1)); g.setAttribute('tint', A(tint, 3));
  const home = sky.home; S.eye.value.set(home.xyz[0], home.xyz[2], -home.xyz[1]); S.here.value = home.index;
  const stars = new THREE.Points(g, new THREE.ShaderMaterial({ uniforms: S, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, depthTest: false,
    vertexShader: `${glsl('jump')} in float light; in vec3 tint; uniform vec3 eye, ahead; uniform int here; uniform float gain, px, fast; out vec3 c; out float R;
      void main() { vec3 v = position - eye; float d2 = dot(v, v), b = gain * light / d2 * 1063.8; vec4 j = jumpStar(normalize(v), ahead, fast); vec3 t = tint;
        if (fast > 0.) { vec3 s = jumpShift(tint, j.w); float m = max(s.r, max(s.g, s.b)); b *= m; t = s / max(m, 1e-4); }
        R = max(.8, .85 * px); float k = 2. * b * px * px / (R * R); R *= pow(max(k / 1.2, 1.), .35); c = max(mix(vec3(dot(t, vec3(.33))), t, 1.25), 0.) * min(k, 1.2);
        gl_Position = (projectionMatrix * mat4(mat3(viewMatrix)) * vec4(j.xyz, 1.)).xyww; gl_PointSize = 2. * R + 2.; if (gl_VertexID == here || d2 < 1e-4) gl_Position = vec4(2., 2., 2., 1.); }`,
    fragmentShader: 'in vec3 c; in float R; void main() { gl_FragColor = vec4(c * clamp(R + .5 - length(gl_PointCoord - .5) * (2. * R + 2.), 0., 1.), 1.); }' }));
  stars.frustumCulled = false; far.add(stars); }

// ---------------------------------------------------------------- pictures: sky, solid things, volumes at half size, all joined
const target = o => new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, ...o });
const skyT = target({ depthBuffer: false }), solidT = target({ samples, depthTexture: new THREE.DepthTexture(4, 4, THREE.FloatType) }), cloudT = target({ depthBuffer: false }), lastT = target({ depthBuffer: false });
const U = { uNoise, depth: { value: solidT.depthTexture }, full: { value: new THREE.Vector2() }, small: { value: new THREE.Vector2() }, near: { value: .1 }, farz: { value: 1 }, time: { value: 0 } };
const AHEAD = 'uniform sampler2D depth; uniform vec2 small; uniform float near, farz; float ahead(float z) { z = z * 2. - 1.; return 2. * near * farz / (farz + near - z * (farz - near)); }';
const QUAD = 'out vec2 uv0; void main() { uv0 = uv; gl_Position = vec4(position.xy, 1., 1.); }';
const J = { sky: { value: skyT.texture }, aspect: { value: 1 }, middle: { value: new THREE.Vector2() }, ring: { value: 0 }, pull: { value: 0 }, power: { value: 0 }, wave: { value: new THREE.Vector2() }, dot_: { value: new THREE.Vector2() }, pixel: { value: .001 }, uNoise, time: U.time, uLight: { value: C([1, 1, 1]) }, uCore: { value: C([1, 1, 1]) } };
const behind = new FullScreenQuad(new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: J, vertexShader: QUAD, fragmentShader: `${glsl('jump')} in vec2 uv0; uniform sampler2D sky; uniform vec2 middle, wave, dot_; uniform float aspect, ring, pull, power, pixel, time; uniform vec3 uLight, uCore;
  void main() { vec2 k = vec2(aspect, 1.), at = uv0 * k; vec3 b = vec3(at, 1.); if (ring > 0.) b = jumpBend(at, middle, ring, pull); vec2 from = b.xy; if (wave.y > 0.) from += jumpWave(at, middle, wave.x, wave.y);
    vec3 c = textureLod(sky, from / k, 0.).rgb * b.z; if (ring > 0.) c += jumpLight(at, middle, ring, power, max(ring * .005, pixel * 1.1), time, uLight, uCore);
    c += uCore * dot_.y * clamp((dot_.x - length(at - middle)) / pixel + .5, 0., 1.); gl_FragColor = vec4(c, 1.); }` }));
const join = new FullScreenQuad(new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { ...U, solid: { value: solidT.texture }, cloud: { value: cloudT.texture }, heat: { value: [new THREE.Vector4(), new THREE.Vector4()] }, aspect: J.aspect }, vertexShader: QUAD,
  fragmentShader: `${G.common} in vec2 uv0; ${AHEAD} uniform sampler2D solid, cloud; uniform vec4 heat[2]; uniform float aspect, time;
  void main() { vec2 uv = uv0; for (int i = 0; i < 2; i++) if (heat[i].w > 0.) { vec2 d = (uv0 - heat[i].xy) * vec2(aspect, 1.) / heat[i].z; float w = exp(-dot(d, d)) * heat[i].w; uv += (fxNoise(vec3(uv0 * vec2(aspect, 1.) / heat[i].z * .35 + vec2(0., -time * .5), time * .4)) - .5) * w; }
    vec4 sum = vec4(0.); float total = 0., z = ahead(textureLod(depth, uv, 0.).r); vec2 at = uv / small - .5, base = floor(at + .5), f = at - base;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 o = vec2(x, y), t = (base + o + .5) * small, r = o - f; float w = exp(-dot(r, r) * .85) / (.002 + abs(ahead(textureLod(depth, t, 0.).r) - z) / z); sum += textureLod(cloud, t, 0.) * w; total += w; }
    sum /= total; gl_FragColor = vec4(sum.rgb + sum.a * textureLod(solid, uv, 0.).rgb, 1.); }` }));
const out = new OutputPass(); out.renderToScreen = true;

// a volume: a box in the scene whose shader marches from the eye to the nearest solid thing. call gives light (rgb) and what still shows through (a)
const VOLV = 'out vec3 at; void main() { at = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }';
function volume(shaders, call, uniforms, defines = {}, head = '') {
  const u = { ...U, back: { value: new THREE.Matrix4() }, scale: { value: 1 }, ...uniforms }, m = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.ShaderMaterial({ uniforms: u, defines, side: THREE.BackSide, depthTest: false, depthWrite: false, transparent: true,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.SrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.SrcAlphaFactor, vertexShader: VOLV,
    fragmentShader: `${glsl(...shaders)} ${AHEAD} ${head} in vec3 at; uniform mat4 back; uniform float scale;
      void main() { vec3 from = (back * vec4(cameraPosition, 1.)).xyz, dir = at - from; float l = length(dir); dir /= l;
        float z = ahead(textureLod(depth, gl_FragCoord.xy * small, 0.).r), zb = 1. / gl_FragCoord.w, solid = z > farz * .9 ? 1e6 : l * z / zb, jitter = fxJitter(gl_FragCoord.xy); gl_FragColor = ${call}; }` }));
  m.frustumCulled = false; m.onBeforeRender = () => u.back.value.copy(m.matrixWorld).invert(); m.u = u;
  m.box = (lo, hi) => { m.geometry.dispose(); m.geometry = new THREE.BoxGeometry(...hi.map((v, i) => v - lo[i])).translate(...hi.map((v, i) => (v + lo[i]) / 2)); return m; }; fog.add(m); return m;
}

// ---------------------------------------------------------------- the effects as parts to put in a scene
const flag = lighter || undefined;
const KIND = D.exhaust.kinds;
function exhaust(mouth, look, colors, lighter) {
  const size = Math.sqrt(mouth.half[0] * mouth.half[1]), grow = (1 + look.spread * look.length) * 1.25;
  const m = volume(['exhaust'], 'vec4(exhaust(from, dir, solid, jitter), 1.)', { uMouth: { value: new THREE.Vector4(...mouth.half, +(mouth.shape === 'round'), look.length) }, uJet: { value: new THREE.Vector4(look.spread, look.flow, look.ragged ?? 1, 1) },
    uCells: { value: new THREE.Vector4(...(mouth.cells ?? [4, 4]), mouth.fill ?? .6, KIND[look.drive]) }, uLight: { value: C(colors.light) }, uCore: { value: C(colors.core) }, uEdge: { value: C(colors.edge) }, uGain: { value: 1 }, uTime: U.time }, lighter ?? flag ? { EXHAUST_FAR: 1 } : {});
  m.box([-mouth.half[0] * grow, -mouth.half[1] * grow, -.5 * size], [mouth.half[0] * grow, mouth.half[1] * grow, look.length * size]); m.power = p => { m.u.uJet.value.w = p; m.visible = p > .01; }; m.size = size; return m;
}
const AT = (o, m) => { m.matrixAutoUpdate = false; o.updateWorldMatrix(true, false); const p = V(), q = new THREE.Quaternion(); o.matrixWorld.decompose(p, q, V()); m.matrix.compose(p, q, V(1, 1, 1)); m.matrixWorldNeedsUpdate = true; return m; };
const shelf = {}; let used = new Set();
async function model(f) { used.add(f); const g = await (shelf[f] ??= src.model(f).catch(e => { delete shelf[f]; throw e; })); const s = g.scene; s.clips = g.animations; s.visible = true; const flies = /_sections\.glb$/.test(f) || Object.values(D.engines.craft).some(e => e.model === f); s.traverse(o => { if (/^(Collision|Trigger)/.test(o.name) || flies && (o.isLight || /_Light_Unsafe$/.test(o.name))) o.visible = false; if (o.isMesh) { o.castShadow = o.receiveShadow = true; o.frustumCulled = false; } }); s.position.set(0, 0, 0); s.rotation.set(0, 0, 0); s.scale.setScalar(1); return s; }
function play(m, name) { const c = m.clips.find(x => x.name === name); if (!c) return () => {}; const x = new THREE.AnimationMixer(m), a = x.clipAction(c); a.setLoop(THREE.LoopOnce); a.clampWhenFinished = true; a.play(); return t => x.setTime(clamp(t, 0, c.duration - 1e-3)); }
const named = (m, re) => { const l = []; m.traverse(o => { if (re.test(o.name)) l.push(o); }); return l; };
function exhausts(m, craft, look) {
  const marks = Object.fromEntries(named(m, /^Main_/).map(o => [o.name, o]));
  return craft.exhausts.map(x => { const o = marks[x.markers[0]], e = exhaust(x, look.engine, look); if (x.at) { const h = new THREE.Object3D(); h.position.set(...x.at); h.quaternion.copy(o.quaternion); m.add(h); AT(h, e); } else AT(o, e); return e; });
}
function light(color, cd, range = 0) { const l = new THREE.PointLight(C(color), cd, range, 2); scene.add(l); return l; }
function sparks(count, grain, fly, cold) {
  const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([0, -1, 0, 1, -1, 0, 1, 1, 0, 0, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.instanceCount = count;
  const u = { uNoise, uFrom: { value: V() }, uNormal: { value: V(0, 0, 1) }, uAlong: { value: V(0, 0, -1) }, uDown: { value: V(0, -9.8, 0) }, uFly: { value: new THREE.Vector4(...fly, 0) }, uGrain: { value: new THREE.Vector4(...grain) }, uFloor: { value: 0 }, again: { value: V(0, 1e9, 0) }, move: { value: V() }, view: { value: new THREE.Vector2() }, tint: { value: C(cold ?? [1, 1, 1]) } };
  const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: u, transparent: !cold, blending: cold ? THREE.NoBlending : THREE.AdditiveBlending, depthWrite: !!cold, side: THREE.DoubleSide, vertexShader: `${glsl('sparks')} uniform vec2 view; uniform float uFloor; uniform vec3 again, move; out vec3 c; out vec2 q; flat out float own; uniform vec3 tint;
    void main() { float id = float(gl_InstanceID) + 1., t = uFly.w; vec3 shift = vec3(0.);
      if (again.x > 0.) { vec3 g = sparkAgain(id, t, again.x); t = g.z < 0. || g.z > again.y || fxRandom(floor(g.z * 5.) + 3.).x < again.z ? -1. : g.x; id = g.y; shift = move * g.z; } vec3 a = shift + sparkAt(id, max(t - .022, 0.)), b = shift + sparkAt(id, t);
      a.y = a.y < uFloor ? uFloor + (uFloor - a.y) * .22 : a.y; b.y = b.y < uFloor ? uFloor + (uFloor - b.y) * .22 : b.y; own = fxRandom(id + 77.).x; c = uGrain.z > .5 ? sparkGlow(id, t) : tint * (.5 + .7 * fxRandom(id).x); q = position.xy;
      float size = uGrain.x * (.5 + fxRandom(id + 3.).x); if (uGrain.z < .5) { vec3 r = fxRandom(id + 9.) - .5; b = a + normalize(r) * size * 2.4; }
      vec4 A = projectionMatrix * viewMatrix * vec4(a, 1.), B = projectionMatrix * viewMatrix * vec4(b, 1.); vec2 d = (B.xy / B.w - A.xy / A.w) * view; float l = length(d); d = l > 1e-4 ? d / l : vec2(1., 0.);
      vec4 P = mix(A, B, position.x); float w = size * projectionMatrix[1][1] * view.y * .5 / P.w, W = max(w, .9); c *= uGrain.z > .5 ? min(w / W * 1.6, 1.) : 1.; P.xy += vec2(-d.y, d.x) * position.y * W * 2. / view * P.w + d * (position.x * 2. - 1.) * W / view * P.w;
      gl_Position = t < 0. || (uGrain.z > .5 && t > sparkLife(id)) ? vec4(2., 2., 2., 1.) : P; }`, fragmentShader: cold ? 'in vec3 c; in vec2 q; flat in float own; void main() { vec2 p = vec2(q.x * 2. - 1., q.y); float a = atan(p.y, p.x), s = own * 6.2831853, k = floor((a + s) / 1.2566) * 1.2566 + .6283 - s, r = .62 + .34 * fract(sin(own * 91.7) * 437.5); if (dot(p, vec2(cos(k), sin(k))) > r * .8 || abs(dot(p, vec2(sin(s), cos(s)))) > .62 * r + .1) discard; gl_FragColor = vec4(c * (.35 + .75 * fract(sin(own * 37.7 + floor((a + s) / 1.2566)) * 91.3)), 1.); }' : 'in vec3 c; in vec2 q; void main() { gl_FragColor = vec4(c * q.x * sqrt(max(1. - q.y * q.y, 0.)) * 1.7, 1.); }' }));
  m.frustumCulled = false; m.u = u; m.onBeforeRender = () => u.view.value.copy(U.full.value); scene.add(m); return m;
}
function mark(kind, size, core, seed = .37) {
  const u = { uNoise, kind: { value: kind }, uAge: { value: 0 }, uSize: { value: size }, seed: { value: seed }, uCore: { value: C(core) }, lit: { value: 1 } };
  const m = new THREE.Mesh(new THREE.PlaneGeometry(size * 4, size * 4), new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    vertexShader: 'out vec2 q; void main() { q = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: `${glsl('mark')} in vec2 q; uniform float lit, uAge, uSize, seed; uniform int kind; uniform vec3 uCore; void main() { Mark m = mark(kind, q, uSize, uAge, seed, uCore); float e = 1. - smoothstep(1.7, 2., length(q) / uSize); gl_FragColor = vec4((m.color * lit * m.cover + m.glow) * e, m.cover * e); }` }));
  m.u = u; scene.add(m); return m;
}
function puff(look, seed = 0) {
  const m = volume(['puff'], 'puff(from, dir, solid, jitter)', { uPuff: { value: new THREE.Vector4(0, look.hides, 1, seed) }, uGrainColor: { value: C(look.color ?? [.5, .5, .5]) }, uSunDir: { value: V(.4, .8, .45).normalize() }, uSun: { value: C([1.5, 1.45, 1.35]) }, uSky: { value: C([.38, .4, .44]) }, uGlow: { value: C([0, 0, 0]) } });
  m.box([-1, -1, -1], [1, 1, 1]); m.show = (p, r, age) => { m.visible = age > 0 && age < 1; m.position.copy(p); m.scale.setScalar(Math.max(r, .001)); m.u.uPuff.value.x = clamp(age, 0, 1); }; return m;
}
function shieldOn(mesh, colors, scale) {
  const u = { uNoise, uHit: { value: Array.from({ length: 8 }, () => new THREE.Vector4(0, 0, 0, -1)) }, uPower: { value: new Float32Array(8) }, uScale: { value: scale }, uCharge: { value: 1 }, uBreak: { value: new THREE.Vector4(0, 0, 0, -1) }, uLight: { value: C(colors.light) }, uCore: { value: C(colors.core) }, uTime: U.time, uGain: { value: 1 } };
  mesh.material = new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, vertexShader: 'out vec3 p, n, e; void main() { p = position; n = normal; e = (inverse(modelMatrix) * vec4(cameraPosition, 1.)).xyz - position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `${glsl('shield')} in vec3 p, n, e; void main() { gl_FragColor = vec4(shield(p, normalize(n), normalize(e)) * (gl_FrontFacing ? 1. : .35), 1.); }` }); mesh.castShadow = mesh.receiveShadow = false; return u;
}
const sunny = (dir, power = 3, sky = .35, box = 200) => { const l = new THREE.DirectionalLight('#fff4e6', power); l.position.copy(V(...dir).normalize().multiplyScalar(box * 2)); l.castShadow = true; l.shadow.mapSize.set(4096, 4096); Object.assign(l.shadow.camera, { left: -box, right: box, top: box, bottom: -box, far: box * 5 }); l.shadow.bias = -.0005; l.shadow.normalBias = box * .0008; scene.add(l, l.target); scene.environment = room; scene.environmentIntensity = sky; return l; };

// puts shader code into the material that a model already has, for marks, hot edges or a stun
function into(o, head, uniforms, spots) { [o.material].flat().forEach(x => { if (!x.isMeshStandardMaterial) return; const old = x.onBeforeCompile, oldKey = x.customProgramCacheKey?.(); x.onBeforeCompile = (s, r) => { old?.call(x, s, r); Object.assign(s.uniforms, uniforms);
  if (!s.vertexShader.includes('vFx;')) { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vFx; varying vec3 vFn;').replace('#include <project_vertex>', '#include <project_vertex>\nvFx = (modelMatrix * vec4(transformed, 1.)).xyz; vFn = mat3(modelMatrix) * objectNormal;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vFx; varying vec3 vFn;'); }
  s.fragmentShader = s.fragmentShader.replace('varying vec3 vFn;', `varying vec3 vFn;\n${head}`); for (const [at, code, before] of spots) s.fragmentShader = s.fragmentShader.replace(`#include <${at}>`, before ? `${code}\n#include <${at}>` : `#include <${at}>\n${code}`); }; x.customProgramCacheKey = () => (oldKey ?? '') + head.length + spots.map(k => k[1].length).join(); x.needsUpdate = true; }); }
// list: { kind, at, n, x (along), size, age, seed, far }. Draws them in the surface's own material, so that dents bend the light and holes show what is behind
function marked(root, list, core, filter = () => true) {
  const MARKS = list.length, u = { uNoise, mAt: { value: Array.from({ length: MARKS }, () => new THREE.Vector4()) }, mN: { value: Array.from({ length: MARKS }, () => V(0, 0, 1)) }, mX: { value: Array.from({ length: MARKS }, () => V(1, 0, 0)) }, mK: { value: Array.from({ length: MARKS }, () => new THREE.Vector4(-1, 0, 0, 0)) }, mS: { value: new Float32Array(MARKS).fill(1) }, mC: { value: C(core) } };
  const set = () => list.forEach((m, i) => { u.mAt.value[i].set(m.at.x, m.at.y, m.at.z, m.size); u.mN.value[i].copy(m.n); u.mX.value[i].copy(m.x).addScaledVector(m.n, -m.x.dot(m.n)).normalize(); u.mK.value[i].set(m.on === false ? -1 : m.kind, m.age ?? 0, m.seed ?? .37, m.far ?? 0); u.mS.value[i] = m.speed ?? 1; }); set();
  const head = `${glsl('mark')}\nuniform vec4 mAt[${MARKS}], mK[${MARKS}]; uniform vec3 mN[${MARKS}], mX[${MARKS}], mC; uniform float mS[${MARKS}];
    Mark fxOne(int i, vec2 q) { if (int(mK[i].x) == MARK_TRAIL) return markTrail(q, mAt[i].w, mK[i].w, mS[i], mK[i].y, mK[i].z, mC); return mark(int(mK[i].x), q, mAt[i].w, mK[i].y, mK[i].z, mC); }
    vec3 fxGlow = vec3(0.), fxTilt = vec3(0.); float fxHole = 0.; vec4 fxInk = vec4(0.);
    void fxMarks(vec3 eye) { for (int i = 0; i < ${MARKS}; i++) { if (mK[i].x < 0.) continue; vec3 d = vFx - mAt[i].xyz, n = mN[i], x = mX[i], y = cross(n, x); vec2 q = vec2(dot(d, x), dot(d, y)); float s = mAt[i].w, deep = dot(d, n), reach = int(mK[i].x) == MARK_TRAIL ? mK[i].w + s * 3. : s * 1.7;
      if (abs(deep) > s * 1.6 + reach * .15 || max(abs(q.x), abs(q.y)) > reach || dot(normalize(vFn), n) < .25) continue; float e = max(s * .012, length(eye) * .0008); Mark m = fxOne(i, q), a = fxOne(i, q + vec2(e, 0.)), b = fxOne(i, q + vec2(0., e)); float edge = 1. - smoothstep(reach * .85, reach, max(abs(q.x), abs(q.y)));
      vec3 t = vec3(m.height - a.height, m.height - b.height, 0.) / e; fxTilt += (x * t.x + y * t.y) * edge; fxInk = mix(fxInk, vec4(m.color, 1.), m.cover * edge); fxGlow = fxGlow * (1. - m.cover * edge * .5) + m.glow * edge;
      if (m.deep > .01) { vec3 v = normalize(-eye); v = vec3(dot(v, x), dot(v, y), dot(v, n)); fxGlow = mix(fxGlow, int(mK[i].x) == MARK_HOLE ? markInside(q, v, s, mK[i].y, mK[i].z, vec3(.9)) : vec3(.002), m.deep); fxHole = max(fxHole, m.deep); } } }`;
  root.traverse(o => { if (o.isMesh && filter(o)) { o.material = Array.isArray(o.material) ? o.material.map(x => x.clone()) : o.material.clone(); into(o, head, u, [['map_fragment', 'fxMarks(cameraPosition - vFx); diffuseColor.rgb = mix(diffuseColor.rgb, fxInk.rgb, fxInk.a);'], ['roughnessmap_fragment', 'roughnessFactor = mix(roughnessFactor, .75, fxInk.a);'], ['metalnessmap_fragment', 'metalnessFactor = mix(metalnessFactor, .35, fxInk.a);'], ['normal_fragment_maps', 'normal = normalize(normal + (viewMatrix * vec4(fxTilt, 0.)).xyz);'], ['opaque_fragment', 'outgoingLight = outgoingLight * (1. - fxHole) + fxGlow;', true]]); } });
  return { list, set };
}
// gas that streams out of an opening at a place, along a way
function jet(o) {
  const long = o.reach || o.speed * o.life, wide = (o.radius + long * o.spread) * 1.7, lift = V(...(o.lift ?? [0, 0, 0])), q = new THREE.Quaternion().setFromUnitVectors(V(0, 0, 1), o.way.clone().normalize()), back = q.clone().invert(), L = lift.clone().applyQuaternion(back), sun = (o.sun ?? V(.4, .8, .45)).clone().normalize().applyQuaternion(back), drift = L.clone().multiplyScalar(.5 * (o.reach ? Math.min(o.life, 4) : o.life) ** 2);
  const lo = V(-wide, -wide, 0).min(V(-wide, -wide, 0).add(drift)), hi = V(wide, wide, long).max(V(wide, wide, long).add(drift)), m = volume(['jet'], 'jet(from, dir, uLo, uHi, solid, jitter)', { uJetShape: { value: new THREE.Vector4(o.radius, o.spread, o.speed, o.reach ?? 0) }, uJetTime: { value: new THREE.Vector4(0, -1, o.life, o.ragged ?? 1) }, uJetLift: { value: new THREE.Vector4(L.x, L.y, L.z, o.hides) }, uGrainColor: { value: C(o.color) }, uSunDir: { value: sun }, uSun: { value: C(o.light ?? [2, 1.95, 1.85]) }, uSky: { value: C(o.sky ?? [.05, .055, .065]) }, uGlow: { value: C(o.glow ?? [0, 0, 0]) }, uLo: { value: lo }, uHi: { value: hi } }, flag ? { JET_FAR: 1 } : {}, 'uniform vec3 uLo, uHi;');
  m.box(lo.toArray(), hi.toArray()); m.position.copy(o.at); m.quaternion.copy(q); m.show = (since, stopped = -1) => { m.visible = since > 0 && (stopped < 0 || stopped < o.life); m.u.uJetTime.value.x = since; m.u.uJetTime.value.y = stopped; }; return m;
}
// a strip between two places that faces the viewer
function strip(call, uniforms, shaders, half, head = '') {
  const u = { uNoise, uTime: U.time, a: { value: V() }, b: { value: V(0, 0, 1) }, half_: { value: half }, view: { value: new THREE.Vector2() }, ...uniforms };
  const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 2, 1, 1).translate(.5, 0, 0), new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, vertexShader: `uniform vec3 a, b; uniform float half_; uniform vec2 view; out vec2 q; out float W; void main() { vec3 d = b - a, p = mix(a, b, position.x), s = normalize(cross(d, cameraPosition - p)); vec4 c = projectionMatrix * viewMatrix * vec4(p, 1.); W = max(half_, .8 * c.w * 2. / (view.y * projectionMatrix[1][1])); q = vec2(position.x * length(d), position.y); gl_Position = projectionMatrix * viewMatrix * vec4(p + s * position.y * W, 1.); }`,
    fragmentShader: `${glsl(...shaders)} ${head} in vec2 q; in float W; uniform vec3 a, b; uniform float half_; void main() { gl_FragColor = vec4(${call} * half_ / W, 1.); }` })); m.frustumCulled = false; m.onBeforeRender = () => u.view.value.copy(U.full.value); m.u = u; scene.add(m); return m;
}
function arcs(from, to, o, colors) {
  const N = 48, g = new THREE.InstancedBufferGeometry().copy(new THREE.PlaneGeometry(1, 2, N, 1).translate(.5, 0, 0)); g.instanceCount = o.branches + 1;
  const u = { uNoise, uTime: U.time, uFrom: { value: from }, uTo: { value: to }, uArc: { value: new THREE.Vector2(o.stray, o.seed ?? .2) }, uNow: { value: new THREE.Vector2() }, uLight: { value: C(colors.light) }, uCore: { value: C(colors.core) }, uGain: { value: o.gain ?? 1 }, half_: { value: o.width_m / 2 }, view: { value: new THREE.Vector2() } };
  const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, vertexShader: `${glsl('arc')} uniform float half_; uniform vec2 view; out vec2 q; flat out float id; out float k; void main() { id = float(gl_InstanceID); float x = position.x, e = .5 / ${N}.; vec3 p = arcAt(id, x), d = arcAt(id, min(x + e, 1.)) - arcAt(id, max(x - e, 0.)), s = normalize(cross(d, cameraPosition - p)); vec4 c = projectionMatrix * viewMatrix * vec4(p, 1.); float w = half_ * (id < .5 ? 1. : .6 * (1. - .6 * x)), W = max(w, .9 * c.w * 2. / (view.y * projectionMatrix[1][1])); k = w / W; q = vec2(x, position.y); gl_Position = projectionMatrix * viewMatrix * vec4(p + s * position.y * W, 1.); }`,
    fragmentShader: `${glsl('arc')} in vec2 q; flat in float id; in float k; void main() { gl_FragColor = vec4(arcLight(id, q.x, q.y) * k, 1.); }` })); m.frustumCulled = false; m.onBeforeRender = () => u.view.value.copy(U.full.value); m.u = u; scene.add(m);
  const rnd = n => { const f = k => k - Math.floor(k); return [f(Math.sin(n * 12.9898) * 43758.5453), f(Math.sin((n + 71.7) * 78.233) * 24634.6345)]; }; m.power = t => { const s = t * o.strikes_per_s + rnd((o.seed ?? .2) * 91)[0], k = s - Math.floor(s), b = rnd(Math.floor(s) + (o.seed ?? .2) * 31)[1] <= o.burns ? Math.exp(-k * 5) + .35 * Math.exp(-(((k - .4) / .08) ** 2)) : 0; u.uNow.value.set(Math.floor(s) % 997, b); return b; }; return m;
}
// how many of the room's lamps the page can carry: the nearest ones, at its exposure
function lamps(r, near, count, share = .001) { const l = []; r.updateMatrixWorld(true); r.traverse(o => { if (o.isLight) { o.userData.cd ??= o.intensity; l.push([o, o.getWorldPosition(V()).distanceTo(near)]); } }); l.sort((a, b) => a[1] - b[1]).forEach(([o], i) => { o.visible = i < count; o.intensity = o.userData.cd * share; }); return l.slice(0, count).map(x => x[0]); }

// ---------------------------------------------------------------- the first
const START = {
  async exhaust(c, kind, lim) {
    const craft = kind === 'shuttle' ? `${c}_shuttle` : `${c}_ship`, e = D.engines.craft[craft], look = people[c], m = await model(e.model); scene.add(m); m.updateMatrixWorld(true);
    play(m, 'Drive_Ignite')(99); m.updateMatrixWorld(true);
    const L = cat[craft].size_m.length, ex = exhausts(m, e, look), ps = ex.map(x => V().setFromMatrixPosition(x.matrix)), mid = new THREE.Box3().setFromPoints(ps).getCenter(V()), size = Math.max(...ex.map(x => x.size)), wide = Math.max(new THREE.Box3().setFromPoints(ps).getSize(V()).length() / 2, size);
    sunny([.7, .5, -.25], 2.6, .06, L); const area = e.exhausts.reduce((a, x) => a + 4 * x.half[0] * x.half[1], 0), lamp = light(look.light, 0); lamp.position.copy(mid).z -= size * 2.5;
    const reach = wide + size * look.engine.length * .5, tail = mid.clone(); tail.z -= reach * .35;
    return { seconds: 6, loop: true, views: { side: [tail.clone().add(V(reach * 2.9, reach * .8, -reach * .6)), tail], behind: [mid.clone().add(V(reach * .9, reach * .55, -reach * 2.6)), mid], ship: [V(L * .9, L * .35, -L * 1.15), V(0, 0, -L * .3)], near: [mid.clone().add(V(size * 2 + wide, size * 1.2, -size * 4.5)), mid] },
      at(t) { const p = ramp(.35, 1.1, t) * (1 - ramp(4.9, 5.9, t)); ex.forEach((x, i) => x.power(p * (look.engine.ragged > 1.5 ? .8 + .2 * Math.sin(i * 7 + t * (3 + i % 3)) : 1))); lamp.intensity = D.exhaust.light.cd_per_m2 * area * p * (D.exhaust.light.share[look.engine.drive] ?? 1); } };
  },
  async jump(c, kind) {
    const e = D.engines.craft[`${c}_ship`], look = people[c], m = await model(e.model), L = cat[`${c}_ship`].size_m.length, W = cat[`${c}_ship`].size_m.width, size = Math.max(L, W), j = D.jump, P = look.jump; scene.add(m);
    for (const k of ['uLight', 'uCore']) { const v = look[k === 'uLight' ? 'light' : 'core']; J[k].value = C(v); S[k].value = C(v); }
    const sun = sunny([.6, .7, .5], 2.8, .08, size), mats = new Set(); m.traverse(o => { if (o.isMesh) [o.material].flat().forEach(x => mats.add(x)); }); const keep = [...mats].map(x => [x, x.color.clone(), x.emissive?.clone()]);
    const tint = (to, k) => { const q = C([1, 1, 1]).lerp(C(to), k); for (const [x, a, b] of keep) { x.color.copy(a).multiply(q); if (b) x.emissive.copy(b).multiply(q); } };
    const close = P.seconds * j.leave.close_share, charge = play(m, 'FTL_Charge'), T = cat[`${c}_ship`].clips.FTL_Charge.seconds, rest = V(), pocket = size * j.pocket.radius;
    const swept = exhaust({ shape: 'round', half: [1, 1].map(x => x * size * j.arrive.swept.mouth_lengths) }, { drive: 'cooled', length: j.arrive.swept.length, spread: j.arrive.swept.spread, flow: 9, ragged: 1.6 }, look); swept.power(0);
    function pocketAt(ring, pull, power, s, wave, dot) { J.pull.value = pull;
      const p = rest.clone().project(camera), d = camera.position.distanceTo(rest), k = .5 / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / d;
      J.middle.value.set((p.x * .5 + .5) * J.aspect.value, p.y * .5 + .5); J.ring.value = ring * k; J.power.value = power; J.wave.value.set(wave[0] * k, wave[1]); J.dot_.value.set(dot * J.pixel.value * U.full.value.y / 1080, dot ? 1.25 : 0);
      m.visible = s > .004; m.scale.setScalar(Math.max(s, .004)); m.position.copy(rest);
    }
    const fu = { uNoise, front: { value: 0 }, thin: { value: 1 }, power: { value: 0 }, time: U.time, uLight: { value: C(look.light) }, uCore: { value: C(look.core) } }, front = new THREE.Mesh(new THREE.PlaneGeometry(size * 9, size * 9), new THREE.ShaderMaterial({ uniforms: fu, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, vertexShader: 'out vec2 q; void main() { q = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: `${glsl('jump')} in vec2 q; uniform float front, thin, power, time; uniform vec3 uLight, uCore; void main() { vec2 f = fwidth(q); gl_FragColor = vec4(jumpFront(q, front, max(thin, max(f.x, f.y) * 1.3), power, time, uLight, uCore), 1.); }` })); front.frustumCulled = front.visible = false; scene.add(front);
    const ringAt = (w, z, tone) => { const k = w / j.front.seconds; front.visible = k > 0 && k < 1; front.position.z = z; fu.front.value = size * j.front.lengths_per_s * w * (1 - .25 * k); fu.thin.value = size * .006; fu.power.value = 3.2 * (1 - k) ** 2; fu.uLight.value.copy(C(tone)); fu.uCore.value.copy(C(tone)).lerp(C([1, 1, 1]), .6); };
    const views = { side: [V(size * 2.1, size * .55, size * .9), V(0, 0, size * .3)], behind: [V(size * .9, size * .55, -size * 2.1), V(0, 0, size * .5)], front: [V(-size * 1.0, size * .35, size * 2.9), V(0, 0, size * .2)] };
    const tidy = () => { tint([1, 1, 1], 0); J.ring.value = 0; J.wave.value.set(0, 0); J.dot_.value.set(0, 0); S.fast.value = S.wall.value = 0; };
    if (kind === 'travelling') return { seconds: 8, loop: true, tidy, views: { behind: [V(size * .35, size * .32, -size * 1.5), V(0, 0, size * .9)], side: [V(size * 1.5, size * .3, size * .2), V(0, 0, size * .25)], ahead: [V(0, size * .3, -size * .9), V(0, size * .3, size * 9)] }, at(t) {
      const k = ramp(0, j.travel.rise_s, t); S.fast.value = j.travel.fast * k; S.wall.value = k; sun.intensity = 2.8 * (1 - k * .55); sun.position.set(size * .6, size, size * 2.5).multiplyScalar(2); rest.set(0, 0, 0); m.position.copy(rest); m.visible = true; m.scale.setScalar(1); } };
    if (kind === 'arriving') { const a = j.arrive, a0 = .3; return { seconds: 4, tidy, views, at(t) {
      const bulge = ramp(a0, a0 + a.bulge_s, t), o = clamp((t - a0 - a.bulge_s) / a.open_s, 0, 1), open = 1 - (1 - o) ** 3, w = t - a0 - a.bulge_s - a.open_s * .6, gone = ramp(0, 1.1, w);
      rest.set(0, 0, (open - 1) * L * 1.2); pocketAt(pocket * (.10 * bulge + .9 * open) * (1 + .25 * gone), 1 - gone, bulge * (1 - gone) ** 2, open, w > 0 && w < a.wave_s ? [pocket + size * a.wave_lengths * (w / a.wave_s), .03 * (1 - w / a.wave_s) ** 2] : [0, 0], o > 0 && o < .3 ? 7 * (1 - o * 2) : bulge > 0 && o === 0 ? 1.4 * bulge : 0);
      tint(j.ship.coming, (1 - ramp(0, .9, w)) * .85); const q = V(0, 0, L * .5 * open).add(rest); swept.position.copy(q); swept.u.uGain.value = 2.2; ringAt(t - a0 - a.bulge_s, L * -.2, look.light); swept.power(o > 0 ? open * Math.exp(-Math.max(w, 0) / a.swept.seconds * 2.6) : 0); } }; }
    const l = j.leave, t1 = .4 + T; return { seconds: t1 + close + l.wave_s + .5, tidy, views, at(t) {
      charge(t - .4); const q = clamp((t - .4) / T, 0, 1), beat = .5 + .5 * Math.sin((q * P.pulses - .25) * Math.PI * 2), k = clamp((t - t1) / close, 0, 1), s = 1 - k * k * (1.6 - .6 * k), w = t - t1 - close;
      rest.set(0, 0, L * l.ahead_lengths * k * k); pocketAt(w > 0 ? 0 : pocket * (1.25 - .25 * ramp(0, 1, q)) * (1 - .03 * beat * (1 - k)) * Math.max(s, 0) ** .8, ramp(0, 1, q), (q * q * l.charge.light * (.55 + .6 * beat) + k * .7) * (w > 0 ? 0 : 1), w > 0 ? 0 : Math.max(s, 0), w > 0 && w < l.wave_s ? [size * l.wave_lengths * (w / l.wave_s), .03 * (1 - w / l.wave_s) ** 2] : [0, 0], w > -.03 && w < l.flash_s ? 9 * (1 - Math.max(w, 0) / l.flash_s) ** .5 : 0); ringAt(w, L * l.ahead_lengths, j.front.gone);
      tint(j.ship.gone, ramp(.25, 1, k)); } };
  },
  async shield(c, kind) {
    const e = D.engines.craft[`${c}_ship`], look = people[c], m = await model(e.model), L = cat[`${c}_ship`].size_m.length, W = cat[`${c}_ship`].size_m.width, size = Math.max(L, W), s = await model(e.model.replace(/[^/]+$/, 'effects/shield.glb')); scene.add(m, s); s.updateMatrixWorld(true);
    sunny([.55, .75, .35], 2.8, .10, size); const sheets = []; s.traverse(o => { if (o.isMesh) { if (/Edge/.test(o.name)) o.visible = false; else sheets.push(o); } }); const us = sheets.map(o => shieldOn(o, look, L / 30));
    const eye = V(size * 1.35, size * .55, size * .95), ray = new THREE.Raycaster(), find = (x, y) => { const to = V(x * W * .3, y, L * .5 * 0 + x * L * .3), d = to.clone().sub(eye).normalize(); sheets.forEach(o => o.material.side = THREE.DoubleSide); ray.set(eye, d); return (ray.intersectObjects(sheets, false)[0]?.point ?? to).clone(); };
    const spots = [find(.5, 0), find(-.35, size * .03), find(.9, -size * .01), find(.15, size * .02)], lamp = light(look.light, 0), view = { side: [eye.clone().multiplyScalar(.72), V()], near: [eye.clone().multiplyScalar(.52).add(spots[0].clone().multiplyScalar(.35)), spots[0]], above: [V(size * .4, size * 1.6, size * .5), V()] };
    const list = kind === 'failing' ? [[.3, 0, .7], [.9, 1, .7], [1.6, 2, .7], [2.4, 3, .7], [3.1, 0, 1]] : [[.3, 0, 1], [1.6, 1, .3], [1.85, 2, .3], [2.1, 3, .3]], end = 3.1;
    return { seconds: kind === 'failing' ? 6 : 5, views: view, at(t) { let b = 0, q = 0; us.forEach(u => { list.forEach(([a, i, p], k) => { u.uHit.value[k].set(...spots[i].toArray(), t - a); u.uPower.value[k] = p; }); u.uCharge.value = kind === 'failing' ? Math.max(0, .5 - t / end * .5) * 1.0 + (t < .3 ? .5 : 0) : 1; u.uBreak.value.set(...spots[0].toArray(), kind === 'failing' && t > end ? t - end : -1); });
      for (const [a, i, p] of list) if (t >= a && t < a + .25) { b = p * (1 - (t - a) / .25); q = i; } lamp.position.copy(spots[q]).multiplyScalar(1 + 2 / 30); lamp.intensity = D.shield_hit.light.cd * b * (L / 245) ** 2; } };
  },
  async transporter(c, kind) {
    const look = people[c], T = look.transporter, j = D.transporter; let pad = V(), to = V(.55, 0, .84), turn = 0, ring, lights = [], glow = () => {};
    scene.environment = room; scene.environmentIntensity = c === 'human' && transporterRoom ? .07 : .28; scene.background = C([.012, .013, .016]);
    const own = c === 'human' && transporterRoom; if (own) { const r = await model('common-resolve/common_resolve_transporter.glb'); scene.add(r); r.updateMatrixWorld(true); r.getObjectByName('Pad_01').getWorldPosition(pad); r.getObjectByName('Console').getWorldPosition(to).sub(pad).setY(0).normalize(); to.applyAxisAngle(V(0, 1, 0), .5); turn = Math.atan2(to.x, to.z) - .6; glow = play(r, 'Transporter_Energize'); r.traverse(o => { if (o.isLight) { o.userData.cd ??= o.intensity; o.intensity = o.userData.cd / 1000; } }); }
    else { const f = new THREE.Mesh(new THREE.PlaneGeometry(60, 60).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: '#4a4d52', roughness: .55, metalness: .3 })); f.receiveShadow = true; scene.add(f); const d = new THREE.Mesh(new THREE.CylinderGeometry(.55, .58, .05, 48), new THREE.MeshStandardMaterial({ color: '#25272b', roughness: .4, metalness: .6 })); d.position.y = .025; d.receiveShadow = true; scene.add(d); pad.y = .05; }
    const key = new THREE.SpotLight('#fff3e4', own ? 7 : 90, 14, .6, .6); key.position.copy(pad).add(V(to.x * 2.4 + to.z * 1.2, own ? 2.6 : 3.1, to.z * 2.4 - to.x * 1.2)); key.target.position.copy(pad).y += .8; key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -.0004; scene.add(key, key.target);
    let b, still = () => {};
    if (kind.startsWith('crate')) { b = await model('trade/containers/human_crate_m.glb'); const s = new THREE.Box3().setFromObject(b).getSize(V()); b.scale.setScalar(Math.min(1, .9 / Math.max(s.x, s.y, s.z))); }
    else { b = await model(someone(c)); still = play(b, 'Idle'); }
    b.updateMatrixWorld(true); still(.6); const box = new THREE.Box3().setFromObject(b), h = box.max.y - Math.min(box.min.y, 0) ; b.position.copy(pad); b.rotation.y = turn; if (kind.startsWith('crate')) b.position.y -= box.min.y; scene.add(b);
    const H = Math.max(h, .2) + .05, u = { uNoise, uBeam: { value: new THREE.Vector4(...pad.toArray(), H) }, uScan: { value: new THREE.Vector4(0, j.ways[T.way], T.ragged, 0) }, uLight: { value: C(look.light) }, uCore: { value: C(look.core) } }, undo = [], turned = new Map();
    const PV = s => s.replace('#include <common>', '#include <common>\nvarying vec3 fxAt;').replace('#include <project_vertex>', '#include <project_vertex>\nfxAt = (modelMatrix * vec4(transformed, 1.)).xyz;');
    b.traverse(o => { if (!o.isMesh) return; const old = o.material; undo.push([o, old]); o.material = [old].flat().map(x => { if (!turned.has(x)) { const k = x.clone(); k.side = THREE.DoubleSide; k.onBeforeCompile = s => { Object.assign(s.uniforms, u); s.vertexShader = PV(s.vertexShader);
        s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 fxAt;\n${glsl('transporter')}\nvec4 fxT; float fxM;`).replace('#include <map_fragment>', '#include <map_fragment>\nif (uScan.x > 0.) { fxT = transport(fxAt, gl_FrontFacing, fxM); if (fxT.w < .5) discard; } else { fxT = vec4(0.); fxM = 1.; }').replace('#include <opaque_fragment>', 'outgoingLight = outgoingLight * (gl_FrontFacing || uScan.x <= 0. ? fxM : 0.) + fxT.rgb;\n#include <opaque_fragment>'); }; k.customProgramCacheKey = () => 'fx'; turned.set(x, k); } return turned.get(x); }); if (!Array.isArray(old)) o.material = o.material[0];
      o.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide }); o.customDepthMaterial.onBeforeCompile = s => { Object.assign(s.uniforms, u); s.vertexShader = PV(s.vertexShader); s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 fxAt;\n${glsl('transporter')}`).replace('#include <map_fragment>', '#include <map_fragment>\nfloat m; if (uScan.x > 0. && transport(fxAt, true, m).w < .5) discard;'); }; });
    const sheet = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 1.2).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, vertexShader: 'out vec2 q; void main() { q = position.xz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: `${glsl('transporter')} in vec2 q; uniform float fade; void main() { gl_FragColor = vec4(uLight * transportSheet(q, ${j.sheet.radius_m}) * .8, 1.); }` })), twin = sheet.clone(); scene.add(sheet, twin);
    const lamp = light(look.light, 0, j.light.range_m), air = puff({ hides: j.air.hides, color: [.6, .6, .62] }), into = kind.endsWith('in'), t0 = j.starts_with.at_s, eye = H > 1.2 ? 1.05 : .6, back = H > 1.2 ? 3.3 : 2.3;
    return { seconds: t0 + T.seconds + 1.1, tidy() { scene.background = null; for (const [o, x] of undo) { o.material = x; o.customDepthMaterial = undefined; } }, views: { front: [pad.clone().add(V(back * to.x, eye + .35, back * to.z)), pad.clone().add(V(0, H * .5, 0))], near: [pad.clone().add(V(1.45 * to.x, H * .5 + .45, 1.45 * to.z)), pad.clone().add(V(0, H * .5 + .1, 0))] }, at(t) {
      const k = ramp(0, 1, (t - t0) / T.seconds), x = into ? 1 - k : k; u.uScan.value.x = x; u.uScan.value.w = t; b.visible = x < .999; glow(t);
      const f = clamp(x * 1.28 - .04, 0, 1), on = Math.min(1, 6 * k, 6 * (1 - k)), y = { down: [1 - f], up: [f], middle: [.5 - f / 2, .5 + f / 2], ends: [f / 2, 1 - f / 2], spiral: [1 - f] }[T.way], show = on > 0 && f < 1;
      [sheet, twin].forEach((s, i) => { s.visible = show && T.way !== 'spiral' && y[i] !== undefined; s.position.copy(pad).y += (y[i] ?? 0) * H; }); lamp.position.copy(pad).add(V(.35, y[0] * H, .45)); lamp.intensity = show ? j.light.cd * on : 0;
      const a = (into ? t - t0 - T.seconds * .1 : t - t0 - T.seconds * .75) / j.air.seconds; air.show(pad.clone().add(V(0, H * .3, 0)), j.air.radius_m * (into ? .5 + .6 * clamp(a, 0, 1) : 1.1 - .6 * clamp(a, 0, 1)), a); } };
  },
  async shot(c, kind) {
    const look = people[c], j = D.shot, way = j.weapons[c], f = j.flight[way], hit = j.impact[kind], gun = await model(cat[`${c}_ranged_weapon`].files.model), far_ = 9; scene.add(gun); gun.updateMatrixWorld(true);
    const muz = named(gun, /^Muzzle/)[0], a = muz.getWorldPosition(V()); gun.position.set(-a.x, 1.35 - a.y, -a.z); gun.updateMatrixWorld(true); const from = V(0, 1.35, 0), to = V(0, 1.35, far_);
    scene.environment = room; scene.environmentIntensity = .14; scene.background = C([.010, .011, .013]); const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: '#3b3e43', roughness: .6, metalness: .25 })); floor.receiveShadow = true; scene.add(floor);
    const tex = async n => { const t = await new THREE.TextureLoader().loadAsync(src.file(`shared/materials/${n}`)); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = /color/.test(n) ? THREE.SRGBColorSpace : ''; t.repeat.set(2, 2); t.anisotropy = 8; return t; }, set = { metal: 'painted', rock: 'cast', cloth: 'canvas', shield: 'painted' }[kind];
    const wall = new THREE.Mesh(new THREE.BoxGeometry(2.4, 2.4, .12), new THREE.MeshStandardMaterial({ map: await tex(set + '_color.jpg'), normalMap: await tex(set + '_normal.jpg'), roughness: kind === 'metal' ? .45 : .95, metalness: kind === 'metal' ? .5 : 0, color: { metal: '#7d868e', rock: '#8d8478', cloth: '#56616f' }[kind] ?? '#3a4048' })); wall.position.set(0, 1.35, far_ + .06 + (kind === 'shield' ? .5 : 0)); wall.castShadow = wall.receiveShadow = true; scene.add(wall);
    const key = new THREE.SpotLight('#fff1e0', 95, 30, .7, .6); key.position.set(4, 5, far_ - 4.5); key.target.position.copy(to); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -.0004; scene.add(key, key.target); const k2 = new THREE.SpotLight('#dfe9ff', 80, 20, .8, .7); k2.position.set(3, 4, 2); k2.target.position.copy(from); scene.add(k2, k2.target);
    const su = { uNoise, uLight: { value: C(look.light) }, uCore: { value: C(look.core) }, uKind: { value: f.kind }, uTime: U.time, uGain: { value: 1 }, slim: { value: f.length_m / f.width_m }, tail: { value: V() }, tip: { value: V() }, half_: { value: f.width_m / 2 }, view: { value: new THREE.Vector2() } };
    const bolt = new THREE.Mesh(new THREE.PlaneGeometry(1, 2).translate(.5, 0, 0), new THREE.ShaderMaterial({ uniforms: su, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, vertexShader: `uniform vec3 tail, tip; uniform float half_, uKind; uniform vec2 view; out vec2 q; void main() { q = position.xy; vec3 d = tip - tail, p = mix(tail, tip, position.x), s = normalize(cross(d, cameraPosition - p));
      if (uKind > 2.5 && uKind < 3.5) { vec3 u = normalize(cross(d, vec3(0., 1., 0.))); p = tip + u * (position.x - .5) * 2. * half_ + cross(u, normalize(d)) * position.y * half_; gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.); return; }
      vec4 c = projectionMatrix * viewMatrix * vec4(p, 1.); float w = max(half_, .8 * c.w * 2. / (view.y * projectionMatrix[1][1])); gl_Position = projectionMatrix * viewMatrix * vec4(p + s * position.y * w, 1.); }`, fragmentShader: `${glsl('shot')} in vec2 q; uniform float slim; void main() { gl_FragColor = vec4(shot(q, slim), 1.); }` })); bolt.frustumCulled = false; bolt.onBeforeRender = () => su.view.value.copy(U.full.value); scene.add(bolt);
    const gas = way === 'slug' || way === 'flare', M = j.muzzle, flash = exhaust({ shape: 'round', half: [M.mouth_m, M.mouth_m].map(x => x * (way === 'ring' ? 4 : 1)) }, { drive: gas ? 'bell' : 'cooled', length: M.length * (gas ? 1 : .8), spread: M.spread, flow: 20, ragged: 2 }, gas ? { light: [1, .5, .16], core: [1, .8, .5], edge: [.9, .2, .04] } : look, false); AT(muz, flash); flash.matrix.setPosition(from); flash.u.uGain.value = gas ? 1.5 : 3;
    const mSmoke = puff({ hides: gas ? .2 : 0, color: [.5, .5, .5] }, .8), lamp = light(gas ? [1, .6, .3] : look.light, 0, 12), fl = light(f.kind === 1 ? [1, .6, .3] : look.light, 0, 10), n = V(0, 0, -1); let st = [], mk, pf, su2, glowL = light([1, .45, .12], 0, 2);
    if (kind === 'shield') { const g = new THREE.Mesh(new THREE.SphereGeometry(1.1, 96, 64, 0, Math.PI * 2, 0, Math.PI * .5).rotateX(-Math.PI / 2)); g.position.set(0, 1.35, far_ + 1.1); scene.add(g); su2 = shieldOn(g, look, .03); }
    else { const s = sparks(Math.round(hit.sparks * (flag ? .33 : 1)), [hit.grain_m, hit.life_s, 1, hit.ricochet], [hit.speed_m_s, hit.spread, hit.drag]); st.push(s); if (hit.chips) st.push(sparks(hit.chips, [hit.chip_m, 3, 0, .1], [hit.speed_m_s * .7, .8, 1.2], [.20, .18, .155]));
      for (const x of st) { x.u.uFrom.value.copy(to).addScaledVector(n, .01); x.u.uNormal.value.copy(n); x.u.uAlong.value.set(.18, -.12, .97).normalize(); } mk = mark(hit.mark, hit.mark_m, look.core); mk.position.copy(to).addScaledVector(n, .002); mk.rotation.y = Math.PI; if (!flag) pf = puff(hit.puff, .2); }
    const tf = .25, th = tf + far_ / f.speed_m_s; return { tidy() { scene.background = null; }, seconds: th + 2.8, hit: th, views: { impact: [V(1.05, 1.62, far_ - 1.55), V(0, 1.33, far_)], flight: [V(5.6, 2.0, 3.6), V(0, 1.25, 4.7)], muzzle: [V(.75, 1.55, .95), V(0, 1.33, .02)] }, at(t) {
      const q = t - tf, i = t - th, d = q * f.speed_m_s; bolt.visible = q > 0 && i < 0; su.tip.value.copy(from).z = Math.min(d, far_); su.tail.value.copy(from).z = clamp(d - f.length_m, 0, far_); su.slim.value = Math.max(su.tip.value.z - su.tail.value.z, .05) / f.width_m; if (way === 'ring') { su.half_.value = .05 + .2 * d / far_; su.tail.value.z = su.tip.value.z - .1; }
      fl.position.copy(su.tip.value).z -= .2; fl.intensity = bolt.visible ? f.light_cd : 0; flash.power(q >= 0 && q < M.seconds ? 1 - .6 * q / M.seconds : 0); lamp.position.copy(from).z += .12; lamp.position.x += .05; lamp.intensity = q >= 0 && q < M.light_s ? M.light_cd * (1 - q / M.light_s) : 0; mSmoke.show(from.clone().add(V(0, .05 * Math.max(q, 0), .12 + .25 * (1 - Math.exp(-Math.max(q, 0) * 3)))), .05 + .17 * (1 - Math.exp(-Math.max(q, 0) * 2.5)), q / 1.3);
      for (const x of st) { x.u.uFly.value.w = i; x.visible = i >= 0; } if (mk) { mk.visible = i >= 0; mk.u.uAge.value = i; } if (pf) { const g = 1 - Math.exp(-Math.max(i, 0) * 3.5); pf.show(to.clone().add(V(0, .10 * Math.max(i, 0), -hit.puff.radius_m * (.25 + .6 * g))), hit.puff.radius_m * (.25 + .75 * g), i / hit.puff.seconds); }
      if (su2) { su2.uHit.value[0].set(0, 0, -1.1, i); su2.uPower.value[0] = hit.power; } if (i >= 0) { lamp.position.copy(to).z -= .35; lamp.intensity = i < j.light.seconds ? j.light.cd * (1 - i / j.light.seconds) : 0; } glowL.position.copy(to).z -= .12; glowL.intensity = i > 0 && hit.glow_s ? .10 * Math.exp(-i * 1.5) : 0; } };
  },
  async landing(c, kind) {
    const j = D.landing, g = j.grounds[kind], look = people[c], e = D.engines.craft[`${c}_shuttle`], m = await model(e.model), vac = g.rays > 0; scene.add(m); play(m, 'Gear_Deploy')(99); m.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(m), low = named(m, /^Gear_Contact/)[0]?.getWorldPosition(V()).y ?? box.min.y, w = box.getSize(V()).x, sunDir = V(-.55, .38, .62).normalize(), sky = vac ? [.02, .022, .026] : kind === 'dust' ? [.30, .315, .33] : [.26, .32, .40];
    const sun = sunny(sunDir.toArray(), vac ? 3.6 : 2.3, vac ? .05 : .3, 30); const look2 = { dust: ['#5f4632', '#7d5f45'], dust_vacuum: ['#6b6866', '#8b8885'], snow: ['#6f8096', '#9fb0c2'], spray: ['#16303a', '#1f4450'] }[kind];
    const gm = new THREE.MeshStandardMaterial({ color: '#fff', roughness: kind === 'spray' ? .12 : .96, metalness: 0 }); gm.onBeforeCompile = s => { Object.assign(s.uniforms, { uNoise, gA: { value: new THREE.Color(look2[0]) }, gB: { value: new THREE.Color(look2[1]) }, wet: { value: +(kind === 'spray') }, gT: U.time, air: { value: C(sky) }, haze: { value: vac ? 0 : 1 / 900 } });
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 gp;').replace('#include <project_vertex>', '#include <project_vertex>\ngp = (modelMatrix * vec4(transformed, 1.)).xyz;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 gp; uniform vec3 gA, gB, air; uniform float wet, gT, haze; ${G.common}\nfloat gh(vec2 p) { return wet > .5 ? fxNoise(vec3(p * .045, gT * .05)).x * .5 + fxNoise(vec3(p.yx * .16, gT * .12)).x * .18 : fxNoise(vec3(p * .012, .3)).x * 1.6 + fxNoise(vec3(p * .055, .6)).y * .5 + fxNoise(vec3(p * .31, .1)).x * .10; }`)
        .replace('#include <map_fragment>', 'vec2 gn = fxNoise(vec3(gp.xz * .03, .1)); diffuseColor.rgb = mix(gA, gB, smoothstep(.3, .75, gn.x * .6 + fxNoise(vec3(gp.xz * .21, .5)).y * .4));').replace('#include <normal_fragment_maps>', 'float e = .06 + length(vViewPosition) * .002, h0 = gh(gp.xz); vec3 gN = normalize(vec3((h0 - gh(gp.xz + vec2(e, 0.))) / e, 1.4, (h0 - gh(gp.xz + vec2(0., e))) / e)); normal = normalize((viewMatrix * vec4(gN, 0.)).xyz);').replace('#include <opaque_fragment>', 'outgoingLight = mix(outgoingLight, air, 1. - exp(-length(vViewPosition) * haze));\n#include <opaque_fragment>'); };
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(6000, 6000).rotateX(-Math.PI / 2), gm); ground.receiveShadow = true; scene.add(ground); if (!vac) scene.background = C(sky);
    const du = { uBlow: { value: new THREE.Vector4(0, 0, -1, g.reach_m) }, uSheet: { value: new THREE.Vector4(g.sheet_m, g.roll_m, g.rays, g.hang_s) }, uGrainColor: { value: C(g.color) }, uThick: { value: new THREE.Vector2(g.hides, g.shadow) }, uSunDir: { value: sunDir }, uSun: { value: C([1, .95, .87]).multiplyScalar(vac ? 3.6 : 2.6) }, uSky: { value: C(sky).multiplyScalar(vac ? 1 : .9) }, uGlow: { value: C([0, 0, 0]) } };
    const dv = volume(['dust'], 'dust(from, dir, solid, jitter)', du, flag ? { DUST_FAR: 1 } : {}), W = g.reach_m * 1.35; dv.box([-W, 0, -W], [W, g.roll_m * 2.3 + .5, W]);
    const under = named(m, /^RCS_/).filter(o => V(0, 0, 1).transformDirection(o.matrixWorld).y < -.6), spots = (under.length ? under : named(m, /^Main_\d+$/)).map(o => o.getWorldPosition(V())), feet = spots.slice(0, 4), hot = kind.startsWith('dust') ? feet.map((p, i) => { const k = mark(3, j.heat.radius_m, look.core, i); k.rotation.x = -Math.PI / 2; k.position.set(p.x, .01, p.z); return k; }) : [];
    const jets = feet.map(p => { const x = exhaust({ shape: 'round', half: [.17, .17] }, { ...look.engine, length: 13, drive: 'bell' }, look); x.rotation.x = Math.PI / 2; x.at = p; return x; }), lamp = light(look.light, 0, 40), drops = g.drops ? [sparks(g.drops, [.028, 2.5, 0, 0], [g.drop_speed_m_s, .75, .25], [.75, .82, .88])] : [];
    const T = 9, down = 6, h = t => 14 * (1 - ramp(0, down, t)) ** 1.5; return { seconds: T + 3, tidy() { scene.background = null; join.material.uniforms.heat.value.forEach(x => x.set(0, 0, 0, 0)); }, views: { side: [V(29, 7, 24), V(0, 3, 0)], low: [V(-22, 1.7, 30), V(0, 3.4, 0)], above: [V(24, 24, 24), V(0, 0, 0)] }, at(t) {
      const y = h(t), on = 1 - ramp(7.2, 8, t), s = clamp(1.25 - y / 14, 0, 1) * on; m.position.set(0, y - low, 0); m.updateMatrixWorld(true); const t0 = 1.2, stop = t - 7.6;
      du.uBlow.value.set(Math.max(t - t0, 0), stop > 0 ? 1 : clamp(s * 1.1, 0, 1) * ramp(t0, t0 + 1.5, t), stop > 0 ? stop : -1, g.reach_m); dv.visible = t > t0; du.uGlow.value.set(...look.light).multiplyScalar(j.light.strength * s);
      jets.forEach((x, i) => { x.position.copy(x.at).y += y - low; x.power(on * .8); if (hot[i]) { hot[i].u.uAge.value = stop > -.4 ? stop + .4 : y < 3 ? -1 : 99; hot[i].visible = y < 3; } const p = x.position.clone().setY(Math.max(x.position.y - 1.5, .5)).project(camera), k = .5 / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / camera.position.distanceTo(x.position); join.material.uniforms.heat.value[i]?.set(p.x * .5 + .5, p.y * .5 + .5, 2.2 * k, vac ? 0 : .010 * on); });
      lamp.position.set(0, Math.max(y - .5, .8), 0); lamp.intensity = 55 * on; for (const d of drops) { const k = (t - 2) % .9; d.u.uFrom.value.set(0, .1, -.5); d.u.uNormal.value.set(0, 1, 0); d.u.uFly.value.w = t > 2 && on > .5 ? k + .15 : 9; d.u.uFloor.value = -50; } } };
  } };

// A room around an effect: stages.js says which, and where in it. near: the place its lamps are picked for
let limits = null;
async function hall(share, { spot = 'open', person = false, near = V(0, 0, 97) } = {}) {
  const s = STAGES[stage[+person]], p = s.spots[spot] ?? s.spots.open, r = await model(s.file); scene.add(r); r.rotation.y = p.turn ?? 0; r.position.set(...p.at).applyAxisAngle(V(0, 1, 0), p.turn ?? 0).negate().add(V(...p.to)); r.updateMatrixWorld(true);
  r.traverse(o => { if (s.near && s.near.test(o.name) && o.isMesh) o.visible = o.visible && new THREE.Box3().setFromObject(o).distanceToPoint(near) < 30; if (o.isLight) { o.userData.cd ??= o.intensity; o.visible = false; } if (o.userData.away) { o.visible = true; o.userData.away = false; } if (p.hide?.test(o.name)) { o.visible = false; o.userData.away = true; } });
  const l = lamps(r, near, s.lamps, share * s.light); for (const [x, y, z, cd] of s.add ?? []) { const o = light([1, .96, .9], cd * share, 12); o.userData.cd = cd * 1000; o.position.set(x, y, z); l.push(o); } scene.environment = room; scene.environmentIntensity = s.fill * share; if (!s.stars) scene.background = C([.004, .004, .005]);
  limits = { lo: V(...s.box[0]), hi: V(...s.box[1]), into: r.matrixWorld.clone().invert(), back: r.matrixWorld.clone() };
  const air = new THREE.Box3(V(...s.box[0]), V(...s.box[1])).applyMatrix4(r.matrixWorld); return { r, l, s, air, top: air.max.y };
}
const KINDS = { exhaust: ['ship', 'shuttle'], jump: ['leaving', 'travelling', 'arriving'], shield: ['hit', 'failing'], transporter: ['person_out', 'person_in', 'crate_out', 'crate_in'], shot: ['metal', 'rock', 'cloth', 'shield'], landing: Object.keys(D.landing.grounds) };
const kit = { THREE, V, C, D, G, file: src.file, hall, someone, U, S, J, scene, room, people, cat, clamp, ramp, flag, model, play, named, sunny, light, sparks, mark, marked, into, puff, jet, strip, arcs, lamps, volume, glsl, uNoise, exhaust, shieldOn, camera, join, renderer, AT };
for (const f of [damage, onfoot, mining, weather, surfaces]) { const x = f(kit); Object.assign(START, x.start); Object.assign(KINDS, x.kinds); }

// ---------------------------------------------------------------- drawing
const state = { effect: 'exhaust', culture: 'human', kind: 'ship', view: '' }, waiting = [], took = {}; let now = null, busy = Promise.resolve();
function timed(name, draw) { if (!clock || !state.measure) return draw(); const q = gl.createQuery(); gl.beginQuery(clock.TIME_ELAPSED_EXT, q); draw(); gl.endQuery(clock.TIME_ELAPSED_EXT); waiting.push([name, q]); }
function frame(t) {
  U.time.value = S.time.value = t; now?.at(t); camera.updateMatrixWorld(); U.near.value = camera.near; U.farz.value = camera.far; const r = renderer;
  r.setRenderTarget(skyT); r.clear(); if (!scene.background) r.render(far, camera);
  timed('behind', () => { r.setRenderTarget(solidT); r.clear(); behind.render(r); }); timed('scene', () => r.render(scene, camera));
  timed('volumes', () => { r.setRenderTarget(cloudT); r.setClearColor(0, 1); r.clear(); if (!state.bare) r.render(fog, camera); }); timed('join', () => { r.setRenderTarget(lastT); join.render(r); }); out.render(r, null, lastT);
}
// share: size of the volumes' picture. lift: how far the middle of the scene moves up, as a share of the height, to stay clear of what covers the lower edge; it is drawn that much smaller too
let size = { w: 4, h: 4, d: 1, share: .5, lift: 0 };
function fit(o = {}) {
  const { w, h, d, share, lift } = Object.assign(size, o); renderer.setPixelRatio(d); renderer.setSize(w, h, false); const W = Math.max(Math.round(w * d), 4), H = Math.max(Math.round(h * d), 4), q = [W, H].map(x => Math.max(Math.floor(x * share), 2)); for (const t of [skyT, solidT, lastT]) t.setSize(W, H); cloudT.setSize(...q);
  U.full.value.set(W, H); U.small.value.set(1 / q[0], 1 / q[1]); J.aspect.value = w / h; J.pixel.value = 1 / H; S.px.value = Math.min(W, H) / 1080; camera.aspect = w / h; camera.fov = w / h < 1.1 ? Math.min(72, 2 * Math.atan(Math.tan(20 * Math.PI / 180) * 1.1 * h / w) * 180 / Math.PI) : 40; camera.fov = 2 * Math.atan(Math.tan(camera.fov * Math.PI / 360) * (1 + lift * 2.5)) * 360 / Math.PI / 2; if (lift) camera.setViewOffset(w, h, 0, lift * h, w, h); else camera.clearViewOffset(); camera.updateProjectionMatrix();
}
const free = (o, pictures) => { o.geometry?.dispose(); [o.material ?? []].flat().forEach(m => { if (pictures) for (const v of Object.values(m)) if (v?.isTexture) v.dispose(); m.dispose(); }); };
function clear(s) { for (const o of [...s.children]) { s.remove(o); if (o.isLight) o.shadow?.map?.dispose(); else if (alone) o.traverse(x => free(x)); } }
// with alone, only the models of the effect that plays stay loaded
async function drop(all) { for (const f of Object.keys(shelf)) if (all || !used.has(f)) { const g = shelf[f]; delete shelf[f]; (await g.catch(() => null))?.scene.traverse(o => free(o, true)); } }
const FLOOR = { transporter: .1, shot: .1, landing: .5, weather: .5, rock_break: .3, drill: .3 };
// keeps the camera inside a room, or above the ground
function hold() { const p = camera.position; if (limits) { p.applyMatrix4(limits.into).clamp(limits.lo, limits.hi).applyMatrix4(limits.back); } else if (FLOOR[state.effect]) p.y = Math.max(p.y, FLOOR[state.effect]); else return; camera.lookAt(orbit.target); }
const NEAR = ['transporter', 'shot', 'drill', 'weather', 'glass', 'hologram', 'fire', 'smoke', 'arc', 'stun', 'gas', 'air'];
function go(o = {}) { return busy = busy.catch(() => {}).then(async () => {
  const fresh = ['effect', 'culture', 'kind'].some(k => o[k] && o[k] !== state[k]) || !now; Object.assign(state, o); if (!KINDS[state.effect].includes(state.kind)) state.kind = KINDS[state.effect][0];
  if (fresh) { const was = used; now?.tidy?.(); now = null; clear(scene); clear(fog); limits = null; scene.background = null; if (alone) { used = new Set([...was].filter(f => stage.some(s => STAGES[s].file === f))); await drop(); } used = new Set(); tell(true);
    camera.near = NEAR.includes(state.effect) ? .05 : .5; camera.far = state.effect === 'transporter' || state.effect === 'shot' ? 200 : 60000;
    const next = await START[state.effect](state.culture, state.kind); scene.traverse(x => { if (x.isLight && x.shadow) { if (x.isPointLight && !lampShadows) x.castShadow = false; if (x.shadow.mapSize.x > shadows) x.shadow.mapSize.set(shadows, shadows); } }); if (alone) { next.at(0); renderer.setRenderTarget(solidT); await renderer.compileAsync(scene, camera); renderer.setRenderTarget(cloudT); await renderer.compileAsync(fog, camera); renderer.setRenderTarget(null); await drop(); } now = next; tell(false); }
  if (!now.views[state.view]) state.view = Object.keys(now.views)[0]; const v = now.views[state.view]; orbit.minDistance = 0; orbit.maxDistance = Infinity; camera.position.copy(v[0]); orbit.target.copy(v[1]); camera.lookAt(v[1]); orbit.update(); hold(); fit(); return now; }); }
const gpu = gl.getExtension('WEBGL_debug_renderer_info');                       // for shoot.py
const fx = { scene, camera, orbit, go, frame, fit, hold, drop, state, KINDS, people: Object.keys(people), renderer, get now() { return now && { seconds: now.seconds, loop: !!now.loop, views: Object.keys(now.views), hit: now.hit ?? 0 }; }, card: gpu ? gl.getParameter(gpu.UNMASKED_RENDERER_WEBGL) : '?',
  async measure(at, count = 30) { const one = async bare => { state.bare = bare; for (let i = 0; i < 4; i++) frame(at); gl.finish(); state.measure = true; for (const k in took) delete took[k]; for (let i = 0; i < count; i++) { frame(at); gl.flush(); await new Promise(r => setTimeout(r, 10)); }
      for (let i = 0; i < 100 && waiting.length; i++) { await new Promise(r => setTimeout(r, 20)); while (waiting.length && gl.getQueryParameter(waiting[0][1], gl.QUERY_RESULT_AVAILABLE)) { const [k, q] = waiting.shift(); (took[k] ??= []).push(gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6); } } state.measure = state.bare = false; return Object.fromEntries(Object.entries(took).map(([k, a]) => [k, +a.sort((x, y) => x - y)[a.length >> 1].toFixed(3)])); };
    return one(false); },
  // what the surfaces of an effect add to the scene: pictures with and without them in turn. rest: for an effect inside other materials, a moment without it
  async surface(at, rest, count = 60) { const own = []; scene.traverse(o => { if (o.isMesh && o.material.isShaderMaterial) own.push(o); }); const sum = { on: [], off: [] }; await fx.measure(at, 5);
    for (let i = 0; i < count * 2; i++) { const on = i % 2 === 0, hid = []; if (rest !== null || on) frame(on ? at : rest, 0); if (!on && rest === null) for (const o of own) if (o.visible) { o.visible = false; hid.push(o); }
      const q = gl.createQuery(); renderer.setRenderTarget(solidT); gl.beginQuery(clock.TIME_ELAPSED_EXT, q); renderer.clear(); renderer.render(scene, camera); gl.endQuery(clock.TIME_ELAPSED_EXT); gl.flush(); for (const o of hid) o.visible = true;
      for (let k = 0; k < 200 && !gl.getQueryParameter(q, gl.QUERY_RESULT_AVAILABLE); k++) await new Promise(r => setTimeout(r, 4)); sum[on ? 'on' : 'off'].push(gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6); }
    const mid = a => a.sort((x, y) => x - y)[a.length >> 1]; return { with: +mid(sum.on).toFixed(3), without: +mid(sum.off).toFixed(3) }; } };
return fx;
}
