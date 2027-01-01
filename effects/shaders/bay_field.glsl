// The field that keeps the air in an open bay. Nearly nothing in the middle, a fine weave toward the frame, and a bright seam wherever something passes through it.
// Give it the distance to the solid thing behind it along the line of sight: draw it like a volume (see the guide), or read the depth picture. Needs common.glsl.

uniform vec4 uField;       // half width, half height (m), how much is there (0 to 1), seconds since it was switched on
uniform vec4 uPassing;     // middle (m, on the field) and radius of what passes now; seconds since it has gone through (0 while it is in the field, below 0: nothing)
uniform vec3 uLight, uCore;

// p: place on the field from its middle (m). facing: |dot(normal, eye)|. gap: meters from the field to what is behind it there. before: the same for what stands in front, 1e3 if nothing
vec3 bayField(vec2 p, float facing, float gap, float before, float time) {
  vec2 in_ = uField.xy - abs(p); float side = min(in_.x, in_.y); if (side < 0.0) return vec3(0.0);
  vec2 n = fxNoise(vec3(p * 0.035, time * 0.05)), m = fxNoise(vec3(p * 0.16 + (n - 0.5) * 0.3, time * 0.11));
  float frame = exp(-side * 1.1) * 0.55 + exp(-side * 7.0) * 1.3, sheen = pow(1.0 - facing, 3.0) * 0.5;
  vec2 g = p * 2.2 + (n - 0.5) * 0.7, hex = abs(fract(vec2(g.x + g.y * 0.577, g.y * 1.1547)) - 0.5), w = fwidth(g); float weave = smoothstep(0.43, 0.5, max(hex.x, hex.y)) * smoothstep(0.5, 0.15, max(w.x, w.y));
  float still = frame * (0.35 + 0.9 * m.y) + weave * (0.05 + 0.5 * exp(-side * 0.9)) * m.x + sheen * 0.25 + 0.006;
  float seam = exp(-min(gap, before) * 5.0) + 0.35 * exp(-min(gap, before) * 1.1);
  float ring = 0.0; if (uPassing.w >= 0.0) { float d = length(p - uPassing.xy) - uPassing.z, go = d - uPassing.w * 7.0; ring = (exp(-go * go * 3.0) + 0.5 * exp(-pow(go + 1.5, 2.0) * 3.0)) * exp(-uPassing.w * 1.6) * smoothstep(-0.5, 0.3, d); }
  float rise = smoothstep(0.0, 1.0, uField.w * 1.6 - length(p / uField.xy) * 0.6);
  return (uLight * (still + ring * (0.25 + 0.6 * m.y) + seam * 0.9) + uCore * (seam * seam * 1.4 + exp(-side * 14.0) * 0.4)) * uField.z * rise;
}
