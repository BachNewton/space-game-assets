// A star from close by: its boiling surface, dark spots, the thin red rim, loops of hot gas, and the corona. 1 unit = the star's radius, the star stands at 0.
// The real light is far beyond any screen. uSunView.x is what the ship's windows let through: the surface is drawn at about that brightness. The corona is a million times dimmer
// than the disk: it shows only when something covers the disk, or in an instrument that blocks it. Needs common.glsl. Define SUN_FAR before this file for the lighter version.

uniform vec3 uSunColor;    // from the star's temperature: see sun.json
uniform vec4 uSunView;     // brightness of the disk, brightness of the corona beside it, how active it is (0 to 1), seed
uniform float uGrain;      // granules across one radius: 150 reads well from a ship. Real ones are five times finer

float sunCells(vec3 p, out float own) {                                                            // distance to the edge between granules
  vec3 i = floor(p), f = p - i; float a = 9.0, b = 9.0; own = 0.0;
  for (int k = 0; k < 27; k++) { vec3 c = vec3(float(k % 3), float((k / 3) % 3), float(k / 9)) - 1.0, h = mod(i + c, 289.0), r = fract(sin(vec3(dot(h, vec3(127.1, 311.7, 74.7)), dot(h, vec3(269.5, 183.3, 246.1)), dot(h, vec3(113.5, 271.9, 124.6)))) * 43758.5453), d = c + r * 0.9 - f; float l = dot(d, d); if (l < a) { b = a; a = l; own = r.y; } else if (l < b) b = l; }
  return sqrt(b) - sqrt(a);
}
// n: place on the surface, length 1. mu: cosine between n and the way to the viewer. near: size of a pixel in radii, to let fine things fade
vec3 sunSurface(vec3 n, float mu, float time, float near) {
  vec2 big = fxNoise(n * 0.42 + uSunView.w), mid = fxNoise(n * 1.7 + vec3(0.0, time * 0.0006, 0.0)), warp = fxNoise(n * 5.0 + time * 0.002); float own, dark = 0.0, half_ = 0.0;
  for (int i = 0; i < 9; i++) { vec3 r = fxRandom(float(i) * 5.0 + uSunView.w * 77.0), s = fxRandom(float(i) * 5.0 + 2.0 + uSunView.w * 77.0); if (s.z > uSunView.z * 1.2) continue;
    float la = (r.y > 0.5 ? 1.0 : -1.0) * (0.14 + 0.42 * s.x), lo = r.x * 6.2831853; vec3 at = vec3(cos(la) * cos(lo), sin(la), cos(la) * sin(lo)); float size = 0.022 + 0.07 * r.z * r.z, d = length(n - at) / size + (warp.x - 0.5) * 1.1 + (mid.y - 0.5) * 0.9;
    dark = max(dark, smoothstep(0.62, 0.42, d)); half_ = max(half_, smoothstep(1.25, 1.02, d)); }
  float fine = smoothstep(0.5, 0.12, near * uGrain), edge = mix(0.3, sunCells(n * uGrain + (warp.y - 0.5) * 0.9 + vec3(0.0, time * 0.05, 0.0), own), fine); own = mix(0.5, own, fine);
  float grain = mix(0.80, 1.0, smoothstep(0.0, 0.55, edge)) * (0.86 + 0.24 * own), net = smoothstep(0.035, 0.0, abs(mid.x - 0.5)) * smoothstep(0.45, 0.65, big.y);
  float rays = 0.55 + 0.45 * fxNoise(n * 8.0 + warp.xxy * 0.3).y, limb = 1.0 - 0.66 * (1.0 - mu) - 0.20 * (1.0 - mu) * (1.0 - mu);
  float light = grain * (0.84 + 0.20 * big.x + 0.12 * mid.y) * limb * mix(1.0, 0.72 * rays + 0.1, half_ * (1.0 - dark)) * mix(1.0, 0.16, dark) + net * 0.16 * (1.0 - mu) * uSunView.z;
  return pow(uSunColor, vec3(1.0 + 2.6 * (1.0 - min(light, 1.0)))) * light * uSunView.x;                       // cooler places are redder as well as darker
}

#ifdef SUN_FAR
const int SUN_STEPS = 16;
#else
const int SUN_STEPS = 44;
#endif
// Everything above the surface, as a volume. Box: 3.6 radii each way. Returns light to add
vec3 sunAir(vec3 from, vec3 dir, float solid, float time, float jitter) {
  float b = dot(from, dir), c = dot(from, from), h = b * b - c + 12.96; if (h < 0.0) return vec3(0.0); h = sqrt(h);
  float near = max(-b - h, 0.0), far = min(-b + h, solid), least = sqrt(max(c - b * b, 0.0)); if (far <= near) return vec3(0.0);
  float mid = clamp(-b, near, far); vec3 sum = vec3(0.0), loops = vec3(0.0);
  for (int i = 0; i < SUN_STEPS; i++) {                                                            // most steps near the place where the line of sight passes closest to the star
    float k = (float(i) + jitter) / float(SUN_STEPS) * 2.0 - 1.0, s = k * abs(k), at = mid + (s < 0.0 ? s * (mid - near) : s * (far - mid)), step_ = 2.0 * abs(k) * (s < 0.0 ? mid - near : far - mid) * 2.0 / float(SUN_STEPS);
    vec3 p = from + dir * at; float r = length(p); if (r < 0.999) continue; vec3 n = p / r;
    vec2 a = fxNoise(n * 0.33 + uSunView.w * 1.7), e = fxNoise(n * 1.25 + vec3(r * 0.03, 0.0, 0.0) + a.x * 0.2), g = fxNoise(n * 4.2 + a.y * 0.4);
    float pole = abs(n.y), stream = smoothstep(0.42, 0.78, a.x * 0.6 + e.x * 0.4 + 0.10 * (1.0 - pole)), fall = pow(r, -8.0) * 2.4 + pow(r, -3.2) * 0.22 * stream;
    sum += vec3(1.0, 0.97, 0.92) * fall * (0.30 + 1.5 * stream) * (0.55 + 0.9 * g.y) * step_;
    if (r < 1.20) { float up = (r - 1.0) / 0.20; vec2 w = fxNoise(vec3(n * 1.1) + uSunView.w), t = fxNoise(p * 1.25 + vec3(0.0, time * 0.002, 0.0)), u = fxNoise(p * 5.0 + vec3(time * 0.006));
      float where_ = smoothstep(0.69 - 0.07 * uSunView.z, 0.76, w.x * 0.6 + w.y * 0.4 + 0.06), tall = where_ * (0.35 + 0.65 * w.x), strand = smoothstep(0.050, 0.0, abs(t.x - 0.5 + (u.x - 0.5) * 0.07)) * (0.3 + 1.4 * u.y * u.y);
      loops += (strand * 30.0 * smoothstep(tall, tall * 0.5, up) * step(0.01, tall) + 30.0 * smoothstep(0.022 + 0.03 * u.x, 0.0, up)) * step_ * vec3(1.0, 0.20, 0.13); }
  }
  return sum * uSunView.y + loops * 0.10 * uSunView.x * uSunColor;
}
