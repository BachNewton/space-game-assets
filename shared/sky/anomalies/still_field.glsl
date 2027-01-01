// The Still Field: a ball of space 60 km wide in which nothing keeps moving by itself. The galaxy's dust runs into it at 370 km/s and stops after about 10 km,
// so it hangs there as one thin curtain, curved like the side it came in by. Everything else in the Field is nearly clear. Tunnels show where somebody passed.
// Needs common.glsl and glow.glsl. 1 unit = 1 km, the middle of the Field stands at 0. Nothing in here moves with the time.

uniform vec4 uField;         // radius, dust in the curtain, brightness, how deep the curtain hangs (10.3)
uniform vec3 uDrift;         // the way everything around the Field moves, length 1
uniform vec3 uBand;          // the way to the brightest part of the galaxy: the strongest light there is
uniform vec4 uPaths[FIELD_PATHS];   // the tunnels, as chains of places. a: radius of the tunnel from here to the next place, 0 = the chain ends
uniform vec4 uBurst;         // two rocks that struck each other: where, and how far the pieces got
uniform vec3 uLampAt, uLampWay;     // the ship's search light
uniform vec2 uLamp;          // cosine of half its angle, brightness (0 = off)

#ifdef FIELD_FAR
const int FIELD_STEPS = 12;
const int FIELD_LAYERS = 2;
#else
const int FIELD_STEPS = 29;
const int FIELD_LAYERS = 4;
#endif

// What the tunnels leave of the dust at a place: 0 in a tunnel, more than 1 in its wall, where the dust from the hole lies pressed together
float fieldCut(vec3 p, float pixel) {
  float left = 1.0;
  for (int i = 0; i < FIELD_PATHS - 1; i++) {
    float w = uPaths[i].a; if (w <= 0.0) continue; vec3 a = uPaths[i].xyz, e = uPaths[i + 1].xyz - a, v = p - a; float off = length(v - e * clamp(dot(v, e) / dot(e, e), 0.0, 1.0)) / w; if (off > 1.0 + 5.0 * max(0.05, pixel / w)) continue;
    float soft = max(0.010, 0.6 * pixel / w), rim = max(0.05, 0.9 * pixel / w); left = min(left, 1.0) * smoothstep(1.0 - soft, 1.0 + soft, off) * (1.0 + 9.0 * pow(0.05 / rim, 0.35) * exp(-max(off - 1.0, 0.0) / rim) * (0.25 + 1.6 * skyNoise(p, 0.9, pixel).y));
  }
  return left;
}
// How thick the curtain is at a place (0 to about 3). Torn: the dust between the stars comes in shreds
float fieldShreds(vec3 p, float pixel) {
  vec2 big = skyNoise(p, 27.0, pixel), mid = skyNoise(p + big.x * 4.0, 8.3, pixel), fine = skyNoise(p + mid.x * 1.2, 2.1, pixel), thin = skyNoise(p + fine.x * 0.2, 0.55, pixel);
  return (0.07 + 0.93 * smoothstep(0.43, 0.68, big.x * 0.62 + mid.y * 0.40)) * exp((mid.x - 0.5) * 2.2 + (fine.y - 0.45) * 2.3 + (thin.y - 0.45) * 2.0);
}
float fieldBurst(vec3 p, float pixel) {                                                            // rays of dust from where the rocks struck, each as far as its speed took it
  vec3 o = p - uBurst.xyz; float q = length(o) / uBurst.w; if (q > 1.5) return 0.0;
  vec3 n = o / max(length(o), 1e-3); vec2 a = skyNoise(n, 1.15, 0.0), c = skyNoise(n, 0.42, 0.0), f = skyNoise(p, 1.1, pixel); float ray = smoothstep(0.50, 0.68, a.y * 0.50 + c.y * 0.65), reach = 0.45 + 1.0 * a.x * ray;
  return (ray * smoothstep(reach, reach * 0.5, q) * 1.9 + 1.2 * exp(-q * q * 40.0)) * (0.06 / (0.06 + q)) * (0.4 + 1.4 * f.y);
}
// How far the dust that lies here came from the edge where it entered
float fieldDeep(vec3 p) { float run = dot(p, uDrift); return run + sqrt(max(uField.x * uField.x - dot(p, p) + run * run, 0.0)); }

