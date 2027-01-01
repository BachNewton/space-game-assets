// Two stars that circle each other. The small one, a white dwarf, pulls gas off the large one. Needs common.glsl and glow.glsl.
// 1 unit = the distance between them. The white dwarf stands at 0, the large star at +x. Their path lies in the plane y = 0 and runs from +x toward +z: turn everything with it.

uniform vec3 uTwins;      // mass of the large star / mass of the white dwarf, the level of its surface (see twin_stars.json), temperature (K)
uniform vec4 uRing;       // the disk: inner edge, outer edge, temperature at the outer edge (K), brightness
uniform vec2 uFlow[9];    // the stream: places (x, z) from the large star to the rim of the disk
uniform vec3 uDwarf;      // radius of the white dwarf, temperature (K), flare of the disk: 0 quiet, 1 at its height

#ifdef TWIN_FAR
const int TWIN_STEPS = 14;
#else
const int TWIN_STEPS = 22;
#endif

float twinCells(vec3 p, out float own) {                                                            // rising gas: distance to the dark lane between two cells
  vec3 i = floor(p), f = p - i; float a = 9.0, b = 9.0; own = 0.0;
  for (int k = 0; k < 27; k++) { vec3 c = vec3(float(k % 3), float((k / 3) % 3), float(k / 9)) - 1.0, h = mod(i + c, 289.0), r = fract(sin(vec3(dot(h, vec3(127.1, 311.7, 74.7)), dot(h, vec3(269.5, 183.3, 246.1)), dot(h, vec3(113.5, 271.9, 124.6)))) * 43758.5453), d = c + r * 0.9 - f; float l = dot(d, d); if (l < a) { b = a; a = l; own = r.y; } else if (l < b) b = l; }
  return sqrt(b) - sqrt(a);
}
float twinLevel(vec3 p) { float q = uTwins.x, x = p.x - q / (1.0 + q); return -1.0 / length(p) - q / length(p - vec3(1.0, 0.0, 0.0)) - 0.5 * (1.0 + q) * (x * x + p.z * p.z); }
// The large star fills the whole space that its gravity holds, so it is drawn out to a point toward its companion. Distance along the line of sight, or -1
float twinStar(vec3 from, vec3 dir) {
  vec2 b = skyBall(from - vec3(1.0, 0.0, 0.0), dir, 0.455); if (b.y < max(b.x, 0.0)) return -1.0;
  float t = max(b.x, 0.0), step_ = (b.y - t) / 26.0, last = t;
  for (int i = 0; i <= 26; i++) {
    vec3 p = from + dir * t;
    if (p.x > 0.5482 && twinLevel(p) < uTwins.y) { float a = last, c = t; for (int k = 0; k < 9; k++) { float m = 0.5 * (a + c); vec3 o = from + dir * m; if (o.x > 0.5482 && twinLevel(o) < uTwins.y) c = m; else a = m; } return c; }
    last = t; t += step_;
  }
  return -1.0;
}
vec3 twinSkin(vec3 p, vec3 dir, float pixel) {
  float e = 0.002, o = twinLevel(p); vec3 n = normalize(vec3(twinLevel(p + vec3(e, 0.0, 0.0)) - o, twinLevel(p + vec3(0.0, e, 0.0)) - o, twinLevel(p + vec3(0.0, 0.0, e)) - o)), q = p - vec3(1.0, 0.0, 0.0);
  float mu = max(-dot(n, dir), 0.0), pull = length(vec3(twinLevel(p + vec3(e, 0.0, 0.0)) - o, twinLevel(p + vec3(0.0, e, 0.0)) - o, twinLevel(p + vec3(0.0, 0.0, e)) - o)) / e;
  vec2 big = skyNoise(q, 0.9, pixel), mid = skyNoise(q + uTime * 0.0006, 0.21, pixel), fine = skyNoise(q + vec3(uTime * 0.0008), 0.045, pixel);
  float own, lane = twinCells(q * 105.0 + (vec3(fine, mid.x) - 0.5) * 0.9 + vec3(0.0, uTime * 0.012, 0.0), own), sharp = smoothstep(1.2, 0.3, pixel * 105.0);
  float cells = mix(0.9, (0.70 + 0.30 * smoothstep(0.0, 0.45, lane)) * (0.90 + 0.14 * own), sharp) * (0.84 + 0.20 * mid.x + 0.14 * big.x), spot = 0.0;
  for (int i = 0; i < 7; i++) { vec3 r = fxRandom(float(i) * 3.0 + 4.0), at = normalize(vec3(r.x - 0.5, (r.y - 0.5) * 0.9, r.z - 0.5)); spot = max(spot, smoothstep(1.15, 0.55, length(normalize(q) - at) / (0.05 + 0.10 * r.x * r.y) + (mid.x - 0.5) * 1.2 + (fine.y - 0.5) * 0.7)); }
  float lit = max(dot(n, normalize(-p)), 0.0) / max(dot(p, p), 0.1);                               // the side toward the disk is heated by it
  float kelvin = uTwins.z * pow(clamp(pull / 3.2, 0.25, 1.2), 0.10) * (1.0 - 0.17 * spot) * (1.0 + lit * (0.16 + 0.35 * uDwarf.z)) * (0.97 + 0.09 * (cells - 0.9));
  float light = cells * pow(kelvin / uTwins.z, 3.0) * (0.10 + 0.90 * pow(mu, 0.8)) * (1.0 - 0.5 * spot); vec3 hue = skyGlow(kelvin, 0.0); hue /= max(hue.r, hue.b);
  return pow(hue, vec3(1.25 + 1.1 * max(1.0 - light, 0.0))) * light * 1.15;                        // toward the edge one sees higher, cooler gas: darker and redder
}
// The gas of the disk at a place: light (rgb) and thickness, per unit of length
vec4 twinGas(vec3 p, float pixel) {
  float r = length(p.xz), h = 0.030 * pow(r / uRing.y, 1.15) * uRing.y * (1.0 + 0.8 * uDwarf.z) + 0.0010, a = atan(p.z, p.x), x = uRing.x / r, hit = atan(uFlow[8].y, uFlow[8].x);
  if (abs(p.y) > h * 4.5 || r < uRing.x * 0.9 || r > uRing.y * 1.25) return vec4(0.0);
  float sum = 0.0, line = 0.0, turn = 0.9 * pow(uRing.y / r, 1.5);
  for (int i = 0; i < 2; i++) { float k = fract(uTime * 0.025 + float(i) * 0.5), w = 1.0 - abs(2.0 * k - 1.0), b = a - turn * (k - 0.5) * 8.0 - 2.6 * log(r) - float(i) * 2.1; vec2 c = vec2(cos(b), sin(b));
    vec2 n = skyNoise(vec3(c * 0.20, r * 2.6 + float(i) * 0.37), 1.0, pixel * 2.6), m = skyNoise(vec3(c * 0.34, r * 13.0 + p.y * 5.0), 1.0, pixel * 13.0); sum += w * n.x; line += w * (m.x * 0.5 + m.y * 0.5); }
  float arms = 0.5 + 0.5 * cos(2.0 * (a - 4.2 * log(r / uRing.y)) + 0.6), side = a - hit; side -= 6.2831853 * floor(side / 6.2831853 + 0.5);
  vec2 rag = skyNoise(vec3(p.x, p.y * 2.0, p.z) + vec3(sin(a), 0.0, cos(a)) * uTime * 0.0004, 0.16, pixel), rip = skyNoise(vec3(p.x, p.y * 2.0, p.z), 0.045, pixel);
  float rim = smoothstep(uRing.y * 1.10, uRing.y * 0.97, r + (rag.x - 0.5) * 0.16 + (rip.y - 0.45) * 0.05 + (line - 0.5) * 0.03), swell = exp(-pow((r - uRing.y * 1.0) / 0.030, 2.0)) * exp(-pow((side - 0.25) / 0.45, 2.0)) * smoothstep(0.30, 0.62, rag.x * 0.6 + rip.y * 0.5);      // where the stream lands the rim is thrown up
  float gas = exp(-p.y * p.y / (h * h) * (1.0 - 0.75 * swell)) * (rim + swell * 0.8) * smoothstep(uRing.x * 0.9, uRing.x * 1.3, r) * (0.35 + 0.9 * line) * (0.6 + 0.7 * arms * smoothstep(0.08, 0.3, r));
  float kelvin = uRing.z * pow(uRing.y / r, 0.72) * (1.0 + 1.1 * uDwarf.z) * (0.90 + 0.16 * arms + 0.1 * sum);
  vec3 w = p - vec3(uFlow[8].x, 0.0, uFlow[8].y); float near = 0.0011 / (dot(w, w) + 0.0011) * smoothstep(0.55, 1.0, r / uRing.y);      // the landing spot lights the edge beside it
  return vec4((skyGlow(kelvin, 0.34) * uRing.w * (0.12 + 4.0 * line * line * line * 1.6) + vec3(1.0, 0.84, 0.66) * near * (0.3 + 1.2 * rip.y)), gas * 330.0);
}
float twinTube(vec3 from, vec3 dir, float solid, out float share, out float off) {                  // the stream as a soft rope: thickness along the line of sight
  float sum = 0.0; share = 0.0; off = 0.0; float best = 1e9;
  for (int i = 0; i < 8; i++) {
    vec3 a = vec3(uFlow[i].x, 0.0, uFlow[i].y), b = vec3(uFlow[i + 1].x, 0.0, uFlow[i + 1].y), e = b - a, w = from - a; float ee = dot(e, e), de = dot(dir, e), we = dot(w, e), wd = dot(w, dir), den = max(ee - de * de, 1e-6);
    float k = clamp((we - wd * de) / den, 0.0, 1.0), t = dot(a + e * k - from, dir); if (t < 0.0 || t > solid) continue;
    vec3 near = from + dir * t - a - e * k; float d2 = dot(near, near); if (d2 < best) { best = d2; share = (float(i) + k) / 8.0; off = near.y; }
  }
  float wide = mix(0.020, 0.009, share); return exp(-best / (wide * wide));
}
vec4 twinStars(vec3 from, vec3 dir, float solid, float pixel, float jitter) {
  vec4 sum = vec4(0.0, 0.0, 0.0, 1.0); vec3 behind = vec3(0.0); float through = 1.0;
  float big = twinStar(from, dir); if (big > 0.0 && big < solid) { solid = big; through = 0.0; behind = twinSkin(from + dir * big, dir, pixel * big); }
  vec2 dwarf = skyBall(from, dir, uDwarf.x); if (dwarf.y > dwarf.x && dwarf.x > 0.0 && dwarf.x < solid) { solid = dwarf.x; through = 0.0; behind = vec3(0.72, 0.84, 1.0) * 5.0; }
  { vec3 o = from - vec3(1.0, 0.0, 0.0); float near = max(-dot(o, dir), 0.0), h = 1.0; vec3 p = from + dir * near; if (near < solid) { float up = max(twinLevel(p) - uTwins.y, 0.0) * 0.32; vec3 n = normalize(p - vec3(1.0, 0.0, 0.0)); vec2 a = skyNoise(n, 1.7, pixel), f = skyNoise(p + uTime * 0.0004, 0.13, pixel);      // the thin red rim, and arches of gas over it
    if (p.x > 0.56) behind += through * vec3(1.0, 0.16, 0.10) * (exp(-up / 0.003) * 0.7 + exp(-up / (0.003 + 0.016 * smoothstep(0.50, 0.72, a.x))) * smoothstep(0.50, 0.68, a.x) * (0.15 + f.x * f.y) * 0.9); } }
  float share, off, rope = twinTube(from, dir, solid, share, off), at = solid;
  if (rope > 0.002) {                                                                              // the falling gas: thin and warm at first, whiter as it falls faster
    float k = share * 2.2 - uTime * 0.05; vec2 n = skyNoise(vec3(k * 0.22, off * 7.0, 0.3), 1.0, pixel * 3.0), m = skyNoise(vec3(k * 0.30, off * 24.0, 0.8), 1.0, pixel * 9.0);
    float body = clamp(rope * (0.5 + 1.3 * n.x) * (0.55 + 0.9 * m.y), 0.0, 1.0); vec2 fl = mix(uFlow[int(share * 7.99)], uFlow[int(share * 7.99) + 1], fract(share * 7.99)); at = dot(vec3(fl.x, 0.0, fl.y) - from, dir);
    vec3 light = skyGlow(mix(4300.0, 6800.0, share), 0.5) * mix(0.35, 0.9, share) * (0.6 + 0.8 * m.y); behind = behind * (1.0 - body * 0.85) + light * body; through *= 1.0 - body * 0.85;
  }
  vec2 b = fxBox(from, dir, vec3(-uRing.y * 1.25, -0.045, -uRing.y * 1.25), vec3(uRing.y * 1.25, 0.045, uRing.y * 1.25)); b.y = min(b.y, solid);
  if (b.y > b.x) {
    for (int i = 0; i < TWIN_STEPS; i++) {                                                         // half of the steps close to the plane of the disk
      float k = (float(i) + jitter) / float(TWIN_STEPS) * 2.0 - 1.0, cross_ = clamp(-from.y / (abs(dir.y) < 1e-4 ? 1e-4 : dir.y), b.x, b.y), w = k * abs(k), len = w < 0.0 ? cross_ - b.x : b.y - cross_, t = cross_ + w * len, ds = 2.0 * abs(k) * len * 2.0 / float(TWIN_STEPS);
      vec4 gas = twinGas(from + dir * t, max(pixel * t / max(abs(dir.y), 0.15), ds * 0.10)); float keep = exp(-gas.a * ds); sum.rgb += sum.a * (1.0 - keep) * gas.rgb; sum.a *= keep; if (sum.a < 0.005) break;
    }
  }
  vec3 spot = vec3(uFlow[8].x, 0.0, uFlow[8].y), o = from + dir * clamp(dot(spot - from, dir), 0.0, solid) - spot; float d = length(o * vec3(1.0, 1.5, 1.0)) / 0.022;      // where the stream lands
  sum.rgb += skyGlow(13000.0, 0.3) * exp(-d * d) * 1.1 * (0.6 + 0.8 * fxNoise(o * 9.0 + uTime * 0.03).y);
  return vec4(sum.rgb + sum.a * behind, sum.a * through);
}
