// What damage leaves on a surface: a flat decal, or part of the surface's own material. Needs common.glsl.
// Work in the plane of the surface: x and y in meters from the middle of the mark, z out of the surface.

struct Mark {
  vec3 color;      // of the mark
  float cover;     // how much of the surface below it hides, 0 to 1
  vec3 glow;       // light to add
  float deep;      // 1 = a hole: show markInside there, or cut it out
  float height;    // m, for the normal: see markNormal
};

const int MARK_MELT = 0;     // a shot melted metal
const int MARK_STONE = 1;    // a shot broke stone
const int MARK_CLOTH = 2;    // a shot burned cloth
const int MARK_GROUND = 3;   // ground under an engine. age: seconds since the engine stopped; below 0 it still burns
const int MARK_SCORCH = 4;   // soot, thrown outward
const int MARK_DENT = 5;     // pushed in and scraped
const int MARK_HOLE = 6;     // blown or burned through a hull, with a molten rim
const int MARK_BULLET = 7;   // a small hole in metal, cold
const int MARK_TRAIL = 8;    // cut by a beam that moved along x. size: half its width. Give its length and speed to markTrail

Mark markNone() { return Mark(vec3(0.0), 0.0, vec3(0.0), 0.0, 0.0); }

// age: seconds since the hit. size: radius (m). core: the weapon's own color, for the first moment
Mark mark(int kind, vec2 at, float size, float age, float seed, vec3 core) {
  vec2 n = fxNoise(vec3(at / size * 0.16, seed)), f = fxNoise(vec3(at / size * 0.75, seed + 0.4));
  float r0 = length(at) / size, r = r0 * (1.0 + (n.x - 0.5) * 0.9 + (f.y - 0.5) * 0.35), t = max(age, 0.0);
  vec2 way = at / max(length(at), 1e-5);
  float rays = fxNoise(vec3(way, seed * 3.0) * 0.55).y;
  Mark m = markNone(); m.color = vec3(0.012, 0.011, 0.010);
  if (kind == MARK_MELT) {                                                           // a pit with a raised lip, soot around it
    float pit = 1.0 - smoothstep(0.24, 0.30, r), lip = exp(-pow((r - 0.31) / 0.05, 2.0));
    float soot = (1.0 - smoothstep(0.3, 0.75 + rays * 0.9, r)) * 0.85;
    float blue = exp(-pow((r - 0.55) / 0.12, 2.0)) * 0.5;                            // colors that heat leaves on steel
    m.cover = clamp(max(pit, soot * 0.8) + lip * 0.5, 0.0, 1.0);
    m.color = mix(m.color, vec3(0.16, 0.15, 0.15), lip) + vec3(0.03, 0.035, 0.09) * blue; m.deep = 0.0; m.height = (lip * 0.06 - pit * 0.10) * size;
    float crust = smoothstep(0.42, 0.62, f.x * 0.5 + f.y * 0.5);
    m.glow = fxHeat(1.15 * exp(-r * r * 3.0) * exp(-t * 0.95) * (0.55 + 0.6 * crust)) * (pit * 0.8 + lip + 0.25 * (1.0 - smoothstep(0.3, 0.7, r)));
    m.glow += core * 5.0 * exp(-t * 26.0) * (1.0 - smoothstep(0.2, 0.5, r));
  } else if (kind == MARK_STONE) {                                                   // fresh, paler stone in a broken bowl
    float bowl = 1.0 - smoothstep(0.42, 0.60, r + (f.x - 0.5) * 0.5), dust = (1.0 - smoothstep(0.5, 1.0 + rays * 0.7, r)) * 0.45;
    m.color = mix(vec3(0.34, 0.32, 0.29), vec3(0.20, 0.185, 0.165) * (0.55 + f.y), bowl); m.cover = max(bowl, dust);
    m.color = mix(m.color, vec3(0.03), exp(-r * r * 20.0) * 0.8); m.height = -bowl * (0.22 + 0.16 * f.y) * size;
    m.glow = fxHeat(0.9 * exp(-r * r * 16.0) * exp(-t * 2.2));
  } else if (kind == MARK_CLOTH) {                                                   // a hole that creeps outward with a thin ember edge
    float grow = 0.20 + 0.20 * (1.0 - exp(-t * 0.8)), hole = 1.0 - smoothstep(grow - 0.015, grow + 0.015, r);
    float char_ = 1.0 - smoothstep(grow, grow + 0.30, r), edge = exp(-pow((r - grow - 0.02) / 0.022, 2.0));
    m.color = mix(vec3(0.05, 0.035, 0.025), vec3(0.006), max(hole, char_ * char_)); m.cover = max(hole, char_ * 0.95); m.deep = hole;
    m.glow = fxHeat(0.72 * smoothstep(0.3, 0.7, f.x + 0.18) * exp(-t * 0.42)) * edge;
    m.glow += core * 3.0 * exp(-t * 26.0) * (1.0 - smoothstep(0.1, 0.4, r));
  } else if (kind == MARK_GROUND) {                                                  // glows while it burns, then cools from its edge
    float heat = exp(-r * r * 2.6) * (age < 0.0 ? 1.0 : exp(-t * 0.55)) * (0.72 + 0.5 * f.x);
    m.cover = (1.0 - smoothstep(0.35, 1.15, r)) * (0.55 + 0.3 * rays); m.color = vec3(0.035, 0.030, 0.026);
    m.glow = fxHeat(heat * 0.92);
  } else if (kind == MARK_SCORCH) {                                                  // thick in the middle, streaks toward the edge, paint blistered
    float streak = 0.35 + 0.95 * smoothstep(0.30, 0.72, rays * 0.7 + n.y * 0.3), body = 1.0 - smoothstep(0.25, max(streak, 0.4), r0 * (1.0 + (f.x - 0.5) * 0.35));
    float blister = smoothstep(0.52, 0.62, f.y) * smoothstep(0.9, 0.3, r0);
    m.cover = clamp(body * (0.55 + 0.45 * n.x) + 0.35 * exp(-r0 * r0 * 5.0), 0.0, 0.96) * smoothstep(0.0, 0.12, body);
    m.color = mix(vec3(0.045, 0.038, 0.032), vec3(0.010), smoothstep(0.2, 0.9, body)); m.height = blister * 0.004 * size;
    m.glow = fxHeat(0.55 * exp(-t * 1.6) * smoothstep(0.55, 0.75, f.x) * exp(-r0 * r0 * 9.0));
  } else if (kind == MARK_DENT) {                                                    // a bowl, a crease across it, paint gone at the edge of both
    float q = r0 * (1.0 + (n.x - 0.5) * 0.7), bowl = (1.0 - smoothstep(0.20, 0.82, q)) * (0.85 + 0.3 * n.y), fold = at.y / size + (n.y - 0.5) * 0.5, crease = exp(-fold * fold * 260.0) * (1.0 - smoothstep(0.35, 0.85, r0));
    float rub = smoothstep(0.52, 0.70, fxNoise(vec3(at.x / size * 0.10, at.y / size * 2.6, seed + 0.2)).y) * (1.0 - smoothstep(0.15, 0.6, r0));
    float chip = smoothstep(0.60, 0.63, fxNoise(vec3(at / size * 1.6, seed + 0.9)).y * 0.6 + f.y * 0.4) * exp(-pow((q - 0.62) / 0.16, 2.0)), folds = (f.y - 0.5) * exp(-pow((q - 0.5) / 0.28, 2.0));
    m.height = -(bowl * 0.30 + crease * 0.03 + folds * 0.07) * size; m.cover = clamp(rub * 0.28 + max(crease * 0.7, chip) * 0.85 + bowl * 0.10, 0.0, 1.0);
    m.color = mix(vec3(0.24, 0.23, 0.22), vec3(0.05, 0.045, 0.04), step(0.5, f.x) * 0.6 + rub * 0.3);
  } else if (kind == MARK_HOLE) {                                                    // torn petals bent outward, slag at the rim, soot and blued steel around it
    float a = rays * 0.34 + (n.x - 0.5) * 0.34 + (f.y - 0.5) * 0.10, edge = 0.46 + a * 0.55, q = r0 - edge;
    float hole = 1.0 - smoothstep(-0.008, 0.008, q), rim = exp(-pow((q - 0.035) / 0.045, 2.0)) * step(0.0, q + 0.01);
    float tear = exp(-pow((fract(rays * 7.0 + seed) - 0.5) / 0.05, 2.0)) * exp(-max(q, 0.0) * 9.0);
    float soot = 1.0 - smoothstep(0.05, 0.25 + rays * 0.85, q), blue = exp(-pow((q - 0.24) / 0.09, 2.0));
    m.deep = hole; m.cover = clamp(max(hole, max(soot * 0.85, rim)), 0.0, 1.0); m.height = (exp(-max(q, 0.0) * 9.0) * 0.16 - tear * 0.08 + rim * 0.04 * (f.x - 0.3)) * size;
    m.color = mix(vec3(0.014, 0.013, 0.012), vec3(0.13, 0.12, 0.115), rim * (0.4 + 0.6 * f.x)) + vec3(0.02, 0.025, 0.07) * blue * (1.0 - soot * 0.5);
    float keep = 0.55 + 0.9 * f.x;                                                   // thick slag stays hot for longer
    m.glow = fxHeat(1.12 * exp(-max(q, 0.0) * 8.5) * exp(-t * 0.16 / keep)) * (1.0 - hole) * (0.35 + 0.9 * f.x);
    m.glow += core * 4.0 * exp(-t * 14.0) * exp(-abs(q) * 7.0);
  } else if (kind == MARK_BULLET) {                                                  // bare metal, a dark hole, a few cracks in the paint
    float q = r0 * (1.0 + (f.y - 0.5) * 0.22), hole = 1.0 - smoothstep(0.24, 0.27, q), cone = (1.0 - smoothstep(0.27, 0.52, q)) * (1.0 - hole);
    float crack = exp(-pow((fract(rays * 5.0 + seed) - 0.5) / 0.045, 2.0)) * (1.0 - smoothstep(0.5, 0.95, q)), chip = 1.0 - smoothstep(0.50, 0.54, q + (rays - 0.5) * 0.5);
    m.deep = hole; m.cover = clamp(max(chip, crack * 0.7), 0.0, 1.0); m.height = (-cone * 0.18 - hole * 0.3) * size;
    m.color = mix(vec3(0.21, 0.20, 0.195), vec3(0.34, 0.33, 0.32), cone) * (1.0 - hole * 0.97) * (0.6 + 0.7 * f.x);
    m.glow = fxHeat(0.75 * exp(-t * 5.0)) * cone;
  }
  return m;
}

