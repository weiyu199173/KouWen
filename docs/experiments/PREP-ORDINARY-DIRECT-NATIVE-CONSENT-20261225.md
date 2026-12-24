# 新普通云语音原音风险确认及固定官方 ASR 骨架（未真发）

本人明确普通云端优先、原DSH唯一主控；旧真人入口明确“不上传原音”，不能因Key或文字批准沿用。新独立 native 风险窗重用原Gtk掩码/默认取消模式，本次新直开麦（不是Siri待命/喊名测试）、初始安静门后的完整语段、设备初始缓冲可能含点击以前所采声音、不作物理ADC承诺、避免他人谈话与敏感内容。独立必勾选音频范围（默认未勾），可单选最多一次累积前缀（默认关，重复完整WAV而非stream）；初次不加载本地重ASR/KWS，实际新source及原Host另片。限一完整语段，ASR 1或2尝试/245或490帧/7.35或14.7s素材/各8或16逐请求取整秒，实际新开麦最多30s整批150s；DSH一轮、无Search/屏/文件/输入，1024/off、无自动重试。官方[ASR guide](https://api-docs.deepseek.com/guides/asr/) 与[API](https://api-docs.deepseek.com/api/asr/)、[开放平台隐私](https://cdn.deepseek.com/policies/zh-CN/deepseek-open-platform-privacy-policy.html)。Key本机同一新掩码输入，仅两独立Python cap各一次领取，未跨Node/SDK/renderer/存储；处理/保留/去标识训练评估及费用风险明确；清引用非内存底层零化证明，已送不保证撤销。

## 精确候选

最新公开基线 8e6616af838d6a2235f47be59be81937becdd4e9/treef45010ed5565a6604abd874ab16dcdb878e6a830，已合原owned TLS冒烟/真实撤回修复等。初冻结 **ff3072841f3fb322a8213baedf116c4b51a60acd/tree595a342a22900f8b89467888f589f71af879c36a** (本机89464c1) 新9+旧14=23/23；B新9/9 2.156s真实socket/getaddrinfo硬127→4 local, blocked nonloopback0。随后A新实际体验红：私有TLS connect后POST前被同源同ordinal真实final替换，prefix已保守reserve没POST，旧代码整批retired且final无法用，输出 `interim:false,first_post_attempts:0,first_retired:true,final_candidate:false,actual_owned_receiver_calls:0,actual_external:0`，0外部、本机脚本1.03966s，不是数据越权却违反可选暂稿不能夺最终。保旧两边证据，修仅known zero POST+真实pre-send denial证据、同源仍现、socket/watcher已确认drained/current，原prefix额度已消不重发，原同ordinal完整后续可用；已实际POST503或unknown则闭批，即使随后原句完整也不盲重试。C原Host锁内需要即时local veto单独Event/原Key引用清，不调用transport；随后outside锁full revoke即便已veto仍清精确ASR cap/socket。注意源实际deadline/退役须调用full revoke，非仅轮询is_current。

最终 **d7ad71fea40a8e9d9c3668dc88a9921e909e04e6/treec6d24e792ab9b01737ae3bfa8d1fe594adfe058f** (本机d25e1b86300dcbb318fd5d67b81886d1c373380b)，初8e6616父两commit，5文件（4新增+原ownedwire共固定socket方法钩子；old exact loopback still hard127）：
- desktop/assistant/ordinary_audio_consent.py `fcf45c1acead646fddda304925b99589d2dfa73d`
- desktop/assistant/ordinary_asr_official.py `5092069d2fdfd9ea21ea1977bf1deef4a17c68bf`
- desktop/assistant/ordinary_asr_wire.py `ebead452ff871b1255f560dee6cf1ba11c7b7b9c`
- desktop/assistant/test_ordinary_asr_official.py `3e3768de71eacc67bd94a32f40eff9a81f07a281`
- desktop/assistant/test_ordinary_audio_consent.py `f087dc467999ee04817e0ee2a76f4cb3e6dfd2ca`

B最终逐5blob读回一致。actual `OfficialAsrAccess` 仅新exact native(real=True)+fresh direct actual source proof(grant)→原选择的immutable snapshot, 固定 `api.deepseek.com:443 /v1/tools/asr` TLS系统证书、单file WAV/Bearer、same guarded socket/absolute cutoff；fixture(real=False)、无grant/错owner/raw arbitrary post拒绝。无默认调用者/CLI、物理边界未证、C真source/原Host real门与新launcher下一片。正式 `send_snapshot` 仅返现临时、真实完整结果 pending/take_once/candidate_current；不能直接操作或从语义发明端点。实际ack和Key错误全部固定拒，而非fake/external provider成功。

## 支持证据

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_ordinary_audio_consent desktop.assistant.test_ordinary_asr_official desktop.assistant.test_ordinary_asr_wire desktop.qa.test_ordinary_source_wire -q
```

最终26/26 10.514s exit0无skip（新12+旧14）。B终定向4/4 1.301s（实际local numeric连接3、blocked nonloopback0，旧9不累计），含新3/风险文案控制。

合成native-shaped exact mint/原source identity由test明确模拟，唯一 official HTTPSConnection符号被替换为实际自有127 TLS连接（断言固定官方host/port和系统证书标准），synthetic Key不是实际凭据。新scope假Gtk默认不选/取消/错Key、清掩码值；原灵敏scope bound复核和新fresh proof/actual lane身份；1final+可选prefix同Key独立一次领取/正确预算/真正owned TLS bytes及无实际source/API；撤权idle同步ASR key引用清除、held读取本机关断；raw/JSON归一凭据echo拒；已知从未POST的prefix迟到保final额度，其实际POST503拒继任；短veto后outside完整revoke仍退本机cap。真实API/原生Gtk / 用户实际直接开麦 / 真ADC / 真SDK/任务执行未测，用户设备未碰。此阶段明确没有真正外发，不以官方host参数被测试捕获冒称真实服务回执。
