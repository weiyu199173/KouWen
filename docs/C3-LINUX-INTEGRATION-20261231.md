# C3 Linux live integration checkpoint (2026-12-31, UTC+8)

Status: **software candidate, human acceptance pending**. Do not merge main until explicit owner acceptance.

## Provenance and independent integration

- Main preserved: `77851257486d259fc99d059f47ec879a9f3237c4`.
- Earlier one-review checkpoint preserved: `b92bb4cd3b20674ecdd56e67a8f850bfde98674a`.
- Device intent branch: `6183c94ee1d0a663fa5b9eaf04de3c376cdc45fb`.
- Independent review: `f8f6d8490eadf8ab19eadc1d7bc0488d85e50601`; later Linux diagnostic candidate `8ea9ebb1bf13c37f4fb3b7e177e3f508815b1cfa`.
- Shared ancestor `2e7069a0eccac8a74450fc9d0abbefd2d77629ee`; device/review divergence 15/8 commits.
- Integrated branch `agent/dot/integrated-linux-live-20261231` merge `688c98538b6e86ca808b39c66bd40eab733de37e`; local exact equivalent `8487d7790aae41c90d1b643010fde362c72b43f5`.
- Additional exact Stop correction published `d1abb0e9cf71af14e9254c44ba349b2e1226dbd9`; actual installed local commit `a8727f829dda835faf4ff657a013536173876fe7`, exact same tree `de0db01205360e231acb4837e397218ef737f1f5`.

## Decisions and evidence

Adopt independent HTTP/claim preemption, unallocated claim retirement, positive mechanical release recovery, selected target retention in place rather than restoring a duplicate target, no-frame/visual recovery, and anonymized diagnostics. Resolve only two overlapping conflicts: in-place goal retention in Host (avoid reconstituting a goal after exact Stop), and cloud-pause fixture waiting for actual semantic model request. Preserve local C3 annotation and existing A/VIS/DSH pathways rather than replacing whole files blindly.

Additional exact Stop correction: cancel only matching original request/goal revision/nonce, expose pending claim in actual menu, update detached unknown-release conversation projection truthfully. Regression asserts wrong identity is rejected and older ACK cannot overwrite newer intent. Unknown mechanical release remains unknown: new text/model decision is not blocked, physical input remains restricted until positive evidence of release. No false ACK or automatic replay of ambiguous POST.

Current limitations: a live pipe that never returns a strict terminal, or a physically ambiguous accept, is not proven fully automatically recoverable. Preserve uncertainty and account for goals/receipts rather than blindly retrying the same input. Real workload or provider delays require measured evidence; no claims about human performance until live run.

## Installed candidate

Independent application directory. Existing API configuration and historical installations are not replaced. Tracked source matches exact commit. Wheel SHA256 `ca0d30a7cd2d7da722923b1e0cd623a174e977646b68e8a250f639bb8715ad54`; 208 installed Python files compared to wheel, zero mismatches. Native source identical to previous compiled source; actual binary hash `72d07b21f8328b0c97002ca0f8b9cd8320e48eb4271ded8f11babfd7741bf2d8`. Local X11 environment checks returned ready, one display, mic not activated. Native Rust previous 24/24 pertains to unchanged binary, not a new live input test.

## Regression state

- VIS node suite: 130 pass.
- DSH bridge node suite: 27 pass, 1 skip (official module fixture unavailable); no live DSH request.
- Main's archived C1 keyboard/voice-scroll regression against installed integrated engine: 30 pass.
- Initial activation gate: 15 pass before exact Stop correction; repeat after correction.
- Extended Host and engine runs interrupted by remote network disconnect; detached sequential reruns in progress. Record final outcomes separately; do not treat partial logs as passes.
- Human acceptance: **not yet tested**. Owner opens mic and freely chooses tasks. Only anonymous counts/timing/resources retained; no raw audio, screenshots, keys or unnecessary personal text.

### 00:21 UTC+8: software regression completed, live guide launched

- Expanded Host: 358 cases; initial run 349 pass, 2 skip, 7 harness errors. Three missing copied fixture imports and four old C1 synthetic ingress objects missing the new exact claim predicate. Bind the actual C3 predicate in C1 fixture, without changing runtime behavior. All seven affected cases passed on exact rerun. Total 356 pass, 2 skip.
- Expanded installed engine: 392/392 pass in 253.634 seconds, final exit 0.
- Repeated final activation gate: 15/15 pass.
- Prior main C1 30/30, VIS 130/130, DSH bridge 27 pass/1 skip. Suites overlap, so do not sum as unique tests.
- Test-only fixture commit local `8eabdac3bae9afac5e3694117b13de9bb599d606`, remote `7adace6a7aa12a6e319f49500c35bc5d38b5c75b`. Running source has this commit; unchanged production wheel and native binary.
- Real X11 startup detection passed (one display); verified no prior test app process or occupied local port before guide launch. Anonymous resource monitor waiting for actual entry. Owner invited to open microphone and choose instructions at 00:21. **No human test yet verified.**
