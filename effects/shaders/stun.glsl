// A stunning shot takes hold of a body: current creeps over it from the place of the hit, in thin lines, and dies away. Call it in the material that the model
// already has, and add what it returns. It needs no second mesh and it works on people, suits and drones. Needs common.glsl.

uniform vec4 uStun;        // place of the hit, in the same space as p (m); seconds since then
uniform vec3 uLight, uCore;

// n: normal, eye: from p to the viewer, length 1
vec3 stun(vec3 p, vec3 n, vec3 eye) {
  float t = uStun.w; if (t < 0.0 || t > 1.5) return vec3(0.0);
  float d = distance(p, uStun.xyz), beat = floor(t * 22.0), front = t * 5.5 - d;                  // the current reaches the feet after a quarter of a second
  vec2 a = fxNoise(p * 0.95 + vec3(beat * 0.131, beat * 0.073, 0.0)), b = fxNoise(p * 2.9 + vec3(0.0, beat * 0.17, beat * 0.09));
  float x = (a.x - 0.5) + (b.x - 0.5) * 0.35, line = exp(-x * x * 9000.0), fine = exp(-pow((b.y - 0.55) / 0.018, 2.0)) * 0.35;
  float here = smoothstep(0.0, 0.25, front) * exp(-t * 2.6) * (0.35 + 0.65 * smoothstep(0.35, 0.65, a.y)), hit = exp(-d * d * 260.0) * exp(-t * 11.0);
  return mix(uLight, uCore, line) * (line * 3.5 + fine) * here + uCore * hit * 3.0 + uLight * 0.10 * here * pow(1.0 - abs(dot(n, eye)), 2.0);
}
