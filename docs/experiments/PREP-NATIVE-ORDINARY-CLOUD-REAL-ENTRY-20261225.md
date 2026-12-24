# 普通云端语音首个真实可用的独立直开麦测试入口（实际服务尚未由本片调用）

## 用户明确范围

本次普通云端优先、Live下一版。原DeepSeek/DSH唯一主控。旧实机入口明确“不发送原音”，没有继承、替换或扩大3ffa/a55等冻结批次。用户本轮另明确同意原音测试并愿本人输入本机Key、开麦；实际调用由主控持本次人的明确授权另启，**此专项开发/独验均无实际Key、账户服务、真麦、屏幕、输入、真实SDK或用户机操作**。本次特设普通直开QA，不是Siri持续待命，不是原生流式ASR。实际新开的独占Capture/初始安静门后原完整语段（驱动初始缓冲可能含点击开麦以前采音，非物理ADC保证），一次完成/可选一次重复全WAV前缀。≤2 ASR尝试/490帧累计14.7s/逐请求进整16秒，单份≤245帧7.35s；未选prefix则1次。DSH一完整自然委托、无Search/屏/文件/输入，1024输出上限/推理off。新麦≤30s、整批≤150s。实际成本/保留/延迟另核；原始未发语音/Key不落repo。用户另希望有较长时间观察，原展示窗可保留到本次原150s或本人关闭，录音/授权/模型/费用**不延**、不再开麦、无盲重试。实际源退出仍依原Host撤回语义，原固定终态实际持久可见性以本人原生体验为准。

## 可执行选择

仅在已获本人明确新scope之后（旧flag永远不选此模式）从下述精确源码根启：
```sh
python3 -B -m desktop.qa.native_ordinary_cloud_dsh --check-assets --node-root <已有锁Node工具根>
python3 -B -m desktop.qa.native_ordinary_cloud_dsh --confirmed-ordinary-raw-audio-preview --node-root <同根>
```
若既有 Node 在正确PATH，可省 node-root；不需 model-dir/wake-model-dir、本地重ASR/KWS或新SDK安装。资产检查不启麦/窗口/Key/API/屏幕/输入；实际Flag依次原native risk card（新明确声音scope checkbox，默认不选、可选prefix另checkbox默认关）、同一新本机mask Key、approval自己构造登记同一原NaturalDshAccess（1turn/noSearch，不能绑定既有/另一个cap）、原小球显示后**本人点麦**，fresh source proof、原quiet gate、ready再聆听。说一句自由自然委托，在范围内DSH自主文字答复；非业务题脚本。新版可见临时的真实ASR prefix与最终转写严格分开，不触发任务/伪高亮。开麦默认关、不代输入Key。

`OfficialAsrAccess` 还必须同一新native approval(real mint)、同一fresh original Capture grant、实际同一source-selected PCM snapshot、同一本次已登记原 DSH cap 当前；固定官方asr/path/HTTPS/新Bearer，1次具体房源采集权限不等于任务/设备。原source emitted exact proof/start/end/PCM/receive marks，host原同turn receipt gate，actual provisional caption需current, actual final仅一次take的 exact receipt，撤回Event/absolute deadline在原锁同turn传播，原SDK admission/结果仍原current；无另Host/agent。源退役/关麦短veto不等网络，outside lock full retire ASR凭据/socket与同批DSH；已送不能保证远端撤销。官方ASR response 200/JSON/duration_ms严格验，真实duration tolerance未验证；不以fake一次成功推断正式真实。实际行为另归档，不改冻结源码证据。

## 精确冻结与检验

基main99dca21f1707e489ca5ae4f28916c02ae937c792/tree6d89ce7b2ceae0b56d902bf1ed2fa19842bb5dcb（已合fake direct/source、旧ASR/owned TLS/真实安全骨架）。C Python 61fd5e291eaafd0c922cfed89c56cf85593b89ac，C最终UI 893a6f163c3c743d628eba4b92e6f7597ca81e3e；用户scope new actual 配置 A/C组合历史 5a4c0296668a350573f25d4214451c5424e19fbe/treeae4186b8ba9abde87f581a86bf0be60654df9cf5（本机7473798）。最终公开 **c32303815b551686b56e49b84d803d6d1e02b108/tree d9d8d82b04b1606004c803904687edea192ac1b4**，本机faf0b3a58b6cf876ee05769899a84aca307fccbd 同树；父仅两launcher+test展示窗改动。以下14源码/test blob远端已全部逐一读回与实际测试树相等：

