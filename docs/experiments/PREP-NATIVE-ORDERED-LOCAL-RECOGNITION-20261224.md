# 普通本地连续语音识别 · 原宠独立候选（2026-12-24）

基线已合入 main 6c1f93947d817d55052e7b24f129b244729f935f（严格持续语音原Host与实时声源合成回环，不是正式操控）。此前本人实际两轮带时间听写，真实默认44100Hz的录音未通过原timed arm、无稿、已释放、0模型/屏幕/输入；扩审44.1数学后的实际设备仍拒，不猜硬件坏，不重复单次取稿，也不降低真实控制路径。

负责人同意两路**显式分离**：普通本地文字识别/聊天可使用独占合法Capture的已接收callback顺序和实际完整帧，严格检查格式/count/status/queue/顺序/FIR/单读者/起始真实静音、无缺帧假静音，任何失败正确撤；该证据不是物理ADC、物理无线丢包完整性、跨画面时间或定位证据。真实控制/指词/输入仍要求独立严格timed + ClockMap/ScopeAccess/新画面核验，不自动从已拒操控切入有序聊天。C最终 7573be61e2d2ca4135ebf4b5cc7996a5bca3f266 / tree5705a22b9887c4a8e390da71183e3bad0e57ae41，111/111；低层mode选择先于争用拒，不能同Capture失败后换模式；预token撤回保留。此候选基于它的实际序号源，另外核验实际同scope而非首帧自证。

## 真实本地预览入口（独立、未真实启动）

原桌宠原Host，明确“本地连续语音识别/待命验证”，不是AI答复或电脑操控。无Key、模型、DSH、屏幕/输入、真实工具或正文记录。只允许原两声控命令voice_capture/attention，同一私有认证HTTP，其他普通/特例历史、提醒、预览、scope、旧任务、外部等均拒；原普通CLI不变。默认关闭麦克风；预览一次本人开启，真实本地KWS若已有经核验固定资源用它，缺资源明确点球一次备用注意力，不人工制造WakeDecision或ASR-only模拟唤醒。之后连续说2句短话，每句完整结尾约0.9秒实静音，只显示实际末稿，不逐句领取、确认或Send，不保存。单一Capture最多30秒（现有非监督上限、不是最终产品待命时间），前置准备180秒；显式关麦、失联、到期撤源。每次新起声/源失效即清旧暂态字幕；退出报告只有计数/固定枚举，无本人转写/原音/Key或数据路径。实际本人此**新入口**尚未验，不自动唤醒或开启录音。

Linux 使用已准备并校验的公共ASR/PortAudio缓存（无模型密钥）：

~~~sh
assets="$HOME/.cache/kouwen-qa-voice"
PYTHONPATH="$assets/python:$PWD" LD_LIBRARY_PATH="$assets/native/usr/lib/x86_64-linux-gnu"   python3 -B -m desktop.qa.native_continuous_local_recognition --model-dir "$assets/model" --check-assets
# 本人同意并亲自开启后，仅本地预览，绝不输入Key：
PYTHONPATH="$assets/python:$PWD" LD_LIBRARY_PATH="$assets/native/usr/lib/x86_64-linux-gnu"   python3 -B -m desktop.qa.native_continuous_local_recognition --model-dir "$assets/model" --local-preview
~~~

若真实已固定本机KWS资源可明确添加 --wake-model-dir（必须实际校验，失败拒而非假唤醒）。无此模型时先点球展开、本人点一次麦、待原宠显示本机待命，再点球一次备用注意力，等约一秒安静，然后说两句短话，中间真正安静，看到各本机字幕即可。可关麦退出；不发图、不动实际电脑、不调用任何模型API。原原生菜单与renderer失败/退出撤源；独立短时tmpfs profile，退出清理。

## 实证和下一步

云端实际入口Factory + 原Host/实际本机认证HTTP + 原C Capture（脚本44100、clock=0/ADC缺失）同源真实公开0.wav锁ASR两次，逐字相同于真实16k公开转写；此前非唤醒段未递交/无字幕，备用注意力只一次；两个自然末稿无模型/取稿/Send。实际source ordinal+scope、numeric伪时钟/错scope/跨模式拒；原HTTP早拒其他route，关闭实际fake driver只close1、字幕清、不会重开。虚构profile SQLite逐行dump无转写，真实API/Key/图片/输入0。A2/2；原UI专属本地字幕与其他旧交互32/32；受影响原严格与有序连续源、原Capture/听写、实际锁SDK原Host及native overlay回归92/92、原UI66/66（不同集合不相加）；真实CLI --check-assets校验成功，KWS absent明确false、窗麦模型输入0。真实设备及原生用户观感B尚未验。下一独立B原worker+本机HTTP/原JS复核后才由本人决定实际试；绝不用公开样音冒称真人。实际模型聊天后续另按本人批准接收方/范围/费用，不能由本次识别许可推出。序号证据不得进入控制/视觉Scope。

07:07/07:12正式目标另为真实获准操控全任务保持唤醒/屏缘与顶部黑洞提示、顶部左临时静音/恢复（保留任务/高亮、旧源实际释放后新源）右Stop、球面板彻底关闭；必要时独立固定角落小状态条（任务结束仍静音或确需提醒，正常待机隐藏、点恢复同授权不自动开麦）。本无模型识别预览没有实际操作、高亮或临时静音任务，这些功能属于后续原Host真实任务生命周期接线，不凭演示冒充完成。保留原CORE与七阶段验收，不合并未经复核代码；回退回main，不改系统/用户配置、消息或任何真实外部状态。
