// Exact original WebGL2 shader text from MakkiShizu/dsh-blackhole
// dbe2e5a08b071ad2d93060c023776583cd6eb4a1, lib/client.js.
// MIT, includes s13k (s0xDk/ghostty-blackhole) and MakkiShizu copyrights.
// See LICENSE. No plugin/session/controller/runtime code is included.
export const VERT = `#version 300 es
void main() {
  vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
  gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
`;
export const FRAG = `#version 300 es
precision highp float;
precision highp int;

// blackhole.frag — geodesic-traced Schwarzschild black hole, ported from
// s0xDk/ghostty-blackhole (blackhole.glsl, MIT) to WebGL2 / GLSL ES 3.00.
// Each near-field pixel integrates its own null geodesic
// (Binet form: a = -(3/2) h^2 x / r^5); the far field uses the analytic
// weak-field deflection. The lensed background sky is a procedural texture
// (uBackground) instead of the terminal framebuffer, and the result is
// composited as a premultiplied-alpha overlay above the page.

uniform vec2  uResolution;
uniform float uTime;
uniform float uWall;
uniform float uLastActivity;
uniform float uLevel;
uniform int   uMode;
uniform sampler2D uBackground;
uniform vec2  uFollowPos;
uniform float uFollowWeight;
uniform float uHoleRadius;
uniform float uLensDepth;
uniform float uStarGain;
uniform float uDiskInner;
uniform float uDiskOuter;
uniform float uDiskIncl;
uniform float uDiskRoll;
uniform float uDiskGain;
uniform float uDiskOpacity;
uniform float uDiskTemp;
uniform float uDopplerMix;
uniform float uDiskBeam;
uniform float uDiskSpeed;
uniform float uDiskWind;
uniform float uDiskContrast;
uniform float uExposure;
uniform float uDriftSpeed;
uniform float uWorkArea;
uniform float uDilationMin;
uniform float uTokenAreaMin;
uniform float uTokenAreaMax;
uniform float uTokenHomeX;
uniform float uTokenHomeY;
uniform float uTokenEase;
uniform float uTokenReach;
uniform float uTokenCalm;
uniform float uTokenRush;
uniform float uHoleOpacity; // opacity of the hole itself (shadow + accretion disk)
uniform float uSkyOpacity;  // opacity of the lensed starfield sky plane
uniform float uSky; // 1 = draw the lensed starfield sky around the hole; 0 = hole only (page shows through)
uniform float uRot; // rigid-body spin of the whole disk + photon ring about the hole axis (radians)
uniform int   uSteps;

const int MODE_POMODORO = 0;
const int MODE_CONTEXT  = 1;
const int MODE_MANUAL   = 2;
const int MODE_DEMO     = 3;

const float WORK_PERIOD_MIN = 55.0;
const float BREAK_MIN       = 5.0;
const float IDLE_FADE_SEC   = 90.0;
const float DEMO_SEC        = 42.0;
const float DEMO_GROW_SEC   = 40.0;
const float DEMO_XFADE      = 0.18;
const float DEMO_LEVEL_FLOOR = 0.08;
const float B_CRIT          = 2.5980762;

out vec4 fragColor;

float hash21(vec2 p) {
    p = fract(p * vec2(234.34, 435.345));
    p += dot(p, p + 34.23);
    return fract(p.x * p.y);
}

float vnoiseWrapY(vec2 p, float perY) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float y0 = mod(i.y, perY), y1 = mod(i.y + 1.0, perY);
    return mix(mix(hash21(vec2(i.x, y0)), hash21(vec2(i.x + 1.0, y0)), f.x),
               mix(hash21(vec2(i.x, y1)), hash21(vec2(i.x + 1.0, y1)), f.x),
               f.y);
}

vec2 mirrorUV(vec2 u) { return 1.0 - abs(1.0 - mod(u, 2.0)); }

vec2 rot(vec2 v, float a) {
    float c = cos(a), s = sin(a);
    return vec2(c * v.x - s * v.y, s * v.x + c * v.y);
}

vec2 lissa(float t) {
    return vec2(0.75 * sin(t * 0.37) + 0.25 * sin(t * 0.83 + 1.0),
                0.70 * sin(t * 0.54 + 2.1) + 0.30 * sin(t * 1.07));
}

vec3 blackbody(float T) {
    float t = clamp(T, 1500.0, 40000.0) / 100.0;
    float r = t <= 66.0 ? 1.0 : clamp(1.292936 * pow(t - 60.0, -0.1332047), 0.0, 1.0);
    float g = t <= 66.0 ? clamp(0.3900816 * log(t) - 0.6318414, 0.0, 1.0)
                        : clamp(1.1298909 * pow(t - 60.0, -0.0755148), 0.0, 1.0);
    float b = t >= 66.0 ? 1.0 : (t <= 19.0 ? 0.0 : clamp(0.5432068 * log(t - 10.0) - 1.1962540, 0.0, 1.0));
    return vec3(r, g, b);
}

vec3 stars(vec3 d) {
    vec2 sph = vec2(atan(d.x, -d.z), asin(clamp(d.y, -1.0, 1.0)));
    vec2 g   = sph * 40.0;
    vec2 id  = floor(g);
    float hh = hash21(id);
    if (hh < 0.92) return vec3(0.0);
    vec2 f   = fract(g) - 0.5;
    vec2 off = (vec2(hash21(id + 17.3), hash21(id + 31.7)) - 0.5) * 0.7;
    float spark = smoothstep(0.10, 0.0, length(f - off));
    float tw    = 0.7 + 0.3 * sin(uTime * (0.5 + 2.0 * hash21(id + 5.1)) + 40.0 * hh);
    vec3 tint   = mix(vec3(1.0, 0.82, 0.60), vec3(0.75, 0.85, 1.0), hash21(id + 2.9));
    return tint * spark * tw * ((hh - 0.92) / 0.08);
}

struct DiskLook {
    float temp, incl, roll, inner, outer, opac, dopp, beam, gain, contr, wind, speed, expo, star;
};

DiskLook lookUniforms() {
    return DiskLook(uDiskTemp, uDiskIncl, uDiskRoll, uDiskInner, uDiskOuter, uDiskOpacity,
                    uDopplerMix, uDiskBeam, uDiskGain, uDiskContrast, uDiskWind, uDiskSpeed,
                    uExposure, uStarGain);
}

DiskLook mixLook(DiskLook a, DiskLook b, float f) {
    return DiskLook(
        mix(a.temp,  b.temp,  f), mix(a.incl,  b.incl,  f),
        mix(a.roll,  b.roll,  f), mix(a.inner, b.inner, f),
        mix(a.outer, b.outer, f), mix(a.opac,  b.opac,  f),
        mix(a.dopp,  b.dopp,  f), mix(a.beam,  b.beam,  f),
        mix(a.gain,  b.gain,  f), mix(a.contr, b.contr, f),
        mix(a.wind,  b.wind,  f), mix(a.speed, b.speed, f),
        mix(a.expo,  b.expo,  f), mix(a.star,  b.star,  f));
}

DiskLook demoSlot(int i) {
    if (i == 0) return DiskLook( 5500.0, 1.50,  0.35, 1.8,  8.0, 0.90, 0.60, 2.5, 2.2, 1.6, 7.0, 5.0, 1.40, 0.0);
    if (i == 1) return DiskLook( 4500.0, 1.52,  0.10, 2.2,  7.0, 0.85, 0.35, 2.0, 1.4, 0.5, 7.0, 5.0, 1.20, 0.0);
    if (i == 2) return DiskLook( 3800.0, 0.55, -0.30, 2.2,  6.0, 0.45, 0.90, 3.5, 1.6, 0.4, 3.0, 2.5, 1.10, 0.0);
    if (i == 3) return DiskLook( 6500.0, 0.30,  0.00, 3.0, 10.0, 0.50, 0.80, 2.5, 1.0, 1.1, 7.0, 5.0, 1.00, 0.0);
    if (i == 4) return DiskLook(15000.0, 1.30,  0.35, 3.0, 14.0, 0.35, 1.00, 4.0, 1.2, 1.3, 8.0, 5.0, 0.80, 0.0);
    if (i == 5) return DiskLook(18000.0, 1.05,  0.55, 3.0, 16.0, 0.30, 1.00, 5.0, 1.0, 1.5, 9.0, 6.0, 0.75, 0.0);
    if (i == 6) return DiskLook( 5500.0, 1.50,  0.35, 1.8,  8.0, 0.00, 1.00, 2.5, 0.0, 1.6, 7.0, 5.0, 1.00, 0.6);
    return DiskLook( 5500.0, 1.50,  0.35, 1.8,  8.0, 0.90, 0.60, 2.5, 2.2, 1.6, 7.0, 5.0, 1.40, 0.0);
}

DiskLook demoLook() {
    float u = mod(uTime, DEMO_SEC) / DEMO_SEC * 8.0;
    int i = int(min(u, 7.999));
    float f = smoothstep(1.0 - DEMO_XFADE, 1.0, fract(u));
    int j = i + 1 >= 8 ? 0 : i + 1;
    return mixLook(demoSlot(i), demoSlot(j), f);
}

void main() {
    vec2  res    = uResolution;
    // Ghostty's fragCoord y runs TOP-DOWN; WebGL's gl_FragCoord y runs
    // bottom-up — convert here so every downstream y-semantic (corner home,
    // work-area shield, drift box) matches the upstream shader exactly.
    vec2  uv     = vec2(gl_FragCoord.x / res.x, 1.0 - gl_FragCoord.y / res.y);
    float aspect = res.x / res.y;
    float yUp    = 1.0 - uv.y;
    float t      = uTime * uDriftSpeed;

    // NOTE: no struct-returning ternary here — ANGLE (D3D11) rejects
    // "?: on structures" even in ESSL 3.00, so use if/else assignment.
    DiskLook L = lookUniforms();
    if (uMode == MODE_DEMO) L = demoLook();

    float rin  = max(L.inner, 1.6);
    float rout = max(L.outer, rin + 0.5);

    float I, sz;
    vec2  center;
    if (uMode == MODE_POMODORO) {
        float workSec  = WORK_PERIOD_MIN * 60.0;
        float cycleSec = workSec + BREAK_MIN * 60.0;
        float phase    = mod(uWall, cycleSec);
        float collapse = min(60.0, workSec * 0.15);
        float grow = clamp(phase / workSec, 0.0, 1.0)
                   * (1.0 - smoothstep(workSec - collapse, workSec, phase));
        I = mix(0.12, 1.0, grow);
        float idle = max(0.0, uTime - uLastActivity);
        I *= 1.0 - smoothstep(IDLE_FADE_SEC, max(BREAK_MIN * 60.0, IDLE_FADE_SEC + 1.0), idle);
        sz = mix(0.22, 1.0, I);
        float ext = (rout / B_CRIT) * uHoleRadius * sz;
        float yLo = uWorkArea + 0.12 + ext;
        float yHi = max(yLo, 0.90 - ext);
        float spd = mix(0.35, 1.0, I);
        center = vec2(
            0.5 + (0.24 * sin(t * 0.21) + 0.05 * sin(t * 0.083)) * spd,
            1.0 - mix(yLo, yHi, 0.5 + (0.42 * sin(t * 0.157 + 2.0) + 0.08 * sin(t * 0.117)) * spd));
        center += I * vec2(0.040 * sin(t * 0.83) + 0.020 * sin(t * 1.31),
                           0.030 * sin(t * 1.03 + 1.0));
    } else {
        float lvl = (uMode == MODE_DEMO)
                  ? mix(DEMO_LEVEL_FLOOR, 1.0, min(mod(uTime, DEMO_SEC) / DEMO_GROW_SEC, 1.0))
                  : uLevel;
        if (lvl < 0.0) { fragColor = vec4(0.0); return; }
        float g = pow(clamp(lvl, 0.0, 1.0), uTokenEase);
        I = mix(0.10, 1.0, g);
        float rhMin = sqrt(uTokenAreaMin * aspect / 3.1415927);
        float rhMax = sqrt(uTokenAreaMax * aspect / 3.1415927);
        float rhT = mix(rhMin, rhMax, g) * (uHoleRadius / 0.08);
        sz = rhT / max(uHoleRadius, 1e-4);
        float marg = min(rhT * mix(1.45, 0.90, g), 0.5 * (1.0 - uWorkArea - 0.03));
        float xPad = marg / aspect;
        vec2  fullLo = vec2(min(xPad, 0.5), marg);
        vec2  fullHi = vec2(max(0.5, 1.0 - xPad), max(marg, 1.0 - (uWorkArea + 0.03 + marg)));
        vec2  corner = clamp(vec2(uTokenHomeX, uTokenHomeY), fullLo, fullHi);
        float reach  = mix(0.06, max(uTokenReach, 0.06), g);
        vec2  lo = vec2(mix(corner.x, fullLo.x, reach), fullLo.y);
        vec2  hi = vec2(fullHi.x, mix(corner.y, fullHi.y, reach));
        vec2  room   = max((hi - lo) * 0.5, vec2(0.0));
        vec2  wobAmp = min(vec2(0.010 + 0.030 * g), max(room * 0.35, vec2(0.006)));
        vec2  ampEff = max(room - wobAmp, vec2(0.0));
        vec2  wander = mix(lissa(t * uTokenCalm), lissa(t * uTokenRush), g);
        center = (lo + hi) * 0.5 + wander * ampEff
               + wobAmp * vec2(cos(t * 0.8), sin(t * 1.0));
    }

    center = mix(center, uFollowPos, clamp(uFollowWeight, 0.0, 1.0));

    float vis = smoothstep(0.0, 0.10, I);
    if (vis <= 0.0) { fragColor = vec4(0.0); return; }
    float rh = uHoleRadius * sz;

    float dil = mix(1.0, uDilationMin, I);
    float shield = vis * smoothstep(uWorkArea, uWorkArea + 0.18, yUp);

    vec2  p    = (uv - center) * vec2(aspect, 1.0);
    float plen = length(p);

    float windowF = exp(-pow(plen / (7.0 * rh), 2.0));

    // Overlay envelope. R1 must stay strictly below R2: smoothstep(edge0,
    // edge1, x) is UNDEFINED when edge0 >= edge1, and big-disk presets
    // (Quasar outer=14, Blazar=16, White Dwarf Beam=18) push rout/B_CRIT+1.35
    // past 6.5 — on ANGLE the reversed edges invert env (hole vanishes, the
    // surrounding sky stays). Cap R1 at 5.0*rh so the fade band always exists.
    float R1 = min(rh * (rout / B_CRIT + 1.35), rh * 5.0);
    float R2 = rh * 6.5;
    float env = 1.0 - smoothstep(R1, R2, plen);

    float W  = B_CRIT / max(rh, 1e-4);
    vec2  pr = rot(vec2(p.x, -p.y), L.roll) * W;
    float b  = length(pr);

    float bmax = rout + 3.0;
    float Z0   = max(14.0, rout + 5.0);

    if (b >= bmax) {
        float u    = Z0 * inversesqrt(Z0 * Z0 + b * b);
        float defl = (2.0 / (W * W)) / max(plen, 1e-4)
                   * (1.29 * u + 0.07) * max(uLensDepth - 2.14 * u + 0.75, 0.0)
                   * windowF * shield;
        vec2  dir  = p / max(plen, 1e-5);
        vec3  term = vec3(0.0);
        float ab = 0.035 * smoothstep(1.0, 2.0, b / bmax);
        for (int i = 0; i < 3; i++) {
            float k   = 1.0 + (float(i) - 1.0) * ab;
            vec2  sp  = p - dir * defl * k;
            vec2  suv = mirrorUV(center + sp / vec2(aspect, 1.0));
            term[i]   = texture(uBackground, suv)[i];
        }
        vec3 d = normalize(vec3(-(pr / b) * (2.0 / b), -1.0));
        // far field: only the sky layer exists here (outside the disk region)
        vec3  skyLayer = term + stars(d) * L.star * windowF;
        float skyA = uSky * uSkyOpacity * vis * shield * env;
        fragColor = vec4(skyLayer * skyA, skyA);
        return;
    }

    vec3  x  = vec3(pr, Z0);
    vec3  v  = vec3(0.0, 0.0, -1.0);
    float h2 = dot(pr, pr);

    float ci = cos(L.incl), si = sin(L.incl);
    vec3  n  = vec3(0.0, si, ci);
    vec3  e2 = vec3(0.0, ci, -si);
    float sdir = L.speed < 0.0 ? -1.0 : 1.0;
    float spd  = abs(L.speed);

    vec3  emitc = vec3(0.0);
    float trans = 1.0;
    bool  captured = false;
    float sPrev = dot(x, n);
    vec3  xPrev = x;

    for (int i = 0; i < uSteps; i++) {
        float r2 = dot(x, x);
        if (r2 < 1.0) { captured = true; break; }
        if (x.z < -Z0 && v.z < 0.0) break;
        if (r2 > 4.0 * Z0 * Z0) break;
        float r  = sqrt(r2);
        float dt = clamp(0.16 * r, 0.03, 1.5);
        vec3 a = -1.5 * h2 * x / (r2 * r2 * r);
        v += a * (0.5 * dt);
        x += v * dt;
        r2 = dot(x, x);
        r  = sqrt(r2);
        a  = -1.5 * h2 * x / (r2 * r2 * r);
        v += a * (0.5 * dt);

        float s = dot(x, n);
        if (s * sPrev < 0.0 && trans > 0.02) {
            float tc = sPrev / (sPrev - s);
            vec3  xc = mix(xPrev, x, tc);
            float rc = length(xc);
            if (rc > rin && rc < rout) {
                float band = smoothstep(rin, rin * 1.25, rc)
                           * (1.0 - smoothstep(rout * 0.70, rout, rc));
                float phi   = atan(dot(xc, e2), xc.x);
                // rigid-body spin: the whole disk + photon ring revolve about the
                // hole axis (uRot, radians) — the inclination is untouched
                float turns = (phi + uRot) / 6.2831853;
                float kep   = pow(rin / rc, 1.5);
                float gloc  = sqrt(max(1.0 - 1.5 / rc, 0.02));
                float swirl = rc * L.wind * 0.12 - t * kep * spd * gloc * dil * sdir;
                float streaks = vnoiseWrapY(vec2(rc * 2.8, turns * 19.0 + swirl * 3.0), 19.0) * 0.65 +
                                vnoiseWrapY(vec2(rc * 1.0, turns * 9.0  + swirl * 1.5 + 7.0), 9.0) * 0.35;
                streaks = 0.35 + L.contr * streaks * streaks;
                vec3  gasdir = normalize(cross(n, xc)) * sdir;
                float beta   = clamp(inversesqrt(max(2.0 * (rc - 1.0), 0.2)), 0.0, 0.99);
                float g      = gloc / max(1.0 + beta * dot(gasdir, normalize(v)), 0.05);
                g = mix(1.0, g, L.dopp);
                float xpr   = max(1.0 - sqrt(rin / rc), 0.0);
                float tprof = pow(rin / rc, 0.75) * pow(xpr, 0.25) / 0.488;
                vec3  cbb   = blackbody(L.temp * tprof * g);
                float boost = pow(g, L.beam);
                float density = band * streaks;
                emitc += trans * cbb * (L.gain * 2.2 * density * tprof * tprof * boost);
                trans *= 1.0 - clamp(L.opac * density, 0.0, 1.0);
            }
        }
        sPrev = s;
        xPrev = x;
    }
    if (!captured && dot(x, x) < 4.0) captured = true;

    vec3 bg = vec3(0.0);
    if (!captured) {
        vec3 d = normalize(v);
        bg += stars(d) * L.star * windowF * shield;
        if (d.z < -0.05) {
            float tpl = (-uLensDepth - x.z) / d.z;
            vec3  hp  = x + d * tpl;
            vec2  q   = rot(hp.xy, -L.roll) / W;
            vec2  sp  = vec2(q.x, -q.y);
            vec2  suv = mirrorUV(center + (p + (sp - p) * windowF * shield) / vec2(aspect, 1.0));
            float toward = smoothstep(0.05, 0.35, -d.z);
            bg += texture(uBackground, suv).rgb * toward;
        }
    }

    // Two independently-opacity'd layers, composited hole-over-sky
    // (premultiplied "over"). Hole = shadow + accretion disk (uHoleOpacity);
    // sky = the lensed starfield plane (uSkyOpacity). With uSky off the sky
    // layer vanishes and only the hole renders over the untouched page.
    vec3  diskCol   = vec3(1.0) - exp(-emitc * L.expo);
    vec3  skyLayer  = bg * trans;
    vec3  holeLayer = diskCol;
    float skyA  = uSky * uSkyOpacity * vis * shield * env;
    float holeA = uHoleOpacity * vis * shield
        * (captured ? 1.0 : max(max(diskCol.r, diskCol.g), diskCol.b));
    vec3  col   = holeLayer * holeA + skyLayer * skyA * (1.0 - holeA);
    float alpha = holeA + skyA * (1.0 - holeA);
    fragColor = vec4(col, alpha);
}
`;
export const GARGANTUA = Object.freeze({ diskTemp: 4500, diskIncl: 1.52, diskRoll: 0.1, diskInner: 2.2, diskOuter: 7.0, diskOpacity: 0.85, dopplerMix: 0.35, diskBeam: 2.0, diskGain: 1.4, diskContrast: 0.5, diskWind: 7.0, diskSpeed: 5.0, exposure: 1.2, starGain: 0 });