vec3 fieldLight(vec3 p, vec3 dir, float shade) {
  float c = dot(dir, uBand); vec3 light = (vec3(1.0, 0.78, 0.58) * exp(-shade) * mix(1.0, 0.6 / pow(1.36 - 1.2 * c, 1.5), 0.4) + vec3(0.30, 0.38, 0.58) * 0.30 * exp(-shade * 0.8)) * uField.z;
  if (uLamp.y > 0.0) { vec3 w = p - uLampAt; float q = dot(w, w) + 0.01, s = dot(w, uLampWay) / sqrt(q); light += vec3(0.90, 0.95, 1.0) * uLamp.y * smoothstep(uLamp.x, mix(uLamp.x, 1.0, 0.35), s) / q; }
  return light;
}
vec4 stillField(vec3 from, vec3 dir, float solid, float pixel, float jitter) {
  vec4 sum = vec4(0.0, 0.0, 0.0, 1.0); vec2 b = skyBall(from, dir, uField.x); bool inside = b.x < 0.0 && b.y > 0.0; b = vec2(max(b.x, 0.0), min(b.y, solid)); if (b.y <= b.x) return sum;
  if (!inside) {                                                                                   // from outside the curtain is so thin that a few layers, met exactly, show it better than steps
    for (int i = 0; i < FIELD_LAYERS * 2; i++) {
      int side = i / FIELD_LAYERS, k = side == 0 ? i : FIELD_LAYERS * 2 - 1 - i; float deep = uField.w + (float(k) - 0.5 * float(FIELD_LAYERS - 1)) * 0.9 / float(FIELD_LAYERS); vec3 mid = uDrift * deep; vec2 hit = skyBall(from - mid, dir, uField.x);
      float t = side == 0 ? hit.x : hit.y; if (hit.y <= hit.x || t < b.x || t > b.y) continue;
      vec3 p = from + dir * t, n = (p - mid) / uField.x; float face = -dot(n, uDrift); if (face < 0.0 || dot(p, p) > uField.x * uField.x) continue;
      float gone = fieldCut(p, pixel * t), d = (fieldShreds(p + uDrift * float(k) * 0.35, pixel * t) * min(gone, 2.0) + 0.55 * clamp(gone - 1.0, 0.0, 2.0)) * face * sqrt(face) * uField.y / float(FIELD_LAYERS) * min(1.0 / max(abs(dot(n, dir)), 1e-3), 1.7) * smoothstep(0.03, 0.42, abs(dot(n, dir))), shade = fieldShreds(p + uBand * 1.4, 0.4) * 1.1, cut = exp(-d);
      sum.rgb += sum.a * (1.0 - cut) * fieldLight(p, dir, shade); sum.a *= cut;
    }
  }
  float len = b.y - b.x, power = inside ? 2.6 : 1.0;
  for (int i = 0; i < FIELD_STEPS; i++) {
    float k = (float(i) + jitter) / float(FIELD_STEPS), t = b.x + len * pow(k, power), ds = len * power * pow(max(k, 1e-3), power - 1.0) / float(FIELD_STEPS), near = max(pixel * t, ds * 0.05); vec3 p = from + dir * t; float edge = smoothstep(uField.x, uField.x * 0.8, length(p));
    float d = 0.006 * edge * smoothstep(0.35, 0.65, skyNoise(p, 17.0, 0.3).x), shade = inside ? 1.5 : 0.0; d += fieldBurst(p, near) * 0.55;
    if (inside) { float x = (fieldDeep(p) - uField.w) / 0.95; x = exp(-x * x); if (x > 0.01) { d += x * fieldShreds(p, near) * 0.75 * uField.y * (0.55 + 0.9 * skyNoise(p, 0.17, near).y); shade += x * (1.6 + 2.2 * fieldShreds(p + uBand * 0.8, 0.3)); } d += 0.045 * edge * (0.3 + skyNoise(p, 1.3, near).y); }
    if (d > 0.0) d *= fieldCut(p, near);
    float cut = exp(-d * ds); sum.rgb += sum.a * (1.0 - cut) * fieldLight(p, dir, shade); sum.a *= cut; if (sum.a < 0.006) break;
  }
  return sum;
}
