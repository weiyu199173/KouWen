# Stage9 shared visual candidate (Win/macOS/Linux)

Independent visual review based on public KouWen main
`82c57295ba6e93d7bc98134bc732b4e363c53965`. The reviewed paths match the earlier public comparison baseline. This development branch is not a complete desktop application. The active public Host and old
entry page have deliberately not been replaced: the public Host lacks its
new renderer/module static routes. `native-entry-visual.patch` is the
review-ready **HTML-only** proposed entry transition; it must wait until the
actual owning carrier has its normal, approved static resource routes. No
renamed resource, alternative loader, hidden transport, or Host copy is
provided. No device/control, permission, input, model, credential or user
record is included in this change.

## Common source now available

- `desktop/pet/web/horizon.js` is the exact Stage9 transparent procedural
  renderer (SHA256 `39028702ab29490b3fcea2b33032a54e26477fcc20412dd1c27914802a3e3fde`).
  Its optical core and all 27 clips match the already public
  `docs/motion/model.js`; no old raster animation is used by this renderer.
- Exact Stage9 presentation-only `orb-motion-contract.mjs`,
  `task-briefing.js`, `pet.css`, `pet-interaction.css`,
  `visual-refresh.css`. Reducers are bounded presentation of actual
  current observations, not a task scheduler, action or authorization.
- The existing public `pet.js` and its live page are unchanged. The 8-field visual preference-to-native page update still requires normal integration with the owning carrier; no mixed private file or hunk is published here.
- Official DSH settings client/schema/generator/manifest are the exact
  Stage9 rc.1 visual settings candidate. The generator reproduces
  `client.js` byte-for-byte. Build-script whitespace only is normalized.

The 8 appearance settings are: translucency 0–100 (default 85),
intensity 35–145 (100), reduced motion, hover-follow, size 65–135 (100),
flow 0–350 (100), amplitude 0–180 (100), rate 50–150 (100). Older
4-field accepted configurations migrate the four newer values to 100.
No permission or unrelated fields accepted. Exact current settings
readback remains necessary before claiming a saved setting. The native
physical window's own receipt is separate; the 178×142 CSS subject,
176×139 canvas and 132×109 compact subject are not a new native hit box.

## Existing platform seam

The following public runtime sources are already byte-identical to
the Stage9 app runtime; independently verified, no copies
or rewrites required:

| Existing path under development/computer-engine-next/computer_engine/runtime | Stage9 SHA256 |
|---|---|
| guide_projection.py | 0b60520a468e9ef9e39452505f75e1aa349186a973155b55881a479575890721 |
| presentation.py | 0d06ab6535eedfb3a8d710b2425304edc0c02ada012dd960c7fc8208da7056ea |
| presentation_geometry.py | 1c8f1e4dc447afb071110f681199a25b92ed31696785b8c40cb7315f2956e520 |
| guide_follower.py | 7074642fe3914941a422cb720e2ad80fbd3579748cdabbeeff3ba21369d5b24c |
| visual_motion.py | 2be4270f0dfebe9a3b52c07fe4113fb83492ba5129a31fc4229ae2edbf3c7d36 |
| presentation_binding.py | 29213ee0f53acbf22e5f2b180cdea8f09c1dd52d518fae1630c571fd0503e41c |
| renderer_binding.py | 394e97360b460b5a6cc38b73b69f2ba40fefb2a15dfe7c37cc74985be2bd92c2 |

The display-only observer reads `data-orb-motion`,
`data-orb-motion-completion`, `data-orb-motion-transition`,
the existing voice status, and `data-appearance-*`. The native presenter
may pass only the real existing typed display projection:
`KWLight.applyNativeMotion(document.body,{clip,active})`.
For a stopped/closed owner, clear with `{clip:null,active:false}`.
No fake success or second pointer. Supported motion keys are
flip/barrel/tumble/arrive/idle/near/tap/rest/wake/listen/speak/rethink/
unsure/mute/think/act/verify/approve/done/notice/stop/hold/fail/lift/land/
yield/hide. The completion pulse is receipt-driven; initial seed and
replayed snapshots are not a new completion.

