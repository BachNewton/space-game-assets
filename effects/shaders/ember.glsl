// Torn metal that still glows. Call it in the material of the torn edges, and add what it returns to the surface's own light. Needs common.glsl.

#define EMBER_SPOTS 4
uniform vec4 uHot[EMBER_SPOTS];   // places that were torn or burned through (in the same space as p), and how far the heat reaches (m). 0 = unused
uniform vec2 uCool;               // seconds since the damage, seconds until it is half as hot: 20 for thin plates, 120 for beams

// size: of the glowing patches (m), about a fifth of the reach
vec3 ember(vec3 p, float size, float time) {
  float near = 0.0;
  for (int i = 0; i < EMBER_SPOTS; i++) if (uHot[i].w > 0.0) near = max(near, 1.0 - distance(p, uHot[i].xyz) / uHot[i].w);
  if (near <= 0.0) return vec3(0.0);
  vec2 a = fxNoise(p / size * 0.11), b = fxNoise(p / size * 0.47 + 0.3);
  float heat = exp2(-uCool.x / (uCool.y * (0.5 + a.x))) * sqrt(near) * smoothstep(0.60 - 0.34 * near, 0.95 - 0.34 * near, a.y * 0.55 + b.x * 0.45) * 1.2;
  heat *= 0.94 + 0.12 * fxNoise(vec3(p / size * 0.05 + time * 0.07)).y;                          // gas that still streams past fans it
  return fxHeat(heat) * smoothstep(0.12, 0.3, heat);
}
