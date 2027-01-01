// What the other shaders of this folder share. Put it in front of each of them.
// GLSL ES 3.00 / GLSL 3.30. Plain functions: paste them in, or translate them (texture -> Sample, mix -> lerp, fract -> frac for HLSL).
// Meters and seconds. Colors are linear light: 1.0 is a white wall in the sun, more is brighter than that.

uniform highp sampler3D uNoise;     // shared/nebulae/volumes/detail.raw: red = soft, green = threads. Linear filter, repeat, mipmaps

vec2 fxNoise(vec3 p) { return textureLod(uNoise, p, 0.0).rg; }

// Differs between neighboring pixels, so that few steps through a volume leave no bands.
float fxJitter(vec2 pixel) { return fract(52.9829189 * fract(dot(pixel, vec2(0.06711056, 0.00583715)))); }

// Three numbers from 0 to 1 that belong to a whole number.
vec3 fxRandom(float n) { return fract(sin(vec3(n, n + 71.7, n + 157.3) * vec3(12.9898, 78.233, 37.719)) * vec3(43758.5453, 24634.6345, 17853.1237)); }

// The glow of hot matter: 0 = dark, 0.3 = dull red, 0.6 = orange, 1 = yellow-white.
vec3 fxHeat(float heat) {
  float h = clamp(heat, 0.0, 1.3);
  return vec3(1.0, 0.30 * h * h + 0.38 * h * h * h, 0.03 * h + 0.42 * h * h * h * h * h) * h * h * h * 5.0;
}

// Where a line of sight enters and leaves a box.
vec2 fxBox(vec3 from, vec3 dir, vec3 lo, vec3 hi) {
  vec3 inv = 1.0 / (dir + step(abs(dir), vec3(1e-6)) * 1e-6), a = (lo - from) * inv, b = (hi - from) * inv;
  vec3 n = min(a, b), f = max(a, b);
  return vec2(max(max(n.x, n.y), max(n.z, 0.0)), min(f.x, min(f.y, f.z)));
}
