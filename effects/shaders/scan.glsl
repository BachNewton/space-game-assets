// A scan: a front sweeps over the thing and leaves fine contour lines behind it for a moment, as if it were being drawn. Then a thin outline says: known.
// scanSurface goes into the material that the thing already has. scanEdge draws the outline from a picture in which only the scanned thing was drawn, white on black.
// In space nothing is seen between the scanner and the thing. Needs common.glsl. Fragment shaders only (fwidth).

uniform vec4 uScanWay;     // which way the front moves (length 1), and where it is now: dot(p, way) at the front (m)
uniform vec4 uScanLook;    // thickness of the front (m), meters between two contour lines, how far behind the front they last (m), brightness
uniform vec3 uLight, uCore;

float scanLine(float x, float wide) { float w = max(fwidth(x), 1e-5), d = abs(fract(x - 0.5) - 0.5) / w; return smoothstep(wide + 0.7, wide - 0.3, d) * smoothstep(0.55, 0.15, w); }    // wide: half width in pixels. Lines that crowd together fade out

vec3 scanSurface(vec3 p, vec3 n, vec3 eye) {
  float s = dot(p, uScanWay.xyz) - uScanWay.w, behind = -s, wide = max(uScanLook.x, fwidth(s) * 1.6); if (s > wide * 3.0) return vec3(0.0);      // never thinner than about three pixels, so that it shows on a large ship too
  float front = exp(-s * s / (wide * wide)), wake = behind > 0.0 ? exp(-behind / uScanLook.z * 14.0) : 0.0, left = behind > 0.0 ? exp(-behind / uScanLook.z * 3.0) : 0.0;
  vec3 up = abs(uScanWay.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0), side = normalize(cross(up, uScanWay.xyz)); up = cross(uScanWay.xyz, side);
  float lines = max(scanLine(dot(p, uScanWay.xyz) / uScanLook.y, 0.55), 0.6 * scanLine(dot(p, up) / uScanLook.y, 0.4));
  float grain = fxNoise(p / uScanLook.y * 0.31).y;
  return ((uLight + uCore) * front * (1.5 + 1.5 * grain) * 2.0 + uLight * wake * (0.30 + 0.30 * grain) + uLight * lines * left * 0.9 + uLight * left * (0.03 + 0.20 * pow(1.0 - abs(dot(n, eye)), 2.0))) * uScanLook.w;
}
// The outline. mask: 1 where the thing is. at: place in that picture (0 to 1). pixel: size of one pixel there. wide: thickness in pixels. Returns how much line is here
float scanEdge(sampler2D mask, vec2 at, vec2 pixel, float wide) {
  float here = textureLod(mask, at, 0.0).r, most = 0.0;
  for (int i = 0; i < 16; i++) { float a = float(i) * 0.3926991, r = i % 2 == 0 ? 1.0 : 0.6; most += textureLod(mask, at + vec2(cos(a), sin(a)) * pixel * wide * r, 0.0).r; }
  return smoothstep(0.02, 0.30, most / 16.0) * (1.0 - here);                                     // outside the thing only, so that it hides nothing of it
}
