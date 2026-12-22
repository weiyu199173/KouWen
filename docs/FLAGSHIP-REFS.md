# 远端分支审计快照

> **历史/固定证据，不是当前状态或排期。** 本文原有结论与命令只在所述基线和配置下成立。新会话请先读[现行实证状态](PROJECT-STATUS.md)、[开发计划](../TASKS.md)及[仓库索引](REPOSITORY-MAP.md)；以 [CORE](../CORE.md) 为产品契约。

基线 `efd0f851c32d6f54c476ee3bdd0014336f018eb7`。排除符号引用。共 493 个分支，含 main。祖先 201，另查 276，摘取 16。
逐行给出关系、完整提交、分支、从共同祖先到该头的改动文件数及前三个主要路径。祖先包括基线自身。摘取仅标明主线提交说明有该头的 cherry-pick 来源，可能做过适配。另查包含已改写、部分采用、等效或过期的工作，不能据此断言未合入。未逐行审核全部历史分支。

复核用 `git merge-base --is-ancestor <SHA> efd0f85`、`git log efd0f85 --grep=<SHA>` 和 `git diff --stat efd0f85...<SHA>`。按提交重放，避免分支移动改变结论。

```text
祖先 a078c2425ccd2953d8de73e92fe370c0fbc71f0e agent/dev-549272e876/checked-mic-close 0
祖先 edf014f855e142a34f16fe7ae1dd354c7e88c7e0 agent/dev-549272e876/editor-draft-readback-stage 0
祖先 7daa65de5d704de92582ff68be2adc9f22e19e6f agent/dev-549272e876/g01-anchored-cancel-variant 0
祖先 7c4a8c7e5e1ab89432794c125577ba60a6532ead agent/dev-549272e876/g01-control-expired-decision 0
祖先 f9773149e83713b22d73f80b7d84878f3e77c58e agent/dev-549272e876/g01-followup-onset-expiry 0
祖先 1f7318bd4dc16b8a0ed863bd4355d663b7922387 agent/dev-549272e876/g01-g02-g04-g09-clock 0
另查 6a3ca4e000fd0b61429fa53a029524271291717d agent/dev-549272e876/g01-g02-g09-aligned-plan 8 desktop/pet,desktop/qa,docs
祖先 5ec57d75b9889ccb72a17cd9a5e09787c853201c agent/dev-549272e876/g01-g04-g09-owned-fence 0
祖先 3e36dffb11cb1655b0dba4e9b6b86cc353d16a89 agent/dev-549272e876/g01-g05-readonly-preview-integration 0
另查 b544e314638e7593b1b8e82155c9e3919ea8c812 agent/dev-549272e876/g01-g07-observer-seam-proof 3 desktop/qa,docs
祖先 d18db6e16f3aa8ea0915065fac9b30ebf0277304 agent/dev-549272e876/g01-g08-draft-gesture 0
另查 bd15c3fdad8f44762303f2d2699b3e481641bff8 agent/dev-549272e876/g01-g08-local-reply-chain-proof 5 desktop/qa,docs
祖先 821a199790047500779a3da3e1f4b720674098ca agent/dev-549272e876/g01-g09-current-plan 0
祖先 ca6d62f689281c7c39780aca3b3076597f203eb1 agent/dev-549272e876/g01-g09-shared-cancel 0
祖先 72a0b99088cfbe2fbe69be9de88328549e957d4d agent/dev-549272e876/g01-host-mute-publication 0
祖先 4a59504ff2cf90f7675a2d4395761722763245c6 agent/dev-549272e876/g01-host-voice-fence 0
祖先 b91e466d2c38168833c5c7f59a93052df497f866 agent/dev-549272e876/g01-linux-collapsed-voice-cues 0
祖先 8bf3c126203e6537ac856c8dee4ee824a3c16311 agent/dev-549272e876/g01-linux-voice-admission-feedback 0
祖先 00bbf9c27ed02284e03bad92536bbff4df12ba16 agent/dev-549272e876/g01-local-text-goal-revision 0
另查 ff11ebad3d5b18e0028825dd16bed10a62857825 agent/dev-549272e876/g01-local-turn-observer 4 desktop/voice,docs
祖先 1a149e2269f248d405651665d48a3c9a280b0b3e agent/dev-549272e876/g01-order-terminal-feedback 0
另查 288f2aa9bdba64d32873dbc1056a6d7a570c4727 agent/dev-549272e876/g01-order-turn-epoch 5 desktop/grounding,docs
另查 7967aa923428b1da4e7820bdc7d14c0c450a2a9c agent/dev-549272e876/g01-oversize-preview-discard 6 desktop/pet,desktop/voice,docs
另查 61ab4b26cf1634ba95833d342a9b5072d3eaf39f agent/dev-549272e876/g01-same-pointer-voice-wait 4 desktop/qa,desktop/pet,docs
另查 91169e57f94e3c3c3dc8fd1cc0cb4de6f4d534a5 agent/dev-549272e876/g01-source-sync-stop 4 desktop/pet,desktop/qa,docs
祖先 f65706d7de78162f3900adb84006d329d10099e9 agent/dev-549272e876/g01-supervised-turn-expiry 0
祖先 235428dd1e74490882ca019d62dc21fdbe9a2bbb agent/dev-549272e876/g01-terminal-revision-experiment 0
祖先 1f2c47280d0fe0629c52f0922fdacdc89bb97fe4 agent/dev-549272e876/g01-typed-order-clarify 0
祖先 14b32dfce9a0165e601247cfb788d9c45321743f agent/dev-549272e876/g01-v2-native-voice-exit-budget 0
另查 1bbab88f70bb1a4010103587ae6eeee5f3cd008a agent/dev-549272e876/g01-voice-approval-revision-proof 4 desktop/qa,docs
另查 98f282af79dc14f3650c4522b4affab767f39065 agent/dev-549272e876/g01-voice-draft-withdraw 4 desktop/voice,desktop/host.py,docs
祖先 67ab159e532eec76126ef78049c8e3a312fd6e59 agent/dev-549272e876/g01-voice-gesture-revision 0
祖先 70005a3cc98e1bd2689e55051d7aa46d1d7ba493 agent/dev-549272e876/g01-voice-unavailable-preserve 0
祖先 6b06f78fc8a208c4ab574e153477018bec7d1e84 agent/dev-549272e876/g02-drawn-frame-guard 0
另查 9a4a404904db7ca86f617ac0e72d69eb68a3d2d4 agent/dev-549272e876/g02-focus-gap-e56 2 experiments
祖先 74bfa15bc37c4307f1c5a3214d4154979fa8e6ec agent/dev-549272e876/g02-g04-independent-source-lanes 0
另查 446b7228c672254414c3759f6f9e64b8550c2b64 agent/dev-549272e876/g02-http-clock-bounds 6 desktop/pet,docs
另查 9b03d97d0a5466f569ca6b990ead997e6e6fdddd agent/dev-549272e876/g02-live-source-fence 5 desktop/pet,docs
另查 4fb9c245cd749f4d86cad42d45a81cc585bebf69 agent/dev-549272e876/g02-observed-encode-gap 3 desktop/pet,docs
另查 16d9bd3707c7d95ac51dd67eac8176af230e63ef agent/dev-549272e876/g02-pointing-age-evidence 4 experiments
另查 52f462c33ea21cb6390f149a468e8231b7d7201b agent/dev-549272e876/g02-r13-replay-e56 3 experiments
另查 c83769c46f979a49d9919490d069676bc1719f48 agent/dev-549272e876/g02-source-proof 4 experiments
另查 7f630e2a3245c41166e5cfa61d65dda9e83881b4 agent/dev-549272e876/g02-utterance-history 5 experiments
另查 ddba3edcfe9deda903f3c0d5085a995c968803b4 agent/dev-549272e876/g03-counter-terminal-reasons 3 desktop/execution,docs
另查 3b74f4d4b80fa5821c8998b39c63ee9d74c45660 agent/dev-549272e876/g03-local-consent-fixture 4 desktop/grounding,docs
祖先 c3fb9fbb39336d23e3cb5a046f05ff6aeda9d616 agent/dev-549272e876/g03-owned-local-counter-ipc 0
祖先 73a8cfb54bb865965252baed4826786d2aeaee7f agent/dev-549272e876/g03-prior-submission-notice 0
祖先 796bb054b8e0817ac7bd245f51bd980fbeb35d65 agent/dev-549272e876/g03-queued-source-witness 0
祖先 c2a8945df05f3b8f4264ab92f9222b16979aa445 agent/dev-549272e876/g03-readback-target-scope 0
祖先 68eb3ddf4051549a2f7c8256088a1624469273f3 agent/dev-549272e876/g03-unified-readback-attribution 0
祖先 020f783e211d9d6c6a49f7eb9dbb6287e7c20eef agent/dev-549272e876/g03-unknown-input-local-review 0
祖先 8ee943e8b510612f87042528770ad00f7551099f agent/dev-549272e876/g03-v3-notepad-readback-handoff 0
祖先 7df0d50c03c7cb00502a3755d1210d3e61839408 agent/dev-549272e876/g03-visual-outcome-regression 0
另查 ba40b726bc91dcb8dfe9517b8fcbf38c64473ee0 agent/dev-549272e876/g04-fixture-identity 5 experiments
祖先 70def4e6badbf06d4f5bb095ca04c4d893e28f6e agent/dev-549272e876/g04-g05-coherent-preview 0
祖先 2b56f5853ad99ca9d0ea788a1bd6fcd11b1912bb agent/dev-549272e876/g04-g08-native-preview-stop 0
另查 a856fa7506446ffe0e9d325f6701a7ac59ab2593 agent/dev-549272e876/g04-g09-visibility-holdout 2 desktop/grounding,docs
祖先 1dedc5e45e93f4cf85e54e44cb1da77864826976 agent/dev-549272e876/g04-native-voice-preflight 0
祖先 004f7ae074b7f36ba9f7e3a8d4ceea38d885e6e9 agent/dev-549272e876/g04-native-voice-qa 0
祖先 087a9689ee8317cfc6637d0786892d788a579e4d agent/dev-549272e876/g04-owned-console-revocation 0
另查 e8c88228d2e48c6ca9176f194f5a69a226850564 agent/dev-549272e876/g04-owned-native-foreground-refresh 3 desktop/smoke,docs
祖先 00ac8fc91855fe4b0e219a738d038579fb1d23cd agent/dev-549272e876/g04-owned-pet-observer 0
另查 a68a9d887896746aa5dba142ae0c711c51a1d3eb agent/dev-549272e876/g04-owned-qt-candidate 7 desktop/smoke,desktop/grounding,desktop/host.py
另查 1b4238c6ecd8d7ccc91b4106e127de12f41cd850 agent/dev-549272e876/g04-owned-record-viewport 5 desktop/smoke,desktop/execution,desktop/qa
祖先 7c87dcbb44ae075f5c2c852fc2b844ea9098b200 agent/dev-549272e876/g04-owned-window-evidence 0
祖先 fff5827a420a654445c5007e4bffaac478a67710 agent/dev-549272e876/g04-stale-review-target 0
祖先 5342f1ad30da7cbf7bedd353bc2ee6496f432f0a agent/dev-549272e876/g04-v2-observer-visibility-fence 0
祖先 9e18c2c4162bb5d1cb98b744afbd3bc219738334 agent/dev-549272e876/g04-win32-owned-windows-evidence 0
另查 a0f9d7547bbf2cf875d86c35370a39530771474a agent/dev-549272e876/g04-windows-voice-preflight-pins 4 desktop/native,desktop/voice,docs
祖先 adb6792a4b1b45b22199ece13efdf5c6e2b4370f agent/dev-549272e876/g04-x11-capture-evidence 0
另查 939c6a6a019740558f57c7bf185c3b331a817919 agent/dev-549272e876/g04-x11-window-evidence-review 1 docs
祖先 43d155ead8c9d3f27269d5558c9d3e17314cd74c agent/dev-549272e876/g05-control-lease-unavailable 0
祖先 2c3f52922201b090f982f9b1b51dd05f2bf4e3ad agent/dev-549272e876/g05-explicit-preview-stop 0
另查 45b5ed428e5b2df0467c381c52998c9b5e94f3b6 agent/dev-549272e876/g05-foreground-calculator-review-queue 3 desktop/host.py,desktop/scheduler,desktop/test_foreground_calculator_queue.py
另查 86d0d7dc7c95c61456698316931061972a5f0dae agent/dev-549272e876/g05-foreground-stop-during-watch-archive 4 desktop/host.py,desktop/scheduler,desktop/test_foreground_calculator_queue.py
祖先 2344395008e21b38eeb83ef0827627e08bb38475 agent/dev-549272e876/g05-g07-independent-stop 0
另查 c7b9d5fc3bdc49d40cb4beb6c67a707f85df44a5 agent/dev-549272e876/g05-hermes-reply-not-receipt 5 desktop/pet,desktop/host.py,desktop/test_hermes_reply_projection.py
祖先 0aceb33e0d97d2dbebdd484b2bc5844c31ccc4da agent/dev-549272e876/g05-linux-host-monitor-status 0
祖先 d9cb3d31e824b3463f25bade66e33bd5fe910756 agent/dev-549272e876/g05-linux-x11-watch-preflight 0
祖先 ac9ad4462d4344dcc2443f3549821c48f39c4f1b agent/dev-549272e876/g05-local-unavailable-sample-history 0
祖先 fa02877e52b708691324773cdfe63468bee8c272 agent/dev-549272e876/g05-local-wait-deadline 0
祖先 0415f6b5550ffcef962c18a83cd4bd1400330d7f agent/dev-549272e876/g05-observation-final-poll-scope 0
祖先 7fbc47226b310e3bceac66ec9309630cdb9d2d43 agent/dev-549272e876/g05-observation-report-syntax-help 0
祖先 3225c4a10ebb5645f5888aa0898ad265cc6fb69f agent/dev-549272e876/g05-observation-view-recheck 0
另查 f9b8c4f5a533f4026a6a17f3ef5b1a69e6d1971d agent/dev-549272e876/g05-order-pet-preview 12 desktop/pet,desktop/grounding,desktop/TIMELINE.md
另查 fd942e9f909dbb24fabb95236725a3067181a1fe agent/dev-549272e876/g05-pet-reopen-current-scope 4 desktop/pet,desktop/qa,docs
祖先 581afe039f80a2074de7c4aeb2b65350485fed7b agent/dev-549272e876/g05-repoint-feedback 0
祖先 45f73ed536d16a84b8649da3b0a3173763deaac9 agent/dev-549272e876/g05-review-callback-stop 0
祖先 d148f315ea17e5879a69e1886f15d3cee0860784 agent/dev-549272e876/g05-v3-typed-readonly-results 0
祖先 f8d3c29ef9b0e05e568c49bed2c2f30a2f714d7b agent/dev-549272e876/g05-visual-review-explicit-stop 0
祖先 f308737f2af201dd3314e34d8dec872b4f331e9f agent/dev-549272e876/g05-x11-keyboard-idle-guard 0
另查 be904c2d2910be56427c8229fdf982fdc140a38e agent/dev-549272e876/g06-changed-data-e56 4 experiments
另查 1e1f1835a4efb1a4eed7bf2660395f5e42187966 agent/dev-549272e876/g06-coherent-source-scoring 4 desktop/smoke,docs
另查 ba3ce1e86d17ebcf34ad2ab6d9837173d170e79a agent/dev-549272e876/g06-host-owned-x11-draft 5 desktop/execution,desktop/host.py,desktop/task_review.py
祖先 c603c1136e86f27eccb094d34c9fb7c2a7bc4213 agent/dev-549272e876/g06-linux-record-preflight 0
另查 3503029df59c3ecac67af10d1b30d28811d2edd3 agent/dev-549272e876/g06-observation-readback 6 desktop/pet,desktop/TIMELINE.md,docs
祖先 3d2d158c3e1405d806c8821118ee2cd775a9a53b agent/dev-549272e876/g06-order-hit-recheck 0
祖先 fec81d0cd26fb04cfa39a515c938d6031810c52e agent/dev-549272e876/g06-owned-archive-original-scope 0
另查 a60d9e46b83d9e884df7e647ac93baf21d76205c agent/dev-549272e876/g06-owned-voice-pet-session 5 desktop/smoke,docs,desktop/qa
祖先 7b28dbd0af009645582ea8b6712c8727b175df01 agent/dev-549272e876/g06-owned-x11-queue-arbitration 0
祖先 d69ab6aab57af20827d6b3e5df36f4e8a3db5e29 agent/dev-549272e876/g06-pointing-replay 0
祖先 a9b0b89b2b4c79a1d8e845cc0b100a489f9e6ed3 agent/dev-549272e876/g06-private-xvfb-capture-only 0
祖先 2a171ac969563528313ea56f1687e2886ed2bf9f agent/dev-549272e876/g06-v2-blind-two-window-qa 0
祖先 c4bab02138b61aa1a8cc59afbc8b3e5490de80c6 agent/dev-549272e876/g06-v2-fictional-historical-draft 0
祖先 43069e08bfb4b299eb00ef0851665f213411a267 agent/dev-549272e876/g06-v2-sampling-coverage 0
祖先 5a1547b225fcf1dc2ae7cf5c182fd58b29c9d597 agent/dev-549272e876/g06-x11-fixture-save-focus 0
祖先 3b2f21cd47b9fdece0c663b13ae8bf1f8d73048a agent/dev-549272e876/g06-x11-fixture-single-save-readback 0
另查 d6d7c87fedd8ecf47520611556687cf5fed9a21e agent/dev-549272e876/g07-accepted-handoff-delivery 7 desktop/qa,docs
祖先 cf9546cd69f069a0a1d4e71b5ed700a1fa6f3a83 agent/dev-549272e876/g07-browser-share-exit-hint 0
祖先 d3b2e79473c08ee079d330390f3f94a1fac7ff05 agent/dev-549272e876/g07-coherent-voice-draft-snapshot 0
祖先 ed62c3826055218ce0d4f290cb4887977e8626ad agent/dev-549272e876/g07-independent-watch-close-note 0
另查 3dacd526c616b3ac0ca59b07de990cefae04f90c agent/dev-549272e876/g07-integrated-voice-recheck 4 desktop/qa,docs
祖先 42145b1bf07ca4bb24ad27d4b357f170abc00f4a agent/dev-549272e876/g07-linux-monitor-explicit-stop 0
另查 07856ebe1e0702edf3a4ea20f60e309ca96404e6 agent/dev-549272e876/g07-local-reply-withdrawal 7 desktop/pet,desktop/assistant,desktop/host.py
另查 52f54075abc1e259612cb2e7b3a8d59609f25688 agent/dev-549272e876/g07-mandarin-pause-snapshot-race 5 experiments
另查 987166af7f82d62c29cd5b06fd3d6f5f84205218 agent/dev-549272e876/g07-mic-stop-during-open-ack 4 desktop/pet,docs
祖先 37efd5bd295efa1e38d1c1e615f1cebbeac47d7c agent/dev-549272e876/g07-monitor-stale-ui-gesture 0
祖先 98ead3da68134ebd9208f7f17dc8c218b422337c agent/dev-549272e876/g07-owned-voice-click-deadline 0
祖先 179937e62d5bbbab2cef9245667c43f5833b7bc9 agent/dev-549272e876/g07-passive-session-expiry 0
另查 5cccd0fa7b91d548d39958d19b9ce4816ade2d7c agent/dev-549272e876/g07-passive-warmup 5 desktop/voice,desktop/host.py,docs
祖先 154e45ca570ddad5c6b738c00daca231fc4675e6 agent/dev-549272e876/g07-screen-stop-fence-reports 0
祖先 4f2242e51e00b186116a9318fdd559ece5d2b7c1 agent/dev-549272e876/g07-supervised-stop-receipt 0
祖先 65a0915d8865b454ab76c38e26a51262a89bd9bc agent/dev-549272e876/g07-supervised-timeline-mic-receipt 0
另查 bbf84f1088acfcec5ea3ce58c6f95227a6639317 agent/dev-549272e876/g07-supervised-track-await 4 desktop/pet,desktop/voice,docs
另查 694c3b83cacfa127aa124a7e74f4d92f00338629 agent/dev-549272e876/g07-task-stop-during-mic-release 7 desktop/qa,docs
祖先 01e92c49a7d92cb97b267f03d1ed62d1e0573516 agent/dev-549272e876/g07-task-stop-review-lock 0
祖先 856b90b8354b6b452ef4f383d341bf83fdd60351 agent/dev-549272e876/g07-tester-review-gesture 0
另查 5fa42fd761c8b179c5679c0585fbe9486ad426c8 agent/dev-549272e876/g07-two-passive-sessions-proof 3 desktop/qa,docs
另查 8ca0b8791ab4768607f8383374889ce35173b045 agent/dev-549272e876/g07-visible-review-gesture 3 desktop/pet,docs
祖先 d28f27f216597c2d681a67307a8d677b1535abe2 agent/dev-549272e876/g07-warmup-draft-gesture 0
祖先 d5c912200073da7da1a9e2910e092762146f1a10 agent/dev-549272e876/g07-watch-capture-clock-witness 0
祖先 aad1bb839c625b9c66160c9b8899b452a176d913 agent/dev-549272e876/g07-watch-profile-lock-fairness 0
祖先 0996fb7f93b6b824c9bdc2008b013df84ea7c514 agent/dev-549272e876/g07-watch-worker-drain-evidence 0
祖先 adb1816e532c52485a3d0cb1525c96a74ac2139c agent/dev-549272e876/g07-windows-mic-status 0
另查 7b3f2d258c373c3e21a2f3d296d11a3f47ba79ac agent/dev-549272e876/g08-composer-owner-proof 4 desktop/qa,docs
另查 513a7414be355e56757d9484802ef0726baa085e agent/dev-549272e876/g08-composer-provenance-trial 4 desktop/voice,desktop/qa,docs
祖先 6673c59afd7084d677796bc5e117d74a564065f1 agent/dev-549272e876/g08-draft-handoff-feedback 0
祖先 208c1e439fb7bcdc64d8e2fab4c919fecc8e4443 agent/dev-549272e876/g08-hermes-addressed-text-routing 0
祖先 7bac1dba3eac5b1c360470566208b103b1253e60 agent/dev-549272e876/g08-hermes-complete-http-body 0
另查 33dd26c5a50eba2bf49ee71ed407d87962a48a6f agent/dev-549272e876/g08-hermes-complete-text 5 desktop/pet,desktop/host.py,desktop/test_hermes_long_answer.py
祖先 fa25cfd510a8aac7b04fa4ecd027d6e0a5b6f141 agent/dev-549272e876/g08-hermes-config-route-separation 0
另查 bfe28722b99993a1e6ee26ded33b3e602a2f15fe agent/dev-549272e876/g08-hermes-new-conversation 7 desktop/pet,desktop/host.py,desktop/test_hermes_new_conversation.py
另查 9555f446440ed01f690bcfb8b271e388429822ef agent/dev-549272e876/g08-hermes-pet-scoped-gestures 5 desktop/pet,desktop/qa,docs
祖先 e1e2f6621f7133f0462d12b74ca0a4a49788014d agent/dev-549272e876/g08-hermes-pre-send-withdrawal 0
祖先 8f916c909ef37a12652adff1f7b98a4614a8d64f agent/dev-549272e876/g08-hermes-reply-evidence 0
祖先 99a5f5c567d26976c70642ae894afbaf8a0e00b8 agent/dev-549272e876/g08-hermes-transport-evidence 0
另查 a800ebd43e6bd438eb7e871f48bf239645b77a11 agent/dev-549272e876/g08-hermes-voice-composer 6 desktop/pet,docs
祖先 c7536ea02f509ccc7da49b9d39c5b2ca4780abdd agent/dev-549272e876/g08-hermes-withdrawn-local-review 0
另查 b7658da761ea84e40815a5d1312f3adb97c1f68d agent/dev-549272e876/g08-host-reply-mark 3 desktop/host.py,desktop/test_reply_projection.py,docs
另查 13df195bc9759226e9558a3fad26233e12ceb7f7 agent/dev-549272e876/g08-kokoro-mandarin-cpu-gate 3 experiments
祖先 6d49444a0156fb93508305ca14a4ca18c0907403 agent/dev-549272e876/g08-local-chat-bubble 0
祖先 3d9cbd3b393287d077d49acbb7f5ac4dd7d89be2 agent/dev-549272e876/g08-local-clarify-label 0
祖先 3ac10b23df8601c09d01d09d3a08fb3df2724343 agent/dev-549272e876/g08-local-visual-progress 0
另查 2d187517f58ab9fbbdb88e57f84ccaf069fe44f0 agent/dev-549272e876/g08-manual-playback-suggestion 4 desktop/voice,desktop/qa,docs
另查 8d561f315ebb3d6efc136e0f34fdf59774c3365c agent/dev-549272e876/g08-output-wrapper-receipts 3 desktop/qa,docs
另查 65d6b43bfdb3f111753d2d356a27d8d7792452d7 agent/dev-549272e876/g08-owner-bound-recovery 5 experiments,docs
另查 b46676811b17709387ba28439b42a3a8c29bf43e agent/dev-549272e876/g08-playback-availability 3 desktop/host.py,desktop/test_host.py,docs
另查 99e3b082188501b7a2ea1bcb7824ecef419cb9ee agent/dev-549272e876/g08-private-playback-seam 3 desktop/qa,docs
祖先 1ca681cb38d90a014070d984f46e4c435b3bde14 agent/dev-549272e876/g08-review-text-rejection 0
另查 7212362e2df75e6f613dee16feb6088a2c88c087 agent/dev-549272e876/g08-scoped-task-stop-preview 6 desktop/qa,desktop/grounding,desktop/host.py
另查 5fea18c24ed678c9f666e8219b3485e36bdb9f1c agent/dev-549272e876/g08-task-stop-scope 3 desktop/pet,docs
祖先 b56b6254dfc7268653635cb73863d2b7342c12cf agent/dev-549272e876/g08-v2-glass-no-filter-fallback 0
祖先 b9fec5f741fcbd8e03723d93a902ec6e09389b66 agent/dev-549272e876/g08-v2-hermes-session-echo 0
祖先 29702f2494996e57896165cf97758fc71ef050dc agent/dev-549272e876/g08-v2-hermes-startup-triage 0
祖先 ed94ada9cbd2beac9ef3da1f07c92d5e9ec161a6 agent/dev-549272e876/g08-v2-local-task-review 0
祖先 123a74e5d126496a6008b14ea221f58aa1e38578 agent/dev-549272e876/g08-v2-profile-startup-refusal 0
祖先 2514a66f27980c14de0e4150be311931b9bcbb04 agent/dev-549272e876/g08-v3-hermes-text-not-operation 0
另查 776deb60cf86536a3f6779b183309487557bedc6 agent/dev-549272e876/g09-acoustic-wake-miss 9 desktop/pet,desktop/voice,desktop/timeline.py
祖先 c286d5a4672caf5864636eb864a77241f67f52c6 agent/dev-549272e876/g09-calculator-division-preflight 0
祖先 02895bdbea6dffd6fe00e4118686782007114841 agent/dev-549272e876/g09-control-complete-model-response 0
另查 2909c1b76fb911b21c4323c07360e89cce1a8804 agent/dev-549272e876/g09-decision-ab-evidence 6 desktop/grounding,docs
另查 9f5cb1c976d8c2c4233054d2e831eeea248769b5 agent/dev-549272e876/g09-eager-source-cancel 4 desktop/grounding,desktop/host.py,docs
另查 4971f6dc90fc97c4860bab105f010ecbbe3b062d agent/dev-549272e876/g09-explicit-image-consent 4 desktop/control,desktop/qa
祖先 8ad84560dc590803d937e4c2ca4ce3918a37d80e agent/dev-549272e876/g09-g01-g07-combined-acceptance 0
另查 ebb0b626b75082c4953c2725a96d19ea6b21a221 agent/dev-549272e876/g09-g01-source-stop-ack 8 docs,desktop/grounding,desktop/pet
另查 f5a4a0e2058b0b59b76cc2b00365f3bdca67614c agent/dev-549272e876/g09-host-plan-preview 12 desktop/grounding,desktop/pet,desktop/host.py
祖先 4c1d33e8c55e24efc873cc5bb88b610edf04aff5 agent/dev-549272e876/g09-host-synthetic-vision-review 0
祖先 1395ad1c1f8a7b74c3f3a22437e367a50cf612cd agent/dev-549272e876/g09-local-validation-label 0
另查 7a292b1cb2c6b2f4e30ef62b800cd3336883ae86 agent/dev-549272e876/g09-plan-source-receipt 6 desktop/grounding,desktop/pet,desktop/qa
祖先 ce7aefb89361da8e845a6f1748a48e35b02346fe agent/dev-549272e876/g09-probe-model-relation 0
另查 4c839b17d5393ca5ebe1dc0f8e379d980f61cad1 agent/dev-549272e876/g09-shared-frame-voice-decision 6 desktop/pet,docs
祖先 4ec645ae9d29bc0281c2c787bf06e8a8fcc9689d agent/dev-549272e876/g10-editor-receipt-consistency 0
另查 2bc21e214cc6f4d36113a1ee337bc366ca2432a5 agent/dev-549272e876/g10-exact-counter-readback 3 desktop/execution,docs
祖先 c362ac9139eb038e37acc6e3af7b14f2f5edf5cb agent/dev-549272e876/g10-latest-result-unknown 0
另查 cf58ae7ee04f7c9372bc9a2dab4f454a201eec74 agent/dev-549272e876/g10-note-stream-fixture 4 desktop/grounding,docs
另查 c49bd859f0a29370b6dda641e9e49c236627705b agent/dev-549272e876/g10-restart-cancel-gap 2 desktop/assistant,docs
祖先 892930f6b67bdc0c87d2ad635ba19343a3099c11 agent/dev-549272e876/g10-result-transaction-crash 0
另查 0007f80e4add8b3ae0b1be8d3836b182106c8688 agent/dev-549272e876/g10-stop-before-result-marker 5 desktop/assistant,desktop/host.py,desktop/test_latest_result_unknown.py
另查 0287a740eeb62fa512ef3f75d0b1c53ad557fc5b agent/dev-549272e876/g10-supervised-calculation-readback 7 desktop/pet,desktop/voice,desktop/host.py
另查 7f8d277ceebd5d6d70add4de52aad806f230bdb1 agent/dev-549272e876/g10-unknown-draft-exact-repeat 3 desktop/host.py,desktop/test_unknown_draft_repeat.py,docs
祖先 3c247b612b587c92e01d83132bda1daa6e4e5af4 agent/dev-549272e876/g10-v2-calculator-release-evidence 0
祖先 f89679572742d93169a23429f2a34efd2c1a1043 agent/dev-549272e876/g10-v3-textedit-readback-path 0
祖先 5dd9ac4b88eb299a4c22a601b8d57b533b3ea18c agent/dev-549272e876/g11-g12-continuity 0
另查 2bc607ae38c903fb8be1e2993de2e37d961313e1 agent/dev-549272e876/g11-named-memory-scope 3 desktop/assistant,docs
另查 a929c950fdce013d36009b95710a3c6b11acd338 agent/dev-549272e876/g11-numbered-edit-concurrency 2 desktop/assistant,docs
另查 d836353caa54f24cb615c6baeae184f69da7aaa1 agent/dev-549272e876/g11-project-format-snapshot 3 desktop/assistant,docs
祖先 69f337d0f3db8e644b7a1ef433755b43ac144d2e agent/dev-549272e876/g11-recent-dialogue-read 0
另查 44e5954db6ef0ad551f86eb2fb026de9d8d0c67d agent/dev-549272e876/g11-recent-lineage-limits 2 desktop/assistant,docs
祖先 1fc7271edd98976797f27cc7b0e894215945870d agent/dev-549272e876/g11-visible-list-no-schema 0
另查 1b4beb23b3bbdab67cf84c067c3d1676c7f279ea agent/dev-549272e876/g11-visible-version-confirmation 3 desktop/assistant,docs
祖先 d1fbb8e44e2a17fe86d49a6ae6b0b54642d42705 agent/dev-549272e876/g11-withdraw-forgotten-result 0
祖先 8fda8faade3559337637f400d42ff1cde7eae1c7 agent/dev-549272e876/g12-confirm-reminder-reschedule 0
另查 6a89ffad23c5df5b3744a64aa148b1b1006174cd agent/dev-549272e876/g12-current-result-publication 4 desktop/assistant,desktop/host.py,desktop/test_result_query_publication.py
另查 32d5a5902e70ccc380e64c1dcebe86c858bba3c5 agent/dev-549272e876/g12-current-result-reply 3 desktop/assistant,desktop/test_result_context_publication.py,docs
祖先 b352e0acda3f5ce924a3282dccd4343332a5e53f agent/dev-549272e876/g12-editor-reminder-reference-guard 0
祖先 247c505ae507c45ab234219c5dc08e414df23469 agent/dev-549272e876/g12-g10-result-state 0
祖先 2d2bd62d63ed1e4b9c60af99a284b512e10bc207 agent/dev-549272e876/g12-local-late-summary-catchup 0
祖先 77563c011e5d307ff00debb88a83194dfdc795ab agent/dev-549272e876/g12-observation-reconnect-summary-state 0
另查 a3ca79e6a52264a795a8d4b204a78b9c454cf222 agent/dev-549272e876/g12-readonly-resume-receipts 3 desktop/assistant,docs
另查 1604a97a6baffbfd4b59b07f00952c19c8442d85 agent/dev-549272e876/g12-relative-reminder-lost-reply 2 desktop/assistant,docs
另查 7fce72099852d2b3f642ee3f2dfa8b35fb6cb9c1 agent/dev-549272e876/g12-relative-reminder-readback 8 desktop/pet,desktop/assistant,desktop/host.py
另查 0c1fc7b11d69a94c4f6699f55ffcff588720b4e0 agent/dev-549272e876/g12-reminder-logical-request 2 desktop/assistant,docs
祖先 89e53177068e4b935879c8f2670a88a95e1c340f agent/dev-549272e876/g12-result-hint-generation 0
另查 09baaff7f5605f2b7d09433d7c53f36f5d4eabaf agent/dev-549272e876/g12-unknown-readback-crosscheck 2 desktop/assistant,docs
祖先 19a3841b723ad71db77f1f1a3768ee3353e236a8 agent/dev-549272e876/g12-v2-local-observation-ledger 0
祖先 ace3dda75561fb110d82901ca31869002cd0c7c4 agent/dev-549272e876/g12-v2-scoped-local-scheduler 0
祖先 92f5cf8784843f78dd3d2686663933dfa086a0ed agent/dev-549272e876/g12-v3-observation-correction-clues 0
祖先 75de32286220970e4afd6c472cbf7b0806943051 agent/dev-549272e876/g12-v3-observation-resume 0
另查 aeb7e203ec224a5ba0caeb248a7df7461bfe3955 agent/dev-549272e876/g12-verified-object-reminder-proof 2 desktop/assistant,docs
祖先 d633ff67495c0fe61c4080dd984d3658b9579fa1 agent/dev-549272e876/g13-direct-name-binding 0
另查 cb7ae98c994b12f7ef9317885cfa298eca9a3ecc agent/dev-549272e876/g13-offline-reviewed-observations 5 desktop/assistant,docs
祖先 fd148361fc2ead082207f56fbf9d7fd039e7ead5 agent/dev-549272e876/g13-pinned-source-root 0
祖先 e75fcd8bd4bc452e64666a20d60e5af3d7389929 agent/dev-549272e876/g13-reviewed-report-link 0
祖先 27ef17d50e3df6943828c1516b094f5612217642 agent/dev-549272e876/g13-source-byte-evidence 0
祖先 9d314175d9bb282da1b3aba47837d509cfe7769a agent/dev-549272e876/g13-static-runtime-matrix 0
另查 c2fda8310ee316d7c1fe64879251f3d1c41968eb agent/dev-549272e876/isolated-voice-preview 3 desktop/voice
祖先 f9c9e163bb111a06a70389232021cb36ef28377a agent/dev-549272e876/live-caption-tail 0
祖先 dcab7f9521a4c14ea1756671dd55df182c02152f agent/dev-549272e876/mic-close-feedback 0
祖先 ccc5c57d8edac37478b526148d547ed9d82f3512 agent/dev-549272e876/offline01-exact-return-ab 0
祖先 f3cab746cbb71b13b9d87032a308d2ca169ed5bf agent/dev-549272e876/offline01-observe-latest-encode 0
祖先 88f918ebce86d60fb7705ad400e73bb16a6f63b2 agent/dev-549272e876/offline02-synthetic-png-ab 0
祖先 528a3daf630e383189547bce1fea9781230f72f7 agent/dev-549272e876/offline03-voice-observation-alignment 0
祖先 1ac71741872027a0cef3e401cb7ae5d0cf235187 agent/dev-549272e876/offline05-reviewed-literal-fixtures 0
祖先 7cc48c1ca38a57ccec949faefb0e99dc2267517e agent/dev-549272e876/offline05-shift-tab-evidence 0
祖先 5a845476bea1c874404fdb6dd3f9eacaea47735d agent/dev-549272e876/offline06-offset-readback-ab 0
另查 bd7a6bd3c3e535f0fc58b1663ad86709da49561d agent/dev-549272e876/offline07-consented-preview-ab 4 desktop/control
祖先 4ff344ed7d4ef337c7408603ecf2bb71cc3ead40 agent/dev-549272e876/offline07-local-window-handoff 0
祖先 003857eeaf00353bb7a91ec8659f29aa82543f24 agent/dev-549272e876/offline08-bounded-proposal-stream 0
祖先 b2ec6d0cc6f33ef43e481aac9c02cf6a2afdeff3 agent/dev-549272e876/offline09-session-intent-ab 0
祖先 bc8bc22cf49ae629068a97b7a86d04a1edc8fc14 agent/dev-549272e876/offline10-readonly-monitor-handoff 0
祖先 896984a4128cac968830a13c5ef40acc32c7fd7c agent/dev-549272e876/offline11-visual-budget-ab 0
祖先 c6556fdbc4d7b6dec4fe075b72953e0f373e0844 agent/dev-549272e876/offline12-local-progress-stages 0
祖先 17fa29867ba3c322e654907e2e22c4c7f192953e agent/dev-549272e876/offline13-local-continuation-note 0
祖先 212c269a4034899be68577e317301dad7ef987f8 agent/dev-549272e876/offline14-synthetic-holdout-score 0
祖先 e29e865c682ea3c694b25993036368b61e3cda38 agent/dev-549272e876/passive-fault-draft-feedback 0
祖先 21ba31378aa32464914f53aed369bf61531f4eaf agent/dev-549272e876/passive-followup-queue 0
另查 a1b7b00666d1e519c5ef72874cdcb88cb15a4230 agent/dev-549272e876/playback-receipt-contract 2 desktop/voice
祖先 7a7a60afc089e2c26a95752539e01a02fc118d26 agent/dev-549272e876/reminder-recheck-before-insert 0
祖先 1b44e2f8b56ddfadb23e7951ea2d522a6934fca5 agent/dev-549272e876/stale-reply-status 0
祖先 27fe3ca7d3e950ce34ad6f30d9a8e7a94d359643 agent/dev-549272e876/timeline-resize-decode 0
另查 b1f3293147ca5eb2c399612233b9c956e8ef6c70 agent/dev-549272e876/voice-draft-origin 3 desktop/pet,desktop/host.py
祖先 7cd43e26d1741286c34327aaf4c093e6710b794d agent/dev-549272e876/xieyue-ambiguous-public-defs 0
摘取 755e93d38b72a887986833ad14d6037156c273ec agent/dev-d6cfd14cdc/d01-dsh-explicit-end 3 desktop/assistant,desktop/host.py,packages/xk-agent
摘取 89af02952d291c862ab6c53c1bf1aadec946c2d5 agent/dev-d6cfd14cdc/d01-dsh-pending-snapshot 2 desktop/assistant,desktop/host.py
摘取 1e45607b9c4b49c5995eaf614d4188d5d6c386b3 agent/dev-d6cfd14cdc/d01-dsh-profile-file-fence 3 desktop/assistant,desktop/host.py
摘取 a744a7dd533176bc38e2e4c1aeca13f225687c04 agent/dev-d6cfd14cdc/d01-dsh-worker-recover 4 desktop/assistant,desktop/host.py,packages/xk-agent
摘取 5e4b6cf663b35df246afa03358e89334fd038a6b agent/dev-d6cfd14cdc/d02-dsh-files-no-quota-cleanup 3 packages/xk-agent
摘取 f2cb5ab44aac3e4eb816c0ab087f41a400af8dad agent/dev-d6cfd14cdc/d02-dsh-first-use-feedback 5 desktop/assistant,packages/xk-agent,desktop/host.py
另查 0f5861bd97268a42ed20dd20478bfee361c8e804 agent/dev-d6cfd14cdc/d02-native-session-api-setup 8 desktop/native,desktop/host.py
另查 aac02e94fd385f912d75855fb792e37d0c94db49 agent/dev-d6cfd14cdc/d02-review-image-ready 2 desktop/pet
摘取 d753882ae51c6d7628fc05dee1f1b1f921100d8a agent/dev-d6cfd14cdc/d06-confirmation-witness 4 desktop/control
摘取 557c94088ac06db23502f533aaa5923cf7f8add4 agent/dev-d6cfd14cdc/d07-empty-followup-feedback 3 desktop/voice
摘取 c817b7d6ae36af582dfc8a080923fd6d155d3382 agent/dev-d6cfd14cdc/d07-expire-partial-voice-cue 2 desktop/voice
摘取 6ab88403d3e6144eef7c6f3c6f121910d44b0db6 agent/dev-d6cfd14cdc/d08-monitor-stop-clock-floor 2 desktop/scheduler,desktop/test_monitor_status.py
另查 60b5778c73aed1719f9d302e5c1ce517e999f663 agent/dev-d6cfd14cdc/d08-monitor-stop-receipt-ui 4 desktop/pet,desktop/host.py,desktop/test_monitor_status.py
另查 a5dbae5bf1c1fb63ca5885dc275186622931b938 agent/dev-d6cfd14cdc/d08-resume-snapshot-time 3 desktop/observation_resume.py,desktop/test_observation_resume.py,docs
另查 9b326bdca6d5546fdfa8c66ef2eb89408eba18b8 agent/dev-d6cfd14cdc/d09-native-clarification-label 3 desktop/native,desktop/test_local_clarify_label.py
另查 b69e30153cbb72539c164aa2c5588a214dec1211 agent/dev-d6cfd14cdc/d09-native-visual-progress-label 3 desktop/native,desktop/test_visual_progress.py
摘取 27b6279ab5d4a0519a2fe06525f03c0b3c45aeb4 agent/dev-d6cfd14cdc/d09-recent-dialogue-view 3 desktop/assistant,desktop/host.py,desktop/test_recent_dialogue_review.py
摘取 ad5aa0f7ecb6f519420c007b948b5d42de81d6cb agent/dev-d6cfd14cdc/d11-explicit-node 4 desktop/assistant,desktop/host.py,packages/xk-agent
摘取 b714588f120b160bec25a4d343b3384104026f2e agent/dev-d6cfd14cdc/d11-host-ui-asset-preflight 2 desktop/host.py,desktop/native
另查 281e67871aac50a5fff791e518545b135dd9a7db agent/dev-d6cfd14cdc/d11-macos-native-candidate 6 desktop/distribution
另查 336ee7c882ebfc139ed0c65dfe0f99fb59f2d143 agent/dev-d6cfd14cdc/d11-macos-signed-payload-gate 6 desktop/distribution
摘取 96f60ccc36204c55a663554ccf0f9458c64b3620 agent/dev-d6cfd14cdc/d11-offline-cli-install-check 5 packages/xk-agent
摘取 f75cac21a2227923dc5e607c86959c91a8d238fd agent/dev-d6cfd14cdc/d11-qa-wheelhouse-check 4 scripts,desktop/native,desktop/voice
摘取 217b99c61e171ac766384c7a64e69098fc7bae8f agent/dev-d6cfd14cdc/d11-scope-native-smoke 4 desktop/native,desktop/smoke
另查 1d452a2edc3954e78c5a45d53074592f0e3888a0 agent/dev-d6cfd14cdc/d11-win11-config-beta 8 desktop/distribution
另查 1ad4abb2ba862d4d79ad5837ad0bfc828de780d2 agent/dev-d6cfd14cdc/d11-win11-offline-payload 4 desktop/distribution
另查 55c33e515668d5fff0c665d915f1c1446d666b6b agent/dev-d6cfd14cdc/d11-win11-pre-signing-installer 7 desktop/distribution
祖先 0e1ae5149e2a3d03e266ca6ebcf2d7eb783ec61d agent/dev-ea55197087/calculator-grammar-tests 0
另查 281dc85cb656ed621cc02f0e9a250b6aec776ef2 agent/dev-ea55197087/chromium-bin-optional 5 desktop/pet
另查 8279fda60db9a043a09c7562179d71554204f3c7 agent/dev-ea55197087/chromium-gate-docs 4 desktop/execution,CONTRIBUTING.md,desktop/smoke
另查 80ed7eb967d74b6b22303691032b2d7a128619f5 agent/dev-ea55197087/consent-split 2 desktop/grounding
另查 03d0b0c413ff87a1bab1b6387a236077724e3d42 agent/dev-ea55197087/decision-layer 4 desktop/grounding
另查 3a7bbda4bf2a8009585483a7730d62f5107e3295 agent/dev-ea55197087/fixture-invocations 3 "docs,scripts
另查 7dd959afeb89c212dcec7fbb405a8d380036271a agent/dev-ea55197087/flake-audit 2 desktop/pet
另查 9b786e3460b287adfefaccf86722d303fc4532f6 agent/dev-ea55197087/frame-keyframes 2 desktop/grounding
另查 7bb3ec58012cea68edc1294170660742630eef1f agent/dev-ea55197087/g01-revision-ledger 3 desktop/voice
另查 7aa401b8fecb843adb79d373dfed73247a7bb05a agent/dev-ea55197087/g02-pointer-span 3 desktop/grounding
另查 5c620672d059454fac2e1e922b6317fffed035af agent/dev-ea55197087/g04-x11-window-evidence 4 desktop/grounding
另查 23fea2a478afe0b30ce9e034413658933377361d agent/dev-ea55197087/g05-evidence-panel 5 desktop/pet
另查 5e7eff37ce15d25584503fd78bf88270394e8b2b agent/dev-ea55197087/g05-reason-display 5 desktop/pet,desktop/TIMELINE.md
另查 dcee76abdd3a33484f7c2e06f1acf97963bda51a agent/dev-ea55197087/g06-pointing-cases 5 desktop/grounding
另查 166153d7196be4aaeea7e896ccba70b66be55fe1 agent/dev-ea55197087/g07-session-boundary 8 desktop/voice,desktop/pet
另查 e43f4cc21aecf2748f30d0e1225e52d3996644c5 agent/dev-ea55197087/g08-stop-timing 6 desktop/pet,desktop/STOP-TIMING.md,desktop/execution
另查 3478f2c1514eaa9a2bc5365c5fcc931eba2b38b8 agent/dev-ea55197087/g09-decision-policy 4 desktop/grounding
另查 0e3d37b16db494477f0d26980a2106315480edaa agent/dev-ea55197087/g10-plan-gate 4 desktop/execution
祖先 d539d409554a470ab7d37415e76aa85495174704 agent/dev-ea55197087/g11-memory-edit 0
另查 12eda9782fd9935c46ef59a9492690d3dcea7231 agent/dev-ea55197087/g12-resume-ledger 4 desktop/assistant
祖先 81a7f4580342e2635808df797ccfec557992c4b5 agent/dev-ea55197087/issue-24 0
另查 04baa62ad4818a0f46d1a9b8723f5cef8c70d213 agent/dev-ea55197087/issue-25 2 desktop/voice
另查 34b03c5bd56f6b33c8d4917e0760e9ec4b69b44e agent/dev-ea55197087/issue-26 6 desktop/qa
祖先 dc9e783e9450d903887d949718ba2401dd88e279 agent/dev-ea55197087/issue-27 0
另查 3fd3740926109f9cab4571fc2633d3d1a59bcc1d agent/dev-ea55197087/js-checks 1 .github
祖先 710db802979061a2626ba811444516dbf52b65b2 agent/dev-ea55197087/official-home 0
另查 bd62b0abe3d6e2929a3914c476c498a06d5302ad agent/dev-ea55197087/official-home-flagship 0
另查 91393c69c310f175e51b4052b9f411df840c30cf agent/dev-ea55197087/one-command-tests 3 scripts,CONTRIBUTING.md
另查 c954a98d5279790a6cd396ef30e729f3332d903b agent/dev-ea55197087/orb-startup-plan 1 desktop/pet
另查 5e0015c4d4869e9537498c84eb0730801938bede agent/dev-ea55197087/pet-check-audit 1 desktop/pet
另查 a44b3b1d8180b699ceebd79d2d9d293d1f0621dd agent/dev-ea55197087/plan-gate 2 desktop/grounding
另查 b641fc0a2f26951b69d7b5f57074d2f3d6cb978d agent/dev-ea55197087/pr-go-checks 1 .github
另查 08fab9393810539b1b4b7ea78c36ccd8cea06d59 agent/dev-ea55197087/register-33 2 .github,TASKS.md
另查 d7ac4277d36518f599fe33831d2256b37a1485ea agent/dev-ea55197087/step-release 2 desktop/execution
另查 d53ac70f9c7dc1a4df4ef57c1635dccf24ebda7b agent/dev-ea55197087/timeline-first-paint 1 desktop/pet
另查 5c1bd718912efc934336409b59c6d70a5244243c agent/dev-ea55197087/timeline-flake-note 1 desktop/TIMELINE.md
祖先 ae2ded2c750d7c2c82ac2dd45f00edfbae198161 agent/dev-ea55197087/voice-last-command 0
另查 7c971e01747d362fcd05ecd3b87dd42fbdde3149 agent/docs-20261219 6 "docs,README.md
另查 d0af4dd42650353955cc93a2adf5f8f37b5129cb agent/grounding-cases/pointing-cases-reader 2 desktop/grounding
另查 2751176bbdc9278e66ad6718241f201259616d21 agent/grounding-cases/pointing-replay 4 desktop/grounding
另查 d7d69ade48b01eb79e8b1ce8ac3d97b802942bb0 agent/improve-20261219 17 desktop/pet,eval,desktop/qa
另查 b764fc393ed007736942463c809159caf8e069dc agent/pine-7b32/comparison-decisions 1 docs
另查 ddb3f9763060067c5045135ff9228943d6ad4e74 agent/pine-7b32/coverage-matrix 1 docs
另查 51e725d82f1682117c4085488e3516b6fdffbf4e agent/pine-7b32/first-demo-acceptance 1 desktop/qa
另查 94b3fc35f06b0b161caeac65bfc698876a4acca2 agent/pine-7b32/g01-compare 3 desktop/voice
另查 d4b93a9667d5ed838b8de9bbd19da1eb6f01c5cb agent/pine-7b32/g01-revisions 2 desktop/voice
另查 0a22684db1d4f6451bcf53edff452db5e1c27b86 agent/pine-7b32/g02-compare 3 desktop/grounding
另查 15902d9e441dc5701f9ae2fad5fd5ceb5d707fcc agent/pine-7b32/g02-speech-pointer 2 desktop/grounding
另查 b3672492e07cc5e8f508613192c1b79b5601ba1e agent/pine-7b32/g03-compare 3 desktop/grounding
另查 d569ee7ac24454f15601bbf2616b3f96341386e6 agent/pine-7b32/g03-send-gate 2 desktop/grounding
另查 0b894ba1c51e474040898bc89afac8d0a189df8c agent/pine-7b32/g04-window-identity 2 desktop/grounding
另查 cfb03ca1193a44066782280d508049d8aae4677a agent/pine-7b32/g07-preview-compare 4 desktop/voice
另查 8d89828ce687604eaf078155d510a9a69d380baf agent/pine-7b32/g07-repro 4 desktop/voice
另查 2a00b80c143c40f34eba2a21fecdf013f2fba3b1 agent/pine-7b32/g08-stale-control 4 desktop/voice,desktop/KEYBOARD-UNKNOWN-STATE.md,desktop/pet
另查 a50b6a5a5ad5e017ffbfc7b39b77168e09921dbf agent/pine-7b32/g08-stop-timing 2 desktop/STOP-TIMING.md,desktop/test_host_stop_timing.py
另查 7094eb4e4c7b4915a1972eab66c8b5c0b0ff79ce agent/pine-7b32/g09-policy-counts 3 desktop/grounding
另查 67d693ac33f4d6bb761d845449348abe281bc082 agent/pine-7b32/g10-attempts-ui 6 desktop/execution,desktop/pet,desktop/host.py
另查 a1d7cbdfa6758ebe03fb93e004597962878f22e3 agent/pine-7b32/g10-host-attempts 4 desktop/execution,desktop/host.py
另查 b00c338cb22dc98a5fa8c2e88abcbf18fce15ae9 agent/pine-7b32/g10-host-recovery 14 desktop/execution,desktop/pet,desktop/host.py
另查 3f12d08c0c008e59b0810731b7658c78aecc65eb agent/pine-7b32/g10-plan-stream 3 desktop/execution
另查 502684fd626208f7d29482686427cb9b5fbcccfe agent/pine-7b32/g10-readback-replan 3 desktop/execution
另查 e09e484a0437652d9dba0c255505a58588c29351 agent/pine-7b32/g10-recovery-entry 7 desktop/pet,desktop/execution
另查 c4f07f1a6ef6562568ba8e6c54f9c05ddd2a7a05 agent/pine-7b32/g10-submission-authority 2 desktop/execution
另查 d2c2ae9025efdb5bc36758e648be39f0d17f5f96 agent/pine-7b32/g10-submission-count 2 desktop/execution
另查 525efba6cd08667079eaafc948116bf1c3034d3f agent/pine-7b32/order-draft-readback 2 desktop/qa
另查 83db17a89b0230ad8cb9569ed317bbc04cf00d67 agent/pine-7b32/preview-chunk-budget 4 desktop/voice
另查 0f2e2db2f95481e157b73a3290bcc1471f2d5db6 agent/qa-20261219 3 desktop/qa,"docs
另查 fabcdf55e6908da6bfaec2e4aa3b6817fedfee29 agent/ux-20261219 9 docs,desktop/pet,"docs
另查 596b78cfbb65f63f04e86ee4eecf372f98e07bff assistant/reminder-boundary 1 desktop/assistant
祖先 74b4e6cedf67be0712478b27b264e10deefe8b6d claim/issue-24 0
另查 101875a490b93592c24fa61b97dcf286ad14d2d3 claim/issue-25 0
另查 b7bc1139ebe0ab51c1ffed23cf4f1b98e5ae3aa0 claim/issue-26 0
祖先 30ad2e3c836d3828bff0eb6087b935865ea091e1 claim/issue-27 0
祖先 d9143c4c468b24a3990b4d29f7b56da40fc664ba codex/autonomy-spec-o 0
祖先 3b9ae4cf67b2eb657de4ec128b60ed1e60e67c5a codex/core-baseline 0
祖先 5c042094734e00b802ca7ad630c7ee3a7a388b4f codex/core-roadmap 0
祖先 0c349caa539c477d451e2a9dee1acdc3590cd506 codex/dom-evidence 0
祖先 10416a611c8669168c1e10e74d346cda3a746432 codex/free-selection 0
祖先 4f3de9052e37f34db86fc293704e6504a6a2ef66 codex/integrate-g 0
祖先 895a988bc6d23dcd687e6ca3b630a1d99c4480ed codex/integrate-h 0
祖先 0eb08ae042b60020b49d5ee595e0cfc9ab70b231 codex/integrate-j 0
祖先 a02f14ef4bb3ce2ba7360146a9acdcc4014ebada codex/integrate-k 0
祖先 659ac01f2aeb1715c604257d6ccf58cb3e02a046 codex/integrate-l 0
祖先 c593636c58ccd49e3a2722d8540a40d622354e1b codex/m1-goals 0
祖先 de0330bc3876febe63eb917ebd97da5d0478aba6 codex/point-in-time 0
祖先 55307d5a5546b707e6a2f7e2d1440a6a1819ce05 codex/pointing-i 0
祖先 fa8dc8a3b4ecdbe030d9ee71a5b0a3b002e6e011 codex/realtime-timeline 0
另查 fc9d2b0bd88db5f8f1984ea8a9c0222a3be33aff codex/reminder-command-guards 12 desktop/assistant,desktop/execution,desktop/README.md
另查 0cbc33fa2ec98597f8d79114d499816261b5f427 codex/reminder-followup 8 desktop/assistant,desktop/pet,desktop/host.py
祖先 b08c44dbc208b64ab7c2e665c8d43fb2b2a2c10b codex/review-m1 0
祖先 8934596196d331f05756b91dce4b9bb0fbad7b1a codex/supervised-m 0
祖先 352126e1f323203b99ad8ee1ba260294990514e4 codex/team-flow 0
祖先 79141076b4bc630f93a2c38ea26ea5f01a58aadf codex/two-tracks-n 0
另查 c2530a4a422baae56979293aa89977cb57ad54d5 codex/voice-memory-guards 9 desktop/voice,desktop/assistant,desktop/pet
祖先 765af1ad016b0b67ddd1e06f1385ed0a97504bc4 codex/voice-partials 0
另查 02b056281e680abbae71391be8c23d778c9b3e5a codex/workflow-handoff-guards 8 desktop/execution,desktop/smoke
另查 565361632e6dee49b03a5ae6028fcd3c39693f5b desktop/error-copy-height 2 desktop/host.py,desktop/pet
另查 79d096696a45cad24e7e17368eb6c34b7c19482e desktop/error-next-step 1 desktop/host.py
另查 a444486aa73bad954833ee85e3c7c78f382a6634 desktop/first-run 5 desktop/pet
另查 8c7ac0407374e7bfe2b313f5eb2a953d693c6824 desktop/notice-hold 4 desktop/pet
另查 f0f50c48a3ef2fdab8fe7c0afea0db9affaa7e8b desktop/pet-split 2 desktop/pet
另查 8cfdb880afa85e99ba3c5ac47efbdb4c37493980 desktop/risky-resubmit 3 desktop/pet,desktop/host.py
另查 3b3b37e0bde712095052462cf64385d8f0ca4312 docs/error-copy 3 desktop/host.py,desktop/qa,docs
另查 f16fed3fe9a01f99335bbfa45d3c25a41eee7592 fix/voice-reject-faulted-passive-capture 3 desktop/voice
另查 bf169fcd0663962c2c83a3c2d76ff64c2a8825f5 grounding-pipeline 15 desktop/grounding,desktop/execution
祖先 9bc324d5389c01047d55b3a9bf0a4cfcce7a160e integration/dsh-pet 0
祖先 0430f24fe5916eed8333b757a71b7dce1f73322c integration/dsh-start 0
祖先 efd0f851c32d6f54c476ee3bdd0014336f018eb7 integration/dsh-vision 0
祖先 efd0f851c32d6f54c476ee3bdd0014336f018eb7 main 0
另查 c6555d586d893fa0784ae57bc71b4a59339b25ba next/blackhole-desktop 436 experiments,eval,milestones
另查 db3382a1edcd85d3fa82a9351f88acefdc6ff07f next/commercial-readiness 8 scripts,eval,README.md
另查 3a7beab65ef1b6340d5089f788f5f81340a4c3a2 next/compatibility-docs 5 "docs,docs
另查 5cfc7e3dc1c214e8798224a75df6a297ffd10c32 next/context-budget-hints 4 chat.go,chat_context_test.go,scripts
另查 bb40e45b26d8c7fa486ce5a2684cd510475ce16a next/cpu-acceleration 93 vendor,scripts,eval
另查 1901545faea5999afa274e5bde859d62c76e4cde next/document-generation-screen 14 eval,scripts,"docs
另查 dd52fce4295692e6198a5c1e133351923a1be1d2 next/document-quality 15 eval,experiments,scripts
祖先 174d51c83860535fd18aadf934751f3466116e18 next/evidence-lookup 0
另查 7432fa2b2d2e1a97557c28459df383c597d7a00c next/finder-linux-engine-proof 46 experiments,"docs,scripts
另查 e6dea1bcf812509147137ccefd9eef75b226b17d next/institution-engine-exit-linux 61 experiments,scripts,"docs
另查 486fcb9b8f8c4518048e303f2019b6c442dcb682 next/institution-offline 25 "docs,scripts,web
另查 929ed9face41b9b92b9cfd873b6b8f037b6f31b2 next/institution-readonly-linux 59 experiments,scripts,"docs
另查 2516c9c7e16900d3ee5a3b4a2422fe1da35ecd83 next/institution-trial-candidate 56 experiments,scripts,"docs
另查 9a15aeb997e8da8b7b5af287d00b5fcd32f23b6c next/local-dictation 45 eval,web,"docs
另查 4e72594695948bfbfd0b6629e0422826ffa2c4f6 next/local-evidence-context 30 "docs,scripts,web
另查 465a3ba41551a5c3b3caea06dfe8421145e4174d next/macos-desktop-contract 32 experiments,"docs,scripts
另查 ce54a81aaafe7057691a479b2298d3adb33c45b1 next/macos-finder-integration 45 experiments,"docs,scripts
另查 56163df9cd19db69aa69193409b23fcc8d52c6ba next/macos-finder-native-retest 45 experiments,"docs,scripts
另查 235796a7c9a45fd527937bed82c83ecd98071e38 next/macos-real-package-smoke 47 experiments,"docs,scripts
另查 0afbfaee03005aa88e4bc8d622f9c765dc423d8e next/model-free-packaging 13 scripts,web,chat.go
另查 0c28ee62062c9fb1edfd8afa46957e8a63aaf85b next/offline-history-choice 9 web,scripts,chat.go
另查 7d092fd46c72d7c46e8adf30f6fe9657e987c992 next/offline-inspect 7 "docs,.github,inspect_offline.go
另查 d3ecc9daf81c9cea53b6a1860147e032a342b8ca next/offline-length 4 scripts,chat.go,chat_length_test.go
祖先 28cc36bad699d863c346a1fef18dcb0fc6ad1942 next/portable-regression 0
另查 580d87601d58f194baffe42e828ea1ff96a71394 next/postsign-evidence 11 experiments,scripts,eval
另查 c691be7b40b7faedffed609038848bc5c222f370 next/preview-accuracy-docs 4 "docs,README.md
另查 13f8819c0a2cabf3d6af008718880c51a7646a38 next/preview3-candidate 3 scripts,.github
祖先 9d6618fc2a1c18a6f6b0fa7f58913b6f340edb49 next/release-provenance 0
另查 9fe64cf43a5166dabd535b02f237c94d22bb4ccf next/standalone-evidence 8 extras,"extras
另查 fa614c461d086f1654e9872ffc73e0b655b6dd4d next/standalone-evidence-context 8 extras,"extras
另查 c8bc86335e0a2bb20d897ad3e4c1f9a671f9884b next/startup-diagnostics 17 "docs,web,scripts
祖先 949d060ddb4c21fdf9bb8eacd2c901760d05a881 next/stream-preview 0
另查 f9413754a23462ad2bd6d01a1d9b54967beb9f14 next/usb-low-load 5 scripts,.github,"docs
另查 6cca85a62c7b7b35d314d41772983c222e9e7fac next/v03-desktop-agent 268 experiments,eval,milestones
另查 86f67b82f401a294b6b73eed2c893aefa7739bf0 next/verify-bundled-model 16 "docs,scripts,web
另查 8e6e9828296fa287b3b8c878cb54cf5664bde2b0 next/visual-refresh 20 desktop/pet,desktop/distribution,desktop/assistant
另查 3507d1067c68b9c84c1ece47e7e93bf7028fe7b7 next/volunteer-desktop 13 desktop/distribution,desktop/pet,desktop/assistant
另查 b02d31b740862338c85fac793b9ca52af5276e3f next/windows-regular-launcher 58 experiments,scripts,"docs
另查 3dc0ef69200692a2c551f9fc2b1a88fe9a9f8682 qa/desktop-native-qualification 107 desktop/qa,desktop/smoke,desktop/voice
另查 20b709ec9eb873d79b50b8166d39e1ef016c5a74 qa/merge-readiness 1 scripts
另查 a8c2a507fc8bc72bc504a04f7e906c70e5fe79ae qa/obsidian-glass 115 desktop/qa,desktop/pet,desktop/smoke
另查 ad1bf99bbe103dbf7071cb021e5499b331b64ff8 qa/pointing-coverage 2 desktop/qa,docs
另查 f728c7954b3835b17854f38e6842a75666ab6fc8 release/engine-ready-edge 6 "docs,scripts,core_test.go
另查 ffac8642bb47be3bc55c19eefa02fead870fd01a release/engine-ready-push 4 core_test.go,"docs,main.go
另查 7f2e3408e8a4b098fdc6c98a15c2d60c195da984 release/engine-wait-progress 4 core_test.go,"docs,main.go
另查 1ff059ddec4050ad33ae83e56c5cea8ea65b759d release/first-run-failures 3 "docs,main.go,scripts
另查 e1dccc2c258df16d28cffa39cd824bd67bcc3756 release/gate-fault-injection 10 scripts,"docs
另查 9a4b33eca172b5bec797332f21c157aa6073a213 release/inspect-offline-smoke 3 scripts,"docs
另查 2a5ef707817bf339131db974e554341eed41be31 release/launcher-exec-check 2 scripts
另查 6b6f36705345220c70c0e34a90726b07bb5ce597 release/message-language 5 scripts,"docs,main.go
另查 b773a08c6fd3abf50b9def43bbef7030b752ce10 release/startup-latency 2 "docs,scripts
另查 bd673a1940bde243da6ef9c15242dde8789f43a2 release/upgrade-proposal 1 "docs
另查 43c5a663a3788ccf002b311d6ecd540f671646ca release/win-launcher-static 6 scripts,"docs,main.go
另查 7d8f44f482e1f7bed12c287d8d89681679795f95 review/approved-glass-desktop 31 desktop/pet,desktop/host.py,desktop/native
另查 5350284ef2e3bfed3974f45ef692daee16cefa21 review/collab-memory-command-guards 2 desktop/assistant
另查 f3548a71124ab20b647532ccb1a114f48e1a74ae review/collab-orb-test-timing 1 desktop/pet
另查 237d2f5bc90935a9f2f32d25dbc99c50a98ba6e7 review/collab-questions-do-not-delete 2 desktop/assistant
另查 f9890ce5bfd84b9375d2b9805e9c2987f076fe26 review/collab-reminder-guards 3 desktop/assistant
另查 3e555c929c4ce86ec93e6deba680bd2e6f36c5de review/collab-touch-targets 1 desktop/pet
另查 89c820a18339937fc15362055057bd0d0ff40afc review/collab-ultra-narrow-settings 2 desktop/pet
另查 bdebd6c232f759cd5cb3b1833361d0f316dedbe8 review/collab-voice-followup-reset 2 desktop/voice
另查 90f3ff3698d03bb8fadb92a6a7de65de5e25400e review/collab-voice-release-state 4 desktop/voice,desktop/host.py,desktop/pet
另查 b0006db462364772023bf0f7252d974baebb54a9 review/collab-workflow-receipts 2 desktop/execution
祖先 737f89d35c69b0fcc98164ca5f9809cded236b50 review/desktop-main-candidate 0
另查 0e7f8313c0fd6fcb5084f029a99b43632ab40735 review/desktop-qa-evidence-boundaries 1 desktop/qa
另查 1a0a501c63816f794d6ab0ed6e7dfac1847c911a review/dictation-fixture-release-after-edit 2 desktop/pet
另查 86411b68fee430eaafb41901cf7b410aaeb91348 review/linux-readonly-atlas-qa 3 desktop/qa
另查 3f55c8226de6bb52ed31a5c4875f4770575ba47d review/mic-disconnect-neutral 2 desktop/pet
另查 19419ea0f00d56b0bbb2b15f6130124e8c49e75e review/passive-followup-cue 3 desktop/voice,desktop/pet
另查 1cddfcff2553335573280b760df69b203e6bd3a5 review/passive-voice-draft-handoff 3 desktop/voice,desktop/host.py
另查 f6b442cef6e6cbed726e6743448f3d6d55be3505 review/passive-voice-stop-scope 4 desktop/voice,desktop/host.py
另查 5a9831e4a4c69375ec1247ca15e4c84d5ca4b783 review/passive-voice-visible-feedback 2 desktop/pet
另查 4a213f077e672a4d3057752a9832c8fb170a89ed review/voice-capture-direction 8 desktop/pet,desktop/voice,desktop/host.py
另查 884b1f03c83ba2eb1d53fe302c74a1a543c53d33 review/voice-state-refresh 2 desktop/pet
另查 0cc8b639216da9100a32edbbe8d62f665f67da17 review/xieyue-static-source-only 3 desktop/assistant
另查 08a46f7c981cef47965c9d7df273667f7bc76827 security/sec-9a41/authz-bypass-audit 8 desktop/execution,desktop/assistant,desktop/grounding
祖先 026eaa5030a9313ec827ab348fa284a9194364c3 security/sec-9a41/loopback-authz 0
祖先 68db6c76a00aa70426a5d383176bed03846cc5c1 trae/agent-2032862a508688c9 0
祖先 5098c1dcd797168ecbe4d27cdfd3586b2a1062a6 trae/agent-34192d099b298d1b 0
祖先 e56d874600a183a81d4884b2e1f1d7ddb839284d trae/agent-6d313f090d71c4f6 0
祖先 e56d874600a183a81d4884b2e1f1d7ddb839284d trae/agent-82556793fb04fa53 0
另查 869001495b4c8ef184a5b6dcc4024bc32cd2393b trae/agent-Dcv9bC 6 desktop/grounding,site
另查 e262c35e968c398a3179ef99118248b435fd4eb4 trae/agent-HZqYda 2 ".uploads,README.md
祖先 e56d874600a183a81d4884b2e1f1d7ddb839284d trae/agent-b74e206bbfb9810c 0
另查 cee5127525bf40b715dac50716ab622a772a6a93 trae/desktop-assistant-review 11 desktop/voice,desktop/assistant,desktop/README.md
另查 90c7fdc2ef47cd63d33d68a7de469744093ad5d3 ux/consent-flow 8 ux
另查 f64130a6485057e85e2d9d1636c74d16ae752ce2 ux/failure-recovery 13 ux
另查 d7c6ad2aba3af03ebb6a7700eef88f9b7db9fa28 ux/first-run 6 ux
另查 2ed953a15b85c3595acd67ae7c6e7362df09ee05 ux/g04-identity 4 ux
另查 21f6d82e7e91eabaf95404f8c55a98ef35e096d7 ux/g04-partial 4 ux
另查 39686b113bb995293e4988188fb4ae291cc904b1 ux/g07-presence 4 ux
另查 45b15a4287031753ceda12e6d98517785edea28d ux/g08-restart-recovery 4 desktop/recovery,ux
另查 a6e91b91d30fc9777f109d352399828b4b4a2bb8 ux/g09-confidence 5 ux
另查 e76c4533fa7ec0320e85f408386f066d117ff221 ux/g11-projects 2 ux
另查 9b6c74f0fb73854da3db0f83c6735ffa35dd6304 ux/g12-memory 2 ux
另查 3a4e7dcb5ad2f67f85bf07c5f4a4e2d078ef188d ux/g13-bundle-adapter 2 desktop/assistant
另查 970f5cae630b364d6a753eb9e95e7e4f82fbb55f ux/g13-version-evidence 12 ux
另查 07d047c7e425f83b6a24c36ea867a6a410c95a6b ux/session-interrupted 3 web
另查 80691dfe8250f7865ee9c371ab00ac874f6996f0 ux/session-restore 1 web
另查 7aee48c84bea75a6bb95ada16da27f1d6ca5335e ux/stop-generation 5 web,"docs,scripts
另查 8cc111c3bf8997e664999ea8200b12554e82593f ux/wait-progress 6 web,"docs,scripts
祖先 634a1d62f25f11db9a534d33e96f113cdd1f3824 voice/mic-clock-domain 0
另查 7f76c7be5c0b74be07e992399842d9c2e681cc56 voice/notice-collision 2 desktop/pet
另查 f29c9a85d2c58c973c38b3e14243fe3fe906d35d voice/preview-race 5 desktop/voice
另查 62ceb33d0b73fe976ce83593053cb56eacdd638e voice/session-limit-hint 5 desktop/pet,desktop/voice
```
