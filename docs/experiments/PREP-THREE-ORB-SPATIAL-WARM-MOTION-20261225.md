# Optional Three.js spatial warm motion, independent preview

**Accepted visual baseline:** `8dbbc2cdeeeb21d326eeca826e9cbbf47c330a97`, tree `8cb37bb352f78d8b79c2f11e6f4ea91aa362bc2c`. At 11:34 on 2026-12-25 the user explicitly approved that actual native appearance (“完美，我们做到了”). Preserve that exact branch and the original WebP default. This separate experiment responds to the subsequent request for additional multi-axis poses, occasional quarter/half turns, and varied particles; its subjective native look is NOT yet approved.

## One optical system, not separately rotated rings

- Keep the approved warm copper/white-hot `ACCRETION_FIELD`, black silhouette shader, disc fold, shadow, optional optical edge, direct/bent fragments, geometry counts, and 176×139 canvas in the existing 178×142 native shaped carrier. No new ring, renderer, draw, window or task control. The viewing angle is a common physical two-axis orientation: one continuously unwrapped roll of the whole image with the same inclination in the physical disk/motes and the facing bent-image shader. Integrated azimuth and inward phases never reset for a pose.
- A true 180° **image roll**, not a claim of physical rear-side GR ray tracing: space roll can reach left/right/vertical/opposing orientation. The existing facing bent approximation keeps actual plane inclination between 55° and 88°; as the common roll approaches vertical, its tilt smoothly opens to at most 68° so the luminous disc does not collapse to an almost invisible line. Front/back radial material still comes from the same existing shader. This is a conservative cinematic stylization, not a model of the actual back side.
- Angular velocity integrates with acceleration and a braking-distance bound, capped at 72°/s for idle and 148°/s for state changes before the original small own-hover offset. Seeded idle: usual relaxed variation between infrequent quarter-turns/half-turns (every third/sixth idle decision, irregular 5.5–11s intervals after initial 2.6s). The retained half-turn heading is not forcibly reset after every pose. Real state modes still come solely from the preexisting authoritative observation reducer; the explicitly labelled demo only animates authored local samples. Reduced motion is still static.
- A 160px major axis cannot stand vertically inside a 139px-high canvas. Use a conservative inscribed capsule support bound on the **single shared optical axis**, including deformed inner plane and existing particle margin; near-vertical poses smoothly fit inward and recover width in the approved rest pose. The event horizon size is unchanged. To keep the original inner bent-light ridge visible around that unchanged black shadow, its same-radius projection is corrected by the common fit factor; only the tail fits inward. No second halo or independently rotated arc. Existing offset remains bounded at 0.09 local world units; center, native transform, click region, original geometry and authority do not change.
- Reuse the same 72 motes, five occasional falling ones, original positions and brightness seed, and single Points draw. A deterministic per-particle scalar gives only small independent differences in apparent size, luminance and orbital speed; count, limited infall and actual time/axis remain the same. No global pointer tracker; current trusted own pointer hover only, not during drag/capture. Clear stale hover on entering the existing dragging state.
- The input issue is independent. Do **not** combine or imply a fix for actual GNOME/XWayland missed clicks. The prior f7c identical-visual baseline and optional redraw both still failed in the user's actual reports, despite all arrived 10/10 native/DOM/GDK down/up being accepted. The GDK-region A/B is independently frozen at `2812f187a49bd071bba6570fa254e1d63599886b` and not part of this tree. No user machine access by this implementation.

## Software evidence and limits

Restored the exact public baseline after cloud temporary storage was lost; official npm Three.js 0.180.0 archive independently SHA-512 verified again. Actual Node/V8 export uses genuine r180 Three matrices/geometries. New spatial assertions check the original actual scene through 55/63/76/88° tilt, 0–355° screen roll in 5° steps, both signs of worst local drift on each axis, 36 azimuths, five radii and folded/particle bounds. Includes exact same black event-horizon size/center and common axis, 72 fixed motes, seed and velocity, visible 90°/approximately 180° transition and shared lens/plane fit. Lower-angle bounds from the previous tests were deliberately changed for the requested larger posture; before updating those expectations, two old tests failed on exactly those old amplitude limits, not on renderer or geometry. The other old assertions passed.

```
KOUWEN_THREE_QA_MODULE_DIR="$PWD/.qa" node --test \
 desktop/pet/tests/test_orb_load.cjs desktop/pet/tests/test_three_orb_controls.mjs \
 desktop/pet/tests/test_three_preview_glass.cjs desktop/pet/experiments/orb-motion-contract.test.mjs \
 desktop/pet/tests/test_pet_split.cjs
KOUWEN_THREE_QA_ARCHIVE="$PWD/.qa/three-0.180.0.tgz" \
 PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_native_three_orb_preview -q
```

Actual 108 JS tests passed, no skip. Existing six preview Python tests passed with authorized temporary directory and the original loopback-only fixture (the first sandbox-read-only attempt had two TemporaryDirectory setup errors; not product failures).

Additional isolated EGL/Mesa GLES3.2 actual shader compile/link and native offscreen draws: same four original draw objects, actual r180 projection matrices; frame buffer 352×278 reduced to original 176×139. Eight authored/seeded samples on synthetic navy and white backgrounds, actual alpha bounding box stayed inside buffer. All center RGBA=[0,0,0,255]. Poses: demo t=1.4s 18°, 5.5s −35.9°, 9.6s 89.7°, 13.25s −88.0°, 14.8s −159.9°; idle t=20s 103.9°, 43s −156.9°, 60s −73.4°. The early vertical-spike experiment visibly narrowed excessively; the final coupled tilt and inner-ridge fit specifically preserved a wider disc and curved light. Offscreen software appearance is not an actual GTK, screen, pointer or hardware performance result. Frame scheduling, DPR/raster, fallback, sensors and native source are unchanged; actual user GPU/CPU and visual acceptance must be measured, not inferred.

## Exact optional trial

Use the original verified Three.js tar local to the tester:

```
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m desktop.qa.native_three_orb_preview \
 --renderer three --three-archive /absolute/path/three-0.180.0.tgz \
 --palette warm --optical-edge --confirmed-read-only-orb-preview --motion-demo
```

Omit `--motion-demo` to see long irregular idle (allow up to about a minute for the large turn). This read-only preview never invokes real audio, screen, operation, API, official tasks or other user's windows. A failure uses the original validated fallback rather than two renderers. No main merge. Roll back via the exact approved 8dbbc2c commit if user prefers its motion.
