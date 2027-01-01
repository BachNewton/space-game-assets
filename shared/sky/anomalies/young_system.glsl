// A young system: a star half hidden in a wide disk of dust and gas, with gaps where planets gather. Needs common.glsl and glow.glsl.
// 1 unit = the outer edge of the disk. The star stands at 0, the disk lies in the plane y = 0 and turns from +x toward +z.

uniform vec4 uYoung;      // dust, brightness, how thick the disk is at its edge, turns per second at the outer edge
uniform vec4 uGaps[3];    // the gaps: distance from the star, half width, angle of the planet in it, how empty (0 to 1)
uniform vec4 uCrash;      // where two large bodies struck each other, and how far the hot dust has spread
uniform vec4 uLampAt;     // the ship's search light: place, brightness (0 = off)
uniform vec4 uLampWay;    // its direction, cosine of half its angle

#ifdef YOUNG_FAR
const int YOUNG_STEPS = 18;
#else
const int YOUNG_STEPS = 35;
#endif

// Dust at a place (x), and how much of the star's light reaches it (y)
vec2 youngDust(vec3 p, float pixel, float lod, float ds, float seen) {
  float r = length(p.xz) + 1e-4, h = uYoung.z * pow(r, 1.22) + 0.0008, y = p.y / h; if (r > 1.25 || abs(y) > 4.2) return vec2(0.0, 1.0);
  float a = atan(p.z, p.x), turn = 6.2831853 * uYoung.w * uTime * pow(r, -1.5) * 0.15, lane = 1.0, wave = 0.0, gap = 0.0;
  float ragged = 0.09 * sin(a * 3.0 + r * 11.0) + 0.06 * sin(a * 7.0 - r * 23.0 + 1.3) + 0.04 * sin(a * 16.0 + 2.1);
  for (int i = 0; i < 3; i++) { vec4 g = uGaps[i]; float x = (r - g.x) / g.y + ragged, in_ = exp(-x * x * x * x); lane *= 1.0 - g.w * in_; gap = max(gap, in_); float rim = (abs(r - g.x) - g.y * 1.35) / (g.y * 0.35); lane += 0.70 * exp(-rim * rim);      // dust piles up at the edges of a gap
    if (i == 0) continue; float s = a - g.z + 2.4 * log(r / g.x) * sign(r - g.x); s -= 6.2831853 * floor(s / 6.2831853 + 0.5); wave += exp(-s * s * 16.0) * exp(-abs(r - g.x) / g.x * 5.0); }      // the two outer planets pull a faint wave through the disk beside them
  float b = a - turn - 0.12 * log(r); vec2 e = vec2(cos(b), sin(b)), c = e * r, arc = vec2(r * 9.0, a * r * 2.0);
  vec2 big = skyNoise(vec3(c.x, p.y, c.y), 0.62, pixel), ring = skyNoise(vec3(e * 0.10, r * 2.6), 1.0, pixel * 2.6), thread = skyNoise(vec3(e * 0.30, r * 9.0), 1.0, pixel * 9.0), mid = skyNoise(vec3(e.x * 0.10 + p.y * 1.6, e.y * 0.10, r) + big.x * 0.1, 0.17, pixel), fine = skyNoise(vec3(e.x * 0.11 + p.y * 1.4, e.y * 0.11, r) + mid.x * 0.03, 0.043, pixel);      // drawn out along the way it turns
  float detail = (big.x - 0.5) * 1.2 + (ring.x - 0.5) * 2.6 + (thread.y - 0.45) * 2.4 + (mid.y - 0.45) * 1.9 + (fine.y - 0.45) * 2.2, clump = 0.0, body = exp(-0.5 * y * y * (0.7 + 0.9 * big.y));
  bool thin = (body * lane + gap * 0.3) * exp(detail) * uYoung.x * ds * seen < 0.0015;               // nothing here that anybody would see: the rest of the work is saved
  if (gap > 0.05 && !thin) {                                                                                // what is left in a gap hangs in streams along the way it turns, and gathers in clumps
    float t = 6.2831853 * uYoung.w * uTime * 0.9; vec2 u = vec2(cos(a - t), sin(a - t)); vec2 s1 = skyNoise(vec3(u * r * 0.55, r * 3.0) + vec3(0.0, p.y * 5.0, p.y * 9.0), 0.16, pixel * 3.0), s2 = skyNoise(vec3(u * r, p.y * 1.3).xzy + 0.3, 0.075, pixel);
    clump = gap * exp(-0.35 * y * y) * (smoothstep(0.50, 0.74, s1.x * 0.5 + s1.y * 0.6) * 0.05 + smoothstep(0.66, 0.80, s2.x + (fine.y - 0.45) * 0.35) * smoothstep(0.54, 0.66, s1.x) * 2.6);
  }
#ifndef YOUNG_FAR
  if (lod < 0.16 && !thin) { float k = 1.0 - smoothstep(0.06, 0.16, lod); vec2 n1 = skyNoise(vec3(c.x, p.y, c.y) + fine.x * 0.006, 0.0125, pixel), n2 = lod < 0.04 ? skyNoise(vec3(c.x, p.y, c.y) + n1.x * 0.0015, 0.0031, pixel) : vec2(0.45);      // up close: shreds and threads
    detail += ((n1.y - 0.45) * 3.4 + (n2.y - 0.45) * 2.6 * (1.0 - smoothstep(0.015, 0.04, lod))) * k; }
#endif
  float rough = exp(detail);
  float d = body * lane * (1.0 + 0.9 * wave) * rough * pow(r + 0.03, -0.9) * smoothstep(0.012, 0.035, r) * smoothstep(1.15, 0.62, r + (big.x - 0.5) * 0.5) + clump * exp(detail * 0.5) * pow(r + 0.03, -0.9);
  float edge = 1.0; if (lod < 0.5 && !thin) { float k = 1.0 - 0.010 / r; vec2 m2 = skyNoise(vec3(e.x * 0.10 + p.y * 1.6 * k, e.y * 0.10, r * k) + big.x * 0.1, 0.17, pixel), f2 = skyNoise(vec3(e.x * 0.11 + p.y * 1.4 * k, e.y * 0.11, r * k) + mid.x * 0.03, 0.043, pixel); edge = mix(1.0, clamp(0.55 + (mid.y - m2.y) * 2.5 + (fine.y - f2.y) * 3.6, 0.10, 2.6), smoothstep(0.5, 0.3, lod)); }      // the side toward the star is lit, the other lies in shade
  float veil = exp(-abs(y) * 0.9) * 0.010 * rough * (1.0 - 0.8 * gap);                                                 // the last of the cloud that it was born from
  if ((d + veil) * uYoung.x * ds * seen < 0.0012) return vec2((d + veil) * uYoung.x, 0.5);
  float up = abs(p.y) / r / (uYoung.z * 1.25);                                                     // how steeply the star sees this place: the flat middle lies in the shadow of what is closer in
  vec2 hole = skyNoise(vec3(e * 0.30, p.y / r * 1.6), 1.0, 0.004), slit = skyNoise(vec3(e * 1.15, p.y / r * 5.0), 1.0, 0.004);      // the walls are torn, so light comes through in shafts that all point away from the star
  float shaft = mix(smoothstep(0.50, 0.66, hole.x * 0.55 + slit.y * 0.5), 0.42, smoothstep(0.12, 0.7, lod)), open = exp(-3.2 * exp(-up * up * 1.1));
  return vec2((d + veil) * uYoung.x, edge * (open * (0.45 + 1.5 * shaft) + 0.55 * shaft * exp(-up * up * 0.2) * (0.25 + gap)));
}
vec4 youngSystem(vec3 from, vec3 dir, float solid, float pixel, float jitter) {
  vec4 sum = vec4(0.0, 0.0, 0.0, 1.0); vec3 keep3 = vec3(1.0); vec2 b = fxBox(from, dir, vec3(-1.2, -0.34, -1.2), vec3(1.2, 0.34, 1.2)); b.y = min(b.y, solid);
  float near = max(-dot(from, dir), 0.0), miss = length(from + dir * near); const vec3 RED = vec3(0.72, 1.0, 1.42);
  if (b.y > b.x) {
    float t = b.x; bool first = true;
    for (int i = 0; i < YOUNG_STEPS; i++) {
      vec3 p = from + dir * t; float r = length(p.xz), h = uYoung.z * pow(min(r, 1.2), 1.22) + 0.0008, span = b.y - b.x;
      float ds = clamp(max(abs(p.y) - 3.0 * h, 0.0) / max(abs(dir.y), 0.05) * 0.8, min(0.36 * h, 0.0010 + t * 0.115) + 0.006 * t + 0.0002, 0.12); ds = max(ds, min(span / float(YOUNG_STEPS) * 0.35, 0.0010 + t * 0.12)); if (first) { t += ds * jitter; p = from + dir * t; first = false; }
      if (t > b.y) break;
      float R = length(p) + 0.01; vec2 d = youngDust(p, max(pixel * t, ds * 0.12), t, ds, keep3.g); float c = dot(p / R, dir), g = 0.45, ph = mix(1.0, (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * c, 1.5), 0.6);
      vec3 cut = exp(-d.x * ds * RED), hue = mix(vec3(1.0, 0.74, 0.50), vec3(0.96, 0.52, 0.26), clamp(1.0 - d.y, 0.0, 1.0));
      vec3 star = hue * (d.y * ph * 0.20 / (0.06 + R * sqrt(R)) + 0.006 / (0.1 + R)) + vec3(1.0, 0.30, 0.07) * 0.6 * exp(-R * 30.0) + vec3(0.13, 0.16, 0.24) * 0.055;
      for (int k = 0; k < 3; k++) { vec3 w = p - vec3(cos(uGaps[k].z), 0.0, sin(uGaps[k].z)) * uGaps[k].x; star += vec3(1.0, 0.42, 0.14) * 0.00010 / (dot(w, w) + 0.00003); }          // planets still hot from gathering light the dust around them
      vec3 w = p - uCrash.xyz; float q = length(w) / uCrash.w; star += vec3(1.0, 0.30, 0.08) * 1.3 / (1.0 + q * q * 2.0);
      if (q < 2.2) { vec2 n = skyNoise(normalize(w) * 0.35 + q * 0.05, 1.0, 0.0), m = skyNoise(w, uCrash.w * 1.1, pixel * t); float hot = exp(-q * q * 2.0) * (0.25 + 1.5 * m.y) + exp(-pow((q - 1.0 - (n.x - 0.5) * 0.9) / 0.20, 2.0)) * n.y * (0.4 + m.y);      // the cloud of a collision, still glowing
        sum.rgb += keep3 * skyGlow(900.0 + 1500.0 * hot, 0.35) * hot * hot * ds / uCrash.w * 5.0; }
      if (uLampAt.w > 0.0) { vec3 o = p - uLampAt.xyz; float l = dot(o, o) + 1e-7, s = dot(o, uLampWay.xyz) / sqrt(l); star += vec3(0.90, 0.95, 1.0) * uLampAt.w * smoothstep(uLampWay.w, mix(uLampWay.w, 1.0, 0.4), s) / (l * 4e4 + 0.02) * exp(-sqrt(l) * 30.0); }
      sum.rgb += keep3 * (1.0 - cut) * star * uYoung.y; keep3 *= cut; t += ds; if (keep3.r < 0.015) break;
    }
  }
  float half_ = 0.0052, d = miss / half_, edge = pixel * near / half_;                             // the star itself, dimmed and reddened by what lies before it
  if (near < solid && dot(from, dir) < 0.0) sum.rgb += keep3 * vec3(1.0, 0.66, 0.42) * 7.0 * clamp((1.0 - d) / max(edge, 1e-3) + 0.5, 0.0, 1.0);
  float q = dot(from, dir), den = max(1.0 - dir.y * dir.y, 1e-4), up = (from.y - q * dir.y) / den, at = (from.y * dir.y - q) / den;      // two thin jets of gas along its axis, in knots
  if (at > 0.0 && at < solid) { float u = abs(up), sway = (fxNoise(vec3(0.6, u * 0.5 - uTime * 0.002, 0.1)).x - 0.5) * 0.03 * u, off = length(from + dir * at - vec3(sway, up, sway)), w = 0.003 + 0.014 * u, n = skyNoise(vec3(off * 6.0, u * 1.6 - uTime * 0.004, up > 0.0 ? 0.2 : 0.7), 1.0, 0.001).y, knot = 0.10 + 4.5 * pow(fxNoise(vec3(0.3, u * 0.85 - uTime * 0.004, up > 0.0 ? 0.2 : 0.7)).y, 3.0) * (0.3 + 1.5 * n);
    sum.rgb += keep3 * mix(vec3(1.0, 0.42, 0.30), vec3(0.7, 0.8, 1.0), exp(-u * 9.0)) * exp(-off * off / (w * w)) * knot * exp(-u * 3.0) * smoothstep(0.006, 0.03, u) * 0.32; }
  return vec4(sum.rgb, dot(keep3, vec3(0.3, 0.5, 0.2)));
}
