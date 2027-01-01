// The stream behind an engine: a volume in the space of its marker. +Z runs along the exhaust, 0 is the mouth. Needs common.glsl.
// It gives light and covers nothing, so its picture is added to the one behind it.
// Define EXHAUST_FAR before this file for the lighter version.

uniform vec4 uMouth;     // half width, half height (m), 1 = round or 0 = box, length of the stream in mouth sizes
uniform vec4 uJet;       // spread, flow (mouth sizes per second), ragged, power (0 to 1)
uniform vec4 uCells;     // small jets across and up, open share of each, kind: 0 bell, 1 furnace, 2 grid, 3 cooled, 4 field
uniform vec3 uLight, uCore, uEdge;      // colors from cultures.json
uniform float uGain, uTime;             // brightness: 1.0

#ifdef EXHAUST_FAR
const int EXHAUST_STEPS = 8;
#else
const int EXHAUST_STEPS = 26;
#endif

float exhaustSize() { return sqrt(uMouth.x * uMouth.y); }
float exhaustLength() { return uMouth.w * exhaustSize() * mix(0.3, 1.0, uJet.w); }
// Draw a box with these corners.
vec3 exhaustLow() { return vec3(-uMouth.xy * (1.0 + uJet.x * exhaustLength() / exhaustSize()) * 1.25, -0.5 * exhaustSize()); }
vec3 exhaustHigh() { vec3 l = exhaustLow(); return vec3(-l.xy, exhaustLength()); }

vec3 exhaustAt(vec3 p) {
  float size = exhaustSize(), z = max(p.z, 0.0), k = z / exhaustLength(), kind = uCells.w;
  float wide = 1.0 + uJet.x * z / size;
  vec2 q = p.xy / (uMouth.xy * wide), a = abs(q);
  float r = uMouth.z > 0.5 ? length(q) : mix(pow(pow(a.x, 8.0) + pow(a.y, 8.0), 0.125), length(q), smoothstep(0.0, 0.7, k));
  if (r > 1.6 || k > 1.0) return vec3(0.0);
#ifdef EXHAUST_FAR
  vec2 n = vec2(0.5);
#else
  float run = z / (size * sqrt(wide)) - uTime * uJet.y;                                       // the pattern travels with the stream
  vec2 n = fxNoise(vec3(q * 0.16, run * 0.022)) * 0.65 + fxNoise(vec3(q.yx * 0.42 + 0.3, run * 0.060)) * 0.35;
#endif
  float soft = mix(0.12, 0.8, smoothstep(0.0, 0.45, k));
  float body = 1.0 - smoothstep(1.0 - soft, 1.0 + soft * 0.5, r + (n.x - 0.5) * uJet.z * (0.25 + k) * 1.6);
  float thin = exp(-3.0 * k) * (1.0 - k) * (1.0 - k) / (wide * wide);                          // it spreads, cools and goes dark
  float dens = body * thin * max(0.15, 1.0 + (n.y - 0.5) * 3.2 * uJet.z * smoothstep(0.0, 0.12, k));
  vec3 color = mix(uEdge, uLight, smoothstep(0.02, 0.45, body * exp(-2.2 * k) * (1.15 - r * 0.35)));
  float core = 0.0;
  if (kind < 0.5) core = exp(-r * r * 5.0) * exp(-z / (size * 1.5)) * 1.5;                    // the hot heart of a magnetic nozzle
  else if (kind < 1.5) { dens *= 0.8; core = body * exp(-z / (size * 0.35)) * 0.9; }
  else if (kind < 2.5) {
    vec2 cell = (fract((q * 0.5 + 0.5) * uCells.xy) - 0.5) * 2.0 / uCells.z;
    float across = 2.0 * uMouth.x / uCells.x, join = smoothstep(0.5, 9.0, z / across);
    float jet = exp(-dot(cell, cell) * 1.6) * 1.9;
    dens *= mix(jet, 0.85, join); core = body * jet * exp(-z / (across * 2.0)) * 0.8;
  } else if (kind < 3.5) { dens *= 0.42 * smoothstep(-0.5, 3.0, z / size); core = body * exp(-z / (size * 0.3)) * 0.25 * smoothstep(0.0, 0.5, z / size); }
  else {
    float ring = fract(z / (size * 0.75) - uTime * uJet.y / 4.0), edge = (r - 0.92 + 0.5 * k) / 0.085;
    dens = exp(-edge * edge) * exp(-abs(ring - 0.5) * 9.0) * (1.0 - k) * 7.0;
    color = uLight;
  }
  return (color * dens + uCore * core) * smoothstep(-0.5, -0.1, p.z / size);
}

// from, dir: the line of sight in the marker's space, dir of length 1. solid: meters to the nearest solid thing on it. Returns light to add.
vec3 exhaust(vec3 from, vec3 dir, float solid, float jitter) {
  vec2 span = fxBox(from, dir, exhaustLow(), exhaustHigh());
  span.y = min(span.y, solid);
  if (span.y <= span.x) return vec3(0.0);
  float stride = (span.y - span.x) / float(EXHAUST_STEPS);
  vec3 light = vec3(0.0);
  for (int i = 0; i < EXHAUST_STEPS; i++) light += exhaustAt(from + dir * (span.x + (float(i) + jitter) * stride));
  light *= stride / exhaustSize() * uGain * 0.88 * uJet.w;
  return light / (1.0 + max(light.r, max(light.g, light.b)) * 0.16);                            // bright places keep their hue
}
