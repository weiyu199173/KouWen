# 将已接纳普通长句任务与麦源生命周期分离

独立候选 `f1dd9c894567dd0e9c357c736006b584e54ed6a2`/tree 62f20ba03f500097cebf5889f7b7825944d3ee17（本机同树 42ef970988225fd610ab19ffeb994eb82a93b769），base 实际长档498174d9603a1eb7de273336dcd73fc8de19df0b/tree2d482ce87427bd90835db35b084aeefd225e83dd。保持实际用户已确认的旧候选不变。

真人498174d此次仅聚合：两次ASR实际成功、同源1 onset/1 segment/50quiet、完整交原Host1，末声9994→硬封11504ms；DSH实际Messages0、Host accept21497→failed26266约4.77秒；原实际source正常到期60s晚于该失败。本独立片不解释该次真实DSH失败，A/B另查真实SDK/协议。

原旧实现两条软件期限退役：精确同根已原Host接纳、真正owned TLS模型请求已等待回应，仅注入原source clock或原Host request_until跨界，均实际known release、approval revoke、没有采纳模型结果。原复现未改生产，本机单测试提交29cdaf52098a31ef621739d334f552a5205fb224/tree2c3445ce60e82368fee1de25319216c6617f1c67，2/2 1.318s。注入相对测试时钟不是实际墙钟60秒或测得模型费用。

改动仅新真实形状long direct：原实际OfficialASR唯一完整已领回执、精确 source/grant/owner、原Host实际委托与自然语言reserve的task/revision/LocalReply/ticket成功；在原Host短锁内形成同一事实，原reader实际关闭麦克风，原DSH ask worker在Host/voice锁外最多3秒等实际close回执。unknown/超时/原真正故障/撤权均不派发；正常已知close清原ASR key/PCM，音频权失效，无更多读取/ASR。已接纳相同任务只能沿原DSH唯一cap/原本机Event/原Host身份与原批绝对150s新鲜门等待，原止与老语音请求不可复活。正常源deadline与任务deadline分离，不能通过局部末稿或未接纳任务取得新权限。显式Stop/关麦撤权及原批到期旧回执均拒；原短档、其他语音与真实控制/屏幕权限不变。已真实终结的文字回执不因语音收尾而改写为停止。实际UI确认已关麦仍显示原任务处理中，原Stop可用，不自动重新开麦。源正常close诊断为normal_release/complete_released及原source elapsed，不对用户声源/物理ADC推断。

## 实际受控验证

- `python3 -B -m unittest desktop.qa.test_native_ordinary_task_handoff -v` 最终新8；包含旧两期限注入原意图转绿、真实unknown driver close 0 model且保未证进程槽、已知关闭后的原明确mute/Stop与总批150s拒晚回复、held actual driver.close期间明确mute即时拒、原capture期限在held normal close越界后仍仅actual known close→同根1模型请求。真实原Host/Capture，合成PortAudio、合成native-shaped approval/key，固定官方两个HTTPS符号只接自有127 TLS，对DSH进程交换为原fixture。真实硬件、API、用户录音/Key、实际SDK子进程均0。
- 首新6/6 3.802s；随后29/30，旧long integration仍要求normal close后读完新增合成PCM，真实源已关闭所以该旧断言证实不适用；明确改为原source join/known close，随后新帧0读取，不降低原唯一task和2ASR断言。
- 最终实际联合32/32 14.587s `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_native_ordinary_task_handoff desktop.qa.test_native_ordinary_long_source desktop.qa.test_native_ordinary_direct_official.DirectOfficialGate desktop.qa.test_native_ordinary_direct_audio.NativeDirectAudio desktop.qa.test_native_ordinary_retirement desktop.qa.test_native_ordinary_cloud_pipeline desktop.qa.test_native_ordinary_cloud_launcher -q`，新8在其内，不重复累计。
- 原DOM两模块88/88 1.038s incl新known release待任务、旧3个direct，`node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs`。实际GUI仍未验。
- 独立代码/实机整合须另审；未接入当前实际用户启动或真实API，不作为首次实际SDK无Messages的修复声明。
