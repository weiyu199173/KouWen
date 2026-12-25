# Same warm optical system: slight vertical compression and faster shared flow

User asked to see the selected warm version with its extra circle removed, a subtle local optical bend, slightly flattened rather than fully round, and a noticeably faster accretion flow, together. The exact prior no-secondary-halo + verified native edge-pin checkpoint is independently recoverable at public commit `10092e68ee820946a0ebb280e70c2b1fbbde4e9d` (branch `prep/three-orb-no-secondary-halo-20261225`, tested tree `83d4d2224252e0fbea9371db41ea20b7a06e5fa9`). B's five native files remain identical. No screen sampling, real background refraction or new state/capability.

## Narrow changes
- Apply one world-space vertical scale of .95 to the entire optical scene, translated about the existing shadow center y=.13. Sphere, direct accretion plane, both lensed arcs and motes all inherit the same transform. No independent ring deformation, camera/viewport, CSS, click shape or drag-position change. Horizontal size and center remain fixed.
- Feed the exact same shared time uniform at 1.5× the elapsed animation phase for direct/bent accretion material and particles. Existing differential orbital rate, pulse/wave cadence, state energy, pause/reduced-motion, palettes, logical raster budget, actual frame scheduler, and mesh/draw count are unchanged.
- Warm remains default; cold and local optical bend off remain explicit alternatives. Optical bend is limited to already-covered generated disc light; no actual desktop behind the canvas is sampled or claimed to be refracted.

## Actual software evidence
At logical 176×139, the real locked Three r180 matrices and four shader geometry draws rendered in Mesa software OpenGL ES 3.2, via a 352×278 synthetic RGBA offscreen sample reduced to logical size. Previous no-halo vs slightly flattened and faster variant:
- Exact black-center RGBA remains [0,0,0,255].
- Thresholded near-black, nearly opaque pixels old bbox x57..117 / y35..95, new bbox x57..117 / y37..94 at phase sample 1.2 s; at 1.7 s the new bbox remains the same. This is an image metric, not a physical raytrace claim.
- New phase 1.2→1.7 s changes 2,129 logical RGBA pixels by >15 in at least one channel. Joint direction and shared time are also asserted directly by actual Three tests. This is not a real GPU/fan or compositor measurement.
- Real Node targeted regressions 8/8, including actual exact Three scene, shared center/axis, .95 vertical transform, unchanged horizontal radius, exact 1.5× time, reduced-motion zero time, no extra halo, startup ownership and slim controls.
- Native edge-pin and read-only preview source unchanged; parent had 30/30 Python incl B23. Native user edge/release and subjective warm visual acceptance remain pending, and this is still an explicit read-only preview. No task/mic, true desktop capture or external model/API.

```
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m desktop.qa.native_three_orb_preview \\
 --renderer three --three-archive /absolute/three-0.180.0.tgz \\
 --palette warm --optical-edge --confirmed-read-only-orb-preview --glass-sample
```

Further occasional inward-curving sparse particles and real Host/DSH state-based animation are separate requested experiments; do not characterize this speed-only adjustment as any real task state or enable new controls. No main merge or default renderer change.
