# Computer-engine three-platform software CI candidate

**Development-branch fixture CI; not a release or real-desktop acceptance.** The publication layout is:

- repository root: `.github/workflows/computer-engine-ci.yml`
- `development/computer-engine-next/computer_engine/ci/` and `development/computer-engine-next/tests/test_ci_workflow.py`
- the existing `development/computer-engine-next/patches/freefall-native-reviewed.patch` and native/Rust/Python candidate sources

The workflow keeps manual dispatch with a bounded platform choice (all, Ubuntu 24.04, Windows 2025 or macOS 15) and permits a push trigger only on `dev/computer-engine-rewrite-20261228` when this exact workflow file changes. The current push trigger runs **only Windows 2025** to recheck the two corrected Windows fixtures without spending another Linux/macOS runner. Ordinary source pushes do not trigger this workflow. No Actions run is requested locally; the coordinating maintainer controls the branch update. No production deployment, artifact upload, signed installer, hosted model, real microphone, real screen or live keyboard/mouse test is configured. The actual per-platform GUI and licensing of redistributed build outputs remain separate acceptance work.

## Sources and dependencies

| source | locked commit | license |
|---|---|---|
| Freefall (walidboulanouar/freefall) | 9c899c04a16f013cac4e5ec325580dcf4c4253e4 | MIT |
| MiniSkydive (MiG-NJU/MiniSkydive) | ea8252910bd03098c0fe0563aabea74e0f2f65fd | Apache-2.0 |

`prepare verify` requires correct checked-out commits, clean tracked files and exact LICENSE bytes. The original notices and root licenses stay in upstream source copies. Upstream branding/assets are not bundled for the product. Reviewed native and common owner patches apply to isolated new directories under RUNNER_TEMP (outside the repository), never to the pristine source. GitHub runner checkouts disable CRLF conversion; every checkout uses a full pinned action commit and does not persist credentials.

Python 3.12 fixture dependencies are generated from the **exact** Freefall pinned runtime metadata plus its exact NumPy pin and fixture-only socksio 1.0.0/PyYAML 6.0.3. No local speech weights, cloud API key or runtime downloads are configured. The requirements list generated locally has 47 lines (platform markers preserved). CI uses binary wheels only, no dependency auto-resolution, and `pip check`. These version pins are **not** a newly verified cross-platform wheel-hash lock or redistributable bundle; published artifacts require the original per-platform hashes or complete independent pinned checksums, signatures, SBOM and third-party licenses. Rust uses upstream 1.98.1 and checked-in Cargo locks; Windows staged adapter has its own Cargo.lock with original registry tuple locks. Linux compiles against host distro PipeWire/GIO development headers, pkg-config, binutils and Clang (CI runner packages, not a portable distribution lock). Swift's original package has no external SwiftPM packages; the runner records the actual compiler version, and real macOS deployment signing/notarization is not inferred.

## Jobs

- Each selected GitHub-hosted runner: Python source stage and stdlib unittest fixtures; provider/audio/pixel/lifecycle data are synthetic. Source hashes and licenses checked before/after.
- Linux: exact current Linux `prepare_owner_stage` includes common core and GUI patches, app wire, native owner runtime, GIO apps and ink. Same-owner MemTransport and app wire tests, native Linux library with `gio-apps,pipewire`, and release-mode **development ELF** build. Actual ELF version requirements are checked via `readelf --version-info`, reject malformed/private/above GLIBC 2.39, and report hash and length. Build output is not a released or installed package; no portal opening or real capture is requested.
- Windows x64: isolated `prepare_owner_stage.py`, common owner patch and GUI stage; native MSVC same-owner and app wire fixtures, adapter library/binary build with `owner-gui`. Real GUI fixture requiring `FREEFALL_WINDOWS_E2E` remains explicitly outside this job.
- macOS: isolated reviewed Swift patch, original application and libraries build, selected drawing/mapping/client fake-stop Swift tests. An explicit nonzero Swift Testing summary is required, not an empty successful filter. This is not code signing, TCC, live screen or GUI validation.
- The final status explicitly states that no live desktop acceptance has occurred.

## Locally verified

2026-12-27: workflow policy parse and positive/negative unit tests 6/6; actual read-only upstream verification and all three isolated source staging steps successful, with identical pristine SHA/LICENSE and tracked state after preparation. No GitHub runner invoked and no real desktop or device opened. CI dependency installation on fresh hosted runners, MSVC linking and Swift native build remain pending the explicit CI run.

2026-12-28: updated workflow policy 8/8, all three current source stages successful, pristine verification successful; local real ELF parser checked /bin/true (GLIBC 2.34). At the time of this local check, the hosted build/GLIBC check had not run.

The development ELF ceiling 2.39 targets Ubuntu 24.04, not the upstream AppImage release ceiling 2.35 for Ubuntu 22.04. Known GLIBC_ABI_DT_RELR version need implies 2.36 even without a corresponding symbol; unknown ABI/private requirements still fail. No packaged or installed runtime is claimed.

## Actual hosted run and focused follow-up

Run 52153533579 on 3df2ec4cc1143fc5acd436620544429f3c894435: Ubuntu 24.04 and
macOS 15 succeeded (Python Linux 203 tests, Linux native 4+3+126 fixtures,
development ELF GLIBC 2.39; Swift 139 fixtures). Windows 2025 failed in two
Python fixtures; the locale-dependent mock pipe and coarse-clock Stop frame
fixture are corrected and pass 6/6 in a local software run. Actual Windows
hosted MSVC steps did not run on that attempt. The focused workflow change is
statically verified 10/10, not yet dispatched on its new commit. No binary
artifact was uploaded and no real desktop acceptance is claimed. A rerun of only
failed jobs on the old commit would not include the source corrections; the new
workflow-specific push must use the corrected commit.
