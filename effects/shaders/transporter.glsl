// Takes a person or a thing apart in thin slices, from one side to the other, and puts it together the same way. Needs common.glsl.
// It works inside the material that the model already has. Draw both sides of each surface while it runs.

uniform vec4 uBeam;        // middle of the pad on the floor (world, m), height of what stands on it
uniform vec4 uScan;        // share that is gone (0 to 1), way: 0 down, 1 up, 2 from the middle, 3 from the ends, 4 spiral; ragged, seconds
uniform vec3 uLight, uCore;

const float TRANSPORT_BAND = 0.20;    // how far behind the front slices still show, as a share of the height
const float TRANSPORT_SLICE = 0.022;  // distance between slices (m)

// 0 = taken first, 1 = taken last
float transportOrder(vec3 p) {
  vec3 q = p - uBeam.xyz;
  float h = clamp(q.y / uBeam.w, 0.0, 1.0);
  if (uScan.y < 0.5) return 1.0 - h;
  if (uScan.y < 1.5) return h;
  if (uScan.y < 2.5) return abs(h - 0.5) * 2.0;
  if (uScan.y < 3.5) return 1.0 - abs(h - 0.5) * 2.0;
  return fract(atan(q.z, q.x) / 6.2831853 + 0.5) * 0.28 + (1.0 - h) * 0.72;
}

// p: place in the world. front: gl_FrontFacing. Returns light to add, and in w whether the place is there at all (0: discard).
// mostly: how much of the ordinary surface is left, 0 to 1. Multiply the surface's own color by it.
vec4 transport(vec3 p, bool front, out float mostly) {
  float n = fxNoise(p * 1.7).x - 0.5, fine = fxNoise(p * 7.0 + 0.3).y - 0.5;
  float gone = uScan.x * (1.0 + TRANSPORT_BAND + 0.08) - 0.04;                       // starts before and ends after the body
  float past = gone - transportOrder(p) + (n * 0.07 + fine * 0.05) * uScan.z;        // above 0: the front has passed
  mostly = 1.0;
  if (past < 0.0) {
    float heat = exp(past * 34.0);                                                   // the last skin before the front begins to shine
    return vec4(front ? uLight * heat * 0.9 : uCore * 0.9, 1.0);                     // the cut itself is bright, and never hollow
  }
  float left = 1.0 - past / TRANSPORT_BAND;
  if (left <= 0.0) return vec4(0.0);
  float slice = abs(fract(p.y / TRANSPORT_SLICE + fine * 0.35) - 0.5) * 2.0;         // 0 in the middle of a slice
  float width = left * left * 0.62, hole = fxNoise(p * 3.1 + uScan.w * 0.25).y;
  if (slice > width || hole < 0.62 - left * 0.55) return vec4(0.0);
  mostly = 0.0;
  return vec4(mix(uLight, uCore, left * left * 0.7) * (0.25 + 1.9 * left * left), 1.0);
}

// The sheet of light that lies at the front, for a flat ring or disk that the game moves along with it. r: meters from the middle of the pad.
float transportSheet(vec2 q, float pad) {
  float r = length(q) / pad, a = atan(q.y, q.x);
  float n = fxNoise(vec3(q * 0.9, uScan.w * 0.5)).y, line = (r - 0.96) / 0.02;
  return exp(-line * line) * 1.3 + smoothstep(0.5, 0.96, r) * step(r, 0.97) * smoothstep(0.35, 0.8, n) * 0.22;
}
