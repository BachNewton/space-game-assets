// A planet without a sun, frozen and dark. Its air lies on the ground as frost. Where its moon pulls hardest the crust is open in two long systems of cracks.
// Needs common.glsl and glow.glsl. 1 unit = the planet's radius, it stands at 0. roguePlanet() draws everything; rogueRift(), rogueSkin() and rogueHeat() give the surface alone, for a model.

uniform vec4 uStarlight;     // all the light there is from outside: color, and how much of it comes from uSkyWay
uniform vec3 uSkyWay;        // the way to the brightest part of the galaxy
uniform vec4 uCracks;        // temperature (K), brightness, width, height of the vapor
uniform vec4 uRifts[4];      // two systems, two lines each: the axis of the great circle that it follows, half its length (radians); the direction of its middle, how warm (0 to 1)
uniform vec4 uMoon;          // where the moon stands, and its radius
uniform vec4 uLampAt;        // the ship's lamps: place, brightness (0 = off)
uniform float uScan;         // 0 what the eye sees, 1 the picture in infrared

#ifdef ROGUE_FAR
const int ROGUE_STEPS = 7;
#else
const int ROGUE_STEPS = 16;
#endif

// Distance to the nearest crack in its own half widths (x), and how close the warm zone is (y: 0 to 1)
vec2 rogueRift(vec3 n, float pixel) {
  vec2 a = skyNoise(n, 1.9, pixel), b = skyNoise(n, 0.47, pixel), c = skyNoise(n + 0.3, 0.12, pixel), f = skyNoise(n, 0.031, pixel); float best = 1e3, warm = 0.0;
  for (int i = 0; i < 2; i++) {
    vec3 axis = uRifts[i * 2].xyz, mid = uRifts[i * 2 + 1].xyz; float half_ = uRifts[i * 2].w, heat = uRifts[i * 2 + 1].w, along = atan(dot(n, cross(axis, mid)), dot(n, mid)), ends = smoothstep(half_, half_ * 0.72, abs(along) + (b.x - 0.5) * 0.25);
    float off = dot(n, axis) + (a.x - 0.5) * 0.34 + (b.x - 0.5) * 0.10 + (c.x - 0.5) * 0.030 + (f.x - 0.5) * 0.008, zone = exp(-abs(off) / 0.055) * ends;
    float w = uCracks.z * (0.30 + 1.5 * smoothstep(0.35, 0.65, b.y)) * ends + 1e-5, one = abs(off) / w, two = abs(off - 0.030 - 0.035 * (b.x - 0.3)) / (w * 0.45), three = abs(off + 0.045 + 0.05 * (c.x - 0.5)) / (w * 0.35);      // one long crack, with two thinner ones beside it
    float branch = abs(c.x - 0.5 + (f.x - 0.5) * 0.3) / (w * 3.5 * zone * zone * zone + 1e-5);
    best = min(best, min(min(one, two), min(three, branch))); warm = max(warm, zone * heat);
  }
  return vec2(best, warm);
}
// Color of the frost and rock (rgb) and height (a)
vec4 rogueSkin(vec3 n, vec2 rift, float pixel) {
  vec2 a = skyNoise(n, 1.3, pixel), b = skyNoise(n + a.x * 0.12, 0.34, pixel), c = skyNoise(n + b.x * 0.02, 0.085, pixel), f = skyNoise(n, 0.019, pixel);
  float range = smoothstep(0.50, 0.66, a.x * 0.55 + b.x * 0.45), plain = smoothstep(0.58, 0.40, a.x), old = smoothstep(0.56, 0.68, a.x * 0.6 + b.x * 0.4);
  vec3 frost = mix(vec3(0.74, 0.77, 0.82), vec3(0.80, 0.75, 0.69), smoothstep(0.35, 0.65, a.y)), tar = vec3(0.30, 0.19, 0.14), rock = vec3(0.16, 0.15, 0.16);      // frozen nitrogen; a rust that starlight made of it over ages; bare water ice and rock
  vec3 col = mix(frost, tar, clamp(0.30 + old * (0.15 + 0.5 * c.x) - 0.5 * plain * b.x, 0.0, 1.0)); col = mix(col, rock, range * smoothstep(0.50, 0.66, c.x * 0.6 + f.x * 0.4) * 0.55); col *= 0.80 + 0.4 * (c.x - 0.3);
  float snow = smoothstep(0.10, 0.24, rift.y * (0.35 + 1.3 * b.x) + (c.x - 0.5) * 0.10) * (1.0 - smoothstep(0.60, 0.95, rift.y)); col = mix(col * 0.55, vec3(1.0, 1.02, 1.05), clamp(snow * 1.3, 0.0, 1.0));       // vapor falls again beside the cracks, as fresh snow
  col = mix(col, vec3(0.045, 0.04, 0.04), smoothstep(5.0, 1.5, rift.x));                                                                // along their edges the ground is bare
  return vec4(col, range * (0.45 * b.x + 0.40 * c.y + 0.15 * f.y) + (1.0 - plain) * 0.15 * b.x + 0.03 * c.y);
}
vec3 rogueHeat(vec2 rift, float grain) { float core = exp(-rift.x * rift.x * 1.6); return (vec3(1.0, 0.26, 0.055) * core * (0.25 + 1.3 * grain) + vec3(1.0, 0.72, 0.30) * exp(-rift.x * rift.x * 9.0) * grain * 0.9) * uCracks.y; }

