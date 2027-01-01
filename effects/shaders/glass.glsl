// Windows and glass: fingers and dust, scratches, cracks from a hit, and what is left in the frame after it broke. Reflections come from the engine's own material
// (no color, metalness 0, roughness 0.03, index 1.5): this says what to change in it. Needs common.glsl.
// Draw glass after everything solid: color = light of the material + behind * (1 - hide). Both sides of a pane, back side first.

uniform vec4 uGlassHit;    // place of the hit on the pane (m), how far its cracks reach (m), seconds since the hit (below 0: none)
uniform vec4 uGlassLook;   // grime (0 to 1), scratches (0 to 1), share of the cracks' reach that has fallen out (0 to 1), seed

// p: place on the pane in meters. Returns x = hide (0 clear), y = add to the roughness, z = 1 where the glass is gone. tilt: add to the normal, in the plane of the pane
vec3 glass(vec2 p, out vec2 tilt) {
  tilt = vec2(0.0);
  vec2 a = fxNoise(vec3(p * 0.16, uGlassLook.w)), b = fxNoise(vec3(p * 0.9, uGlassLook.w + 0.3)), s = fxNoise(vec3(p.x * 0.55 + p.y * 0.06, p.y * 0.006, 0.7)), s2 = fxNoise(vec3(p.y * 0.34 - p.x * 0.21, (p.x * 0.34 + p.y * 0.21) * 0.014, 0.2));
  float film = uGlassLook.x * smoothstep(0.35, 0.8, a.x * 0.6 + b.y * 0.4), fine = uGlassLook.y * (smoothstep(0.012, 0.0, abs(s.x - 0.5)) * smoothstep(0.5, 0.75, a.y) + smoothstep(0.006, 0.0, abs(s2.x - 0.52)) * smoothstep(0.45, 0.7, b.x));
  vec3 o = vec3(film * 0.15 + fine * 0.40, film * 0.30 + fine * 0.25, 0.0);
  float age = uGlassHit.w; if (age < 0.0) return o;
  vec2 d = p - uGlassHit.xy; float r = length(d), far = uGlassHit.z * smoothstep(0.0, 1.0, min(age * 28.0, 1.0)), turn = atan(d.y, d.x), spokes = 19.0;   // cracks run faster than the eye can follow
  float wander = (fxNoise(vec3(d * 0.7, uGlassLook.w)).x - 0.5) * 0.5 * smoothstep(0.02, 0.4, r), t = (turn / 6.2831853 + 0.5) * spokes + wander, k = floor(t); vec3 q = fxRandom(mod(k, spokes) + uGlassLook.w * 91.0), q2 = fxRandom(mod(k + 1.0, spokes) + uGlassLook.w * 91.0);
  float from = k + q.x * 0.55, to = k + 1.0 + q2.x * 0.55; if (t < from) { to = from; k -= 1.0; q = fxRandom(mod(k + spokes, spokes) + uGlassLook.w * 91.0); from = k + q.x * 0.55; }
  float across = (t - from) / (to - from), arc_ = 6.2831853 / spokes * r, reach = far * (0.45 + 0.55 * q.y);
  float spoke = min(t - from, to - t) * arc_;                                                                                     // meters to the nearest spoke
  float ring = log2(max(r, 0.004) / 0.016) * 1.45 + q.z * 0.8 - 0.10 * sin(across * 3.1416), cell = floor(ring), next = exp2((cell - q.z * 0.8) / 1.45) * 0.016, next2 = exp2((cell + 1.0 - q.z * 0.8) / 1.45) * 0.016;
  float round_ = min(abs(r - next), abs(next2 - r)), on = smoothstep(reach, reach * 0.9, r), has = step(fxRandom(cell * 7.0 + k * 31.0).x, 1.15 - r / max(reach, 0.01) * 0.75);
  vec3 f = fxRandom(cell * 13.0 + mod(k, spokes) * 57.0 + 3.0); float inside = on * smoothstep(reach, 0.0, r);
  if (on > 0.0) {
    tilt = (f.xy - 0.5) * 0.10 * inside * has;
    float wide = 0.0013 + 0.0014 * inside, line = max(smoothstep(wide, wide * 0.3, spoke), has * smoothstep(wide, wide * 0.3, round_)) * on, glitter = smoothstep(0.016, 0.003, min(spoke, round_)) * inside * b.y;
    float crushed = smoothstep(0.035, 0.008, r + (b.x - 0.5) * 0.02);
    o.x = max(o.x, max(line * (0.55 + 0.45 * f.z), crushed * 0.9) + glitter * 0.28); o.y += line * 0.5 + crushed * 0.6; tilt += (f.yz - 0.5) * line * 0.9;
    float gone = far * uGlassLook.z * (0.55 + 0.75 * q.z); if (uGlassLook.z > 0.0) { if (next2 < gone) o.z = 1.0; else if (next < gone) o.x = max(o.x, smoothstep(0.011, 0.004, r - next) * 0.9); }              // what is left shows its thick edge
  }
  return o;
}
