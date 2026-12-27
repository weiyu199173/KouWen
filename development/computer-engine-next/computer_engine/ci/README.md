# Computer-engine three-platform software CI candidate

**Manual only; not a release or real-desktop acceptance.** The publication layout is:

- repository root: `.github/workflows/computer-engine-ci.yml`
- `development/computer-engine-next/computer_engine/ci/` and `development/computer-engine-next/tests/test_ci_workflow.py`
- the existing `development/computer-engine-next/patches/freefall-native-reviewed.patch` and native/Rust/Python candidate sources

No Actions run is requested by this patch. A workflow living only on a development branch may not be dispatchable until the default branch contains that workflow. No automatic trigger, production deployment, upload, signed installer, hosted model, real microphone, real screen or live keyboard/mouse test is configured. The actual per-platform GUI and licensing of redistributed build outputs remain separate acceptance work.

## Sources and dependencies

| source | locked commit | license |
|---|---|---|
| Freefall (walidboulanouar/freefall) | 9c899c04a16f013cac4e5ec325580dcf4c4253e4 | MIT |
| MiniSkydive (MiG-NJU/MiniSkydive) | ea8252910bd03098c0fe0563aabea74e0f2f65fd | Apache-2.0 |

`prepare verify` requires correct checked-out commits, clean tracked files and exact LICENSE bytes. The original notices and root licenses stay in upstream source copies. Upstream branding/assets are not bundled for the product. Reviewed native and common owner patches apply to isolated new directories under RUNNER_TEMP (outside the repository), never to the pristine source. GitHub runner checkouts disable CRLF conversion; every checkout uses a full pinned action commit and does not persist credentials.

Python 3.12 fixture dependencies are generated from the **exact** Freefall pinned runtime metadata plus its exact NumPy pin and fixture-only socksio 1.0.0/PyYAML 6.0.3. No local speech weights, cloud API key or runtime downloads are configured. The requirements list generated locally has 47 lines (platform markers preserved). CI uses binary wheels only, no dependency auto-resolution, and `pip check`. These version pins are **not** a newly verified cross-platform wheel-hash lock or redistributable bundle; published artifacts require the original per-platform hashes or complete independent pinned checksums, signatures, SBOM and third-party licenses. Rust uses upstream 1.98.1 and checked-in Cargo locks; Windows staged adapter has its own Cargo.lock with original registry tuple locks. Linux compiles against host distro PipeWire development headers and Clang (CI runner packages, not a portable distribution lock). Swift's original package has no external SwiftPM packages; the runner records the actual compiler version, and real macOS deployment signing/notarization is not inferred.

## Jobs

- All three GitHub-hosted runners: Python source stage and stdlib unittest fixtures; provider/audio/pixel/lifecycle data are synthetic. Source hashes and licenses checked before/after.
- Linux: isolated reviewed native patch + common owner client patch; same-owner four MemTransport tests, original Linux library tests and real PipeWire-feature compilation. No portal opening or real capture is requested.
- Windows x64: isolated `prepare_owner_stage.py` then common owner patch; native MSVC fixture and adapter library/binary build with `owner-effects`. Real GUI fixture requiring `FREEFALL_WINDOWS_E2E` remains explicitly outside this job.
- macOS: isolated reviewed Swift patch, original application and libraries build, selected drawing/mapping/client fake-stop Swift tests. An explicit nonzero Swift Testing summary is required, not an empty successful filter. This is not code signing, TCC, live screen or GUI validation.
- The final status explicitly states that no live desktop acceptance has occurred.

## Locally verified

2026-12-27: workflow policy parse and positive/negative unit tests 6/6; actual read-only upstream verification and all three isolated source staging steps successful, with identical pristine SHA/LICENSE and tracked state after preparation. No GitHub runner invoked and no real desktop or device opened. CI dependency installation on fresh hosted runners, MSVC linking and Swift native build remain pending the explicit CI run.
