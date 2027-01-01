// Air that you can see: fog, falling snow and rain far off, blown sand, ash, and the wall of a sandstorm. A volume in world space: +Y up, 0 = the ground near the viewer.
// Draw it over the whole picture, the sky included. It replaces an engine's own distance fog. Needs common.glsl. Define HAZE_FAR before this file for the lighter version.

uniform vec4 uHaze;        // how much it hides per meter at the ground, height at which it has thinned to a third (m), uneven (0 to 1), how far to look (m)
uniform vec3 uHazeSize;    // size of its lumps (m) along x, y and z: fog 60, 9, 60; sand 90, 14, 30; curtains of rain 120, 2500, 120
uniform vec3 uWind;        // m/s, also down for rain and snow
uniform vec4 uFront;       // a storm's wall: the way it comes from (x, z), meters to its foot (below 0: you are inside), height (m). Height 0 = none
uniform vec3 uHazeColor, uSunDir, uSun, uSky;
uniform vec4 uFlash;       // lightning: its direction, and its brightness now

#ifdef HAZE_FAR
const int HAZE_STEPS = 12;
#else
const int HAZE_STEPS = 30;
#endif

float hazeAt(vec3 p, float time, out float wall) {
  vec3 q = (p - uWind * time) / uHazeSize * 0.14; vec2 a = fxNoise(q), b = fxNoise(q * 3.1 + 0.37);
  float n = a.x * 0.65 + b.x * 0.35, lump = mix(1.0, smoothstep(0.34, 0.68, n) * 2.0, uHaze.z), h = max(p.y, 0.0); wall = 0.0;
  float d = uHaze.x * exp(-h / uHaze.y) * lump;
  if (uFront.w > 0.0) {
    vec3 r = vec3(p.x, p.y - time * 5.0, p.z) / uFront.w; vec2 c = fxNoise(r * 0.33 + 0.1), e = fxNoise(r * 0.95 + 0.6), f = fxNoise(r * 2.7);      // it boils upward at its face
    float into_ = dot(p.xz, uFront.xy) - uFront.z + ((c.x - 0.5) * 2.1 + (e.x - 0.5) * 1.0 + (f.y - 0.5) * 0.4) * uFront.w * 0.55;
    float top = uFront.w * (0.55 + 0.45 * smoothstep(0.0, uFront.w * 2.0, into_)) * (0.7 + 0.6 * c.y);
    wall = smoothstep(0.0, uFront.w * 0.16, into_) * smoothstep(top, top * 0.72, h); d += wall * 0.030 * (0.5 + e.y);
  }
  return d;
}
// Returns light to add, and the share of what is behind that still shows
vec4 haze(vec3 from, vec3 dir, float solid, float time, float jitter) {
  float far = min(solid, uHaze.w), through = 1.0, last = 0.0; vec3 light = vec3(0.0);
  float c = dot(dir, uSunDir), ahead = 0.55 + 0.75 * pow(0.5 + 0.5 * c, 6.0) + 0.9 * pow(max(c, 0.0), 40.0), bolt = pow(max(dot(dir, uFlash.xyz), 0.0), 8.0) + 0.25;
  float skip = 0.0, near = 0.0, n_ = float(HAZE_STEPS);                                             // with a storm's wall ahead, a few steps reach it and the others are for the wall
  if (uFront.w > 0.0) { float go = dot(dir.xz, uFront.xy), gap = uFront.z - uFront.w * 1.1 - dot(from.xz, uFront.xy); if (gap > 0.0) { near = min(go > 0.001 ? gap / go : far, far); skip = floor(n_ * 0.2); far = min(far, near + uFront.w * 4.0); } }
  for (int i = 0; i < HAZE_STEPS; i++) {
    float s = float(i), at, next; if (s < skip) { at = near * (s + jitter) / skip; next = near * (s + 1.0) / skip; } else { float k = (s - skip + jitter) / (n_ - skip), e = (s - skip + 1.0) / (n_ - skip); if (skip < 1.0) { k *= k; e *= e; } at = near + (far - near) * k; next = near + (far - near) * e; }
    vec3 p = from + dir * at; float wall;
    float d = hazeAt(p, time, wall), pass = exp(-d * (next - last)); last = next; if (d < 1e-6) continue;
    float above = uHaze.x * uHaze.y * exp(-max(p.y, 0.0) / uHaze.y) * 0.7, shade = exp(-above / max(uSunDir.y, 0.12)), dim, gust = mix(1.0, 0.58 + 0.95 * smoothstep(0.30, 0.72, fxNoise((p - uWind * time) / uHazeSize * 0.11 + 0.21).y), uHaze.z * min(uHaze.x * 30.0, 1.0));
    if (wall > 0.0) { hazeAt(p + uSunDir * uFront.w * 0.16, time, dim); shade *= mix(1.0, 0.10 + 0.90 * smoothstep(0.0, 1.0, p.y / uFront.w), wall) * (1.0 - 0.75 * dim); }
    light += through * (1.0 - pass) * uHazeColor * gust * (uSun * shade * ahead * 0.40 + uSky * (1.0 - 0.68 * wall) + vec3(0.75, 0.82, 1.0) * uFlash.w * bolt);
    through *= pass; if (through < 0.01) { through = 0.0; break; }
  }
  return vec4(light, through);
}
