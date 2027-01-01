// What an impact leaves on a surface: a flat decal. Needs common.glsl.

uniform float uSurface;    // 0 metal, 1 rock, 2 cloth, 3 ground under an engine
uniform float uAge;        // seconds since the hit; for the ground, seconds since the engine stopped (below 0: still burning)
uniform float uSize;       // radius of the mark (m)
uniform float uSeed;
uniform vec3 uCore;        // the shot's own color

struct Mark { vec3 color; float cover; vec3 glow; float deep; };   // deep: 1 = a hole, for the normal or for showing what lies behind

// at: meters from the middle, in the plane of the surface
Mark mark(vec2 at) {
  vec2 n = fxNoise(vec3(at / uSize * 0.16, uSeed)), f = fxNoise(vec3(at / uSize * 0.75, uSeed + 0.4));
  float r = length(at) / uSize * (1.0 + (n.x - 0.5) * 0.9 + (f.y - 0.5) * 0.35), a = atan(at.y, at.x), t = max(uAge, 0.0);
  float rays = fxNoise(vec3(cos(a), sin(a), uSeed * 3.0) * 0.55).y;
  Mark m;
  m.color = vec3(0.012, 0.011, 0.010); m.glow = vec3(0.0);
  if (uSurface < 0.5) {                                                              // melted metal with a raised lip, soot thrown outward
    float pit = 1.0 - smoothstep(0.24, 0.30, r), lip = exp(-pow((r - 0.31) / 0.05, 2.0));
    float soot = (1.0 - smoothstep(0.3, 0.75 + rays * 0.9, r)) * 0.85;
    float blue = exp(-pow((r - 0.55) / 0.12, 2.0)) * 0.5;                            // colors that heat leaves on steel
    m.cover = clamp(max(pit, soot * 0.8) + lip * 0.5, 0.0, 1.0);
    m.color = mix(m.color, vec3(0.16, 0.15, 0.15), lip) + vec3(0.03, 0.035, 0.09) * blue; m.deep = pit;
    m.glow = fxHeat(1.15 * exp(-r * r * 3.0) * exp(-t * 0.95)) * (pit * 0.8 + lip + 0.25 * (1.0 - smoothstep(0.3, 0.7, r)));
    m.glow += uCore * 5.0 * exp(-t * 26.0) * (1.0 - smoothstep(0.2, 0.5, r));
  } else if (uSurface < 1.5) {                                                       // fresh, paler stone in a broken bowl
    float bowl = 1.0 - smoothstep(0.42, 0.60, r + (f.x - 0.5) * 0.5), dust = (1.0 - smoothstep(0.5, 1.0 + rays * 0.7, r)) * 0.45;
    m.color = mix(vec3(0.34, 0.32, 0.29), vec3(0.20, 0.185, 0.165) * (0.55 + f.y), bowl); m.cover = max(bowl, dust); m.deep = bowl * (1.0 - r);
    m.color = mix(m.color, vec3(0.03), exp(-r * r * 20.0) * 0.8);
    m.glow = fxHeat(0.9 * exp(-r * r * 16.0) * exp(-t * 2.2));
  } else if (uSurface < 2.5) {                                                       // a burnt hole that creeps outward with a thin ember edge
    float grow = 0.20 + 0.20 * (1.0 - exp(-t * 0.8)), hole = 1.0 - smoothstep(grow - 0.015, grow + 0.015, r);
    float char_ = 1.0 - smoothstep(grow, grow + 0.30, r), edge = exp(-pow((r - grow - 0.02) / 0.022, 2.0));
    m.color = mix(vec3(0.05, 0.035, 0.025), vec3(0.006), max(hole, char_ * char_)); m.cover = max(hole, char_ * 0.95); m.deep = hole;
    m.glow = fxHeat(0.72 * smoothstep(0.3, 0.7, f.x + 0.18) * exp(-t * 0.42)) * edge;
    m.glow += uCore * 3.0 * exp(-t * 26.0) * (1.0 - smoothstep(0.1, 0.4, r));
  } else {                                                                           // ground baked by an exhaust: glows while it burns, then cools from its edge
    float heat = exp(-r * r * 2.6) * (uAge < 0.0 ? 1.0 : exp(-t * 0.55)) * (0.72 + 0.5 * f.x);
    m.cover = (1.0 - smoothstep(0.35, 1.15, r)) * (0.55 + 0.3 * rays); m.color = vec3(0.035, 0.030, 0.026); m.deep = 0.0;
    m.glow = fxHeat(heat * 0.92);
  }
  return m;
}