// A cut that a beam draws along +x from 0. size: half width (m). far: how far the beam has come (m). speed: m/s. lasts: seconds since the beam went out, below 0 while it burns
Mark markTrail(vec2 at, float size, float far, float speed, float lasts, float seed, vec3 core) {
  vec2 n = fxNoise(vec3(at / size * 0.07, seed)), f = fxNoise(vec3(at / size * 0.33, seed + 0.3));
  float x = clamp(at.x, 0.0, max(far, 0.0)), d = length(vec2(at.x - x, at.y + (n.x - 0.5) * size * 0.7)) / size, age = (far - x) / max(speed, 0.01) + max(lasts, 0.0);
  float groove = 1.0 - smoothstep(0.30, 0.44, d + (f.y - 0.5) * 0.25), lip = exp(-pow((d - 0.52) / 0.13, 2.0)) * (0.5 + f.x), soot = 1.0 - smoothstep(0.6, 1.9 + n.y * 1.6, d);
  Mark m = markNone();
  if (far <= 0.0) return m;
  m.cover = clamp(max(groove, max(lip * 0.8, soot * 0.72)), 0.0, 1.0); m.color = mix(vec3(0.013), vec3(0.15, 0.14, 0.135), lip * 0.8); m.height = (lip * 0.25 - groove * 0.45) * size;
  m.glow = fxHeat(1.25 * exp(-d * d * 1.5) * exp(-age * (0.55 + 0.5 * f.x)) * (0.75 + 0.45 * f.y)) * (groove + lip * 0.6 + 0.12);
  if (lasts < 0.0) { float tip = length(at - vec2(far, 0.0)) / size; m.glow += (core * 9.0 + 6.0) * exp(-tip * tip * 1.3); }
  return m;
}

