# 首次真实普通云ASR暂稿成功、末段未完成：原源退役诊断（2026-12-25）

本人实际试验使用冻结f523e4392ca48fca3ecec0c5b888fa56f7ca3edd/treebd909b5df021e66a2f817fccfa369b7902bfb900。主控04:20启动及新scope确认；04:22本人反馈仅点一次麦、“一直显示本次已结束”、话还没说完。实际 exit2：source_opened/proof_bound/asr_created/joined/release/worker group/worker exit均真；真实DeepSeek ASR 1 attempt/1 validated/34帧/逐次计量秒2/HTTP200，实际只收到一次前缀，complete_handed=False/audio_worker_failure=audio_scope_retired，ASR failureReason null；0原Host受理/0原DSH/0 Search/0屏输入。**真实云ASR一次已通过，但不是完整一句、未进入DSH、绝非2.2或真实任务成功。** 原话不采集/不恢复；用户不记得话长，点麦/首prefix时刻、尾静音/第二起声/物理音量均未观察，不能从聚合倒推出真实根因。本机实际报告另见主线记录，不回写旧真候选。

## 同聚合可复现的两条真实软件路径（owned TLS）

原定早期诊断短scope MAX245×30ms=7.35s（含前后支持/内部停顿）、0.9s真实静音硬端点、30s录音；只一完整和可选34帧累积暂稿。A/C实际用原Capture/FIR/VAD+原worker+owned127 TLS保前缀回执后：
1. 同句继续响帧使原 retained >245 → `too_long` → 已发布前缀lane退役 `incomplete_after_prefix`，1 onset/0 segments/final没有发布。
2. 真实尾静音30帧已封原final，但末稿尚未被消费即有新起声 → 原lane退役 `new_onset_after_final`，2 onsets/1 segment/final已发布未领取。
二者都真实本机软件复现 **1 ASR attempt/1 validated/34帧/2逐次进整秒/HTTP200, complete_handed=False, failure=audio_scope_retired, 0 Host/0 DSH, known release**。非真人声音/原因，另有实际超时、driver失败、撤回等可能；旧反馈没有证明是哪一条。不伪造原音或本次任务。

## 精确诊断-only冻结

公开 **6d70b97a138a497626b8095613605352223c4615/tree a20fcfe088479df7fddcdb8a97d81771f06307e7**，parent f523 实际候选，本机a7a9cb69b38663ca1f873f7c2c565e8545f70a3c同tree。8路径：
- desktop/voice/continuous.py `0a6c551ebd51edd7b77c5d6ca3d181efa23ba7f5`
- desktop/voice/ordinary_direct_source.py `b7b64ed9577f2677705d86db7b97d51910ec6d33`
- desktop/qa/test_native_ordinary_retirement.py `6f225d4b433dcdd0b6a87f31382dc94a6ed07159`
- desktop/qa/native_ordinary_cloud_dsh.py `13936fafaaedf59633825c56554110f9255807ef`
- desktop/qa/test_native_ordinary_cloud_launcher.py `f68908943f77159fce059d7d78de373366a42e99`
- desktop/qa/test_native_ordinary_cloud_pipeline.py `6d571b4df074f4a365f2dd620e1c1fd60b418021`
- desktop/pet/web/pet.js `0a73663788582a4c167d520070b32418538620c0`
- desktop/pet/tests/test_pet_split.cjs `d26e15b6aee40d6431c05c654a9ba1ca818a2753`

C独立source/UI固定首lane原因及prefix/final实际published/taken，sourceElapsedMs源start到首次stop相对值、原有效/响/静帧、onsets/segments、incomplete/retireReason/frame/captureFailureKind/readerStage白名单。A worker在失败处先instant local veto，再保首source观察（随后full revoke/withdraw；ordinaryCaptureBound false是此时观察，不等于曾未绑定）与waiting_after_prefix等固定阶段，以及 worker start→proof/prefix取/返回/临时caption/final取/返回/host handoff/接受/失败/退出相对毫秒，未观察字段null，不是物理采样/说话时长。最终source独立只读摘要；不包含任何原音/转写/原目标/Key/设备ID/绝对时间或原始异常。UI仅真实已记录too_long/new onset/expiry/capture等提示，未知不猜，区分未形成完整语段、尚未交模型、已交未回复，与真正已答复证据；不把“本次已结束”冒称完成。

实际 A/C 组合9/9 1.641s（两同聚合真实软件反例在source/UI外还检查worker首原因、相对顺序和final_taken/host_handoff null，原正常句实际ownedTLS source→Host对照仍过），实际 DOM直开2/2 .252s；C独立source定向/旧direct10/10、原DOM86/86；B独立C两实际反例2/2 1.336s+UI2/2 .262s，A最终新增白名单+原两实际增强反例3/3 1.226s（数字127连接，0外部），不重复累计。无需真SDK/GUI/Key/API。复验：
```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_native_ordinary_cloud_launcher desktop.qa.test_native_ordinary_cloud_pipeline desktop.qa.test_native_ordinary_retirement -q
node --test --test-name-pattern='direct ordinary' desktop/pet/tests/test_pet_split.cjs
```

本片仅诊断和原终态投影：保原7.35s/0.9s/30s、ASR≤原scope额度、Dsh cap、不改变真实/默认许可、不启新服务/后续麦。不再让用户盲重复旧测试：用户已明确普通应自然完整说话、自动结句、不手工发送，独立新长句profile（20s/1.5s、单完整+可选34帧前缀≤22逐次进整秒、60s独立新开麦上限、150s窗口）及产品正确录音/已受理任务生命周期分离另片、以后仍须独立明确真数据及费用授权，本次短scope不默默扩大。
