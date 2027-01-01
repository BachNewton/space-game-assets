// Flying through a nebula: marches along one line of sight and adds up its light.
// GLSL ES 3.00 / GLSL 3.30. Plain functions: paste them in, or translate them (texture -> Sample, mix -> lerp, fract -> frac for HLSL).
//
// Everything here works in "cube space": 0 to 1 across the nebula's cube.
//     cube position  = (world position - nebula center) / size_m + 0.5        (rotate into the nebula's own axes first, if it is turned)
//     cube direction = world direction, normalized; a distance in meters becomes meters / size_m
//
// Define NEBULA_CHEAP before this file for the far version: fewer, longer steps and no close-up detail.
// Define NEBULA_LARGE for a nebula wider than about 100 km: two more layers of detail close to the eye, and short steps there to show them.

uniform highp sampler3D uDensity;   // red = gas, green = dust. From <name>_gas.raw and <name>_dust.raw. Linear filter, clamp to edge
uniform highp sampler3D uLight;     // rgb = light, a = gap. From <name>_light.raw. Linear filter, clamp to edge
uniform highp sampler3D uDetail;    // red = soft, green = threads. From detail.raw. Linear filter, repeat, mipmaps
uniform vec3 uScale;                // gas_scale, dust_scale, light_scale from volumes.json
uniform vec4 uKey;                  // the strongest star: cube position, and how much its light favors going straight on (0.0 to 0.8)
uniform float uNearDetail;          // strength of the close-up detail: 1.0
uniform float uPixel;               // size of one pixel of this picture at distance 1: 2 * tan(vertical field of view / 2) / height in pixels

#ifdef NEBULA_CHEAP
const int NEBULA_STEPS = 72;
const float NEBULA_STEP = 1.0 / 72.0, NEBULA_GROW = 0.012;
#else
#ifndef NEBULA_STEPS_MAX
#define NEBULA_STEPS_MAX 240
#define NEBULA_STEP_MIN (1.0 / 230.0)
#endif
const int NEBULA_STEPS = NEBULA_STEPS_MAX;
const float NEBULA_STEP = NEBULA_STEP_MIN, NEBULA_GROW = 0.0045;
#endif

// Gas (x) and dust (y) per cube edge at a place. far = how many cube edges away it is, step = length
// of the step there: detail too fine to see is left out.
vec2 nebulaDensity(vec3 p, float far, float step) {
#ifndef NEBULA_CHEAP
  float close = uNearDetail * (1.0 - 0.6 * smoothstep(0.3, 1.3, far)) * (1.0 - smoothstep(1.5, 3.0, far));
  float closest = uNearDetail * (1.0 - smoothstep(0.04, 0.32, far));
  float blur = max(far * uPixel, step * 0.15);                      // as fine as both the pixels and the steps can show
  vec2 a = vec2(0.0), b = vec2(0.0);
  if (close > 0.0) {
    a = textureLod(uDetail, p * 9.0, log2(blur * 1152.0 + 1.0)).rg - 0.5;
    p += vec3(a, a.x - a.y) * 0.011 * close;                       // frays soft edges
    if (closest > 0.0) b = textureLod(uDetail, p.zxy * 41.0 + 0.37, log2(blur * 5248.0 + 1.0)).rg - 0.5;
  }
#endif
  vec2 d = textureLod(uDensity, p, 0.0).rg;
  d *= d * uScale.xy;
#ifndef NEBULA_CHEAP
  d *= exp((a.x * 2.8 + a.y * 3.4) * close - 0.30 * close + (b.x * 2.2 + b.y * 3.0) * closest - 0.20 * closest);
#ifdef NEBULA_LARGE
  float third = uNearDetail * (1.0 - smoothstep(0.012, 0.09, far)), fourth = uNearDetail * (1.0 - smoothstep(0.002, 0.018, far));
  if (third > 0.0) {
    vec2 c = textureLod(uDetail, p.yzx * 190.0 + b.x * 0.35 + 0.71, log2(blur * 24320.0 + 1.0)).rg - 0.5, e = vec2(0.0);
    if (fourth > 0.0) e = textureLod(uDetail, p * 870.0 + c.y * 0.4 + 0.13, log2(blur * 111360.0 + 1.0)).rg - 0.5;
    d *= exp((c.x * 2.6 + c.y * 3.2) * third - 0.22 * third + (e.x * 2.6 + e.y * 3.2) * fourth - 0.22 * fourth);
  }
#endif
#endif
  return d;
}