| 路径 | SHA |
|---|---|
| desktop/assistant/continuous_voice.py | 501b9d4a3b7c0f8f256308ad8c9e842528b2b265 |
| desktop/assistant/ordinary_asr_official.py | e7abb0b8c76b439bd294bc495ee154e2a9b0f96c |
| desktop/assistant/ordinary_audio_consent.py | fc8f1ab5a1e5b7355586d63ca4e1972261baeade |
| desktop/assistant/test_ordinary_asr_official.py | 652fe2964f3f9a507e7cce6ed3671f201fc761e9 |
| desktop/assistant/test_ordinary_audio_consent.py | 60edda999e05de18cbd73fa6f20927e0800f2cdd |
| desktop/pet/tests/test_pet_split.cjs | 4e3f0df7f05b25bfd4e6bff3bbd5c3d65a542c3d |
| desktop/pet/web/pet.js | 3e9a0227d74a68316fb8811660f0d6fe4b83fb0a |
| desktop/qa/native_ordinary_cloud_dsh.py | 02d958615e7ebd3b09dd300825c46c82d9518a6f |
| desktop/qa/native_ordinary_direct_audio.py | 393c251d8adff2a1d177f72aea4c5b7f617f2590 |
| desktop/qa/test_native_ordinary_cloud_launcher.py | f7e39e3a8b46f3236bab2001cfba269807c11ed5 |
| desktop/qa/test_native_ordinary_cloud_pipeline.py | 81db7d7e9cb6367b01cba7223294ed148e1b76de |
| desktop/qa/test_native_ordinary_direct_official.py | d87cdcfb998cf1718822a049ff075b50f4093252 |
| desktop/voice/continuous.py | 794330edea5a268a87136ba71d59197bb6f6c480 |
| desktop/voice/ordinary_direct_source.py | 9a98919adb1d1a919d70498ff7fe5929ceded052 |

实际联合精确 **46/46 Python19.045s 0skip**，其中真正测试原launcher worker+real-shaped native approval/same Key exact orig DSH cap+原44.1k脚本PortAudio假输入+原fresh source/quiet/segment+真实私有TLS ASR2+真实私有TLS模型1的一体1/1 .969s。两个真实官方HTTPSConnection符号仅软件测试替换到固定自有数字127；无外部socket、无实际Key、无本地重ASR/KWS decode（decodeStarted0）、无真实SDK（原exchange在受控fixture）、0Search/屏/input。实际prefix visible transcript、0模型直至完整final、原同task rev1一模型回复、源open/close1/1、exact summary成功。C真实shape独立2/2 2.530s、实际撤回后0bound/0model；真实DOM同原pet55/55 1.615s，binding未ready不能假聆听，partial仅旧字幕和临时chip，错scope/receiver/退役无假字或控制高亮。

最终display-only修改纯入口4/4 .553s（原3+单绝对150s GUI timer，无源、权限变动）。B最终同faf0b3a精确合成13/13 6.384s（其中4launcher+1pipeline+2C true+自动发现6旧fake；另UI1/1 .535s），实际数字127 connect8、blocked nonloopback0。未重复累计旧矩阵。远端后续14blob核实与实测同树。真实原生用户体验/真API响应实际时长/真SDK/真实麦输入必须本人独立测试，未以这些闭环替代。实际第一次要在有限录音时间内说完整短句，不能假保证回复耗时。

## 安全退出/实际记录

新版content-free最终summary打印 `raw_audio_post_attempts`（尝试而非服务端已收/实际收费）、ASR尝试/validated/计整/HTTP status/固定failure reason/drained、完整交Host、accepted/failed/reply、原real_model_wire/termination_diagnostics及release/group状态，不泄Key/语句/原音/请求ID或外部错误。exit0必须actual original source opened/joined/release known、ASR worker退出/连接drained、完整交原Host、Host接受1/答复1/失败0、真实model尝试/validated/completed_text各1、Search0及真实own groups inactive、native返回；否则exit2按真实计数核原因不盲重试。不以已送ASR/模型当任务完成。如果真实HTTP200但validated0，现严格duration_ms和实际响应格式仍可能未知，仅查固定回执，不根据模板猜测。真实试验由主控在已授权本人机器、实际Key和开麦由本人完成；此处没有任何真调用。
