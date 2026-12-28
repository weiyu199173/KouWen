# Independent Windows Stage9 synchronization candidate

Independent development review, not a release or installed build.
Public comparison base: KouWen
9c7fd5e3f4edca8ab65199147c3bb671ef8b482b. The previously tested Stage27
native implementation is included. Freefall source lock
9c899c04a16f013cac4e5ec325580dcf4c4253e4 remains pristine.

## Evidence comparison
Stage9 Linux: real model-generated text entry and Calculator 9 click in
isolated actual GTK fixture, native action acknowledgements and readback;
22 actual frames, 2 native acknowledgements, no added confirmation.
Those receipts are Linux only, not Windows device acceptance.

Stage27 native Windows source restores real WGC/UIA/native input path,
actual application activation/readback, original registered URL/folder
launch, original copy crop, native ink/Guide, verified owner and original
Stop/recipient/confirmation rules. Shared core/platform source matched
the public baseline, so those modules do not need copying.

## New thin connection
- New private executable `kouwen-native-owner-windows --owner-pipe`.
- Windows confirms stdin and stdout are pipe handles. No public listener.
- First typed Open only. One actual existing Worker. Exact existing consent
  and input events; original HMAC session and OS consent are untouched.
- Existing shared stop signal interrupts the native worker on Stop, Close,
  EOF, invalid control or output failure, even if input is queued.
- Duplicate open rejected; no second Worker. No fabricated result/Stop;
  the original native owner emits its receipts. Actual process exit is
  measured by the existing NativeOwnerProcess parent.
- DLL remains available with its original typed interface.
- No provider key accepted by the native executable; existing parent
  OwnerGeneration supplies the original brain credentials privately.

## Tested
Rust 1.98.1, Linux software fixtures: 46/46 (42 Stage27 plus four inherited
pipe fixtures). Python Windows bridge/audio/owner tests: 12/12.
Windows MSVC all-targets cross-check exited 0. The actual executable
refused a Linux host with its honest exit code 2. New Windows profile
fixture and existing OwnerGeneration tests: 5/5. Cross-check is separate
from an actual Windows link or hardware run.

## Not ported
Linux Portal/Xorg/GTK, Unix provider socket, and Linux DSH titlebar close
fix are platform-specific. Native Windows DSH pairing requires authentic
same-user named pipe/ACL and official Windows package validation, not a
Linux transport. Stage9 Linux-specific risk patches were not transplanted;
original Windows safety/target binding remains intact. The common OwnerGeneration now preserves explicit trusted USERPROFILE
only for the Windows native child, sets isolated USERPROFILE for its
brain, and refuses missing/invalid/shared profile. No changes to Linux
environment semantics, no actual profile reads/writes.
No physical Windows WGC, microphone, live model, foreground application,
clipboard, or GUI/transparent overlay device acceptance here. No package
has been published or represented as installable on a user's Windows PC.

## Hosted Windows software result (2026-12-28)

[GitHub Actions 52224275403](https://github.com/weiyu199173/KouWen/actions/runs/52224275403) succeeded in an actual Windows-2025 MSVC runner: targeted shared local SSIP 12/12, full Python 242/242, Windows native Rust 51/51, same-owner speech 4/4 and app-wire 3/3; Windows DLL and owner EXE actually linked. The linked executable passed 3/3 real entry negative software fixtures (no native owner opened), and source integrity was rechecked. First run's POSIX path regression was fixed in PR #3 and reverified on Windows. The exact successful workflow is preserved in main via PR #5. This supersedes the earlier cross-check-only limitation for actual hosted MSVC compile/link and software tests, not for real physical devices, actual DSH Windows pairing, signing, packaging or complete application acceptance.