// Light that the gas gives off here (rgb), and the distance that is surely empty around here (a).
vec4 nebulaLight(vec3 p) {
  vec4 l = textureLod(uLight, p, 0.0);
  return vec4(l.rgb * l.rgb * uScale.z, l.a * 0.25);
}

// Where a line of sight enters and leaves the cube.
vec2 nebulaCross(vec3 from, vec3 dir) {
  vec3 inv = 1.0 / (dir + step(abs(dir), vec3(1e-6)) * 1e-6), a = -from * inv, b = (1.0 - from) * inv;
  vec3 lo = min(a, b), hi = max(a, b);
  return vec2(max(max(lo.x, lo.y), max(lo.z, 0.0)), min(hi.x, min(hi.y, hi.z)));
}

// How much light goes straight on: thin dust in front of a star shines at its edges.
float nebulaPhase(vec3 p, vec3 dir) {
  float c = dot(dir, normalize(uKey.xyz - p)), g = uKey.w;
  float h = 1.0 + g * g - 2.0 * g * c;
  return mix(1.0, (1.0 - g * g) / (h * sqrt(h)), 0.45);
}

// from, dir: the line of sight in cube space. solid: distance to the nearest solid thing on it, in cube edges (from the depth buffer).
// jitter: 0 to 1, different for neighboring pixels. Returns light to add (rgb) and the share of what is behind that still shows (a):
//     color on screen = rgb + a * color behind
vec4 nebula(vec3 from, vec3 dir, float solid, float jitter) {
  vec2 span = nebulaCross(from, dir);
  span.y = min(span.y, solid);
  vec3 light = vec3(0.0);
  float through = 1.0, t = span.x, first = jitter;
  for (int i = 0; i < NEBULA_STEPS; i++) {
    if (t >= span.y || through < 0.006) break;
    vec3 p = from + dir * t;
    vec4 l = nebulaLight(p);
    float ds = NEBULA_STEP + t * NEBULA_GROW;
#if defined(NEBULA_LARGE) && !defined(NEBULA_CHEAP)
    ds = min(ds, 0.0003 + t * 0.07);
#endif
    if (l.a > ds) { t += l.a; continue; }                           // leap over empty space
    ds = min(ds, span.y - t);                                       // stop exactly on solid things, so they cut in softly
    p += dir * ds * first;
    vec2 d = nebulaDensity(p, t, ds);
    float keep = exp(-d.y * ds);
    // light given off inside this step, dimmed by the dust in the same step
    float share = d.y * ds > 1e-3 ? (1.0 - keep) / d.y : ds;
    light += through * share * d.x * l.rgb * nebulaPhase(p, dir);
    through *= keep;
    t += ds;
  }
  return vec4(light, through);
}

// How much of a star's light comes through to the eye: for stars inside the nebula, once per star in the vertex shader.
float nebulaBetween(vec3 eye, vec3 star) {
  vec3 way = star - eye;
  vec2 span = nebulaCross(eye, normalize(way));
  float len = length(way), a = span.x, b = min(span.y, len), sum = 0.0;
  if (b <= a) return 1.0;
  for (int i = 0; i < 48; i++) {
    float d = textureLod(uDensity, eye + way / len * mix(a, b, (float(i) + 0.5) / 48.0), 0.0).g;
    sum += d * d;
  }
  return exp(-sum / 48.0 * uScale.y * (b - a));
}

// A number from 0 to 1 for the jitter. Neighbors differ as much as possible, so a small blur hides it.
float nebulaJitter(vec2 pixel) { return fract(52.9829189 * fract(dot(floor(pixel), vec2(0.06711056, 0.00583715)))); }
