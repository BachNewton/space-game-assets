// Small things in the air, all around the viewer: dust in a beam of light, rain, snow, ash, sand. Each is a strip that the vertex shader places from its number, in a box that
// travels with the viewer and repeats, so a few thousand fill a world. Needs common.glsl.

uniform vec3 uBox;         // size of the box around the viewer (m)
uniform vec3 uEye;         // the viewer
uniform vec3 uDrift;       // how they move (m/s): falling and wind together
uniform vec4 uSway;        // how far they stray (m), how fast (per s), how much their speeds differ (0 to 1), seed

// where number id is at a time
vec3 fallAt(float id, float time) {
  vec3 r = fxRandom(id + uSway.w * 100.0), q = fxRandom(id + 311.0), own = uDrift * (1.0 + (q.x - 0.5) * uSway.z);
  vec3 p = r * uBox + own * time + uSway.x * vec3(sin(time * uSway.y * (0.6 + q.y) + q.x * 40.0), 0.4 * sin(time * uSway.y * 0.7 + q.z * 40.0), cos(time * uSway.y * (0.5 + q.z) + q.y * 40.0));
  return uEye + mod(p - uEye, uBox) - uBox * 0.5;
}
// 1 near the viewer and 0 at the sides of the box, so that none appears suddenly
float fallFade(vec3 p) { vec3 k = abs(p - uEye) / (uBox * 0.5); return 1.0 - smoothstep(0.75, 1.0, max(k.x, max(k.y, k.z))); }