vec3 rogueLit(vec3 col, vec3 n, vec3 p, vec3 dir) {
  float sky = 0.5 + 0.5 * dot(n, uSkyWay); vec3 light = uStarlight.rgb * mix(1.0, 2.2 * sky * sky, uStarlight.w);
  if (uLampAt.w > 0.0) { vec3 w = uLampAt.xyz - p; float d = dot(w, w); light += vec3(0.95, 0.97, 1.0) * uLampAt.w * max(dot(n, w) / sqrt(d), 0.0) / (d * 60.0 + 0.02); }
  return col * light;
}
vec4 roguePlanet(vec3 from, vec3 dir, float solid, float pixel, float jitter) {
  vec2 b = skyBall(from, dir, 1.0), v = skyBall(from, dir, 1.0 + uCracks.w), m = skyBall(from - uMoon.xyz, dir, uMoon.w); vec4 sum = vec4(0.0, 0.0, 0.0, 1.0); vec3 ground = vec3(0.0); float through = 1.0;
#ifndef ROGUE_VAPOR                                                                                  // with the models in the scene, #define ROGUE_VAPOR: then this draws the vapor alone
  if (m.y > m.x && m.x > 0.0 && m.x < solid) {                                                     // the moon: small, grey, as cold as its planet
    vec3 p = from + dir * m.x, n = (p - uMoon.xyz) / uMoon.w; float near = pixel * m.x / uMoon.w; vec2 a = skyNoise(n + 0.4, 0.9, near), c = skyNoise(n, 0.21, near), e = skyNoise(n + vec3(0.01, 0.0, 0.0), 0.21, near), e2 = skyNoise(n + vec3(0.0, 0.01, 0.0), 0.21, near);
    vec3 bump = normalize(n + vec3(c.x - e.x, c.x - e2.x, 0.0) * 2.2); ground = rogueLit(mix(vec3(0.30, 0.29, 0.29), vec3(0.58, 0.58, 0.60), smoothstep(0.25, 0.75, a.x) * 0.6) * (0.75 + 0.45 * c.y), bump, p, dir) + vec3(1.0, 0.3, 0.1) * 0.004 * max(-dot(n, normalize(uMoon.xyz)), 0.0) * uCracks.y; if (uScan > 0.0) ground = mix(ground, vec3(0.05, 0.09, 0.22) * (0.5 + c.y), uScan);
    through = 0.0; solid = m.x;
  }
  bool hit = b.y > b.x && b.x > 0.0 && b.x < solid;
  if (hit) {
    vec3 n = normalize(from + dir * b.x); float mu = max(-dot(n, dir), 0.05), near = pixel * b.x / sqrt(mu), e = max(0.0022, near * 1.5); vec2 rift = rogueRift(n, near); vec4 skin = rogueSkin(n, rift, near);
    vec3 u = normalize(cross(n, vec3(0.13, 0.98, 0.11))), w = cross(n, u); float hu = rogueSkin(normalize(n + u * e), rift, near).a, hw = rogueSkin(normalize(n + w * e), rift, near).a; vec3 bump = normalize(n - (u * (hu - skin.a) + w * (hw - skin.a)) * (0.010 / e));
    float grain = skyNoise(n, 0.05, near).y; ground = rogueLit(skin.rgb, bump, n, dir) + rogueHeat(rift, grain) + skin.rgb * vec3(1.0, 0.24, 0.07) * smoothstep(0.55, 1.0, rift.y) * 0.16 * uCracks.y;
    if (uScan > 0.0) { float t = clamp(0.10 + 0.12 * (1.0 - skin.a) * skin.r + 0.75 * pow(rift.y, 1.5) + exp(-rift.x * rift.x * 0.6), 0.0, 1.0); ground = mix(ground, mix(vec3(0.03, 0.06, 0.20), mix(vec3(0.75, 0.10, 0.30), vec3(1.3, 1.0, 0.45), smoothstep(0.45, 1.0, t)), smoothstep(0.12, 0.6, t)), uScan); }
    through = 0.0; solid = b.x;
  }
#endif
  float start = max(v.x, 0.0), end = min(v.y, solid);
  if (v.y > start && end > start) for (int i = 0; i < ROGUE_STEPS; i++) {                                   // vapor rises over the cracks, lit from below, and comes down as snow
    float at = mix(start, end, (float(i) + jitter) / float(ROGUE_STEPS)), ds = (end - start) / float(ROGUE_STEPS); vec3 p = from + dir * at; float r = length(p); if (r < 1.0) continue; vec3 n = p / r; float up = (r - 1.0) / uCracks.w;
    vec2 k = rogueRift(n, 0.02); if (k.y < 0.02) continue; vec2 s = skyNoise(n + vec3(uTime * 0.0002), 0.19, pixel * at), f = skyNoise(p * vec3(1.0, 1.0, 1.0) - n * uTime * 0.0006, 0.055, pixel * at);
    float jets = smoothstep(0.40, 0.66, s.x), d = (smoothstep(0.35, 0.95, k.y) * jets * exp(-up * 2.2) * (0.2 + 1.6 * f.y) * 42.0 + k.y * exp(-up * 7.0) * 3.0) * smoothstep(1.0, 0.7, up), cut = exp(-d * ds);
    sum.rgb += sum.a * (1.0 - cut) * (vec3(1.0, 0.20, 0.045) * (exp(-up * 3.2) * 0.55 * smoothstep(0.45, 1.0, k.y) * (0.4 + f.y) + 0.03) * uCracks.y + uStarlight.rgb * 0.8) * (1.0 - uScan); sum.a *= mix(cut, 1.0, uScan);
  }
  return vec4(sum.rgb + sum.a * ground, sum.a * through);
}
