# Optional high-resolution Three orb comparison (same material)

Parent **8dbbc2cdeeeb21d326eeca826e9cbbf47c330a97** / tree `8cb37bb352f78d8b79c2f11e6f4ea91aa362bc2c`, the exact visual explicitly approved by user at 11:34. User asked about remaining granular detail at 11:54, then explicitly wanted to compare higher rendering resolution/frame cadence at 11:55–11:57. This is a separate read-only experiment, **not** the original approved warm renderer's default or a main/production change. It intentionally keeps the 8db shader, posture, original full geometry, native hit/runner, warm material, pure black and all original shapes exactly; b1a's larger spatial motions are another independent candidate, not mixed into this benchmark.

- `--quality high` only on an explicit confirmed read-only Three preview: ordinary internal 220×174 becomes 330×261, compact 152×120 becomes 228×180. Same native/CSS sizes and DPR cap 1.5; at device DPR 1, 1.5× each axis, 2.25× raster pixels. No shader, extra draw, texture, screen capture, window, API or microphone. Balanced mode is exactly the old raster and budgets.
- High's target scheduler cadence: active/interaction/listening 1000/30 ms (~30/s), quiet standby 45 ms (~22/s), compared to balanced 34/50 ms. These are requested callback/draw targets, not actual display FPS. Hidden/reduced-motion/positioned/forced-colors and existing hardware-only gate stay unchanged. Software/unknown graphics still retire and restore the original one renderer. No new timers or GPU sampling.
- Six sustained same-budget visible own draw gaps of at least max(100ms,2.5×budget) cause a one-way in-place downgrade to balanced for that preview; a frame or changed state/suspend does not. This is a conservative local cadence signal, not GPU load, temperature or compositor measurement. The original normal metrics schema remains unchanged. Only opted-in high's two existing bounded local observations add `qualityEffective:high|balanced|unknown`; unknown before readiness/after fallback, downgrade cannot be reversed by a later report. No labels or internal identifiers added to the orb.
- At the time of preparing this test the root's actual user machine had high core package temperature (95→91→89°C) after the older 8db preview was already closed. No causal attribution to the orb; not a measurement of high quality. **Do not start this high-load trial before cooled, owner-authorized, directly observed short comparison**. The software downgrade is not a temperature guard; stop manually if temperatures/fan/comfort worsen. Ordinary use remains balanced.

## Actual software validation

Official Three.js 0.180.0 local archive has the existing verified SHA-512. Actual V8 original tests plus two new high-option/one-way cadence/metric assertions **109/109** no skip. Real local Python own loopback and high metric rejection of upshift plus original preview tests **7/7** in 3.097s. No real native device, user window, account, service or API. Exact commands:

```
KOUWEN_THREE_QA_MODULE_DIR=/absolute/verified/r180 node --test \
 desktop/pet/tests/test_orb_load.cjs desktop/pet/tests/test_three_orb_controls.mjs \
 desktop/pet/tests/test_three_preview_glass.cjs desktop/pet/experiments/orb-motion-contract.test.mjs \
 desktop/pet/tests/test_pet_split.cjs
KOUWEN_THREE_QA_ARCHIVE=/absolute/three-0.180.0.tgz \
 PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_native_three_orb_preview -q
```

Additional actual offscreen Mesa GLES3.2 shader compile/link drawing the same four original scene objects: at exact 220×174 and 330×261, four identical seeded/explicit demo time samples each, then downsampled to exactly 176×139 and composited on synthetic navy and white. All pure black center RGBA and nonclipped alpha edges. Higher raster visibly allowed smoother edge/strand sampling in this software comparison, but that is not actual WebKit/hardware presentation or subjective owner approval. No file containing user image or original wallpaper; no real performance claim. Further screen-derivative anti-grain refinement is a separate experiment and must not be confused with more internal pixels.

## Two comparable runs (only quality flag differs)

```
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m desktop.qa.native_three_orb_preview \
 --renderer three --three-archive /absolute/three-0.180.0.tgz \
 --palette warm --optical-edge --confirmed-read-only-orb-preview \
 --warmup-seconds 5 --sample-seconds 30 --quality balanced
# Separate run, only change --quality balanced to --quality high.
```

The root can include `--motion-demo` to observe higher active-mode cadence; use the same demo option in both runs, and close after the second fixed aggregate. Omit demo for identically scoped idle comparison. If either high `qualityEffective` is balanced/unknown, do not claim sustained high quality. Keep original app idle and compare the same explicit user-authorized bounded period, actual draw counts/elapsed, own CPU/GPU/temperature/fan, and user visible quality; no broad process monitoring or real operation. Existing older perf-wrapper schema intentionally not extended here; use this explicit native CLI's two fixed aggregates. No default quality, native shape/A-B input trial or main merge changed.
