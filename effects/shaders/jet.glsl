// Gas that streams out of an opening: air venting into space, steam, an extinguisher, breath, a thruster's puff, drill dust. A volume in the space
// of its marker: +Z runs along the stream, 0 is the opening. Needs common.glsl. Define JET_FAR before this file for the lighter version.

uniform vec4 uJetShape;    // radius of the opening (m), spread (m of radius for each m along), speed (m/s), reach (m): air slows the stream until it stands there. 0 = a vacuum, nothing slows it
uniform vec4 uJetTime;     // seconds since it began, seconds since it stopped (below 0: still on), seconds that the gas stays visible, ragged (0 a smooth stream, 1 billows)
uniform vec4 uJetLift;     // m/s2 in the marker's space: hot gas rises, cold gas sinks, wind carries. w = how much the gas hides at the opening
uniform vec3 uGrainColor;  // of the droplets, ice, powder or smoke
uniform vec3 uSunDir, uSun, uSky;    // toward the brightest light (marker space), its light, light from all around
uniform vec3 uGlow;        // light at the opening

#ifdef JET_FAR
const int JET_STEPS = 10;
#else
const int JET_STEPS = 26;
#endif

// age of the gas that is z meters from the opening
float jetAge(float z) { return uJetShape.w > 0.0 ? -log(max(1.0 - z / uJetShape.w, 0.004)) * uJetShape.w / uJetShape.z : z / uJetShape.z; }
// how far the stream can reach: make the box this long, and as wide as jetWide there, plus the drift 0.5 * lift * life * life
float jetLong() { float t = min(uJetTime.x, uJetTime.z); return uJetShape.w > 0.0 ? uJetShape.w * (1.0 - exp(-uJetShape.z * t / uJetShape.w)) : uJetShape.z * t; }
float jetWide(float z) { return uJetShape.x + z * uJetShape.y; }

float jetAt(vec3 p, out float age) {
  age = 0.0;
  float z = p.z; if (z < 0.0 || (uJetShape.w > 0.0 && z > uJetShape.w * 0.996)) return 0.0;
  age = jetAge(z);
  float left = uJetTime.x - age, over = uJetTime.y >= 0.0 ? uJetTime.x - uJetTime.y : 1e6;    // when this gas left the opening, and when the last did
  if (left < 0.0 || age > uJetTime.z) return 0.0;
  p -= uJetLift.xyz * 0.5 * age * age;
  float wide = jetWide(z), air = uJetShape.w > 0.0 ? 1.0 : 0.0, r = length(p.xy) / wide; if (r > 1.9) return 0.0;
  vec3 q = vec3(p.xy / wide, 0.0);
  float run = left * uJetShape.z / (uJetShape.x * 14.0 + 0.25);                                 // the pattern belongs to the gas, so it travels with it
  vec2 n = fxNoise(vec3(q.xy * 0.20 + uJetShape.x, run * mix(0.030, 0.085, air))) * 0.62 + fxNoise(vec3(q.yx * 0.62 + 0.3, run * mix(0.09, 0.24, air) + age * 0.15)) * 0.38;
  float rough = uJetTime.w * mix(0.35, 1.0, air) * smoothstep(0.0, 3.0, z / uJetShape.x);
  float body = 1.0 - smoothstep(mix(0.15, 0.35, air), 1.0, r + (0.5 - n.x) * 1.6 * rough);
  float streak = 1.0 + (n.y - 0.5) * 2.6 * rough, soft = max(wide * 0.5, 0.02);
  float ends = smoothstep(0.0, 1.0, left * uJetShape.z / soft * 0.25) * smoothstep(0.0, 1.0, (over - left) * uJetShape.z / soft * 0.25 + 0.001);
  float thin = uJetShape.x / wide; thin *= mix(thin, sqrt(thin), air);                          // spread over a wider and wider circle
  float fade = (1.0 - age / uJetTime.z) * mix(0.15, 1.0, smoothstep(0.0, 2.2, z / uJetShape.x));
  return max(body * streak, 0.0) * ends * thin * fade * fade;
}

// Returns light to add (rgb) and the share of what is behind that still shows (a).
vec4 jet(vec3 from, vec3 dir, vec3 lo, vec3 hi, float solid, float jitter) {
  vec2 span = fxBox(from, dir, lo, hi); span.y = min(span.y, solid);
  if (span.y <= span.x) return vec4(0.0, 0.0, 0.0, 1.0);
  float stride = (span.y - span.x) / float(JET_STEPS), through = 1.0, age, other;
  vec3 light = vec3(0.0);
  for (int i = 0; i < JET_STEPS; i++) {
    vec3 p = from + dir * (span.x + (float(i) + jitter) * stride);
    float d = jetAt(p, age); if (d < 0.002) continue;
    float wide = jetWide(p.z), thick = uJetLift.w / uJetShape.x, pass = exp(-d * thick * stride);
    float shade = exp(-jetAt(p + uSunDir * wide * 0.55, other) * thick * wide * 0.9);
    light += through * (1.0 - pass) * (uGrainColor * (uSun * (shade * 0.9 + 0.1) * 0.5 + uSky) + uGlow * exp(-p.z / (uJetShape.x * 9.0)));
    through *= pass; if (through < 0.02) break;
  }
  return vec4(light, through);
}
