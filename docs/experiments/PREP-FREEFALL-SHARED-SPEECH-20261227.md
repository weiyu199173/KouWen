# Original Freefall shared speech preparation (2026-12-27)

Separate from the desktop/text installation candidate. This module does not open a
microphone, choose a provider, create a task, sign a receipt or connect the real
user's configured service. It consumes PCM16 chunks from the existing trusted
single native microphone source, in one actor/utterance, through the unchanged
upstream a85 `make_stt` / `EarlyTranscriber` / `heard_speech` /
`clean_transcript` / `is_stop` implementations. The provider must be the
actually selected and currently authorized original speech provider.

Original cloud auto mode does not upload early; an expressly selected early
mode retains original pause/restart semantics. A valid early result is shared,
a real continuation can require a different waveform, and the same paid
unknown waveform is not automatically uploaded again. The original 120-second
capture/request limit retires an overlong recording rather than submitting a
truncated utterance. Source retirement/cancel prevents any final result.
The old native microphone, output suppression, local Stop and authority remain
necessary; the module does not acquire an independent recording source.

The real provider's signed speech receipt is a required subsequent integration:
the internal result carries the exact provider raw text hash, original cleaned
text hash, exact sent waveform hash and complete sealed waveform hash separately.
Trailing silence or original transcript cleaning can change those hashes. Do not
pretend the hashes are equal, replace the existing receipt registry, import
a visual provider bearer as a speech grant, or dispatch the same recording to
two providers. The same verified final transcript may be used by Root dialogue
or the original Freefall `input.text.append(spoken=true)` path after routing;
neither should transcribe it a second time.

Actual upstream hash-locked original runtime software: **5/5**. The real
upstream DeepSeek transcription adapter made multipart WAV requests to an
owned local fictional endpoint. Original default auto one final request with
no pre-seal upload; explicit early mode successful reuse and a different
complete waveform after continued speech; uncertain early response no replay;
the native cancellation of a held HTTP operation no final; silence and
original-limit overflow no request, and original Chinese stop-word recognition.
No actual microphone, external service, credential, physical action, or app
installation. The existing production native source/official signed receipt
integration remains to be done and independently verified.
