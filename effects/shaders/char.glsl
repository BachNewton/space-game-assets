// What fire does to the thing that burns and to the floor and wall beside it: soot, black and cracked char, and embers that breathe. Call it in the surface's own material:
// mix the surface's color toward black by the first number, add the glow, and set the roughness to 0.95 where it is charred. Needs common.glsl.

uniform vec4 uCharAt[2];    // middle of what burns (m, in the same space as p), and how far soot reaches beyond it (m). Two fires at most
uniform vec4 uCharHalf[2];  // its half sizes (m); w = how far it has burned: 0 untouched, 1 charred through
uniform vec4 uCharTurn;     // cosine and sine of each box's turn around +Y
uniform float uCharHot;     // 1 while it burns. After it goes out: exp(-seconds / 40)

// Returns x = how black, y = how charred; glow is light to add
vec2 char_(vec3 p, vec3 n, float time, out vec3 glow) {
  vec2 sum = vec2(0.0); glow = vec3(0.0);
  for (int i = 0; i < 2; i++) { if (uCharAt[i].w <= 0.0) continue;
    vec3 d = p - uCharAt[i].xyz; vec2 cs = i == 0 ? uCharTurn.xy : uCharTurn.zw; d.xz = vec2(d.x * cs.x - d.z * cs.y, d.x * cs.y + d.z * cs.x);
    vec2 a = fxNoise(p * 0.55 / uCharAt[i].w * 0.35), b = fxNoise(p * 2.1); vec3 q = max(abs(d) - uCharHalf[i].xyz, 0.0); q.y *= d.y > 0.0 ? 0.42 : 1.0;      // soot climbs
    float away = length(q) / uCharAt[i].w + (a.x - 0.5) * 0.9 + (b.x - 0.5) * 0.2, burned = uCharHalf[i].w;
    float soot = smoothstep(1.0, 0.1, away / max(burned, 0.01)) * burned, black = smoothstep(0.42, 0.10, away / max(burned, 0.01)) * burned;
    vec2 cell = fxNoise(p * 3.3 + 0.2), fine = fxNoise(p * 9.0); float crack = 1.0 - smoothstep(0.0, 0.035, abs(cell.x - 0.5 + (fine.x - 0.5) * 0.12));         // wood and plastic char in scales
    float breathe = fxNoise(vec3(p.xz * 0.4, time * 0.09)).x, hot = black * uCharHot * smoothstep(0.50, 0.72, a.y * 0.5 + fine.y * 0.2 + breathe * 0.3 + 0.05);
    glow += fxHeat(hot * (0.28 + 0.42 * crack)) * black * (0.15 + crack); sum = max(sum, vec2(max(soot * 0.9, black), black));
  }
  return sum;
}
