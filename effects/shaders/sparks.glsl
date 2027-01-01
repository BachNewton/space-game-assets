// Sparks, drops and chips that fly from an impact. Each is a strip of two triangles, placed by the vertex shader from its number alone,
// so nothing is stored or updated. Needs common.glsl.

uniform vec3 uFrom, uNormal, uAlong;   // where, which way the surface faces, which way the shot came (all length 1 but the first)
uniform vec3 uDown;                    // gravity in m/s2: (0, -9.8, 0) on a deck with 1 g, zero in free fall
uniform vec4 uFly;                     // speed (m/s), spread (0 a jet, 1 a half dome), drag per second, seconds since the hit
uniform vec4 uGrain;                   // thickness (m), longest life (s), 1 = glows or 0 = a cold chip, how far it follows a ricochet (0 to 1)

vec3 sparkStart(float id) {
  vec3 a = fxRandom(id), b = fxRandom(id + 511.0);
  vec3 mirror = normalize(reflect(uAlong, uNormal)), axis = normalize(mix(uNormal, mirror, uGrain.w));
  float turn = a.x * 6.2831853, up = 1.0 - a.y * uFly.y;
  vec3 s = normalize(cross(axis, abs(axis.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0))), t = cross(axis, s);
  vec3 d = axis * up + (s * cos(turn) + t * sin(turn)) * sqrt(max(1.0 - up * up, 0.0));
  d += uNormal * max(0.05 - dot(d, uNormal), 0.0) * 1.3;
  return normalize(d) * uFly.x * (0.15 + 0.85 * b.x * b.x);
}
float sparkLife(float id) { return uGrain.y * (0.25 + 0.75 * fxRandom(id + 97.0).z); }

// where spark number id is after t seconds
vec3 sparkAt(float id, float t) {
  float k = max(uFly.z, 0.001), e = (1.0 - exp(-k * t)) / k;
  vec3 p = sparkStart(id) * e + uDown * (t - e) / k;
  return uFrom + p;
}
// its light: bright at first, then it cools
vec3 sparkGlow(float id, float t) {
  float k = t / sparkLife(id);
  return k > 1.0 ? vec3(0.0) : fxHeat((1.05 - 0.75 * k) * (0.75 + 0.25 * fxRandom(id + 5.0).y));
}

// For sparks that keep coming (a beam that cuts, a torn cable). Every spark flies again and again, each time as another one.
// since: seconds since the source began. every: seconds between two flights of one spark, at least the longest life.
// Returns: x = seconds since this flight began, y = the number to use as id, z = when it began. Leave it out if z is below 0 or after the source has stopped.
vec3 sparkAgain(float id, float since, float every) {
  float own = fxRandom(id + 41.0).x * every, turn = floor((since - own) / every), t = since - own - turn * every;
  return vec3(t, id + mod(turn, 64.0) * 733.0, since - t);
}
