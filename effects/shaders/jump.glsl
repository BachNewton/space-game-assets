// The jump: a ship folds space around itself into a pocket, the pocket closes, and elsewhere it opens again. Needs common.glsl.
//
// 1. jumpBend moves the picture of everything behind the ship, as a heavy mass would. Use it on the finished picture of the world
//    without the ship, then draw the ship over it.
// 2. jumpLight is the light that runs around the pocket. Add it to that same picture.
// 3. jumpStar and jumpGalaxy turn the sky while travelling. jumpWall is the light on the wall of the pocket, seen from inside.

// at, middle: places on the screen in screen heights. ring: radius of the pocket on the screen, same unit. pull: 0 flat space, 1 a closed pocket.
// Returns where to read the picture (xy), and how much of it reaches the viewer (z): little light gets through the middle of the pocket.
vec3 jumpBend(vec2 at, vec2 middle, float ring, float pull) {
  vec2 d = at - middle;
  float r = max(length(d), 1e-5), reach = r / max(ring * 5.0, 1e-5);
  float shift = pull * ring * ring / r * exp(-reach * reach);
  return vec3(middle + d / r * (r - min(shift, r + ring * 2.5)), mix(1.0, smoothstep(0.12, 0.85, r / max(ring, 1e-5)), pull));
}

// wave: radius of the front that runs outward after the pocket has closed or opened. How far it pushes the picture, in screen heights.
vec2 jumpWave(vec2 at, vec2 middle, float wave, float strength) {
  vec2 d = at - middle;
  float r = max(length(d), 1e-5), x = (r - wave) / max(wave * 0.10, 0.002);
  return -d / r * x * exp(-x * x) * strength;
}

// power: 0 to 1. thick: width of the line in screen heights, at least 1.5 pixels. pixel: one pixel in screen heights.
vec3 jumpLight(vec2 at, vec2 middle, float ring, float power, float thick, float time, vec3 light, vec3 core) {
  vec2 d = at - middle;
  float r = length(d), a = atan(d.y, d.x), x = (r - ring) / thick;
  vec2 n = fxNoise(vec3(cos(a), sin(a), 0.0) * 0.21 + vec3(time * 0.05, 0.0, time * 0.31));
  vec2 m = fxNoise(vec3(cos(a + time * 2.1), sin(a + time * 2.1), 0.3) * 0.55);
  float some = smoothstep(0.40, 0.78, n.y * 0.6 + m.x * 0.4);                                      // light gathers in arcs, never in an even ring
  float line = exp(-x * x) * (0.10 + 2.3 * some * some), around = exp(-abs(r - ring) / (ring * 0.05 + 1e-5)) * 0.05 * (0.3 + some);
  return (mix(core, vec3(1.0), 0.45) * line + light * around) * power;
}

// A star seen from a pocket that moves along ahead. fast: 0 at rest to 0.97. Returns the direction to draw it in; w = how much the light is shifted.
vec4 jumpStar(vec3 dir, vec3 ahead, float fast) {
  float c = dot(dir, ahead), c2 = (c + fast) / (1.0 + fast * c);
  vec3 side = dir - ahead * c;
  float s = length(side);
  return vec4(ahead * c2 + (s > 1e-5 ? side / s : vec3(0.0)) * sqrt(max(1.0 - c2 * c2, 0.0)), (1.0 + fast * c) / sqrt(1.0 - fast * fast));
}
// The other way round, for a picture of the sky: which direction of the resting sky is seen along dir.
vec4 jumpGalaxy(vec3 dir, vec3 ahead, float fast) {
  vec4 r = jumpStar(dir, ahead, -fast);
  return vec4(r.xyz, 1.0 / max(r.w, 1e-3));
}
// Light that is shifted: ahead it turns blue and strong, behind it turns red and fades.
vec3 jumpShift(vec3 color, float shift) {
  float s = clamp(log2(max(shift, 1e-3)), -3.0, 3.0), sum = dot(color, vec3(0.33));
  vec3 to = s > 0.0 ? vec3(0.50, 0.76, 1.35) : vec3(1.5, 0.46, 0.16);
  return mix(color, sum * to, min(abs(s) * 0.45, 0.85)) * clamp(exp2(s * 0.95), 0.0, 2.6);
}

// dir: line of sight. What little gas the pocket sweeps up glows in front of it, and faintly all around.
vec3 jumpWall(vec3 dir, vec3 ahead, float time, vec3 light, vec3 core) {
  float away = acos(clamp(dot(dir, ahead), -1.0, 1.0)), n = fxNoise(dir * 0.18 + ahead * time * 0.02).x;
  return light * (exp(-away * 2.2) * 0.045 * (0.4 + 1.2 * n) + 0.0015) + core * exp(-away * away * 160.0) * 0.16 * (0.7 + 0.6 * n);
}

// The moment when the pocket closes or opens: a thin front of light runs outward, flat, across the way that the ship flies. Draw it on a square that lies across the way,
// around the place where the ship was last or is first. at: meters from that place. front: radius now (m). thin: thickness of the line (m), at least 1.5 pixels
vec3 jumpFront(vec2 at, float front, float thin, float power, float time, vec3 light, vec3 core) {
  float r = length(at), x = (r - front) / thin, k = r / max(front, 1e-4);
  vec2 way = at / max(r, 1e-4), n = fxNoise(vec3(way * 0.45, 0.2)), m = fxNoise(vec3(way * 1.1, 0.7));
  float some = smoothstep(0.34, 0.70, n.y * 0.6 + m.x * 0.4), line = exp(-x * x) * (0.25 + 2.4 * some), after = step(r, front) * exp(-max(1.0 - k, 0.0) * 22.0) * (0.25 + 0.3 * some) * 0.35;
  return (mix(light, core, 0.7) * line + light * after) * power;
}
