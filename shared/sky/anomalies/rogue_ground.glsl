// What the two places to land on the rogue planet need beside their models: ice that one can look into, the light from the glowing floor of the crack, and the vapor that rises from it.
// Needs common.glsl and glow.glsl. 1 unit = 1 m, y up, x along the crack, as in rogue_planet/rogue_planet_crack.glb and rogue_planet_dark.glb.

const vec2 ROGUE_WALLS = vec2(0.0, -170.0);          // z of the two edges of the crack where x = 0
const float ROGUE_FLOOR = -246.0;
const vec3 ROGUE_FIRE = vec3(1.0, 0.24, 0.05);       // color of ground at 1,370 K

// How the crack wanders from side to side: the same formula as line() in build_rogue_planet.py
float rogueLine(float x) { return (1.0 - exp(-x * x / 490000.0)) * (150.0 * sin(x / 2300.0 + 0.4) + 45.0 * sin(x / 610.0)); }

// The light that falls on a surface at p that faces n, to multiply with its color. The floor counts as an endless glowing strip, which has an exact sum; vapor swallows it on the way up
vec3 rogueGlowOn(vec3 p, vec3 n) {
  float y = p.y + p.x * p.x / 1.58e7, z = p.z - rogueLine(p.x), up = max(y - ROGUE_FLOOR, 1.0), wide = 84.0, mid = (ROGUE_WALLS.x + ROGUE_WALLS.y) * 0.5;
  float a = atan(mid - wide * 0.5 - z, up), b = atan(mid + wide * 0.5 - z, up), flat_ = length(n.yz), face = atan(n.z, -n.y);      // angles from straight down
  a = clamp(a, face - 1.5708, face + 1.5708); b = clamp(b, face - 1.5708, face + 1.5708);
  return ROGUE_FIRE * 0.5 * flat_ * max(sin(b - face) - sin(a - face), 0.0) * 9.0 * exp(-up / 46.0) * smoothstep(-20.0, -70.0, y);
}

// Ice and frost close up. p = place, n = its normal, view = the way the eye looks, color = from the picture (linear), clear = 0 frost, 1 ice, wide = size of a pixel there (m).
// Changes the normal n and the roughness; returns the color, with the cracks and bubbles that lie inside the ice
vec3 rogueIce(vec3 p, inout vec3 n, vec3 view, vec3 color, float clear, inout float rough, float wide) {
  float blue = clear * smoothstep(0.10, 0.34, (color.b - color.r) / max(color.b, 0.02));                                            // white ice is full of bubbles and hides what is in it
  float fine = smoothstep(0.03, 0.002, wide), e = max(wide, 0.0035); vec3 g = vec3(0.0);
  if (fine > 0.0) {                                                                                                                // unevenness smaller than a hand
    float a = skyNoise(p, 1.9, wide).y, b = skyNoise(p + 0.5, 0.43, wide).x; vec2 k = vec2(e, 0.0);
    g = vec3(skyNoise(p + k.xyy, 1.9, wide).y, skyNoise(p + k.yxy, 1.9, wide).y, skyNoise(p + k.yyx, 1.9, wide).y) - a; g *= 0.5; g += 0.22 * (vec3(skyNoise(p + 0.5 + k.xyy, 0.43, wide).x, skyNoise(p + 0.5 + k.yxy, 0.43, wide).x, skyNoise(p + 0.5 + k.yyx, 0.43, wide).x) - b);
    n = normalize(n - (g - n * dot(g, n)) * (0.040 / e) * fine * mix(1.0, 0.45, blue)); color *= mix(1.0, 0.80 + 0.42 * a, fine * (1.0 - blue * 0.5));
  }
  if (blue < 0.01) return color;
  vec3 in_ = refract(view, n, 0.763), sum = vec3(0.0); float see = 1.0;
  for (int i = 0; i < 4; i++) {
    float deep = 0.05 * pow(2.6, float(i)); vec3 q = p + in_ * deep; float w = max(wide, deep * 0.02); vec2 s = skyNoise(q * vec3(1.0, 0.7, 1.0), 2.6, w), t = skyNoise(q + 3.1, 0.55, w);
    float split = smoothstep(0.045 + w, 0.0, abs(s.x - 0.5 + 0.12 * (t.x - 0.5))) * smoothstep(0.35, 0.6, t.y + 0.25 * s.y), air = smoothstep(0.72, 0.85, t.y) * 0.35;      // old breaks as pale sheets, air as milky knots
    sum += see * clamp(split * 0.75 + air, 0.0, 1.0) * mix(vec3(0.62, 0.80, 0.90), vec3(0.12, 0.38, 0.55), float(i) / 3.0); see *= 1.0 - 0.6 * clamp(split + air, 0.0, 1.0);
  }
  rough = mix(rough, 0.10, blue * 0.6);
  return mix(color, color * (0.45 + 0.35 * see) + sum * 0.5, blue);
}

