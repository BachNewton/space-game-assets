// Counts what a frame costs: triangles, draw calls, pixels shaded, texture reads, noise reads, loop steps, memory. Nothing is timed, so the result is the same on every computer.
// The real shaders run, with a tally at every texture read and loop step, and add their tallies up where surfaces lie behind each other.
import * as THREE from 'three';
const HEAD = `float cTex = 0., cNoise = 0., cStep = 0.;
vec4 c_tex(sampler2D s, vec2 u) { cTex += 1.; return texture(s, u); } vec4 c_tex(sampler2D s, vec2 u, float l) { cTex += 1.; return textureLod(s, u, l); }
vec4 c_tex(samplerCube s, vec3 u) { cTex += 1.; return texture(s, u); } float c_tex(sampler2DShadow s, vec3 u) { cTex += 1.; return texture(s, u); }
vec4 c_tex(sampler3D s, vec3 u) { cTex += 1.; cNoise += 1.; return texture(s, u); } vec4 c_tex(sampler3D s, vec3 u, float l) { cTex += 1.; cNoise += 1.; return textureLod(s, u, l); }
`;
const open = s => s.replace(/^[ \t]*#include +<([\w\d./]+)>/gm, (_, k) => open(THREE.ShaderChunk[k] ?? ''));
const tally = s => { s = open(s).replace(/\b(?:texture2D|textureCube|textureLod|texture)\s*\(/g, 'c_tex(').replace(/(\bfor \(int [^)]*\)(?: for \([^)]*\))?\s*\{)/g, '$1 cStep += 1.;'); const end = s.lastIndexOf('}'); return HEAD + s.slice(0, end) + ' gl_FragColor = vec4(cTex, cNoise, cStep, 1.) * uOnly; }'; };
const add = { blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor, transparent: false };

export function counter(gl, W, H) {
  const round = (x, n = 1) => +x.toFixed(n), targets = {};
  const read = (w, h, draw) => {
    const t = targets[w + 'x' + h] ??= new THREE.WebGLRenderTarget(w, h, { type: THREE.FloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), c = new THREE.Color(), a = gl.getClearAlpha(); gl.getClearColor(c); gl.toneMapping = THREE.NoToneMapping;
    gl.setRenderTarget(t); gl.setClearColor(0, 0); gl.clear(); draw(); const b = new Float32Array(w * h * 4); gl.readRenderTargetPixels(t, 0, 0, w, h, b); gl.setClearColor(c, a);
    const sum = [0, 0, 0, 0], top = [0, 0]; let seen = 0; for (let i = 0; i < b.length; i += 4) { for (let k = 0; k < 4; k++) sum[k] += b[i + k]; if (b[i + 3]) seen++; if (b[i] > top[0]) { top[0] = b[i]; top[1] = i / 4; } }
    return { sum, seen, top: { reads: top[0], x: top[1] % w, y: h - 1 - Math.floor(top[1] / w) } }; };
  const line = (r, pixels) => ({ pixels_shaded: r.sum[3], of_screen: round(r.sum[3] / pixels, 3), overdraw: round(r.sum[3] / Math.max(r.seen, 1), 2), reads_per_pixel: round(r.sum[0] / Math.max(r.sum[3], 1)), noise_per_pixel: round(r.sum[1] / Math.max(r.sum[3], 1)), steps_per_pixel: round(r.sum[2] / Math.max(r.sum[3], 1)), reads_millions: round(r.sum[0] / 1e6), most_reads: r.top });
  return {
    // a pass that covers the screen; w, h = the size of its picture
    pass(scene, cam, w = W, h = H) { const m = scene.children[0], old = m.material, c = new THREE.ShaderMaterial({ uniforms: { ...old.uniforms, uOnly: { value: 1 } }, vertexShader: old.vertexShader, fragmentShader: 'uniform float uOnly;\n' + tally(old.fragmentShader), depthTest: false, depthWrite: false }); Object.assign(c, add); m.material = c; const r = read(Math.round(w), Math.round(h), () => gl.render(scene, cam)); m.material = old; c.dispose(); return line(r, W * H); },
    // solid things; group(mesh, material) names what a surface is counted as
    solid(scene, cam, group) {
      const back = [], sets = new Map(), dots = []; scene.traverse(o => { if (o.isPoints && o.visible) { dots.push(o); o.visible = false; } }); gl.info.autoReset = false; const count = draw => { gl.info.reset(); draw(); return { triangles: gl.info.render.triangles, draw_calls: gl.info.render.calls }; }, t = new THREE.WebGLRenderTarget(W, H); gl.setRenderTarget(t); gl.clear();
      gl.shadowMap.needsUpdate = true; const all = count(() => gl.render(scene, cam)), was = gl.shadowMap.autoUpdate; gl.shadowMap.autoUpdate = false; gl.shadowMap.needsUpdate = false; const seen = count(() => gl.render(scene, cam)); gl.info.autoReset = true;
      const copies = new Map(); scene.traverse(o => { if (!o.isMesh || !o.visible) return; const one = m => { const g = group(o, m), key = m.uuid + g; if (!copies.has(key)) { const c = m.clone(), only = { value: 1 }, before = m.onBeforeCompile; c.onBeforeCompile = (s, r) => { before.call(m, s, r); s.uniforms.uOnly = only; s.fragmentShader = 'uniform float uOnly;\n' + tally(s.fragmentShader); }; c.customProgramCacheKey = () => 'count' + m.customProgramCacheKey() + g; if (!m.transparent) Object.assign(c, add); else Object.assign(c, add, { transparent: true }); copies.set(key, c); if (!sets.has(g)) sets.set(g, []); sets.get(g).push(only); } return copies.get(key); };
        back.push([o, o.material]); o.material = Array.isArray(o.material) ? o.material.map(one) : one(o.material); });
      const draw = () => gl.render(scene, cam), out = { in_view: seen, shadows: { triangles: all.triangles - seen.triangles, draw_calls: all.draw_calls - seen.draw_calls }, together: line(read(W, H, draw), W * H), parts: {} };
      for (const [g, us] of sets) { for (const [k, v] of sets) for (const u of v) u.value = k === g ? 1 : 0; const r = read(W, H, draw); if (r.sum[3]) out.parts[g] = line(r, W * H); }
      for (const [o, m] of back) o.material = m; for (const o of dots) o.visible = true; for (const c of copies.values()) c.dispose(); t.dispose(); gl.shadowMap.autoUpdate = was; return out; },
    // MiB on the graphics card, uncompressed, with smaller copies; BC7 or ASTC 4x4 takes a quarter
    memory(scenes, volumes = []) { const seen = new Map(), part = {}; for (const s of scenes) s.traverse(o => { for (const m of [o.material ?? []].flat()) for (const v of Object.values(m)) if (v?.isTexture && v.image && !seen.has(v.source.uuid)) { const b = v.image.width * v.image.height * 4 * (v.generateMipmaps === false ? 1 : 4 / 3) / 1048576; seen.set(v.source.uuid, b); } }); part.pictures = round([...seen.values()].reduce((a, b) => a + b, 0)); for (const v of volumes) part.noise_volume = round(v.image.width * v.image.height * v.image.depth * 2 * 8 / 7 / 1048576); return part; } };
}
