# C3 真人阶段里程碑 · 2026-12-31 00:20–00:34 (UTC+8)

**Owner acceptance is partial, authentic and specific.** User reports continuous voice control over an extended session, successful on-screen five-point star drawing and writing, and microphone remaining connected throughout. User explicitly requests preserving these working paths, accepts merging this milestone into main, and reports inaccurate clicking/other operations attributed to DeepSeek vs desktop coordinates. Coordinate root cause not yet established. Do not claim arbitrary computer operation or DSH acceptance.

## Exact rollback / reproduced installation

- Actual installed runtime source `8eabdac3bae9afac5e3694117b13de9bb599d606` (remote equivalent `7adace6a7aa12a6e319f49500c35bc5d38b5c75b`).
- Previously published integration report `bba6807f6abb15eee7802fb117ac932df8976f42` (documentation only after running source).
- Wheel SHA256 `ca0d30a7cd2d7da722923b1e0cd623a174e977646b68e8a250f639bb8715ad54`; native SHA256 `72d07b21f8328b0c97002ca0f8b9cd8320e48eb4271ded8f11babfd7741bf2d8`.
- Preserve actual installation and code; coordinate development must be a separate branch and test install. No changes to accepted ASR, activation, intent/preemption, continuous goal, or drawing functionality absent specific evidence and acceptance.

## Anonymous actual session evidence

- Session application monitored about 563.55 seconds; exit code 0 with clean owner release. One microphone enable accepted, one mute accepted, zero capture failures. 17,662 valid frames; ASR HTTP 200 on 34/34 attempts, 30 accepted transcripts and 4 empty responses. ASR P50/P95 1.510/2.100 s; endpoint P50/P95 0.769/0.811 s.
- Host: 43 voice submissions written (includes retained re-observations, not 43 independent utterances), 1 text submission, 44 actual model first requests, 44 strict responses, 7 voice + 1 text A published. 33 voice C terminals/claim receipts; 20 scheduled, 13 retained for reobserving. Voice queue P50/P95 7.7/14.8 ms versus previous long stalls.
- Native: 33 physical intents, all 33 positive ACKs (23 click, 10 scroll), 33 settled observations, **not** proof of correct click location. Display marks 41, 40 positive ACK and 40 settled; one false ACK. User directly confirms star and handwriting, not inferred from ACK.
- 11 user pause confirmations, 13 retained new targets / ready, 12 parked goals stopped, one orphan release recovered and confirmed. 109 continuation model requests, 57 admitted plans, 44 recovery plans, 41 line rejections and 10 source rejections. One whole goal verified, 13 stopped, no unknown terminal. Goal counts overlap, not independent success rate.
- Host admission to C schedule P50/P95 1.634/1.866 s; native ACK P50/P95 15.7/81.6 ms; next intent after ACK P50/P95 1.446/3.449 s. Native model first token P50/P95 1.233/1.488 s. Full voice observation to C schedule measured 7 samples P50/P95 3.926/4.698 s.
- Aggregate process tree 113 samples, RSS median 592.1 MiB/max 660.3 MiB, average CPU about 0.90 logical core including sampled application descendants. No raw audio, screenshots, credentials or private task text retained in repository.
- DSH real session not exercised; software tests and known fixture skips documented separately.

## Next isolated fix: coordinate fidelity only

Determine whether model coordinate convention, encoded image extent/letterbox, ROI or rotation, display origin, X11 logical/physical transform, or targeting reasoning accounts for observed wrong clicks. First use synthetic and real nonsensitive calibration points with exact frame identity and observable pointer evidence; do not blindly apply an offset or change normalized boundary semantics. Maintain existing ASR/goal/scheduler/draw path. Human retest of clicking still required.