// Old salt on the walls of the niche, looked at from three sides and blended, so that it is stretched nowhere. rel = the place seen from the eye, along the same axes as p (see rogueSalt); n = normal of the model, without its picture, and gets the relief of the picture. Goes before rogueIce()
vec3 rogueOldSalt(vec3 p, vec3 rel, inout vec3 n, sampler2D picture, sampler2D bumps) {
  vec3 q = p / 4.0, qx = dFdx(rel) / 4.0, qy = dFdy(rel) / 4.0, w = pow(abs(normalize(cross(qx, qy))), vec3(4.0)); w /= w.x + w.y + w.z; const vec2 k = vec2(1.0, -1.0);      // the picture is 4 m wide
  vec3 c = w.x * textureGrad(picture, q.zy * k, qx.zy * k, qy.zy * k).rgb + w.y * textureGrad(picture, q.xz, qx.xz, qy.xz).rgb + w.z * textureGrad(picture, q.xy * k, qx.xy * k, qy.xy * k).rgb;
  vec2 a = textureGrad(bumps, q.zy * k, qx.zy * k, qy.zy * k).xy * 2.0 - 1.0, b = textureGrad(bumps, q.xz, qx.xz, qy.xz).xy * 2.0 - 1.0, d = textureGrad(bumps, q.xy * k, qx.xy * k, qy.xy * k).xy * 2.0 - 1.0;
  n = normalize(n + w.x * vec3(0.0, a.y, a.x) + w.y * vec3(b.x, 0.0, -b.y) + w.z * vec3(d.x, d.y, 0.0)); return c;
}

// Salt: a cube that one can look into, clear in parts, with clouds in uneven sheets along its faces and veils of tiny bubbles. rel = the place seen from the eye, along the same axes as p; take it from the place in view space, for far from 0 the numbers are too coarse.
// uv = its place in the salt's picture: each quarter is one face of a crystal from edge to edge, so the distance to the edges and the size of the crystal follow from it. tint = color of the crystal from its points (linear), which also tells one crystal from another; film = color from the picture.
// n comes with the relief of the picture and gets round edges. rough comes from the picture: where it is dull one can't look in. edge: how near the point is to an edge of its face (0 to 1), for rogueSaltThrough()
vec3 rogueSalt(vec3 p, vec3 rel, inout vec3 n, vec3 view, vec2 uv, vec3 tint, vec3 film, inout float rough, float wide, out float edge) {
  vec3 px = dFdx(rel), py = dFdy(rel), N = normalize(cross(px, py)); N *= -sign(dot(N, view)); vec3 r1 = cross(py, N), r2 = cross(N, px); vec2 ux = dFdx(uv), uy = dFdy(uv), tile = floor(uv * 2.0), f = (uv * 2.0 - tile - 0.02) / 0.96; float det = dot(px, r1);
  mat2x3 along = mat2x3(r1 * ux.x + r2 * uy.x, r1 * ux.y + r2 * uy.y); along *= 2.0 / (0.96 * (abs(det) < 1e-12 ? 1e-12 : det));                   // how the place on the face changes with each meter
  float size = clamp(1.0 / max(length(along[0]), 1e-3), 0.005, 1.0); size = exp2(floor(log2(size) * 12.0 + 0.5) / 12.0);
  vec2 rim = min(f, 1.0 - f); float round_ = min(0.0030, size * 0.07); vec2 bend = sign(f - 0.5) * smoothstep(vec2(round_), vec2(0.0), rim * size) * smoothstep(round_ * 1.5, round_ * 0.4, wide); n = normalize(n + (along[0] * bend.x + along[1] * bend.y) * size * 0.8);
  vec3 in_ = refract(view, n, 0.65), go = vec3(in_ * along * size, max(-dot(in_, N), 0.2)), from = vec3(f, 0.0), own = fxRandom(dot(floor(tint * 255.0 + 0.5), vec3(1.0, 7.0, 49.0)));      // the line of sight inside a cube of size 1
  vec2 side = (step(0.0, go.xy) - f) / (abs(go.xy) + 1e-4) * sign(go.xy + 1e-5); float leave = min(1.0 / go.z, max(min(side.x, side.y), 0.0)), see = 1.0; vec3 sum = vec3(0.0), here = p + own * 7.0;
  for (int i = 0; i < 3; i++) {                                                                                              // sheets of cloud, from times when it grew fast
    float at = 0.10 + 0.55 * own[i], way = i == 0 ? go.z : i == 1 ? go.x : go.y, t = (at - (i == 0 ? 0.0 : f[i - 1])) / (abs(way) < 1e-3 ? 1e-3 : way); if (t <= 0.0 || t > leave) continue;
    vec2 s = skyNoise(here + in_ * t * size, size * 1.7, wide), b = skyNoise(here + in_ * (t + 0.5 * (s.y - 0.5)) * size, size * 0.28, wide);
    float a = smoothstep(0.44, 0.70, s.x + 0.35 * (b.x - 0.5)) * (0.14 + 0.46 * b.y) * smoothstep(0.0, 0.12, leave - t) * smoothstep(0.03, 0.25, abs(way)); sum += see * a * vec3(0.93, 0.95, 0.97); see *= 1.0 - a;
  }
  for (int i = 0; i < 2; i++) {                                                                                              // old breaks that healed: curved veils of bubbles
    vec3 o = normalize(own.yzx - 0.5 + vec3(0.31, float(i) - 0.5, 0.17)); float way = dot(go, o), t = dot(0.30 + 0.40 * own.zxy - from, o) / (abs(way) < 0.05 ? 0.05 : way); vec2 s = skyNoise(here + in_ * t * size, size * 1.1, wide); t += (s.x - 0.5) * 0.55; if (t <= 0.0 || t > leave) continue;
    float body = smoothstep(0.40, 0.60, s.y), dots = smoothstep(0.58, 0.78, skyNoise(here + in_ * t * size, 0.030, wide).x); float a = body * (0.09 + 0.34 * dots) * smoothstep(0.0, 0.05, leave - t); sum += see * a * vec3(0.96, 0.98, 1.0); see *= 1.0 - a;
  }
  for (int i = 0; i < 3; i++) {                                                                                              // milk, thickest somewhere about the middle
    float t = leave * (float(i) + 0.5) / 3.0; vec3 q = from + go * t; float a = 1.0 - exp(-leave * 0.8 * smoothstep(0.50, 0.95, skyNoise(here + in_ * t * size + 2.3, size * 2.2, wide).x + 0.55 * (0.42 - length(q - 0.35 - 0.30 * own)))); sum += see * a * vec3(0.88, 0.90, 0.92); see *= 1.0 - a;
  }
  vec3 o = from + go * leave, d = min(o, 1.0 - o); float two = d.x + d.y + d.z - max(d.x, max(d.y, d.z)) - min(d.x, min(d.y, d.z)), far = skyNoise(here + in_ * leave * size, size * 0.55, wide).x;                      // the far faces, seen through the clear part, and where they meet
  float back = mix(0.27, 0.48, smoothstep(0.25, 0.75, far)) * (d.z < min(d.x, d.y) ? 0.85 : d.x < d.y ? 1.20 : 0.70); edge = smoothstep(0.16, 0.0, min(rim.x, rim.y));
  sum += see * (vec3(0.84, 0.94, 1.0) * back + 0.45 * smoothstep(0.035, 0.0, two) * smoothstep(0.40, 0.60, far)); float dull = smoothstep(0.20, 0.75, rough); rough = max(rough, 0.07 + 0.10 * (1.0 - see));
  return tint * mix(sum * film, film * 0.80, dull * 0.45);
}

