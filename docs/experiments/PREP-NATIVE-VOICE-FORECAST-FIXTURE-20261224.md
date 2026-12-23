# 历史限定合成验收：同一声源、DSH真实工具、日预报改口

**07:53 本人澄清：叩问须真正通过 DSH 理解、规划并调用已授权能力，临时改变查询类型也可工作；不可把固定天气目标当产品业务或以专用对话脚本代替 Agent。** 因此本独立分支只保存此前固定复合测试的工程证据，绝不成为正式原生入口。下一候选使用官方 DSH 通用公开只读 Search 工具、自然完整语句及动态参数、同一Host/SDK/任务身份，无手写天气意图白名单，无通用网络/电脑执行权限。

## 实际合成纵切

从独立同源唤醒候选 1a8716b（真实官方本地ASR/KWS；本机受控弱attention、无同句命令）出发。只在 fake key /127 本机隔离天气工具profile下，锁版官方 DSH ctx.tools.register/defineTool 的 weather_lookup 精确两对参数：北京三天后、上海明天；实际数据日期冻结在合成北京时间2026-12-24，分别2026-12-27和2026-12-25。Python独立格点日预报严格校验 helper [b9fbe32](https://github.com/weiyu199173/KouWen/commit/b9fbe32e310dcedcc4792e43a1b21f511000868b) 原样3文件。此fixture不是真实气象站监测或当前预报。实际真实接口/费用尚未取得本轮许可；本fixture不能启用真key、真实预测接口、图像、设备输入或任意URL。

- 原Host、原ContinuousSpeechSource、原Capture 44.1k 合成PortAudio（无ADC，有序PCM，仅文字）、真实锁LocalKWS/ASR、三份固定纯合成公开TTS夹具（唤醒 e81712…、北京 c871fd…、上海 ad8fcf…；不是本人声音，不把样音上传仓库）。一次开麦，第一次真实模型目标唤醒→同source无任务idle→第二次真实目标醒来，之后两完整自然语句经真实本地ASR。KWS错拼只作独立注意力，不采用弱同句suffix。
- 原 DSH 主 SDK 工具链实际 4 个本机 Messages（1024/off/只有weather_lookup）；真实SDK两次tool_use→各一实际本机weather接收→实际tool_result→末回执。独立本机provider返回的是虚构天气；A工具已经返回但实际模型末回执保持在途，真实安静>6秒仍醒并未误终止任务。A/B 模型替身决定工具参数，不证明真实模型理解。改口令原taskID同一，revision+1；B核对后只展示其独立规范化源事实 2026-12-25上海8–12°C、WMO3；不展示模型故意编造999°C。旧A迟到不覆盖；同源最终回待命。2次provider读取，只有B完整回执，关闭实际fake driver一次并释放；外网/真设备/真实模型/电脑操作为0。
- 云 desktop.qa.test_native_voice_weather 2/2（17.858s 的实际KWS/ASR/原Host/官方SDK合成整链和严格范围反例）；直接最终forecast SDK smoke 2 Messages/1 weather tool。原stage/任务气泡身份保留；尚未接受并验证真人天气专属UI，本固定方案不推给用户实测、不合正式产品。

本轮的新通用官方 DSH direct Search 路线应取已核源/调用/撤回规则、官方SDK工具管道及独立来源证据，而非这里的北京／上海、日期、固定语法或答案。不得将候选中的假温度当实际天气，不能声称真实API、用户软件操作、2.2–2.7通过。
