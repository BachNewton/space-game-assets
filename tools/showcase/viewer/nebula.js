// A nebula to fly through: a real volume, marched along every line of sight with shared/sky/nebula.glsl. The viewer fetches this file when someone opens one.
import * as THREE from 'three';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { HOST, HIDE, LIST, load, bytes } from './load.js';
import { SKY } from './sky.js';

const V = (...a) => new THREE.Vector3(...a);
const QUAD = 'out vec2 uv0; void main() { uv0 = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const DIST = `uniform highp sampler2D depth; uniform mat4 lens; uniform mat3 turn; uniform vec3 eye; uniform float size, near, farz;
  float ahead(float z) { z = z * 2. - 1.; return 2. * near * farz / (farz + near - z * (farz - near)); }`;
// how finely it is drawn: part of the screen's width, and the steps. A slow computer moves down the list by itself
const LEVELS = [{ share: .5 }, { share: .4, defines: { NEBULA_STEPS_MAX: 130, NEBULA_STEP_MIN: '(1. / 120.)' } }, { share: .4, defines: { NEBULA_CHEAP: 1 } }, { share: .25, defines: { NEBULA_CHEAP: 1 } }];
const LEAD = V(), HEADING = new THREE.Quaternion().setFromEuler(new THREE.Euler(.1, 2.75, -.1));      // where the ship flies, seen from the camera, in meters

export default async function nebulae({ renderer, scene, camera, phone }) {
  const sky = await SKY, glsl = await fetch(HOST + sky.shader).then(r => { if (!r.ok) throw Error(r.status); return r.text(); });
  const N = { uDensity: { value: null }, uLight: { value: null }, uDetail: { value: null }, uScale: { value: V() }, uKey: { value: new THREE.Vector4() }, uNearDetail: { value: 1 }, uPixel: { value: .001 },
    depth: { value: null }, lens: { value: new THREE.Matrix4() }, turn: { value: new THREE.Matrix3() }, eye: { value: V() }, size: { value: 1 }, near: { value: 1 }, farz: { value: 1 }, px: { value: 1 }, pixel: { value: new THREE.Vector2() } };
  const plain = { depthTest: false, depthWrite: false, toneMapped: false };
  const march = k => LEVELS[k].material ??= new THREE.ShaderMaterial({ ...plain, uniforms: N, vertexShader: QUAD, defines: { ...LEVELS[k].defines }, fragmentShader: `${glsl}
    in vec2 uv0; ${DIST}
    void main() {
      vec3 v = (lens * vec4(uv0 * 2. - 1., 1., 1.)).xyz; v /= -v.z;
      float d = textureLod(depth, uv0, 0.).r, ray = length(v);
      gl_FragColor = nebula(eye / size + .5, turn * v / ray, d >= 1. ? 1e6 : ahead(d) * ray / size, nebulaJitter(gl_FragCoord.xy)); }` });
  // puts the smaller picture of the gas over the full one: each pixel takes the neighbors that lie at its own depth, so the ship's edges stay sharp
  const join = new FullScreenQuad(new THREE.ShaderMaterial({ ...plain, uniforms: { ...N, scene: { value: null }, cloud: { value: null } }, vertexShader: QUAD, fragmentShader: `in vec2 uv0; ${DIST} uniform sampler2D scene, cloud; uniform vec2 pixel;
    void main() {
      vec4 back = textureLod(scene, uv0, 0.), sum = vec4(0.); float full = 0., z = ahead(textureLod(depth, uv0, 0.).r);
      vec2 at = uv0 / pixel - .5, base = floor(at + .5), f = at - base;
      for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 o = vec2(x, y), t = (base + o + .5) * pixel; float far = ahead(textureLod(depth, t, 0.).r);
        vec2 r = o - f; float w = exp(-dot(r, r) * .85) / (.002 + abs(far - z) / z);
        sum += textureLod(cloud, t, 0.) * w; full += w; }
      sum /= full; gl_FragColor = vec4(sum.rgb + sum.a * back.rgb, 1.); }` }));
  const quad = new FullScreenQuad();
  // the nebula's own stars, dimmed by the dust in front of them
  const inner = new THREE.Points(new THREE.BufferGeometry(), new THREE.ShaderMaterial({ ...plain, uniforms: N, blending: THREE.AdditiveBlending, transparent: true,
    vertexShader: `${glsl} in vec3 tint; in float power; uniform float size, px; uniform vec3 eye; out vec3 c; out float z0, R; out vec2 mid;
      void main() { vec4 v = viewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * v; mid = gl_Position.xy / gl_Position.w * .5 + .5; z0 = -v.z;
        float d = length(v.xyz) / size, see = nebulaBetween(eye / size + .5, position / size + .5);
        R = clamp(1.6 * sqrt(power + .05) / d, 1.2, 9.) * px; c = mix(vec3(1.), tint, .7) * see * 1.6; gl_PointSize = 2. * R + 2.; }`,
    fragmentShader: `${DIST} in vec3 c; in float z0, R; in vec2 mid;
      void main() { if (ahead(textureLod(depth, mid, 0.).r) < z0) discard;
        gl_FragColor = vec4(c, 1.) * clamp(R + .5 - length(gl_PointCoord - .5) * (2. * R + 2.), 0., 1.); }` }));
  inner.frustumCulled = false; const innerScene = new THREE.Scene(); innerScene.add(inner);

  // flat tiles become a solid block of data, slice by slice, on the graphics card itself
  const tiles = async data => { const t = new THREE.Texture(await createImageBitmap(new Blob([data], { type: 'image/png' }), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }));
    Object.assign(t, { flipY: false, generateMipmaps: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, needsUpdate: true }); return t; };
  function block(n, format, code, maps, wrap) {
    const t = new THREE.WebGL3DRenderTarget(n, n, n, { format, type: THREE.UnsignedByteType, depthBuffer: false, magFilter: THREE.LinearFilter, minFilter: wrap ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter });
    if (wrap) t.texture.wrapS = t.texture.wrapT = t.texture.wrapR = THREE.RepeatWrapping;
    const q = new FullScreenQuad(new THREE.ShaderMaterial({ ...plain, blending: THREE.NoBlending, vertexShader: QUAD, uniforms: { a: { value: maps[0] }, b: { value: maps[1] ?? null }, z: { value: 0 } },
      fragmentShader: `uniform highp sampler2D a, b; uniform int z; ivec2 tile(int z, int n) { return ivec2(z % 16, z / 16) * n; } void main() { ivec2 p = ivec2(gl_FragCoord.xy); ${code} }` }));
    const was = renderer.getRenderTarget();
    for (let z = 0; z < n; z++) { t.texture.generateMipmaps = !!wrap && z === n - 1; q.material.uniforms.z.value = z; renderer.setRenderTarget(t, z); q.render(renderer); }
    renderer.setRenderTarget(was); q.material.dispose(); q.dispose();
    return t;
  }
  function glowOf(map) {                                                         // the same light in 8 x 8 x 8 places, for what flies inside: [n * n * n][rgb]
    const t = new THREE.WebGLRenderTarget(64, 8, { depthBuffer: false }), out = new Uint8Array(64 * 8 * 4), was = renderer.getRenderTarget();
    const q = new FullScreenQuad(new THREE.ShaderMaterial({ ...plain, blending: THREE.NoBlending, vertexShader: QUAD, uniforms: { a: { value: map } }, fragmentShader: `uniform highp sampler2D a; void main() { ivec2 p = ivec2(gl_FragCoord.xy); ivec3 c = ivec3(p.x % 8, p.y, p.x / 8) * 16; vec3 sum = vec3(0.);
      for (int i = 0; i < 512; i++) { ivec3 o = c + ivec3(i % 8, i / 8 % 8, i / 64) * 2; vec3 l = texelFetch(a, ivec2(o.z % 16, o.z / 16) * 128 + o.xy, 0).rgb; sum += l * l; } gl_FragColor = vec4(sqrt(sum / 512.), 1.); }` }));
    renderer.setRenderTarget(t); q.render(renderer); renderer.readRenderTargetPixels(t, 0, 0, 64, 8, out); renderer.setRenderTarget(was); q.material.dispose(); q.dispose(); t.dispose();
    return out;
  }

  const target = o => new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, ...o });
  const solid = target({ samples: 4, depthTexture: new THREE.DepthTexture(4, 4, THREE.FloatType) }), cloud = target({ depthBuffer: false });
  let level = phone ? 2 : 0, wide = 4, tall = 4, now, ship, mixer, glow;
  function share() { const s = LEVELS[level].share; cloud.setSize(Math.ceil(wide * s), Math.ceil(tall * s)); N.pixel.value.set(1 / cloud.width, 1 / cloud.height); quad.material = march(level); }
  class Gas extends Pass {
    setSize(w, h) { wide = w; tall = h; LEAD.set(Math.min(250, 120 * w / h), w < h ? -150 : -210, -880); solid.setSize(w, h); N.px.value = h / 1080; share(); }
    render(r, write) {
      r.setRenderTarget(solid); r.clear(); r.render(scene, camera);
      N.lens.value.copy(camera.projectionMatrixInverse); N.turn.value.setFromMatrix4(camera.matrixWorld); N.eye.value.copy(camera.position);
      N.uPixel.value = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / cloud.height; N.near.value = camera.near; N.farz.value = camera.far; N.depth.value = solid.depthTexture;
      r.setRenderTarget(cloud); quad.render(r);
      const u = join.material.uniforms, clear = r.autoClear; u.scene.value = solid.texture; u.cloud.value = cloud.texture;
      r.setRenderTarget(write); join.render(r); r.autoClear = false; r.render(innerScene, camera); r.autoClear = clear;
    }
  }
  const pass = new Gas(); pass.enabled = false;

  const lights = new THREE.Group(), key = new THREE.DirectionalLight('#fff', 1), fill = new THREE.DirectionalLight('#fff3e2', .9), air = new THREE.HemisphereLight('#fff', '#fff', 1); lights.add(key, key.target, fill, fill.target, air);
  const way = V(), spot = V(), face = new THREE.Quaternion();
  function light() {                                                             // what the gas around the ship and the strongest star give it
    const q = spot.copy(ship.position).divideScalar(now.size_m).addScalar(.5).multiplyScalar(8).subScalar(.5), c = [0, 0, 0];
    for (let i = 0; i < 8; i++) {
      const at = [i & 1, i >> 1 & 1, i >> 2].map((o, k) => Math.floor(q.getComponent(k)) + o), w = at.reduce((s, a, k) => s * (1 - Math.abs(q.getComponent(k) - a)), 1);
      if (at.some(a => a < 0 || a > 7)) continue;
      const o = (at[1] * 64 + at[2] * 8 + at[0]) * 4; for (let k = 0; k < 3; k++) c[k] += w * (glow[o + k] / 255) ** 2 * now.scale[2];
    }
    const top = Math.max(...c, 1e-4), star = now.stars[0];
    way.set(...star.position).subScalar(.5).multiplyScalar(now.size_m).sub(ship.position); const d = way.length() / now.size_m * 2;
    key.position.copy(ship.position).add(way.normalize().multiplyScalar(1000)); key.target.position.copy(ship.position); key.color.setRGB(...star.color_linear); key.intensity = Math.min(4.5, 1.2 + star.light * 1.1 / (d * d + .1));
    fill.target.position.copy(ship.position); fill.position.set(-.7, .8, .55).applyQuaternion(camera.quaternion).multiplyScalar(1000).add(ship.position);
    air.color.setRGB(...c.map(x => x / top * .75 + .25)); air.groundColor.copy(air.color).multiplyScalar(.5); air.intensity = .16 + Math.min(.8, top * 1.6);
  }

  let slow = 0, calm = 0;
  return { pass, lights, get level() { return level; }, set level(k) { level = k; share(); },
    async load(m, tell) {
      const parts = m.files, first = !N.uDetail.value && !phone, whole = m.size + (first ? sky.detail.size : 0), done = [0, 0, 0], on = i => p => { done[i] = p; tell((done[0] * m.sizes[0] + done[1] * m.sizes[1] + done[2] * sky.detail.size) / whole); };
      const got = await Promise.all([bytes([parts[0]], m.sizes[0], on(0)), bytes([parts[1]], m.sizes[1], on(1)), first && bytes([sky.detail.file], sky.detail.size, on(2))]);
      return { m, maps: await Promise.all(got.map(g => g && tiles(g))) };
    },
    show({ m, maps: [density, lamp, detail] }) {
      for (const k of ['uDensity', 'uLight']) N[k].value?.renderTarget?.dispose();
      const n = phone ? 128 : 256;                                               // values are stored as square roots, so halving the size averages their squares
      const d = block(n, THREE.RGFormat, phone ? 'vec2 s = vec2(0.); for (int i = 0; i < 8; i++) { vec2 v = texelFetch(a, tile(z * 2 + i / 4, 256) + p * 2 + ivec2(i % 2, i / 2 % 2), 0).rg; s += v * v; } gl_FragColor = vec4(sqrt(s / 8.), 0., 1.);' : 'gl_FragColor = vec4(texelFetch(a, tile(z, 256) + p, 0).rg, 0., 1.);', [density]);
      const l = block(128, THREE.RGBAFormat, 'gl_FragColor = vec4(texelFetch(a, tile(z, 128) + p, 0).rgb, texelFetch(b, tile(z * 2, 256) + p * 2, 0).b);', [lamp, density]);
      if (detail) N.uDetail.value = block(128, THREE.RGFormat, 'gl_FragColor = vec4(texelFetch(a, tile(z, 128) + p, 0).rg, 0., 1.);', [detail], true).texture;
      N.uDensity.value = d.texture; N.uLight.value = l.texture; glow = glowOf(lamp);
      for (const t of [density, lamp, detail]) if (t) { t.image.close?.(); t.dispose(); }
      now = m; N.size.value = m.size_m; N.uScale.value.set(...m.scale); N.uKey.value.set(...m.stars[0].position, { dark: .55, reflection: .45 }[m.file.split('/').pop()] ?? .2);
      const own = m.stars.filter(s => s.inside), g = inner.geometry, put = (k, v, c) => g.setAttribute(k, new THREE.Float32BufferAttribute(v, c));
      inner.geometry.dispose(); put('position', own.flatMap(s => s.position.map(x => (x - .5) * m.size_m)), 3); put('tint', own.flatMap(s => s.color_linear), 3); put('power', own.map(s => s.light), 1); g.setDrawRange(0, own.length);
      slow = calm = 0; mixer?.stopAllAction(); ship = mixer = null;
      const at = a => a.map(x => (x - .5) * m.size_m); camera.position.set(...at([.62, .60, 1.82])); camera.fov = 50; camera.near = 20; camera.far = m.size_m * 6;
      return V(...at([.5, .5, .5]));
    },
    async escort() {                                                             // a starship of 200 m, for scale
      const { scene: root, animations } = await load((await LIST).find(x => x.set === 'common-resolve' && x.name === 'Ship'));
      root.traverse(o => { if (HIDE.test(o.name) || o.isLight) o.visible = false; });
      return { root, animations };
    },
    join({ root, animations }) {
      ship = root; camera.updateMatrixWorld(); ship.position.copy(LEAD).applyMatrix4(camera.matrixWorld); ship.quaternion.copy(camera.quaternion).multiply(HEADING);
      mixer = new THREE.AnimationMixer(ship); for (const a of animations) if (/^(Idle|Drive_Ignite)$/.test(a.name)) { const c = mixer.clipAction(a); if (a.name !== 'Idle') { c.setLoop(THREE.LoopOnce); c.clampWhenFinished = true; } c.play(); }
      light();
    },
    // the ship flies ahead: it moves with you and takes its place in front of you again while you travel
    fly(step, dt) {
      if (!ship) return;
      const moving = step.length(); ship.position.add(step);
      if (moving > 1e-3) {
        const k = 1 - Math.exp(-dt * Math.min(1.6, moving / dt / 250));
        ship.position.lerp(way.copy(LEAD).applyQuaternion(camera.quaternion).add(camera.position), k); ship.quaternion.slerp(face.copy(camera.quaternion).multiply(HEADING), k);
      }
      mixer.update(dt); light();
    },
    watch(ms) {                                                                  // half a second below 28 pictures a second: draw it more simply
      if (++calm < 20 || ms > 1000) return;
      slow = THREE.MathUtils.lerp(slow, ms, .1);
      if (slow > 36 && level < LEVELS.length - 1) { level++; share(); slow = calm = 0; }
    } };
}
