// A beam of light and hot gas between two places: a weapon, a mining beam, a tractor beam. Drawn on a flat strip that faces the viewer and has the beam's width:
// there is no halo around it. Needs common.glsl. Adds light and covers nothing.

uniform vec3 uLight, uCore;
uniform float uTime, uGain;
uniform float uKind;       // 0 weapon: dense and steady, 1 mining: pulses run along it, 2 tractor: thin sheets of a tube that move toward the ship

// at: x meters from the start, y across (-1 to 1). wide: half width (m). long: length (m)
vec3 beam(vec2 at, float wide, float long_) {
  float y = at.y, body = sqrt(max(1.0 - y * y, 0.0)), x = at.x / wide;
  if (uKind < 0.5) {
    vec2 n = fxNoise(vec3(x * 0.006 - uTime * 2.3, y * 0.22, uTime * 0.7)), f = fxNoise(vec3(x * 0.021 - uTime * 5.1, y * 0.5 + 0.2, uTime * 1.9));
    float heart = exp(-pow((y + (n.x - 0.5) * 0.5) / 0.34, 2.0));
    return (uLight * body * (0.45 + 1.3 * f.y * n.y * 2.0) + mix(uLight, uCore, 0.8) * heart * 3.4) * uGain;
  }
  if (uKind < 1.5) {
    float run = at.x * 0.55 - uTime * 7.0, beat = pow(0.5 + 0.5 * sin(run * 6.2831853), 6.0), n = fxNoise(vec3(x * 0.010 - uTime * 1.3, y * 0.25, uTime * 0.5)).y;
    float coil = exp(-pow((y - 0.72 * sin(x * 0.22 - uTime * 9.0)) / 0.10, 2.0)) + exp(-pow((y + 0.72 * sin(x * 0.22 - uTime * 9.0)) / 0.10, 2.0));
    return (uLight * (body * (0.14 + 0.35 * n + 0.35 * beat) + coil * 0.5 * body) + uCore * exp(-y * y * 30.0) * (1.2 + 1.6 * beat)) * uGain;
  }
  float rim = 1.0 / max(body, 0.22), band = fract(at.x / (wide * 1.1) + uTime * 0.55), n = fxNoise(vec3(x * 0.05 + uTime * 0.11, asin(clamp(y, -1.0, 1.0)) * 0.30, uTime * 0.05)).y;
  float sheet = smoothstep(0.35, 0.8, n) * 0.5 + 0.12, ring = exp(-pow((band - 0.5 + 0.10 * body) / 0.045, 2.0));       // the near half of each ring bends toward the viewer
  return uLight * (sheet * rim * 0.30 + ring * (0.25 + 0.5 * n)) * smoothstep(1.0, 0.94, abs(y)) * uGain * min(at.x / wide, 1.0);
}
