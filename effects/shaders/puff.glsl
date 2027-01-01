// A small cloud of smoke, steam or stone dust: a ball of 1 m radius, which the game moves and scales. Needs common.glsl.

uniform vec4 uPuff;        // age from 0 to 1, how much it hides, ragged (0 to 1), seed
uniform vec3 uGrainColor, uSunDir, uSun, uSky;
uniform vec3 uGlow;        // light from within while it is young

float puffAt(vec3 p) {
  float age = uPuff.x;
  vec3 q = p * 0.16 + uPuff.w + vec3(0.0, -age * 0.10, 0.0);
  vec2 n = fxNoise(q) * 0.65 + fxNoise(q * 3.3 + 0.21) * 0.35;
  float r = length(p);
  return smoothstep(1.0, -0.25, r + (0.5 - n.x) * 2.4 * uPuff.z + (0.5 - n.y) * 2.2 * uPuff.z * (0.5 + age)) * (1.0 - r * r);
}
// from, dir: the line of sight in the ball's space (divide meters by its radius). Returns light to add, and the share of what is behind that still shows
vec4 puff(vec3 from, vec3 dir, float solid, float jitter) {
  float b = dot(from, dir), h = b * b - dot(from, from) + 1.0;
  if (h <= 0.0) return vec4(0.0, 0.0, 0.0, 1.0);
  h = sqrt(h); float near = max(-b - h, 0.0), far = min(-b + h, solid), through = 1.0, stride = (far - near) / 14.0;
  if (far <= near) return vec4(0.0, 0.0, 0.0, 1.0);
  vec3 light = vec3(0.0);
  float thick = uPuff.y * (1.0 - uPuff.x) * (1.0 - uPuff.x) * 5.0;
  for (int i = 0; i < 14; i++) {
    vec3 p = from + dir * (near + (float(i) + jitter) * stride);
    float d = puffAt(p); if (d < 0.01) continue;
    float pass = exp(-d * thick * stride), shade = exp(-puffAt(p + uSunDir * 0.35) * thick * 0.5);
    light += through * (1.0 - pass) * (uGrainColor * (uSun * shade * 0.5 + uSky) + uGlow * exp(-uPuff.x * 9.0) * exp(-dot(p, p) * 3.0));
    through *= pass;
  }
  return vec4(light, through);
}
