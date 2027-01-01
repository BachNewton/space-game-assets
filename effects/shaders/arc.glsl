// An electrical arc: a thin channel of hot gas that jumps from place to place, holds for some hundredths of a second and jumps again. Also lightning.
// Each arc is a strip of quads. The vertex shader places its points with arcAt, so nothing is stored. Needs common.glsl.

uniform vec3 uFrom, uTo;
uniform vec2 uArc;         // how far it strays, as a share of its length; seed
uniform vec2 uNow;         // number of this strike, and how bright it is now (0 to 1). The game counts them, and sets the point light to the same brightness: see arc.json
uniform vec3 uLight, uCore;
uniform float uGain;

// Arc 0 runs from uFrom to uTo. Arcs 1, 2, 3 ... branch off it and end in the air.
vec3 arcStray(float x, float s) {                              // a path with large and small bends. 0 at both ends
  vec3 a = vec3(fxNoise(vec3(x * 0.055, s * 0.37, 0.1)).x, fxNoise(vec3(x * 0.055, s * 0.37, 0.6)).x, 0.5) - 0.5;
  vec3 b = vec3(fxNoise(vec3(x * 0.23, s * 0.37, 0.3)).y, fxNoise(vec3(x * 0.23, s * 0.37, 0.8)).y, 0.5) - 0.5;
  vec3 c = fxRandom(floor(x * 40.0) + s * 13.0) - 0.5, d = fxRandom(floor(x * 40.0) + 1.0 + s * 13.0) - 0.5;
  return (a * 2.0 + b * 0.8 + mix(c, d, fract(x * 40.0)) * 0.11) * smoothstep(0.0, 0.12, x) * smoothstep(1.0, 0.88, x);
}
vec3 arcMain(float x, float s) {
  vec3 d = uTo - uFrom, u = normalize(cross(d, abs(d.y) < 0.9 * length(d) ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0))), v = cross(normalize(d), u), o = arcStray(x, s);
  return uFrom + d * x + (u * o.x + v * o.y) * length(d) * uArc.x;
}
// x: 0 at the start of this arc, 1 at its end
vec3 arcAt(float id, float x) {
  float s = uNow.x + uArc.y * 57.0; if (id < 0.5) return arcMain(x, s);
  vec3 r = fxRandom(id * 7.0 + s), q = fxRandom(id * 11.0 + s + 3.0) - 0.5; float root = 0.1 + 0.75 * r.x, l = length(uTo - uFrom) * (0.10 + 0.25 * r.y);
  vec3 way = normalize(normalize(uTo - uFrom) * 0.9 + q * 1.6), o = arcStray(x * 0.6 + 0.05, s + id * 3.0);
  return arcMain(root, s) + way * l * x + o * l * uArc.x * 1.5;
}
// its light. y: across the strip (-1 to 1)
vec3 arcLight(float id, float x, float y) {
  float burn = uNow.y, thin = id < 0.5 ? 1.0 : 0.45 * (1.0 - x);
  float body = sqrt(max(1.0 - y * y, 0.0));
  return (mix(uLight, uCore, body) * body * 3.0 + uCore * body * body * body * 5.0) * burn * thin * uGain;
}