// Light that goes through the salt, for each lamp, to multiply with the lamp's light and to add: light = the way to the lamp, edge = from rogueSalt(). Give it the lamp's light without its shadow, or the crystal's own shadow puts it out
vec3 rogueSaltThrough(vec3 light, vec3 n, vec3 view, vec3 color, float edge) {
  float on = pow(max(dot(view, normalize(light - n * 0.35)), 0.0), 4.0), soft = max(0.45 - dot(n, light), 0.0) * 0.16;         // on: the lamp stands behind it; soft: what seeps round to the side away from the lamp
  return color * mix(vec3(1.0, 0.80, 0.62), vec3(1.0, 0.95, 0.90), edge) * (on * (0.5 + 1.4 * edge) + soft * 2.0) * 0.318;
}

// Vapor between the eye and solid (m): thick and lit near the floor, thin and grey where it leaves the crack
vec4 rogueVapor(vec3 from, vec3 dir, float solid, float pixel, float jitter) {
  vec4 sum = vec4(0.0, 0.0, 0.0, 1.0); float end = min(solid, 9000.0), s0 = 0.0, mid = (ROGUE_WALLS.x + ROGUE_WALLS.y) * 0.5;
  int steps = int(min(4.0 + 0.8 * sqrt(end), 28.0));                                          // a wall close by needs few: 5 at 3 m, all 28 from 900 m on
  for (int i = 0; i < steps; i++) {
    float s1 = end * pow(float(i + 1) / float(steps), 2.6), at = mix(s0, s1, jitter), ds = s1 - s0; s0 = s1; vec3 p = from + dir * at; float y = p.y + p.x * p.x / 1.58e7, off = (p.z - rogueLine(p.x) - mid) / (85.0 + 0.16 * max(y, 0.0));
    float thick = exp(-off * off * 1.9) * exp(-max(y, 0.0) / 420.0); if (thick < 0.004 || y > 4000.0) continue;
    vec2 a = skyNoise(vec3(p.x, y * 0.35 - uTime * 9.0, p.z) * 0.001, 1.10, pixel * at * 0.001), b = skyNoise(vec3(p.x, y * 0.5 - uTime * 14.0, p.z) * 0.001, 0.21, pixel * at * 0.001);
    float deep = exp(-max(y - ROGUE_FLOOR, 0.0) / 48.0), d = thick * smoothstep(0.46, 0.74, a.x * 0.65 + b.x * 0.45) * (0.35 + 1.1 * b.y) * (0.0016 + 0.0035 * deep), cut = exp(-d * ds);
    sum.rgb += sum.a * (1.0 - cut) * (ROGUE_FIRE * (0.004 + 1.3 * deep) + vec3(0.050, 0.056, 0.064)); sum.a *= cut;
  }
  return sum;
}
