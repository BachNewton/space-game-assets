// A hologram: a thing made of light above a projector. It is drawn in thin slices, its outline is brighter than its middle, and it covers nothing. No rainbow, no wild flicker:
// it is an instrument. First draw the model's depth alone (no color), then the model with this, adding light, so that only its nearest surface shows. Needs common.glsl.

uniform vec3 uLight, uCore;
uniform vec4 uHolo;        // meters between two slices, how much of it is there (0 to 1: it builds up from below), height of its foot (m), height of its top (m)
uniform float uGain;

// p, n in world space, eye: toward the viewer. own: the model's own brightness here (0 to 1), such as the gray of its color picture; 0.5 if there is none
vec3 hologram(vec3 p, vec3 n, vec3 eye, float own, float time) {
  float up = (p.y - uHolo.z) / (uHolo.w - uHolo.z), front = uHolo.y * 1.04, here = step(up, front);
  float x = p.y / uHolo.x, w = fwidth(x), slice = mix(0.5 + 0.5 * cos(x * 6.2831853), 0.5, smoothstep(0.25, 0.7, w)), rim = 1.0 - abs(dot(n, eye));
  float calm = 0.96 + 0.04 * fxNoise(vec3(time * 0.9, 0.3, 0.7)).x * 2.0, sweep = exp(-pow((up - fract(time * 0.16) * 1.3 + 0.15) / 0.02, 2.0)), edge = uHolo.y < 1.0 ? exp(-pow((up - front) / 0.02, 2.0)) : 0.0;
  float grain = 0.85 + 0.3 * fxNoise(vec3(p.xz * 2.0, time * 1.7)).y;
  float form = max(dot(n, normalize(eye + vec3(0.0, 1.0, 0.0) + 0.8 * cross(vec3(0.0, 1.0, 0.0), eye))), 0.0);   // lit softly from above and one side, or a face has no features
  return (mix(uLight, uCore, 0.35 * own * form) * (0.06 + 1.25 * own * form * form + 0.25 * own) * (0.45 + 0.75 * slice) + mix(uLight, uCore, 0.45) * pow(rim, 2.5) * 1.1 + uLight * sweep * 0.35 + uCore * edge * 1.5) * here * calm * grain * uGain;
}
// The fan of light between the projector and the picture, where there is dust in the air. On a cone's wall, adding light. up: 0 at the projector, 1 at the picture
vec3 hologramFan(float up, float turn, float facing, float time) { float n = fxNoise(vec3(cos(turn) * 0.4, sin(turn) * 0.4, time * 0.03)).y; return uLight * (1.0 - up) * (1.0 - up) * smoothstep(0.0, 0.5, facing) * (0.4 + n) * 0.10 * uHolo.y * uGain; }
