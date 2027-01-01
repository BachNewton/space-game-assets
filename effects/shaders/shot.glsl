// A shot in flight, drawn on a flat strip that faces the viewer. Needs common.glsl. Adds light and covers nothing.

uniform vec3 uLight, uCore;
uniform float uKind;       // 0 pulse, 1 slug, 2 flare, 3 ring (joined), 4 line (marowen)
uniform float uTime, uGain;

// at: x from the tail (0) to the tip (1), y across (-1 to 1). slim: length of the strip divided by its width
vec3 shot(vec2 at, float slim) {
  float y = at.y, x = at.x;
  if (uKind > 2.5 && uKind < 3.5) {                                                // a ring that widens as it goes: at is then the square around it
    float r = length(vec2(x * 2.0 - 1.0, y)), e = (r - 0.84) / 0.07;
    return uLight * exp(-e * e) * 1.6 * uGain;
  }
  float end = min(x, 1.0 - x) * slim, tip = clamp(end, 0.0, 1.0);                  // round ends
  float wide = sqrt(max(1.0 - (1.0 - tip) * (1.0 - tip), 0.0)) * mix(0.35, 1.0, smoothstep(0.0, 0.75, x));
  float body = sqrt(max(1.0 - y * y / max(wide * wide, 1e-4), 0.0));               // thin glowing gas: as bright as it is deep, and then nothing
  if (uKind > 0.5 && uKind < 1.5) return fxHeat(0.25 + 0.72 * x * x) * body * x * 1.2 * uGain;
  if (uKind > 1.5 && uKind < 2.5) return (uCore * 2.5 + fxHeat(1.0)) * pow(x, 3.0) * body * uGain;
  if (uKind > 3.5) return uLight * body * (0.5 + 0.8 * step(0.97, x)) * uGain;
  float n = fxNoise(vec3(x * slim * 0.06 - uTime * 3.0, y * 0.10, uTime * 1.3)).y;
  return (mix(uLight, uCore, body * body * smoothstep(0.2, 0.9, x)) * body * (0.6 + 1.1 * n) * mix(0.35, 2.6, x * x)) * uGain;
}
