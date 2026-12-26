# Ordinary native microphone: one action, initially off

Independent candidate from `392b59b024577d341b5cdca7433a4d140825b0ec`
(tree `2fa1f36d6094ac7195bd83732635b3ca94d1eb3c`).

The old formal launch with `--enable-ordinary-voice` unconditionally
presented a native audio-consent dialog before showing the pet; a separate
button click was still required to open capture. The new launch only
configures the original signed voice-provider readiness. No audio consent
or device opens at boot, no provider key request and no second product
dialog. The existing icon exposes the actual audio scope in its
tooltip/accessible label before the person acts: complete utterances to
the configured official service, possible billing/provider retention,
device initial buffer, until revoked, no screen/file/computer permission.

For the actual ordinary native window, opening requires both the exact
own GTK input event on the currently validated visible mic region and the
existing WebKit trusted button activation, on the same capture revision
and native layout. The event is one-use; a changed placement, revision,
missing/foreign event, old serial or timeout cannot open. The current
private controller activation closure is not exposed to the loopback HTTP
command. The authenticated HTTP close still works independently. All
existing signed audio owner/lease/ASR/close/unknown-release checks remain
unchanged. There is no global input monitoring, arbitrary click, XTEST
identity claim, browser microphone capability, hidden retry or fallback.
Document reload, unmap and renderer loss revoke the original ordinary
voice owner, as for the other native voice modes.

Software-only evidence: actual original Host with controlled signed
ordinary speech peer and ordered PCM synthetic driver starts with
zero device opens. Ordinary HTTP open is denied; one exact native gate
opens once, actual fictional audio receipt is delivered once, original
close releases the source. Affected voice and native geometry software
suite passed 42/42; original full DOM suite passed 98/98, including
the new native one-click and original independent text/mic tests. The
final changed-revision witness focused Python 4/4 passed. Existing
explicit-consent software fixture and prior one-sentence experiment remain
separate, unchanged. No real desktop, microphone, provider, key or API
was accessed. This is a source-only candidate; the official package is
unchanged. Actual GTK/WebKit physical click and OS microphone permission
remain to be verified by the user in the same unified trial.
