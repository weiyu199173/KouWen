# Ordinary paired voice transport — software preparation, 2026-12-26

The product direction is one already-open official Desktop (now alpha.2), one
regular Chat/task owner, freely alternating keys and complete speech. This
change is a **cloud-only independent source/transport contribution**, not a
new launcher, test window, provider account or ordinary task admission route.
The ordinary Host and companion caller must wire the exact interfaces below;
no existing P7, joint-preview or local-only source is promoted.

* Native mic starts off. A trusted launcher must establish **new explicit
  persistent direct listening/raw-audio consent**. Prior one-sentence consent
  is not reusable. Consent includes possible device-buffered speech at open,
  official API-key DeepSeek ASR recipient and transmission of each selected
  complete segment while enabled. No physical ADC post-wake claim. This
  initial direct mode has no claimed acoustic wake; local strict KWS remains
  a separate future integration.
* Original Capture still has one process-wide owner, one reader and real
  device-release receipt. Only the exact new OrdinaryMicLease and its actual
  ContinuousSpeechSource reader can request duration=None. Other capture
  durations and original timed/wake/point contracts are unchanged. Source
  uses original receive-order/FIR checking, startup quiet gate, VAD and
  complete immutable _Final selection. The existing **individual ASR request
  envelope** is 666×30ms PCM frames (19.98s, 1.5s hard quiet); no overall
  utterance count or recording-session duration is introduced. Longer speech
  is not sent as falsely complete: it remains an explicit limitation; a
  future continuous segmentation/aggregation route must join fragments
  before one complete task admission, rather than truncate or auto-submit.
* Original private signed WAV/final contract reused without resetting P7
  counters. One ephemeral local socket/manifest per complete segment, unique
  nonce/request, monotonic generation/epoch/ordinal, exact owner peer,
  no PCM file, exact signed text hash. No retry of a partial/unknown send.
  Source stale/Stop/close removes old currentness. Actual provider callback
  continues to use original alpha.2-compatible provider apply fingerprint
  d6e646f62f7abab6679f9df0ed1cca0ce0abbb54453ae26ae202982fbeb456d1,
  checked API-key-only destination https://api.deepseek.com/v1/tools/asr,
  native registry/credential identity and cancellation; no Key access.
  The actual currently installed alpha.2 package has previously been
  separately checked; this execution does not launch or install it.
* Owner loss/config/permission change retires pending voice; unknown
  device release or unknown task Stop cannot silently reopen. Native mic
  closure is distinct from already-accepted task Stop. The held one-use
  receipt is current only before admission; accepted ordinary tasks must
  use their existing independent task/Stop identity.

## Exact caller interface

Python: OrdinaryVoiceController(link, submit_voice=trusted_cb,
owner_current=trusted_cb, native_consent=trusted_cb). Use the same exact
OfficialOrdinaryLink and its actual Native Host. capture_view reports stage
and revision, request_capture requires exact boolean/revision; no arbitrary
duration. task_stopped(task, confirmed), withdraw(), join(),
shutdown_confirmed() are local shutdown/receipt hooks.
submit_voice receives OrdinaryVoiceReceipt (not text/renderer metadata).
Verify receipt.link is the normal link, reference and text hash match, and
claim() exactly once; current() is the source/capture freshness fence at
the actual pre-admission boundary. Bind signed task source=voice and
reference={epoch,ordinal,nonce,requestId,goalHash}; typed tasks must have no
speech reference. Once the real Host task is accepted, its independent task
current/Stop governs later events. Do not recast a voice receipt as typed UI
input or automatically retry a rejected/busy task.

Node: startOrdinarySpeech(ctx,{root,secret,ownerCurrent}) only after original
official app ready/current pairing, .poll() in existing normal loop,
.claim(ref,goalHash) true exactly once, null only exact in-flight matching
reference, false denied. .close() locally aborts/clears. Use original
speech-contract/bridge/provider modules. Keep source/receipt verification in
the authenticated ordinary grant handling: speech never creates a task.
A previously validated result still needs the same provider instance at
claim. Existing source/provider readiness is not consent.

## Actual bounded software evidence

Base A local 36ad692a5a57c0468a8116d680d7bc930a7504e2, tree
bca7c7c4bb423252c8943d2e706aa7a49210b956. Original Capture / Continuous and
new speech controller tested using actual source reader and fake PortAudio;
actual Python WAV, grant HMAC, ready/final receipt parser using owned fake
socket peer; no real AF_UNIX in this environment (prior EPERM), hardware,
input, screen, native window, real provider or user profile. Multiple
distinct natural utterances on one open, trusted close and new generation,
late held final after close, new onset supersedes unadmitted old result,
idle owner loss, unknown Stop, untyped unlimited-input denial. New 6/6.
Original Continuous/Capture 57 pass + 2 existing skips; combined 65 found.
Original Node speech contract + new exact receipt/replay/provider
replacement 4/4. Commands:

```
python3 -B -m unittest -q desktop.assistant.test_official_ordinary_voice desktop.voice.test_continuous desktop.voice.test_mic
node --test packages/dsh-companion-bridge/test/ordinary-speech.test.mjs packages/dsh-companion-bridge/test/speech-contract.test.mjs
```

The caller must complete actual official-alpha2 Host/Native integration
and use the genuine user's mic gesture/new consent before joint real test.
No claim of end-to-end native microphone/ASR/DSH task acceptance is made here.

## Same ordinary Host integration follow-up

This follow-up binds the above transport to the original CompanionHost,
ordinary gateway, official normal plugin and original two-button UI. The
native launch parameter `--enable-ordinary-voice` is only a request to
show the separate native audio consent; it is not consent on its own.
Use with `--confirmed-ordinary-chat --official-desktop-version 0.4.0-alpha.2`
and the already verified original artifact/profile/options. Declining the
dialog leaves normal keyboard available. Neither launcher nor dialog
opens capture. The installed @kouwen/dsh-ordinary normal package must
contain the deterministic shared speech modules; do not install the old
alpha1 one-shot companion package in place of it. The integrated memory
package and final joint pack version are separate from this intermediate
voice-only build.

Actual original CompanionHost fake peer tests in
desktop.assistant.test_official_ordinary_voice_host: first keyboard, then
actual original ordered complete voice, next keyboard, then another voice
with the same mic open; signed source identity and exact ASR reference
verified, actual Host task completion and same original local SQLite.
Close mic with held ASR result: no task admitted, subsequent keyboard
works. Two tests passed; original ordinary text regression passed. DOM
two targeted checks passed (mic command, keyboard remains available,
real Host listening marker, mic closure). Node grant/receipt 4/4. No
actual official App/Unix socket/API/microphone or personal profile.
A normal intermediate preview.2 archive was deterministically produced
14570 bytes SHA256 77ac8df81aaea87366321595650ef0b10c39ae6efbd8eec57bdf17c90484fd79;
a later combined official memory+voice final archive supersedes it.
A complete voice may wait while a previous exact task is busy; a new
source onset or explicit local Stop/close retires that unadmitted
candidate rather than rescinding an already handed-off task or retrying.
No guarantee of mid-task semantic correction/long-sentence aggregation.