The pure navigation display facts accept only the matching terminal
ordinary DSH task/revision/turn and a bounded safe title, never an
arbitrary session ID, path or URL. They do not perform navigation.
The actual ordinary authenticated carrier must perform the exact existing
DSH session jump; dismiss its visible card only after genuine navigation
success. That mixed integration and the exact live page's motion
subscription have **not** been imported from private Host/pet/bridge code.

The independent engine/model team owns its portable brain version lock and platform runtime integration. The original DSL/parser/action wire remains the
shared interface. This visual candidate neither incorporates the wheel
nor changes its decision logic.

## Independent platform acceptance required

- Windows' present public Ball is a Qt `QSvgRenderer`, 124×106, while its
  panel uses QWebEngine. A shared browser asset alone cannot change that
  actual native sphere. The Windows owner integration must implement the
  same final transparent optical surface in the actual window and preserve
  its layered zero-alpha click-through, menu, focus, true hit geometry,
  monitor/DPI, Stop and independent guide behavior.
- macOS uses WKWebView. Web renderer/DOM may be reused; Cocoa
  transparent-window behavior, retina scaling, actual mouse hit geometry,
  app focus/Space, native permissions and Stop are separate tests.
- Linux Stage9 was the source of the previously tested visuals, not proof
  of either other system. Do not install this independent cloud branch
  on the user's existing machine.
- The current `appearance-file.mjs` publisher is explicitly Linux-only
  (UID, 0700/0600, no-symlink cache). The rc.1 plugin manifest intentionally
  continues to advertise Linux only. Windows and macOS need their normal
  platform-owned visual-only cache/readback implementation with equivalent
  ownership and atomic write protections. No fake settings receipt or
  permission broadening.
- Legacy WebP/SVG and old Three/layered entry are still present on the
  public baseline. They **must not be removed while the active old entry
  still uses them**. After normal new routes and the runtime entry are
  independently approved and validated, remove active legacy references
  and unneeded legacy art, preserving licensing/history. This branch
  does not pretend the actual three-platform desktop entry switched.

## Results and reproducible commands

From the repository root:

    node docs/motion/test.cjs
    node --test desktop/pet/tests/test_horizon_crossplatform.cjs desktop/pet/tests/test_orb_motion_crossplatform.mjs desktop/pet/tests/test_task_briefing.cjs packages/dsh-appearance-settings/test/settings.test.mjs
    node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_review_text_feedback.cjs
    python3 packages/dsh-appearance-settings/build_motion_studio.py

- Final public optic proof: 27 motion states, 216 transparent border frames,
  181 wide-angle views, 5 transitions, 3 full rotations, reduced motion and
  9 host projection examples passed.
- 54/54 new/shared renderer/receipt/navigation/appearance tests and 132/132 existing page/reply-feedback tests passed on the exact public candidate. Eight-field desktop projection is not in this branch. All fixture suites use synthetic inputs only.
- 40/40 public identical shared presentation/renderer/guide module tests
  passed using Python unittest. Command in development/computer-engine-next:
  loop through test_visual_motion.py, test_presentation_binding.py,
  test_presentation_geometry.py, test_renderer_binding.py,
  test_session_presentation.py, test_guide_projection.py, test_guide_follower.py
  with `PYTHONPATH=. python3 -B -m unittest discover -s tests -p "$f" -q`.
- Legacy layered-renderer VM tests were compared against pristine public baseline: the two actual voice-attention layered tests already fail due to missing fixture `window`, not introduced here. The exact public candidate passed the remaining third caption CSS check. No existing test is deleted.
- Isolated Chromium real-canvas test could not run: standard browser binary
  is missing from this cloud's /usr/lib/chromium target. Native Windows /
  macOS graphical, power, hit-test, and full official DSH setting receipts
  remain unverified; no unsupported browser workaround was attempted.
