// Fire, as a volume. 1 unit = radius of what burns, +Y is up, 0 is the burning surface. Needs common.glsl. Define FIRE_FAR before this file for the lighter version.
// With gravity hot gas rises, flames flicker and lick upward. Without it nothing rises: the flame stands around the fuel as a quiet, dim blue ball, and it starves
// unless air blows on it.

uniform vec4 uFire;        // height of the flames in radii (2 to 5), strength (0 to 1), gravity (1 = on a deck, 0 = free fall), seed
uniform vec4 uWind;        // air that blows on it, radii per second, in the fire's space; w = the radius in meters
uniform float uTime;

#ifdef FIRE_FAR
const int FIRE_STEPS = 12;
#else
const int FIRE_STEPS = 32;
#endif

vec3 fireLow() { return mix(vec3(-3.2), vec3(-2.2, -0.1, -2.2), uFire.z); }
vec3 fireHigh() { return mix(vec3(3.2), vec3(2.2, uFire.x * 1.25, 2.2), uFire.z); }

// x = flame, y = heat (0 to 1), z = blue light of clean burning
vec3 fireRise(vec3 p) {
  float h = p.y / (uFire.x * (0.55 + 0.45 * uFire.y)); if (h > 1.25 || h < 0.0) return vec3(0.0);
  p.xz -= uWind.xz * (p.y / 2.6) * (0.4 + h);
  float pace = sqrt(3.0 / uWind.w), t = uTime * pace;                                            // large fires move slowly for their size
  vec2 a = fxNoise(vec3(p.x * 0.105, p.y * 0.052 - t * 0.105, p.z * 0.105) + uFire.w), b = fxNoise(vec3(p.x * 0.31, p.y * 0.14 - t * 0.33, p.z * 0.31) + uFire.w * 2.0);
  p.xz += (vec2(a.x, b.x) - 0.5) * 1.5 * smoothstep(0.0, 0.5, h);
  float r = length(p.xz), puff = 0.5 + 0.5 * sin(6.2831853 * (t * 0.55 - p.y * 0.30) + uFire.w * 20.0);
  float wide = mix(1.05, 0.72, smoothstep(0.0, 0.30, h)) * pow(max(1.0 - h * 0.8, 0.0), 0.8) * (0.72 + 0.35 * puff * smoothstep(0.05, 0.4, h));
  float tongues = (a.y - 0.5) * 1.5 + (b.y - 0.5) * 0.9, d = wide - r + tongues * (0.25 + h * 0.85);
  float flame = smoothstep(0.0, 0.34, d) * (1.0 - smoothstep(0.65, 1.15, h + (0.5 - a.x) * 0.8)), hollow = mix(0.35, 1.0, smoothstep(0.0, 0.3, h));
  return vec3(flame * hollow * uFire.y, clamp(0.56 + d * 0.42 - h * 0.14, 0.35, 0.86), exp(-p.y * 9.0) * smoothstep(0.35, 0.0, abs(wide - r)) * 0.22 * uFire.y);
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
    float pass = exp(-f.x * stride * 2.1);
    light += through * ((1.0 - pass) * fxHeat(f.y) * 1.15 + vec3(0.04, 0.13, 0.62) * f.z * stride * mix(0.42, 0.8, uFire.z)); through *= mix(1.0, pass, 0.7);
  }
  return vec4(light, through);
}
// its light flickers with gravity, and hardly without: multiply the point light by this
float firePower() { return uFire.y * mix(1.0 + 0.04 * sin(uTime * 2.0), 0.72 + 0.56 * fxNoise(vec3(uTime * 0.31 * sqrt(3.0 / uWind.w), uFire.w, 0.5)).x, uFire.z); }