// The normal of the marked surface, in the same plane space. Give it the heights at the place, and a small step e (m) along x and along y.
vec3 markNormal(float here, float right, float up, float e) { return normalize(vec3(here - right, here - up, e)); }

// What shows through a hole: frames, pipes and a far deck in the dark, lit by the hot rim. ray: from the viewer into the surface (z below 0), length 1.
vec3 markInside(vec2 at, vec3 ray, float size, float age, float seed, vec3 lit) {
  vec3 rim = fxHeat(1.0 * exp(-max(age, 0.0) * 0.16)) * 0.16, sum = vec3(0.0);
  float open = 1.0, slant = max(-ray.z, 0.12);
  for (int i = 0; i < 3; i++) {
    float deep = size * (0.16 + 0.42 * float(i)), pitch = size * (0.62 + 0.13 * float(i));
    vec2 p = at + ray.xy / slant * deep + seed * 7.0; float side = i == 1 ? p.y : p.x, along = i == 1 ? p.x : p.y, x = abs(fract(side / pitch) - 0.5) * 2.0;
    float wide = i == 2 ? 0.55 : 0.20, on = 1.0 - smoothstep(wide, wide + 0.05, x), curve = sqrt(max(1.0 - pow(x / (wide + 0.05), 2.0), 0.0)), worn = 0.5 + fxNoise(vec3(side, along * 0.3, float(i)) / size * 0.4).x;
    vec2 here = at + ray.xy / slant * deep; float falls = exp(-dot(here, here) / (size * size) * 0.9) / (1.0 + deep * deep / (size * size) * 5.0);
    sum += open * on * vec3(0.10, 0.095, 0.09) * worn * (lit * 0.5 * falls + rim * falls * 5.0) * (0.35 + 0.65 * curve); open *= 1.0 - on;
  }
  return sum;
}
