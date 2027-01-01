// Fire, as a volume around the thing that burns. 1 unit = uWind.w meters, about the width of one tongue of flame. +Y is up, 0 is the floor, the fuel stands on it.
// The fuel is a box: nearly flat for spilled fuel, long and thin for a cable or the foot of a wall, tall for a crate, a console or a wall that burns upward.
// With gravity hot gas rises in tongues of different heights that join, tear off and lick around the fuel. Without it nothing rises: the flame stands around
// the fuel as a quiet, dim blue ball, and it starves unless air blows on it. Needs common.glsl. Define FIRE_FAR before this file for the lighter version.

uniform vec4 uFuel;        // half width, whole height, half depth of what burns (units); how much of it has caught (0 to 1)
uniform vec4 uFire;        // height of the tallest tongues above the fuel (2 to 5), strength (0 to 1), gravity (1 = on a deck, 0 = free fall), seed
uniform vec4 uWind;        // air that blows on it, units per second, in the fire's space; w = one unit in meters
uniform float uTime;

#ifdef FIRE_FAR
const int FIRE_STEPS = 14;
#else
const int FIRE_STEPS = 40;
#endif

vec3 fireLow() { return mix(vec3(-3.2), vec3(-uFuel.x - 1.4, -0.05, -uFuel.z - 1.4), uFire.z); }
vec3 fireHigh() { return mix(vec3(3.2), vec3(uFuel.x + 1.4, uFuel.y + uFire.x * 1.15, uFuel.z + 1.4), uFire.z); }

// x = flame, y = heat (0 to 1), z = blue light of clean burning
vec3 fireRise(vec3 p) {
  float high = uFire.x * (0.35 + 0.65 * uFire.y), up = max(p.y - uFuel.y, 0.0), h = up / high; if (h > 1.15 || p.y < 0.0) return vec3(0.0);
  float t = uTime * sqrt(3.0 / uWind.w);                                                         // large fires move slowly for their size
  p.xz -= uWind.xz * (up / 2.6) * (0.4 + h);
  vec2 q = abs(p.xz) - uFuel.xz; float side = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);     // how far beside the fuel. Below 0: above it
  if (side > 1.3) return vec3(0.0);
  vec2 slow = fxNoise(vec3(p.x * 0.050, uTime * 0.021, p.z * 0.050) + uFire.w);                  // where it burns high and where low: this wanders
  float caught = smoothstep(1.02 - uFuel.w, 1.25 - uFuel.w, 0.25 + slow.x + 0.35 * fxNoise(vec3(p.xz * 0.13, uFire.w * 3.0)).x);
  vec2 a = fxNoise(vec3(p.x * 0.120, p.y * 0.045 - t * 0.110, p.z * 0.120) + uFire.w); p.xz += (a - 0.5) * 1.1 * smoothstep(0.0, 0.6, h);
  vec2 b = fxNoise(vec3(p.x * 0.270, p.y * 0.095 - t * 0.260, p.z * 0.270) + uFire.w * 2.0), c = fxNoise(vec3(p.x * 0.52, p.y * 0.20 - t * 0.55, p.z * 0.52));
  float n = (a.x - 0.5) * 1.3 + (b.y - 0.5) * 1.15 + (c.y - 0.5) * 0.40 + 0.5;
  float tall = mix(0.40, 1.25, smoothstep(0.34, 0.66, slow.y)), need = pow(h / tall, 0.75) * 0.95 + 0.16;    // a tongue reaches as high as its noise carries it
  float wrap = mix(0.42, 0.30, step(uFuel.y, p.y)) * (0.4 + 1.2 * b.x), out_ = smoothstep(-0.25, wrap, side + h * 0.35);
  float d = n * mix(0.72, 1.0, caught) - need - out_ * 0.85 - (1.0 - caught) * 0.55, flame = smoothstep(0.0, 0.26, d) * (p.y < uFuel.y ? smoothstep(-0.40, -0.05, side) : 1.0);              // what burns is solid: no flame inside it
  float hollow = mix(0.45, 1.0, smoothstep(0.0, 0.4, up + (p.y < uFuel.y ? 0.25 : 0.0)));
  return vec3(flame * hollow * smoothstep(0.02, 0.2, uFire.y), clamp(0.46 + d * 0.50 - h * 0.08, 0.34, 0.80), exp(-up * 7.0) * smoothstep(0.25, 0.0, abs(d)) * 0.10 * uFire.y * caught * step(uFuel.y, p.y + 0.05));
}
vec3 fireFloat(vec3 p) {
  float blow = length(uWind.xyz), r0 = length(p); p -= uWind.xyz * smoothstep(0.6, 3.0, r0) * 0.9;
  vec2 a = fxNoise(p * 0.07 + uFire.w + vec3(uTime * 0.012)), b = fxNoise(p * 0.19 + uFire.w - uTime * 0.02);
  float r = length(p) * (1.0 + (a.x - 0.5) * 0.07), at = 1.75, x = (r - at) / 0.13, shell = exp(-x * x);
  float soot = smoothstep(0.56, 0.85, a.y * 0.6 + b.y * 0.4 + 0.30 * min(blow, 1.0)) * smoothstep(1.0, 1.35, r) * smoothstep(1.75, 1.45, r);
  return vec3(soot * 0.10 * uFire.y, 0.55, (shell + 0.10 * smoothstep(at, 1.0, r) * step(0.9, r)) * uFire.y);
}

// Returns light to add (rgb) and the share of what is behind that still shows (a).
vec4 fire(vec3 from, vec3 dir, float solid, float jitter) {
  vec2 span = fxBox(from, dir, fireLow(), fireHigh()); span.y = min(span.y, solid);
  if (span.y <= span.x) return vec4(0.0, 0.0, 0.0, 1.0);
  float stride = (span.y - span.x) / float(FIRE_STEPS), through = 1.0;
  vec3 light = vec3(0.0);
  for (int i = 0; i < FIRE_STEPS; i++) {
    vec3 p = from + dir * (span.x + (float(i) + jitter) * stride), f = uFire.z > 0.5 ? fireRise(p) : fireFloat(p);
    float pass = exp(-f.x * stride * 1.7);
    light += through * ((1.0 - pass) * fxHeat(f.y) * 1.15 + vec3(0.04, 0.13, 0.62) * f.z * stride * mix(0.42, 0.8, uFire.z)); through *= mix(1.0, pass, 0.7);
  }
  return vec4(light, through);
}
// Its light flickers with gravity, and hardly without: multiply the point light by this, and move the light about by a third of a unit with the same noise, so that shadows shake
float firePower() { return uFire.y * mix(1.0 + 0.04 * sin(uTime * 2.0), 0.45 + 1.1 * fxNoise(vec3(uTime * 0.31 * sqrt(3.0 / uWind.w), uFire.w, 0.5)).x, uFire.z); }
