// What an engine blows off the ground, as a volume around the landing place. +Y is up, 0 is the ground, the craft comes down in the middle.
// Needs common.glsl. Define DUST_FAR before this file for the lighter version.

uniform vec4 uBlow;        // seconds since the jet first reached the ground, strength now (0 to 1), seconds since it stopped (below 0: still blowing), reach (m)
uniform vec4 uSheet;       // thickness of the sheet (m), height of the roll at its front (m), rays (0 a cloud in air, 1 straight rays in a vacuum), seconds it hangs in the air
uniform vec3 uGrainColor;  // color of the dust, snow or spray
uniform vec2 uThick;       // how much it hides (1.0 for dust), and how dark its own shadow is (3 for dust, 9 for snow: its grains are white, so only shadow gives it shape)
uniform vec3 uSunDir, uSun, uSky;   // toward the sun; its light; light from the sky
uniform vec3 uGlow;        // light of the engines on the dust, near the middle

#ifdef DUST_FAR
const int DUST_STEPS = 12;
#else
const int DUST_STEPS = 32;
#endif

float dustFront() { return uBlow.w * (1.0 - exp(-uBlow.x * 0.85)); }
float dustTop() { return uSheet.y * 2.3 + 0.5; }
vec3 dustLow() { float w = uBlow.w * 1.35; return vec3(-w, 0.0, -w); }
vec3 dustHigh() { float w = uBlow.w * 1.35; return vec3(w, dustTop(), w); }

// how much dust is at a place. 1 = thick
float dustAt(vec3 p, bool fine) {
  float r = length(p.xz), front = dustFront(), stop = max(uBlow.z, 0.0), fall = exp(-stop / uSheet.w);
  if (r > front * 1.35 || p.y > dustTop()) return 0.0;
  vec3 out_ = vec3(p.x, 0.0, p.z) / max(r, 0.01);
  float speed = (uBlow.z < 0.0 ? 7.0 : 7.0 * exp(-stop * 1.6)) / (1.0 + r * 0.10);
  float thick = uSheet.x * (0.6 + r * 0.10) * (1.0 + stop * 0.25);
  float size = uSheet.y * (0.35 + 0.65 * smoothstep(0.0, 2.2, uBlow.x)) * (1.0 + stop * 0.12);
  vec2 c = vec2(r - front * 0.86, p.y - size * 0.62) / size;
  float curl = length(c * vec2(0.75, 1.0));
  if (p.y > thick * 3.4 && (uSheet.z > 0.5 || curl > 2.1)) return 0.0;               // nothing here, whatever the noise says
  vec2 n;
  if (uSheet.z > 0.5) {                                                              // no air: grains fly in straight, low rays
    float a = atan(p.z, p.x);
    n = fxNoise(vec3(cos(a) * 1.9, sin(a) * 1.9, r * 0.018 - uBlow.x * 0.55)) * 0.6 + fxNoise(vec3(cos(a) * 5.0, sin(a) * 5.0, r * 0.05 - uBlow.x * 1.3)) * 0.4;
  } else {                                                                           // air: billows that are carried outward. Two copies take turns
    float a = fract(uBlow.x * 0.45), b = fract(uBlow.x * 0.45 + 0.5), up = p.y * 0.5;
    vec3 q = p * vec3(0.062, 0.085, 0.062); q.y -= uBlow.x * 0.012;
    vec2 x = fxNoise(q - out_ * speed * a * 0.14), y = fxNoise(q + 0.37 - out_ * speed * b * 0.14);
    n = mix(x, y, abs(a * 2.0 - 1.0));
    if (fine) n = n * 0.72 + 0.28 * mix(fxNoise(q.zxy * 4.1 - out_.zxy * speed * a * 0.56), fxNoise(q.zxy * 4.1 + 0.5 - out_.zxy * speed * b * 0.56), abs(a * 2.0 - 1.0));
  }
  float scour = smoothstep(1.2, 4.5, r + (uBlow.z < 0.0 ? 0.0 : stop * 2.0));          // the middle is blown clean
  float h = p.y + (0.5 - n.x) * thick * 2.2, sheet = exp(-max(h, 0.0) / thick * 1.6) * scour;
  float roll = 0.0;
  if (uSheet.z < 0.5) roll = smoothstep(1.15, 0.25, curl + (0.5 - n.x) * 1.7 + (0.5 - n.y) * 0.5) * 0.75;   // the front curls up into a ring
  float d = max(sheet * (1.0 - smoothstep(front * 0.9, front * 1.12, r + (n.x - 0.5) * front * 0.5)) * 1.1, roll);
  d *= smoothstep(0.34, 0.64, n.x * 0.6 + n.y * 0.4 + (uSheet.z > 0.5 ? 0.06 : 0.09)) * (1.0 - smoothstep(dustTop() * 0.6, dustTop(), p.y));
  return d * mix(uBlow.y, 1.0, 1.0 - step(uBlow.z, 0.0)) * fall / (1.0 + r * r / (uBlow.w * uBlow.w) * 1.5);
}

// Returns light to add (rgb) and the share of what is behind that still shows (a).
vec4 dust(vec3 from, vec3 dir, float solid, float jitter) {
  vec2 span = fxBox(from, dir, dustLow(), dustHigh());
  span.y = min(span.y, solid);
  if (span.y <= span.x) return vec4(0.0, 0.0, 0.0, 1.0);
  float through = 1.0, c = dot(dir, uSunDir), stride = (span.y - span.x) / float(DUST_STEPS);
  float glance = mix(0.75, 2.4, pow(max(c, 0.0), 6.0));                              // thin dust in front of the sun is bright
  vec3 light = vec3(0.0);
  for (int i = 0; i < DUST_STEPS; i++) {
    if (through < 0.02) break;
    vec3 p = from + dir * (span.x + (float(i) + jitter) * stride);
    float d = dustAt(p, true);
    if (d < 0.004) continue;
    float shade = exp(-dustAt(p + uSunDir * 1.6, false) * uThick.y);
    float pass = exp(-d * uThick.x * 0.55 * stride), r2 = dot(p, p);
    vec3 lit = uGrainColor * (uSun * (shade * 0.95 + 0.05) * glance * 0.52 + uSky * 0.75 * (0.3 + 0.7 * clamp(p.y / uSheet.y, 0.0, 1.0)) * mix(1.0, shade, 0.55) + uGlow / (1.0 + r2 * 0.10));
    light += through * (1.0 - pass) * lit;
    through *= pass;
  }
  return vec4(light, through);
}
