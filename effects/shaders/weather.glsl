// What weather does to surfaces and to the sky. For the ground and for everything that stands outside. Needs common.glsl.

uniform vec4 uWet;         // how wet (0 to 1), how much of the flat ground stands under water (0 to 1), how much snow, ash or sand has settled (0 to 1), rain rings (0 or 1)
uniform vec3 uSettled;     // its color: snow (.82, .86, .92), ash (.10, .095, .09), sand as the ground of that world

// Returns x = share that is covered by snow, ash or sand, y = how wet, z = how much of a puddle. p in meters, +Y up, n the surface's normal
vec3 weatherCover(vec3 p, vec3 n) {
  vec2 a = fxNoise(p * 0.021), b = fxNoise(p * 0.17 + 0.2), c = fxNoise(p * 1.1);
  float flat_ = smoothstep(0.35, 0.95, n.y), need = 0.62 * (1.0 - flat_) + 0.30 * (a.x * 0.4 + b.x * 0.4 + c.y * 0.2);
  float cover = smoothstep(need, need + 0.10, uWet.z) * step(0.02, n.y);
  float pool = smoothstep(0.52, 0.49, a.y * 0.55 + b.x * 0.35 + c.x * 0.10 + 0.22 - 0.30 * uWet.y) * smoothstep(0.985, 0.998, n.y) * step(0.01, uWet.y);
  return vec3(cover, uWet.x * (0.75 + 0.25 * b.y), pool);
}
// Rings that drops leave on standing water: what to add to the normal's x and z
vec2 weatherRings(vec2 p, float time) {
  if (uWet.w < 0.5) return vec2(0.0);
  vec2 sum = vec2(0.0);
  for (int i = 0; i < 3; i++) {
    vec2 q = p * (3.1 + float(i) * 1.3) + float(i) * 7.7, cell = floor(q), f = fract(q); float id = cell.x * 17.0 + cell.y * 131.0 + float(i) * 911.0;
    float beat = time * 1.7 + fxRandom(id).x, turn = floor(beat), age = beat - turn; vec3 r = fxRandom(id + mod(turn, 61.0) * 37.0); vec2 d = f - (0.3 + 0.4 * r.xy); float l = length(d), s = (l - age * 0.42) * 26.0;
    sum += d / max(l, 0.01) * sin(s) * exp(-s * s * 0.10) * (1.0 - age) * (1.0 - age) * smoothstep(0.5, 0.4, l);
  }
  return sum * 0.22;
}
// A layer of cloud overhead. v: direction of view, length 1. flash: direction to the lightning inside it, and its brightness
// Returns x = how much it covers, y = light and dark in it, z = the lightning seen through it
vec4 weatherClouds(vec3 v, float time, float much, vec4 flash) {
  float y = max(v.y, 0.015) + 0.06; vec2 q = v.xz / y; vec2 drift = vec2(time * 0.0012, time * 0.0005);
  vec2 a = fxNoise(vec3(q * 0.034 + drift, 0.1)), b = fxNoise(vec3(q * 0.11 + drift * 2.2 + (a - 0.5) * 0.06, 0.4)), c = fxNoise(vec3(q * 0.37 + drift * 4.0 + (b - 0.5) * 0.10, 0.7));
  float n = a.x * 0.52 + b.x * 0.32 + c.x * 0.16, d = smoothstep(0.62 - much * 0.42, 0.78 - much * 0.28, n);
  float body = smoothstep(0.30, 0.72, a.y * 0.3 + b.x * 0.4 + c.y * 0.3), near = max(dot(v, flash.xyz), 0.0);
  float lit = (pow(near, 60.0) * 1.2 + pow(near, 9.0) * 0.28) * (0.25 + 1.5 * (1.0 - body) * (0.4 + b.y));
  return vec4(d, body, lit, 0.0);
}
