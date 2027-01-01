// A tractor beam: a field that closes around a thing and draws it in. It is a hollow cone from the emitter to the target, seen mostly where the line of sight runs along its
// wall, with waves that travel toward the ship. Draw the cone's wall (no caps, both sides, adding light, no depth written). On the target itself the same waves run
// over its surface, so that it looks held and not painted. Needs common.glsl.

uniform vec4 uPull;        // length (m), radius at the emitter (m), radius at the target (m), strength (0 to 1; flickers while the target fights it)
uniform vec4 uWaves;       // meters from wave to wave, speed of the waves (m/s), how sharp they are, seed
uniform vec3 uLight, uCore;

float tractorWave(float along, float time) { float x = fract(along / uWaves.x + time * uWaves.y / uWaves.x + uWaves.w); return pow(x, uWaves.z) * smoothstep(1.0, 0.90, x); }   // steep at the front, which leads toward the ship

// along: meters from the emitter. turn: angle around the axis. facing: |dot(normal, direction to the viewer)|
vec3 tractorWall(float along, float turn, float facing, float time) {
  float k = along / uPull.x; vec2 ring = vec2(cos(turn), sin(turn));
  vec2 n = fxNoise(vec3(ring * 0.16 + uWaves.w, along * 0.006 + time * 0.10)), m = fxNoise(vec3(ring * 0.55, along * 0.018 + time * 0.33));
  float edge = pow(1.0 - facing, 2.5), sheet = smoothstep(0.38, 0.75, n.x * 0.7 + m.y * 0.3);
  float ends = smoothstep(0.0, 0.03, k) * smoothstep(1.0, 0.70, k), thin = mix(1.0, 0.45, k);
  return (uLight * (edge * 0.55 + sheet * 0.10 + tractorWave(along, time) * (0.16 + 0.5 * edge) * (0.4 + 1.2 * m.x)) + uCore * edge * edge * 0.35) * ends * thin * uPull.w;
}
// In the target's own material: add what it returns. axis: from the emitter to the target, length 1
vec3 tractorHold(vec3 p, vec3 n, vec3 eye, vec3 emitter, vec3 axis, float time) {
  float along = dot(p - emitter, axis), near = max(dot(n, -axis), 0.0), rim = pow(1.0 - abs(dot(n, eye)), 3.0);
  float fine = fxNoise(p * 0.07 + vec3(0.0, 0.0, time * 0.06)).y;
  return uLight * (tractorWave(along, time) * (0.10 + 0.55 * near) + rim * 0.35 * (0.3 + near)) * (0.4 + 1.2 * fine) * uPull.w;
}
