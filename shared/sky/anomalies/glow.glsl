// What the shaders of this folder share. Order of the files: ../../../effects/shaders/common.glsl, this one, then the anomaly's own.
// GLSL ES 3.00 / GLSL 3.30, plain functions. Colors are linear light.
//
// Every anomaly answers one line of sight with four numbers: light to add (rgb), and the share of what lies behind that still shows (a):
//     color on screen = rgb + a * color behind

uniform float uTime;      // seconds

// Color and strength of a glowing black body, 1 = the same gas at 5000 K. squeeze: 1 is true to nature; less draws hot and cool parts closer together
vec3 skyGlow(float kelvin, float squeeze) {
  vec3 c = vec3(1.0, 1.60, 3.09) / (exp(vec3(23587.0, 26644.0, 30942.0) / max(kelvin, 500.0)) - 1.0);
  float light = max(dot(c, vec3(0.2126, 0.7152, 0.0722)), 1e-20);
  c = pow(c / max(c.r, max(c.g, c.b)), vec3(1.5));                                                 // deeper than nature, because the film curve of a game bleaches it again
  return c / dot(c, vec3(0.2126, 0.7152, 0.0722)) * pow(light / 0.0087, squeeze);
}
// Where a line of sight enters and leaves a ball around 0. x > y: it misses
vec2 skyBall(vec3 from, vec3 dir, float radius) {
  float b = dot(from, dir), h = b * b - dot(from, from) + radius * radius;
  if (h < 0.0) return vec2(1.0, -1.0);
  h = sqrt(h); return vec2(-b - h, -b + h);
}
// Detail as fine as one pixel can show. size: of one repeat of the texture, pixel: of a pixel there, same unit
vec2 skyNoise(vec3 p, float size, float pixel) { return textureLod(uNoise, p / size, max(log2(pixel / size * 128.0), 0.0)).rg; }
