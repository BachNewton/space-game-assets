// Smoke that fills a room. A volume: the room's box in the world. Needs common.glsl. Define SMOKE_FAR before this file for the lighter version.
// With gravity it gathers under the ceiling and the clear air below it gets lower and lower: who crouches sees and breathes. Without gravity it spreads from its source as a ball.

#define SMOKE_LAMPS 4
uniform vec3 uRoomLow, uRoomHigh;
uniform vec4 uSmoke;       // full (0 to 1), how much it hides (share of light lost in each meter: 1.0 = eyes see two or three meters), gravity (0 or 1), seconds
uniform vec3 uSource;      // where it comes from
uniform vec3 uGrainColor, uSky;
uniform vec4 uLampAt[SMOKE_LAMPS];      // place, and size of the lamp (m)
uniform vec3 uLampLight[SMOKE_LAMPS];   // color times candela, in the units of your scene. Use the fire, emergency lights, hand lamps

#ifdef SMOKE_FAR
const int SMOKE_STEPS = 10;
#else
const int SMOKE_STEPS = 28;
#endif

float smokeAt(vec3 p) {
  float t = uSmoke.w; vec3 flow = (p - uSource) * vec3(1.0, 0.0, 1.0);
  vec2 a = fxNoise(p * vec3(0.060, 0.10, 0.060) - vec3(t * 0.006, 0.0, t * 0.004)), b = fxNoise(p * 0.23 + vec3(t * 0.016, -t * 0.010, 0.0));
  float n = smoothstep(0.22, 0.78, a.x * 0.6 + b.x * 0.4);
  if (uSmoke.z > 0.5) {
    float tall = uRoomHigh.y - uRoomLow.y, low = uRoomHigh.y - tall * 0.92 * uSmoke.x, k = (p.y - low + (n - 0.5) * 1.1 + 0.12 * exp(-dot(flow, flow) * 0.2)) / 0.45;
    return smoothstep(-0.3, 1.0, k) * (0.25 + 1.3 * n) + 0.10 * uSmoke.x * b.y;                  // a thin haze below the layer
  }
  float reach = length(uRoomHigh - uRoomLow) * 0.75 * uSmoke.x; return (1.0 - smoothstep(reach * 0.55, reach, distance(p, uSource) + (0.5 - n) * 2.2)) * (0.20 + 1.4 * n);
}

vec4 smoke(vec3 from, vec3 dir, float solid, float jitter) {
  vec2 span = fxBox(from, dir, uRoomLow, uRoomHigh); span.y = min(span.y, solid);
  if (span.y <= span.x || uSmoke.x <= 0.0) return vec4(0.0, 0.0, 0.0, 1.0);
  float through = 1.0, last = span.x; vec3 light = vec3(0.0);
  for (int i = 0; i < SMOKE_STEPS; i++) {
    float k = (float(i) + 1.0) / float(SMOKE_STEPS), to = mix(span.x, span.y, k * k * 0.6 + k * 0.4), stride = to - last;            // short steps near the viewer
    vec3 p = from + dir * (last + stride * jitter); last = to;
    float d = smokeAt(p) * uSmoke.y; if (d < 0.003) continue;
    vec3 lit = uSky * (0.35 + 0.65 * exp(-d * 1.2));
    for (int l = 0; l < SMOKE_LAMPS; l++) { vec3 v = uLampAt[l].xyz - p; float q = dot(v, v), c = dot(v, dir) / sqrt(q + 1e-4); lit += uLampLight[l] / (q + uLampAt[l].w * uLampAt[l].w + 0.03) * exp(-d * sqrt(q) * 0.55) * (0.12 + 0.30 * pow(max(c, 0.0), 4.0)); }
    float pass = exp(-d * stride); light += through * (1.0 - pass) * uGrainColor * lit; through *= pass; if (through < 0.015) break;
  }
  return vec4(light, through);
}
