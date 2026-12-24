# 原小黑洞待命／聆听视觉独审（2026-12-25 UTC+08）

最终候选 `784fee531d1521763c00351757ac3ac81eba4790` / tree `31bf5db4595b1690e9f12f549ec72af1a1fac1a2`，精确父 `52156d119703660b98eec088ccdc89fb5ce946ca`；实测 immutable 本地 C 提交 `b054404cf8439cb016e0d06cd5649331e55bbbf3`，相同 tree，独立 git archive，不改 C 源。逐一核对受测 pet.js f25a8093359757a06e1e513d490f4136dfcf43c2、原 split DOM test d2986d141d1fffa776a5577963c28f48b0033d8f、layered-orb e26f293b79372edcc227c94af44da854dc84aa86、black-hole a43e9a4f73415e382531eda7bc72b462e6b42fc1、interaction css ce79a8013de1af04f2dabc033ae1eb940589bb42、visual-refresh a997c9a94fb26b244dad8589292f85539b405039、独立绘制脚本 7c740ccae561992527d243fd4cfb93f8d553d951。C 已回读公网相同八 blob；A 独审只加本档与真原 Host 受控集成测试。

## 实际结果

- 定向 C 新 7 项 + 原 A 模型额度详情 4 项: **11/11, 1615.804ms**, 0 fail/cancel/skip。原 19 层本体 renderer 软件绘制，在同一 idle phase 的真实 standby/listening 投影产生不同 alpha、宽度与周期；reduced motion 静态差别且无动画循环。原真 acting/thinking task pose 优先、不假造接管。CSS 局部调整实际字幕 16px 与有限换行；字幕不抢原 native hit 区，仍一个原 voice card、最多原三任务泡。错误 source、到期、关麦、未证释放、未知 Stop、断连忘记状态变暗；确认 Stop 同次本机声源待命低亮。原详情模型配置/已接纳/已验计数仍只在当前详情，不跨旧根、不假零、不在气泡。
- **独立 2/2, 1.270s, 0 skip**：真实原 `prepare_natural_session` + 原 `ContinuousSpeechSource/Capture` + 44.1k 有序帧脚本 PortAudio、替身本地 ASR/KWS（没有加载权重），使用真正原 Host/SQLite 确切任务。原声源自身诊断，无手构 awake/status。实际待命→唤醒→下一完整本地末稿→原同根 working→确认 Stop / 未知 Stop，原 Host 快照直接内存重放原 DOM；每例拦截所有 socket/HTTPS、假凭据、不启动 Node SDK worker、0 model和Search wire。覆盖本人实际交互源语义：
  - 确认 Stop：原状态 `done / voice wake / continuous stopped`，声源 awake=false、listening=true，原新 standby 低亮、字幕消失。一次源开关 1/1，仅最终关闭，不在 Stop 时关闭。
  - 未知 Stop：原 Host 实际共享 revoke 返回 false，error、声源关闭且监听退，原 renderer 暗、不称已停止成功；一次开关 1/1。已接受旧委托无 late reply。
  - 两例均真实本机等待 task thinking 保护任务 pose、仍原口述文字且放大、短 chip 任务进行中；详情显示同次已接纳 1/3、尝试 0/6，不放到泡、结束移除详情。由实际 awake 快照注入错 receiver/过期负例立即暗，再实际快照恢复；所有 DOM 只读/开详情/关闭/忘记不发指令，0 DOM POST。
- 此处确认 C 初版仅 `status=standby` 表示低亮的静审缺口在最终新增 exact `stopped` 分支已由真实原 Host 正反结果覆盖。非 `stop_unconfirmed`，没有放宽实际源或授予控制。未发现本轮独审软件红，不修改生产。

## 复现

```sh
node --test --test-name-pattern='voice attention|confirmed natural task Stop|actual layered renderer|reduced motion still|caption CSS|natural usage shows|natural detail never|current natural budget|natural fixture and disabled Search' desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_voice_attention_visual.cjs
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v desktop.qa.test_natural_attention_visual_owner_independent
```

边界：C 整体 107/107 与 A 11 定向 + 2 实际原源受控集成是不同证据，不简单相加。此次无真实 API、用户设备、原生 GUI/屏幕、真正声学权重、实际显示器像素/帧率测量、真实接管或操控；软件材料和原 DOM 通过不等于本人实机视觉验收。下一步仅本人同意下原生无 API 看感，单次明确启麦、安静待命、喊名、聆听、讲短句/字幕大、安静回待命或关闭；无需做模型/输入或另批准的真实 DSH 任务。不伪亮 V5，不更换真实 API 候选、次数或授权。