// A quiet black hole with a thin disk. Needs common.glsl and glow.glsl.
// Lengths are in horizon radii: 1 = 29.5 km for 10 suns. The hole stands at 0, the disk lies in the plane y = 0 and turns from +x toward +z.
// Light runs along the curved paths of real space, step by step. The far side of the disk above the hole, its underside below and the thin ring come by themselves.

#ifdef HOLE_FAR
const int HOLE_STEPS = 90;
const float HOLE_STEP = 0.19;
#else
const int HOLE_STEPS = 200;
const float HOLE_STEP = 0.12;
#endif
uniform vec4 uDisk;      // inner edge, outer edge, highest temperature (K), how much it covers (0 to 1)
uniform vec3 uDiskLook;  // squeeze of its brightness, brightness, turns per second at the inner edge
uniform float uPixel;    // size of a pixel at distance 1

// The gas at a place on the disk: light, and how much it covers what is behind (a). g: how far its light is shifted, more than 1 is toward blue. blur: size of a pixel there
vec4 holeGas(vec3 at, float g, float blur) {
  float r = length(at.xz), a = atan(at.z, at.x), x = uDisk.x / r, sum = 0.0, line = 0.0, fine = 0.0;
  float heat = pow(x, 0.75) * pow(max(1.0 - sqrt(x) * 0.985, 0.0), 0.25) * 2.05;                   // a thin disk is hottest a little outside its inner edge
  float turn = 6.2831853 * uDiskLook.z * pow(x, 1.5);
  for (int i = 0; i < 2; i++) {                                                                    // the inside turns faster. Two patterns take turns, so that none winds up forever
    float k = fract(uTime * 0.02 + float(i) * 0.5), w = 1.0 - abs(2.0 * k - 1.0), b = a - turn * (k - 0.5) * 50.0 - 3.4 * log(r) - float(i) * 2.1;
    vec2 c = vec2(cos(b), sin(b)); float o = float(i) * 0.37;
    vec2 n = skyNoise(vec3(c * 0.17, r * 0.10 + o), 1.0, blur * 0.10), m = skyNoise(vec3(c * 0.21 + 0.4, r * 0.55 + o), 1.0, blur * 0.55), q = skyNoise(vec3(c * 0.30 + 0.7, r * 2.1 + n.x * 0.5), 1.0, blur * 2.1);
    sum += w * n.x; line += w * (m.x * 0.6 + m.y * 0.4); fine += w * (q.x * 0.6 + q.y * 0.4);
  }
  float body = smoothstep(0.22, 0.70, sum * 0.55 + line * 0.45), threads = 0.62 + 0.55 * line + 0.45 * (fine - 0.4);
  float edge = smoothstep(uDisk.x, uDisk.x * 1.10, r) * (1.0 - smoothstep(uDisk.y * 0.42, uDisk.y, r + (line - 0.5) * 5.0));
  float cover = edge * (0.42 + 0.58 * body) * clamp(threads, 0.0, 1.0) * uDisk.w;
  return vec4(skyGlow(uDisk.z * heat * g * (0.92 + 0.16 * sum), uDiskLook.x) * uDiskLook.y * (0.55 + 0.65 * body) * threads, cover);
}

// eye, dir: the line of sight as somebody at rest there sees it. way: where it ends up, for the sky behind
vec4 holeRay(vec3 eye, vec3 dir, float pixel, float jitter, out vec3 way) {
  float r0 = length(eye), f0 = 1.0 - 1.0 / r0, gone = 0.0;
  vec3 up = eye / r0, v = dir + up * dot(dir, up) * (sqrt(f0) - 1.0), x = eye, h = cross(x, v);
  float h2 = dot(h, h), E = sqrt(f0), out_ = max(uDisk.y * uDisk.y * 2.0, r0 * r0 * 1.02);
  vec4 sum = vec4(0.0, 0.0, 0.0, 1.0);
  for (int i = 0; i < HOLE_STEPS; i++) {
    float r2 = dot(x, x), r = sqrt(r2), s = clamp(HOLE_STEP * (r - 0.72), 0.03, 30.0) / length(v);
    if (i == 0) s *= 0.5 + jitter;
    vec3 a0 = -1.5 * h2 * x / (r2 * r2 * r), y = x + v * s + a0 * (0.5 * s * s);
    float q2 = dot(y, y); vec3 a1 = -1.5 * h2 * y / (q2 * q2 * sqrt(q2));
    if (x.y * y.y < 0.0) {
      vec3 p = mix(x, y, x.y / (x.y - y.y)); float R = length(p.xz);
      if (R > uDisk.x && R < uDisk.y * 1.25) {
        float g = sqrt(1.0 - 1.5 / R) / (E - sqrt(0.5 / (R * R * R)) * h.y);                       // how the gas's own speed, and the climb out of the hole, shift its light
        vec4 gas = holeGas(p, g, pixel * (gone + s) / max(abs(normalize(v).y), 0.12)); sum.rgb += sum.a * gas.a * gas.rgb; sum.a *= 1.0 - gas.a;
      }
    }
    v += (a0 + a1) * (0.5 * s); x = y; gone += s;
    if (q2 < 1.02) { sum.a = 0.0; break; }
    if ((q2 > out_ && dot(x, v) > 0.0) || sum.a < 0.004) break;
  }
  way = normalize(v);
  return sum;
}
// The same, smooth where the picture of the whole sky is squeezed into the thin ring around the dark middle
vec4 blackHole(vec3 eye, vec3 dir, float jitter, out vec3 way) {
  float r0 = length(eye), c = dot(dir, eye) / r0, off = abs(r0 * sqrt(max(1.0 - c * c, 0.0) / (1.0 - 1.0 / r0)) / 2.598 - 1.0);
  vec4 sum = holeRay(eye, dir, uPixel, jitter, way);
#ifndef HOLE_FAR
  if (off < 0.045 && c < 0.0) {
    vec3 side = normalize(dir - eye / r0 * c) * uPixel, none;
    for (int i = 0; i < 6; i++) sum += holeRay(eye, normalize(dir + side * (float(i) - 2.5) / 6.0 * 1.6), uPixel, jitter, none);
    sum /= 7.0;
  }
#endif
  return sum;
}
// Only where a line of sight ends up: for the sky behind, in a pass of its own before the stars. The dark middle is left to blackHole()
vec3 holeWay(vec3 eye, vec3 dir) {
  float r0 = length(eye), f0 = 1.0 - 1.0 / r0; vec3 up = eye / r0, v = dir + up * dot(dir, up) * (sqrt(f0) - 1.0), x = eye, h = cross(x, v); float h2 = dot(h, h), out_ = max(900.0, r0 * r0 * 1.02);
  for (int i = 0; i < 70; i++) { float r2 = dot(x, x), r = sqrt(r2), s = clamp(0.22 * (r - 0.72), 0.05, 40.0) / length(v); vec3 a0 = -1.5 * h2 * x / (r2 * r2 * r), y = x + v * s + a0 * (0.5 * s * s); float q2 = dot(y, y); vec3 a1 = -1.5 * h2 * y / (q2 * q2 * sqrt(q2)); v += (a0 + a1) * (0.5 * s); x = y; if (q2 < 1.1 || (q2 > out_ && dot(x, v) > 0.0)) break; }
  return normalize(v);
}
