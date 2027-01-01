// A pulsar: a neutron star 24 km across, two beams that sweep around once every 11.8 s, and the wind that its flight through thin gas tears into a tail.
// Needs common.glsl and glow.glsl. 1 unit = 1000 km. The star stands at 0 and flies toward +x. Its axis is uSpin.

uniform vec3 uSpin;      // the axis it turns around, length 1
uniform vec4 uBeam;      // angle between axis and beams (radians), half their width (radians), turns per second, brightness
uniform vec4 uWind;      // distance of the front ahead of the star, brightness of the wind, of the front, length of the tail

#ifdef PULSAR_FAR
const int PULSAR_STEPS = 24;
#else
const int PULSAR_STEPS = 46;
#endif

vec3 pulsarBeam(float time) {                                    // where one beam points. The other one points the other way
  vec3 a = normalize(cross(uSpin, vec3(0.0, 0.31, 0.95))), b = cross(uSpin, a); float k = 6.2831853 * uBeam.z * time;
  return uSpin * cos(uBeam.x) + (a * cos(k) + b * sin(k)) * sin(uBeam.x);
}
// How far the front of the bow wave lies from the star on this side: the shape of every bow wave. c: cosine of the angle to the way it flies
float pulsarFront(float c) { c = clamp(c, -0.9999, 0.9990); float t = acos(c); return uWind.x * sqrt(3.0 * max(1.0 - t / tan(t), 0.0) + 1e-4) / sin(t); }
// The light of one beam, added up along the line of sight. It is nothing by itself: one sees it where it meets gas
float pulsarCone(vec3 from, vec3 dir, vec3 beam, float solid, float pixel) {
  float m = 1.0 / (1.0 + pow(tan(uBeam.y * 1.5), 2.0)), c = dot(dir, beam), d = dot(from, beam), a = c * c - m, b = c * d - m * dot(from, dir), e = d * d - m * dot(from, from), h = b * b - a * e, sum = 0.0;
  if (h < 0.0) return 0.0; h = sqrt(h); float t0 = (-b - h) / a, t1 = (-b + h) / a; if (t0 > t1) { float s = t0; t0 = t1; t1 = s; }
  float s0 = d + c * t0; if (a > 0.0) { if (c > 0.0) { t0 = t1; t1 = 20.0; } else { t1 = t0; t0 = 0.0; } } else if (s0 < 0.0) return 0.0;
  t0 = max(t0, 0.0); t1 = min(min(t1, solid), 20.0); if (t1 <= t0) return 0.0;
  vec3 u = normalize(cross(beam, uSpin)), v = cross(beam, u);
  for (int i = 0; i < 12; i++) {
    float k = (float(i) + 0.5) / 12.0, lo = max(t0, 0.01), grow = log(max(t1, lo * 1.001) / lo), t = lo * exp(grow * k), ds = t * grow / 12.0; vec3 p = from + dir * t; float s = dot(p, beam); if (s < 0.012) continue;
    vec3 o = (p - beam * s) / (s * tan(uBeam.y)); float q = length(o), r = length(p), in_ = r / pulsarFront(p.x / r);
    vec2 n = skyNoise(vec3(dot(o, u) * 0.16, dot(o, v) * 0.16, log(s) * 0.16 - uTime * 0.006), 1.0, pixel * t / s * 3.5), f = skyNoise(vec3(dot(o, u) * 0.55, dot(o, v) * 0.55, log(s) * 0.10 - uTime * 0.010), 1.0, pixel * t / s * 12.0);
    float thread = pow(max(n.y * 0.5 + f.y * 0.62, 0.0), 4.0) * 7.0, gas = 0.10 + 1.5 * smoothstep(0.30, 0.75, in_) * smoothstep(1.06, 0.96, in_) * (0.3 + 1.2 * skyNoise(p, 1.9, 0.02).y) + 0.05 * smoothstep(1.0, 1.1, in_);      // little where the wind is clear, most in the tangle behind the front
    sum += (exp(-q * q * 2.6) * 0.5 + exp(-pow((q - 0.85) / 0.22, 2.0)) * 0.8) * thread * gas * ds / (s * tan(uBeam.y)) * 0.045 / (0.045 + s) * exp(-s / 2.6) * smoothstep(0.014, 0.022, s);
  }
  return sum;
}
// Thin gas: light per unit of length. rgb
vec3 pulsarGas(vec3 p, float pixel) {
  float r = max(length(p), 1e-3), c = clamp(p.x / r, -1.0, 1.0), R = pulsarFront(c); if (r > R * 1.5) return vec3(0.0);
  vec2 big = skyNoise(p + vec3(uTime * 0.10, 0.0, 0.0), 5.0, pixel), mid = skyNoise(p + vec3(uTime * 0.25, 0.0, 0.0) + big.x, 1.6, pixel), low = skyNoise(p * vec3(0.5, 1.0, 1.0) + vec3(uTime * 0.18, 0.0, 0.0), 0.55, pixel);
  float push = pow(0.5 + 0.5 * c, 3.2), s = r / R + (big.x - 0.5) * 0.42 * (1.0 - 0.75 * push) + (mid.y - 0.45) * 0.20 + (low.x - 0.5) * 0.06, back = max(-p.x, 0.0), x = (s - 1.0) / (0.030 + 0.05 * (1.0 - push));
  float knots = smoothstep(0.34, 0.66, big.y * 0.45 + mid.x * 0.55), front = (exp(-x * x) * (0.05 + 2.3 * knots * (0.25 + low.y)) + exp(-pow((s - 1.05) / 0.12, 2.0)) * 0.05) * push;      // brightest where it pushes hardest, gone toward the tail
  float inside = smoothstep(1.0, 0.80, s);
  vec3 q = vec3((p.x + uTime * 0.30) * 0.16, p.yz); vec2 pull = skyNoise(q + (big.y - 0.5) * 0.5, 1.9, pixel), thin = skyNoise(q * vec3(0.6, 1.0, 1.0) + pull.x * 0.25, 0.62, pixel);
  float torn = smoothstep(0.34, 0.62, big.x * 0.7 + mid.x * 0.3 + 0.10 * exp(-back / uWind.w * 3.0)), strand = pow(max(pull.y * 0.60 + thin.y * 0.6, 0.0), 4.5) * 4.0;
  float tail = inside * smoothstep(0.35, 0.62, s) * strand * torn * exp(-back / uWind.w * 1.9) * 0.42 / (0.6 + 0.7 * r);      // close to the star the wind is too fast to shine
  float h = dot(p, uSpin), flat_ = sqrt(max(r * r - h * h, 0.0)), rings = 0.0;                     // the wind leaves in waves along the star's equator
  for (int i = 0; i < 3; i++) { float k = float(i), at = uWind.x * (0.24 + 0.20 * k), y = (flat_ - at * (1.0 + 0.10 * (mid.x - 0.5))) / (0.018 + 0.010 * k), z = h / (0.016 + 0.05 * flat_); rings += exp(-y * y - z * z) * (1.0 - 0.25 * k); }
  return (vec3(0.36, 0.60, 1.0) * tail + vec3(0.62, 0.80, 1.0) * (rings * (0.10 + 2.2 * mid.y * low.y * 2.0) * 1.4)) * uWind.y + vec3(1.0, 0.15, 0.10) * front * uWind.z;
}
vec4 pulsar(vec3 from, vec3 dir, float solid, float pixel, float jitter) {
  vec3 beam = pulsarBeam(uTime), sum = vec3(0.0); vec2 star = skyBall(from, dir, 0.01481); float through = 1.0;
  if (star.y > star.x && star.x > 0.0 && star.x < solid) {                                         // the star: far hotter than any other, hottest where the beams leave it
    solid = star.x; through = 0.0; vec3 c = -dir, off = from + dir * dot(-from, dir); float b = min(length(off) / 0.01481, 1.0), mu = sqrt(1.0 - b * b), turn = 1.0 - (1.0 - mu) / 0.656;      // its gravity bends the light so far that a third of the other side comes into view
    vec3 n = c * turn + off / max(length(off), 1e-6) * sqrt(max(1.0 - turn * turn, 0.0)); float pole = acos(clamp(abs(dot(n, beam)), 0.0, 1.0)), far_ = star.x * pixel / 0.012;
    vec2 a = skyNoise(n, 0.9, far_), f = skyNoise(n + a.x * 0.1, 0.22, far_); float cap = smoothstep(0.30, 0.10, pole + (a.x - 0.5) * 0.10), warm = smoothstep(1.3, 0.2, pole), belt = smoothstep(0.35, 0.62, a.x * 0.6 + f.y * 0.5);
    sum = (vec3(0.10, 0.20, 0.62) * (0.45 + 0.25 * belt) + vec3(0.20, 0.38, 1.0) * warm * (0.55 + 0.5 * f.y) + vec3(0.85, 0.94, 1.0) * cap * (2.6 + 2.0 * f.y)) * (0.10 + 0.90 * pow(mu, 0.8));
  }
  vec2 b = fxBox(from, dir, vec3(-uWind.w * 1.7, -5.0, -5.0), vec3(uWind.x * 1.4, 5.0, 5.0)); b.y = min(b.y, solid);
  if (b.y > b.x) {
    float mid = clamp(-dot(from, dir), b.x, b.y);                                                  // most steps near the star
    for (int i = 0; i < PULSAR_STEPS; i++) {
      float k = (float(i) + jitter) / float(PULSAR_STEPS) * 2.0 - 1.0, s = k * (0.25 + 0.75 * abs(k)), len = s < 0.0 ? mid - b.x : b.y - mid, at = mid + s * len, ds = (0.25 + 1.5 * abs(k)) * len * 2.0 / float(PULSAR_STEPS);
      if (len > 0.0) sum += pulsarGas(from + dir * at, max(pixel * at, ds * 0.15)) * ds;
    }
  }
  sum += vec3(0.60, 0.78, 1.0) * uBeam.w * (pulsarCone(from, dir, beam, solid, pixel) + pulsarCone(from, dir, -beam, solid, pixel));
  return vec4(sum, through);
}
