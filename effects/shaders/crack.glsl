// Rock that is about to break: dark cracks run outward from the place that is worked. Call it in the rock's own material: multiply its color by 1 - x, add z times a light gray, and lower
// the surface by y for the normal where the engine can. Needs common.glsl.

uniform vec4 uCrack;       // the place (in the same space as p), seconds since the first crack. Below 0: none
uniform vec2 uCrackFar;    // how far the cracks reach (m), seconds until they have arrived

// meters to the line where v is 0.5, so that a crack is equally thin wherever it runs
float crackLine(float v, float meters, float least) { return abs(v - 0.5) / max(length(vec2(dFdx(v), dFdy(v))) / max(meters, 1e-6), least); }
// Returns how dark, how deep, and how much fresh pale stone shows along the edges
vec3 crack(vec3 p) {
  float r = uCrackFar.x, d = distance(p, uCrack.xyz) / r, k = clamp(uCrack.w / uCrackFar.y, 0.0, 1.0), pixel = length(vec2(length(dFdx(p)), length(dFdy(p)))); vec3 q = p / r;
  vec2 bend = fxNoise(q * 0.9), a = fxNoise(q * 0.30 + (bend - 0.5).xyx * 0.10), b = fxNoise(q * 0.62 + 0.4 + (bend - 0.5).yxy * 0.14), c = fxNoise(q * 3.0 + 0.7);
  float big = crackLine(a.x, pixel, 1.3 / r), fine = crackLine(b.x, pixel, 2.6 / r);
  if (uCrack.w < 0.0) return vec3(0.0);
  float reach = k * (0.7 + 0.6 * b.y), here = smoothstep(reach, reach - 0.25, d), near = smoothstep(0.8, 0.3, d / max(reach, 0.01)), wide = r * (0.003 + 0.007 * k) * here * (0.5 + c.x) + 1e-5, soft = pixel * 0.6;
  float dark = max(smoothstep(wide + soft, wide * 0.4, big), 0.8 * near * smoothstep(wide * 0.5 + soft, wide * 0.2, fine)) * here;
  float chip = max(smoothstep(wide * 4.0, wide, big), 0.5 * near * smoothstep(wide * 2.0, wide * 0.5, fine)) * here * (1.0 - dark) * smoothstep(0.42, 0.60, c.y);
  return vec3(dark * 0.94, dark * (0.6 + 0.4 * c.x), chip * 0.35);
}
