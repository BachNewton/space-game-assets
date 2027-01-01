// What lies behind everything: the real stars, seen from a given place on the star map, and the galaxy's band. Made by shared/build_sky.py.
import * as THREE from 'three';
import { HOST } from './load.js';
export const SKY = fetch(HOST + 'sky.json').then(r => { if (!r.ok) throw Error(r.status); return r.json(); });
SKY.catch(() => {});                                                             // whoever needs it says so; the page works without

const NEAR_BAND = .24, NEAR_STARS = .8;                                         // as bright as they look next to each other at night
export async function backdrop({ phone = false } = {}) {
  const sky = await SKY, get = f => fetch(HOST + f).then(r => { if (!r.ok) throw Error(`${f}: ${r.status}`); return r; });
  const [raw, picture] = await Promise.all([get(sky.stars).then(r => r.arrayBuffer()), get(sky.bands[phone ? 4096 : 8192]).then(r => r.blob()).then(b => createImageBitmap(b, { imageOrientation: 'flipY' }))]);
  const all = { turn: { value: new THREE.Matrix3() }, base: { value: new THREE.Color(0, 0, 0) } }, root = new THREE.Group();

  const map = new THREE.Texture(picture);
  Object.assign(map, { flipY: false, colorSpace: THREE.SRGBColorSpace, wrapS: THREE.RepeatWrapping, generateMipmaps: false, minFilter: THREE.LinearFilter, needsUpdate: true });
  // star-map.json has z up, the scene has y up: (x, y, z) of the map is (x, z, -y) here. Both shaders put everything at the greatest depth there is
  const band = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), new THREE.ShaderMaterial({
    uniforms: { ...all, map: { value: map }, gain: { value: NEAR_BAND } }, side: THREE.BackSide, depthWrite: false,
    vertexShader: 'out vec3 d; uniform mat3 turn; void main() { d = position; gl_Position = (projectionMatrix * mat4(mat3(viewMatrix)) * vec4(turn * position, 1.)).xyww; }',
    fragmentShader: `in vec3 d; uniform sampler2D map; uniform float gain; uniform vec3 base;
      void main() { vec3 n = normalize(d); vec2 uv = vec2(.5 + atan(n.z, n.x) / 6.28318531, .5 + asin(clamp(n.y, -1., 1.)) / 3.14159265);
        gl_FragColor = vec4(textureLod(map, uv, 0.).rgb * gain + base, 1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        gl_FragColor.rgb += (fract(52.9829189 * fract(dot(floor(gl_FragCoord.xy), vec2(.06711056, .00583715)))) - .5) / 255.; }` }));   // hides the steps of a dark picture

  const n = sky.count, where = new Float32Array(n * 3), light = new Float32Array(n), tint = new Float32Array(n * 3), look = new DataView(raw);
  for (let i = 0; i < n; i++) {
    const o = i * sky.bytes_per_star;
    where.set([look.getFloat32(o, true), look.getFloat32(o + 8, true), -look.getFloat32(o + 4, true)], i * 3); light[i] = look.getFloat32(o + 12, true);
    for (let k = 0; k < 3; k++) tint[i * 3 + k] = look.getUint8(o + 20 + k) / 255;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(where, 3)); g.setAttribute('light', new THREE.BufferAttribute(light, 1)); g.setAttribute('tint', new THREE.BufferAttribute(tint, 3));
  const stars = new THREE.Points(g, new THREE.ShaderMaterial({
    uniforms: { ...all, eye: { value: new THREE.Vector3() }, from: { value: 0 }, to: { value: 0 }, gain: { value: NEAR_STARS }, px: { value: 1 } }, blending: THREE.AdditiveBlending, depthWrite: false,
    vertexShader: `in float light; in vec3 tint; uniform mat3 turn; uniform vec3 eye; uniform int from, to; uniform float gain, px; out vec3 c; out float R;
      void main() { vec3 v = position - eye; float d2 = dot(v, v), b = min(gain * light / d2 * 1063.8, 12.);            // 1 = a star of magnitude 0
        R = max(.8, .85 * px); float k = 2. * b * px * px / (R * R); R *= pow(max(k / 1.2, 1.), .35);   // a brighter star is first brighter, then wider
        c = max(mix(vec3(dot(tint, vec3(.33))), tint, 1.25), 0.) * min(k, 1.2);
        gl_Position = (projectionMatrix * mat4(mat3(viewMatrix)) * vec4(turn * v, 1.)).xyww; gl_PointSize = 2. * R + 2.; if (gl_VertexID >= from && gl_VertexID < to || d2 < 1e-4) gl_Position = vec4(2., 2., 2., 1.); }`,
    fragmentShader: `in vec3 c; in float R; void main() { gl_FragColor = vec4(c * clamp(R + .5 - length(gl_PointCoord - .5) * (2. * R + 2.), 0., 1.), 1.);      // a disk with one soft pixel at its edge
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }` }));
  band.renderOrder = -20; stars.renderOrder = -19; band.frustumCulled = stars.frustumCulled = false; root.add(band, stars);
  const u = stars.material.uniforms;
  return { root, eye: u.eye.value, turn: all.turn.value, base: all.base.value,
    place(folder) {                                                              // stand in the system of a culture, whose own star is the sun there. Anyone else stands in the middle of settled space
      const s = sky.systems[folder]; u.eye.value.set(...(s ? [s.xyz[0], s.xyz[2], -s.xyz[1]] : [0, 0, 0])); u.from.value = s?.index ?? 0; u.to.value = s ? s.index + 1 : 0;
    },
    leaveOut(from, to) { u.from.value = from; u.to.value = to; },
    // turns the sky so that the band crosses the picture at a slant for someone who looks along `way`, with the galaxy's core off to the right (or left) of the middle and above it
    slant(way, roll, side = .1, up = .2) {
      const z = way.clone().normalize().negate(), x = new THREE.Vector3(0, 1, 0).cross(z).normalize(), y = z.clone().cross(x), core = z.clone().negate().addScaledVector(x, side).addScaledVector(y, up).normalize();
      const along = x.multiplyScalar(Math.cos(roll)).addScaledVector(y, Math.sin(roll)); along.addScaledVector(core, -along.dot(core)).normalize();
      return all.turn.value.setFromMatrix4(new THREE.Matrix4().makeBasis(core, along.clone().cross(core), along));
    },
    bright(k, s = k) { band.material.uniforms.gain.value = NEAR_BAND * k; u.gain.value = NEAR_STARS * s; },
    fit(height) { u.px.value = Math.max(.75, height / 1080); } };                // height of the picture in real pixels
}
