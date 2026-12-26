# Ordinary direct speech: preserve low-energy onset and terminal support

Parent public e81fbce927c4a5d14d77d754cded6bb75a36a80e,
tree 1441d9e7de1d7983c6b357fc2349d6258ee25597 (same ordinary audio
as the user's successful 35ad microphone/ASR/task path).

User reported some recognition inaccuracies, possibly pronunciation;
the larger product concern remains natural understanding/task assignment.
No user's voice, microphone, private transcript, actual endpoint or Key
was accessed for this patch. It is not a demonstrated correction of any
particular human recognition error.

Actual source findings:
- Original 30 ms RMS threshold 320; 5-frame (150ms) pre-roll; final
  endpoint waits 50 quiet frames (1.5s) but retains only 19 at its tail
  (570ms). A real low-energy signal need not be silence, so these bounds
  could clip consonants/quiet syllables. Startup still requires 30 quiet
  callback frames (0.9s) after the new direct capture/quiet gate. Speak
  when actually listening; starting before that may discard the first
  phrase. This gate is NOT physical ADC proof and is unchanged.
- Official alpha.2 provider source at 22f5e5ba5fe4990824a6d5101e75d752763d9ac0:
  packages/experimental/speech-to-text-deepseek/src/index.ts (7f0dd69…),
  audio.ts (5a2768c…), request.ts (6af1c56…). Provider declares only
  language auto, sends exact canonical 16k mono PCM16 WAV as multipart
  file to official /v1/tools/asr; no alternate language/model/hint
  fields. KouWen does not rewrite recognized words or infer a corrected
  phrase. Existing 666-frame per-request envelope remains unchanged.

Actual old red (twice, including after cloud reset): the original
ordinary source ran real Capture receive order/FIR, 44.1k integer
PortAudio software frames with low amplitude before/after louder core,
and the actual WAV maker. Exact PCM containment assertion got 5 of
12 leading frames and 19 of 24 terminal frames. Lost synthetic support
210ms/150ms respectively. Basic actual Conversion tests at 16, 44.1 and
48k for 700 and 2500Hz verified output sample count, frequency, and RMS;
not evidence of real microphone quality or recognition accuracy.

Only ordinary_live's original segment selects 12-frame pre-roll (360ms)
and 30-frame retained tail (900ms). Same explicit continuously open
direct-audio scope, no additional source or startup audio, original
RMS decision / 1.5s final latency / 666-frame envelope / old
one-utterance captures / signed receipt / mic Stop unchanged. At most
additional 0.54 seconds selected same-source support per smaller
utterance, so per-request rounded ASR billing may increase by one second.
This is not long-speech merging, linguistic error correction or an
adaptive noise floor; quiet speech outside the preserved intervals can
still be clipped. At the request cap, the existing bounded tail trim
remains; do not claim complete natural long speech.

```
python3 -B -m unittest -q desktop.voice.test_ordinary_live_pcm_support desktop.voice.test_continuous desktop.voice.test_mic desktop.assistant.test_official_ordinary_voice desktop.assistant.test_official_ordinary_voice_host
```

Final: 69 discovered, 67 pass, 2 existing skips, 2.389s. Both old
synthetic lost supports byte-for-byte preserved in new WAV. No real API,
user device or credentials. Keep independent until approved joint
acceptance; no change to official packages, task allocation, visual
material, or main.
