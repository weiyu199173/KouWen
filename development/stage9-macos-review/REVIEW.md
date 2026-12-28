# Stage9 macOS native review candidate

**Source-only, independent review branch. Not a macOS release.** The patch is against the exact public Freefall revision in [UPSTREAM.json](UPSTREAM.json). No private brain wheel/delta, previous mixed Host, account configuration, personal task history, screen/audio recording, credential, or executable is included. This branch does not merge or deploy anything.

## Source and intended boundary

- Original Freefall (MIT), locked at `9c899c04a16f013cac4e5ec325580dcf4c4253e4`; the patch keeps its native `ClientSession`, ScreenCaptureKit, Quartz/CGEvent, AX focus protection, original command parser, overlay drawing, Stop, and native confirmation capsule.
- MiniSkydive (Apache-2.0) at `ea8252910bd03098c0fe0563aabea74e0f2f65fd` was compared for its native Quartz mapping and ScreenCaptureKit path; no MiniSkydive code has been copied into this patch.
- `freefall-client --owner-pipe` is an explicit new entry, not the default original app/CLI entrance. It is only an adapter to an already-present, single, authenticated parent-owned brain. The corresponding Stage9 computer-mode brain and parent-provider integration are not shipped in this candidate. A vanilla public upstream brain is not equivalent to that integrated service. Do not advertise this as a standalone working computer-control product.
- The ordinary native Freefall app remains available through its original entry; this patch makes no DSH caption, Linux Xorg/Portal or GTK change.

## Native source review

| Path | Purpose |
|---|---|
| `app/Sources/FreefallClient/ClientSession.swift` | Original session/owner proof, expected-disclosed-model check before capture, exact retained coordinate mapping, existing stale check and Stop. Main-actor declaration for external typed speech is preserved. |
| `app/Sources/FreefallClient/Capture.swift` | Explicitly chosen display cannot silently fall back to another; the original default current-pointer behavior remains. Native capture permission and actual frames are not fabricated. |
| `app/Sources/FreefallCore/KouwenPipeContract.swift` | Strict typed parent selection, exact loopback endpoint and generated owner-token shape. |
| `app/Sources/freefall-client/KouwenPipeOwner.swift` | Opt-in inherited bounded NDJSON, actual disclosure response, one existing native session and overlay, real-frame readiness, original input/confirmation/Stop/close path. Main-actor annotations on receive/input align with their actual main-queue callbacks. |
| `app/Sources/freefall-client/main.swift` | Explicit new subcommand; original default branches retained. |
| `app/Sources/FreefallApp/KouwenOwnerBridge.swift`, `app/Sources/FreefallClient/KouwenOwnerSpeech.swift` | Existing public in-process and same-owner typed speech event adapters, not a second microphone/session. |
| Three files in `app/Tests/` | Pure typed-event, mapping and selection fixtures; no real device or model action. |

### Authorization, ownership and release checklist

- Original Freefall owner HMAC challenge/proof remains the actual session verification; syntactic token/endpoint validation alone does not prove provider authorization or grant OS permissions. Expected provider/decider are checked on the actual authenticated session **before** starting capture. This endpoint does not adopt an arbitrary local process.
- Parent launches a private inherited stream; no arbitrary desktop command, remote host, model key or raw screen/voice stream is accepted through it. Only close-scoped typed user events for the original brain are forwarded. Actual external model usage is still dependent on the parent's real provider authorization; a native ready event is not a provider authorization.
- Real initial user disclosure remains. No capture/input begins from the new path before the parent sends its actual answer. macOS Screen Recording, Accessibility and Input Monitoring/post-event permission behavior remains native. No system grants are set or bypassed.
- The native original confirmation capsule handles actual required actions; no extra synthetic approvals, fake `confirmed` value or automatic retry. Known secure/unread focus and modifier/focus checks remain in the original native actuator. Guide remains original non-HID mode.
- Capture produces genuine timestamps/mapping. Old frame eviction or different display/scale/arrangement no longer falls back to unrelated current mapping. Original per-point stale/history and generation checks still run.
- Stop/Close/EOF sets the inherited Stop bit before dispatching UI cleanup; original generation checks, hold-release, capture/tap closing and native cleanup remain. No acknowledgement of success is manufactured from sending a command. The optional result timestamp is present only when native reports it.
- Original overlay's drawing and confirmation/Stop capsule are kept; the old companion body is hidden in this explicit parent integration. Normal app quit/background behavior is not changed. No native side API-key lookup, provider lease, separate brain, microphone, scheduler or task archive is created.
- All values in the patch's fixtures are synthetic. The patch adds no real keys/tokens or user-specific data, and no absolute user paths. An actual signed macOS application/helper identity must be tested; Terminal grants must not be treated as product grants.

## Reproduce source checks and later macOS build

```sh
git clone https://github.com/walidboulanouar/freefall.git freefall-review
git -C freefall-review checkout --detach 9c899c04a16f013cac4e5ec325580dcf4c4253e4
git -C freefall-review apply --check /absolute/path/to/freefall-macos-native.patch
git -C freefall-review apply /absolute/path/to/freefall-macos-native.patch
cd freefall-review/app
swift build -c release --product freefall-client
swift test --filter Kouwen
```

Hash the patch and files with the exact values in UPSTREAM.json. Use a separate checkout, not an installed product or an upstream branch. The Swift build/test commands above require a real macOS SDK. Do not invoke the new owner-pipe entry directly with a fabricated token or synthetic consent on a personal desktop: a genuine parent owner and authentic user disclosure are required for a real session.

**Verified in cloud Linux:** exact patch applicability against the pinned pristine public Freefall; syntax parse of all ten Swift files. In separate private Stage9 brain software tests, 67 original plus six macOS route/metadata/Stop/private-socket tests passed (73/73); those private implementation files are intentionally not in this public branch. That result does not test the native Swift executable or make the private brain reproducible solely from this branch.

**Not verified:** macOS SDK type checking/link/build, pure Swift test execution, packaging/signing/notarization/TCC on the product identity, native macOS screenshot/keyboard/mouse/Guide, real voice/DeepSeek/DSH parent pairing or lifecycle, native final VIS, actual real product end-to-end. None is represented by a Linux fixture or a syntax parser.

Next: run the exact Mac SDK build and pure tests; integrate the approved existing parent service; exercise real authorized Mac display, Retina/multi-display coordinates, actual click/type/navigation and Stop/restart, protected/unknown focus and required confirmation, native drawing/Guide with no HID events. Keep any parent and brain work subject to their separate publication review.

## Hosted SDK result (2026-12-28)

[GitHub Actions 52224037702](https://github.com/weiyu199173/KouWen/actions/runs/52224037702) succeeded on one actual ARM64 macOS hosted runner. Swift 6.1.2, Xcode 16.4 (16F6), SDK 15.5, target arm64-apple-macosx15.0. Actual `freefall-client` native compile/link and all eight named pure Swift fixtures passed, followed by rechecking all ten exact source hashes. The corresponding independent workflow is preserved in main. This supersedes the earlier local syntax-only result **for ARM64 compilation and software fixtures only**. Intel macOS compilation, application/helper signing, real TCC/device/desktop/voice/model and complete integration/packaging remain unverified.
