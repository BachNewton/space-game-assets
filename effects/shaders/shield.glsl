// The light of a ship's shield, drawn on its shield.glb. Needs common.glsl. Adds light and covers nothing.
// At rest a shield can't be seen. A hit lights the spot, and a train of waves runs over the surface, the short waves first.

#define SHIELD_HITS 8
uniform vec4 uHit[SHIELD_HITS];      // where it was hit, in the shield's space (m), and seconds since then. Below 0: no hit
uniform float uPower[SHIELD_HITS];   // how hard: 1 = a beam's second or a torpedo, 0.3 = a light shot
uniform float uScale;                // size of the waves (m): 1/30 of the ship's length. For a shield that a person carries, 0.03
uniform float uCharge;               // 1 = full, 0 = about to fail
uniform vec4 uBreak;                 // where it gives way (the last hit), and seconds since then. Below 0: it holds
uniform vec3 uLight, uCore;
uniform float uTime, uGain;

// p: place in the shield's space (m). n: its normal there. eye: from p to the viewer, length 1. All in the same space.
vec3 shield(vec3 p, vec3 n, vec3 eye) {
  float facing = abs(dot(n, eye)), rim = pow(1.0 - facing, 3.0), size = uScale * 30.0;
  vec2 a = fxNoise(p / size * 0.9 + vec3(0.0, 0.0, uTime * 0.018)), b = fxNoise(p / size * 4.3 + vec3(uTime * 0.05, 0.0, 0.0));
  float web = smoothstep(0.42, 0.85, a.y * 0.5 + b.y * 0.5), glow = 0.0, hot = 0.0;
  for (int i = 0; i < SHIELD_HITS; i++) {
    float t = uHit[i].w;
    if (t < 0.0 || t > 3.0) continue;
    float d = distance(p, uHit[i].xyz) / uScale * (1.0 + (a.x - 0.5) * 0.25), w = uPower[i];
    float touch = exp(-d * d / (0.5 + 3.0 * w)) * (exp(-t * 7.0) * 1.7 + exp(-t * 1.6) * 0.35);        // the spot itself
    float reach = 15.0 * (1.0 - exp(-t * 1.5)) + 0.4, back = reach - d;                                // the front of the waves
    float train = back > 0.0 ? exp(-back * 0.34) * smoothstep(0.0, 0.5, back) : 0.0;
    float wave = cos(6.0 * sqrt(max(back, 0.0) * 1.9)) * 0.5 + 0.5;                                    // short in front, longer behind
    float fade = exp(-t * 1.7) * w / (0.6 + d * 0.16);
    glow += (train * (pow(wave, 3.0) * 1.2 + 0.10) * (0.35 + 1.1 * web)) * fade + exp(-d * 0.22) * exp(-t * 2.2) * web * 0.35 * w;
    hot += touch * w * (0.45 + 0.75 * b.y);
  }
  float weak = 1.0 - uCharge;
  float holds = 1.0, torn = 0.0;
  if (weak > 0.02) {                                                                                    // patches drop out and come back
    float beat = fxNoise(vec3(floor(uTime * 11.0) * 0.137, 0.2, 0.7)).x, patchy = a.x * 0.6 + b.x * 0.4 + (beat - 0.5) * 0.35;
    holds = smoothstep(weak * 0.62, weak * 0.62 + 0.10, patchy);
    glow += weak * (0.05 + 0.4 * web * web) * holds;
    torn += weak * exp(-pow((patchy - weak * 0.62 - 0.05) / 0.018, 2.0)) * 0.7;
  }
  if (uBreak.w >= 0.0) {                                                                                // it opens from the last hit outward
    float d = distance(p, uBreak.xyz) / size, front = uBreak.w * 1.1 - d * 0.9 + (a.x - 0.5) * 0.75 + (b.x - 0.5) * 0.30;
    holds *= 1.0 - smoothstep(0.0, 0.04, front);
    float edge = front / (front > 0.0 ? 0.05 : 0.028);
    torn += exp(-edge * edge) * (0.5 + 1.3 * b.y) * 1.5;
    glow = (glow + 0.16 * web * exp(-uBreak.w * 1.2)) * exp(-uBreak.w * 0.8);
    hot *= exp(-uBreak.w * 2.0);
  }
  float line = 1.0 / max(facing, 0.28);                                                                 // more of the sheet lies along a slanted view
  vec3 light = uLight * (glow * holds * line + rim * 0.05 * glow) + mix(uLight, uCore, clamp(hot, 0.0, 1.0)) * hot * holds + mix(uLight, uCore, 0.35) * torn * 0.8;
  light *= uGain;
  return light / (1.0 + max(light.r, max(light.g, light.b)) * 0.14);
}
