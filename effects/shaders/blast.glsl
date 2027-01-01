// A torpedo bursts against a hull, where there is no air: a flash, a shell of hot gas that only grows and thins, and threads of molten metal in it. No smoke rises,
// nothing rolls and nothing falls back. A volume in the space of the hit: +Z points away from the hull. Needs common.glsl.

uniform vec4 uBlast;       // seconds since the hit, speed of the gas (m/s), seconds until it is gone, seed
uniform vec3 uCore;        // the weapon's own color, for the first tenth of a second

float blastRadius() { return uBlast.y * (uBlast.x + 0.012) * (1.0 - 0.25 * uBlast.x / uBlast.z); }

vec4 blast(vec3 from, vec3 dir, float solid, float jitter) {
  float R = blastRadius(), k = uBlast.x / uBlast.z, b = dot(from, dir), h = b * b - dot(from, from) + R * R;
  if (h <= 0.0 || k >= 1.0 || k < 0.0) return vec4(0.0, 0.0, 0.0, 1.0);
  h = sqrt(h); float near = max(-b - h, 0.0), far = min(-b + h, solid), stride = (far - near) / 30.0, through = 1.0;
  if (far <= near) return vec4(0.0, 0.0, 0.0, 1.0);
  vec3 light = vec3(0.0);
  float thin = (1.0 - k) * (1.0 - k) * pow(0.16 / (k + 0.16), 1.25);                        // the same gas in a larger and larger ball
  for (int i = 0; i < 30; i++) {
    vec3 p = (from + dir * (near + (float(i) + jitter) * stride)) / R; if (p.z < -0.05) continue;
    float r = length(p); vec3 way = p / max(r, 1e-4);
    vec2 a = fxNoise(way * 0.33 + uBlast.w + r * 0.035), c = fxNoise(way * 1.15 + uBlast.w * 3.0 + r * 0.10);          // patterns run outward with the gas
    float lobes = 0.62 + 0.38 * smoothstep(0.35, 0.7, a.x) + 0.25 * way.z, q = r / lobes;
    float shell = exp(-pow((q - 0.80) / 0.15, 2.0)) * smoothstep(0.34, 0.66, a.y * 0.5 + c.y * 0.5) * 1.5, core = exp(-q * q * 7.0) * (1.0 - smoothstep(0.0, 0.35, k));
    float thread = pow(smoothstep(0.52, 0.80, c.y * 0.65 + a.y * 0.35), 2.0) * smoothstep(0.15, 0.5, q) * (1.0 - smoothstep(0.85, 1.0, q)) * 2.2;
    float d = (shell + thread + core * 2.0) * (1.0 - smoothstep(0.92, 1.0, r));
    float heat = (0.30 + 0.55 * thread + 0.55 * core + 0.35 * c.x) * (1.0 - 0.5 * smoothstep(0.0, 0.6, k));
    float pass = exp(-d * stride / R * 5.0 * thin);
    light += through * (1.0 - pass) * (fxHeat(min(heat, 1.05)) * 1.3 + uCore * 7.0 * exp(-uBlast.x * 22.0)); through *= mix(1.0, pass, 0.75);
  }
  return vec4(light, through);
}
