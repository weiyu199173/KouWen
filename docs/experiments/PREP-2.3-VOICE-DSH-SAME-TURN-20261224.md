# 2.3 · 真实本机语音草稿到原同一 DSH 委托/修订/私有轮（隔离实证）

基线公开 main `50f8394dca6c4a49b311e642143772a9ef37fa9c`；
独立 [95b2f99](https://github.com/weiyu199173/KouWen/commit/95b2f999c3a03abd0a42868e2101c17d52341590)
tree `a585a76ff11cb0761b11badcba985a656def520d`，后续同分支只增强
实际旧回环响应结束见证和本记录。仅新增工程验证
`desktop/voice/test_dsh_public_voice_turn.py`，未改生产 Host、SDK、
语音控制或 pet JS；实际 Linux voice-only、DSH text/Team 独立权限仍互斥，
不启任何实际语音外发、真实API、真实视觉/执行能力，不签2.2/2.3/R7。

## 实际复用，不新建第二个 Agent/任务/界面

原通用 Host 已有以下接点：真实 `VoiceController` 确认唤醒后的新起声
经 `Host._bind_dsh_onset` 暂停原委托、阻断旧私管，以同一 task 对象 /
profile/project 的私有 _SpeechWitness 维持原身份。
`_store_passive_voice_draft` 只在原许可仍有效时生成草稿，
`take_voice_draft` 只领取一次；原 `_dsh_control` 再按实际当前
taskId/revision、已领取 voiceDraftId 和完整同文检查；仅用户明确发送才
`_ask_dsh_locked(...,revise=task,source="voice")`。原编排保留同任务、
revision递增、原私有 _LocalReply.id 为新轮。旧模型可能已收到内容，
Pause/Stop 不能撤回已经送达请求；迟到和其他会话不得当作当前结果。
原宠在确认领取后绑定同一可见修订，手动编辑可以明确作为该项待核对改口；
不以转写/模型内容直接产生新的授权。

普通起声/ASR部分稿不许可输入或外发；已有安全规则只把明确唤醒后的
真实邀请声段作为暂停/本地草稿来源；正式自然连续交互、保留声学与指针时间
和真实输入另验。当前测试确证旧/新私有 request id，**不是** Linux
native-only 公共简报 serial 或已允许真实联合 voice+DSH 模式。
未来正式适配保留真实 task/revision/turn 归属（尤其同修订内后续文字轮），
不能让页面传来的 turn 或 ASR 文本充当能力。官方 DSH 锁版实验 voice
bundle 云ASR优先、非原生 ADC+指针时钟；继续原轻量本地通道，
详见[已有锁包取舍](PREP-2.3-TIMED-POINT-SPEECH-20261224.md)。

## 本次真的走过的路径

在独立云环境、临时虚构档案，构造原通用 `Host`（已有语音绑定接点）
与真实普通 `DshGateway("offline-fixture",fixture_port=自有本机端口)`、
原 HTTP/私有 stdio/锁 DSH SDK 真实运行；没有把 synthetic gateway
替换成产品功能，也没有加生产入口。固定公开样音0.wav按原项目 SHA、
真实 LocalASR 2.0.4 + 原 Capture/VAD/30ms 采样而设备驱动为已有
PortAudio替身，明确一次脚本单独唤醒（**不是真实声学唤醒识别**）。
原真实完整草稿与独立相同分段PCM解码严格一致；公开样音不是用户的指令，
仅在该虚构场景由测试者确认其作为拟议目标，无用户/样音正文输出或归档。

1. 原 DSH 虚构旧目标的实际本机 POST1 在途；单独唤醒不暂停，
   后续起声暂停原委托，原私有旧轮不再当前。起声和实际最终ASR、
   领取前发送、错误正文、错误修订均不新增本机POST。明确领取一次；
   只有同一草稿手动确认改口才发生实际 POST2：同 taskId，revision+1，
   source=voice，私有request id不同。SDK只收到用户明确的当前文字及
   原目标作为旧背景、无私有任务/轮id、工具或图像；旧轮的本机接收器
   随后实际结束迟到响应尝试，新轮状态仍保留；重发旧draft或旧Stop拒绝。
2. 原目标实际POST1已答；邀请后起声暂停，真实本地ASR已解码但
   QA刻意阻塞其最终回调。在此期间原精确 Stop 撤回旧委托，
   零新增发送；再**独立明确手动发文字**才有后继任务POST2。
   放行迟到ASR后无草稿、没有第三次POST、不影响后继任务。
   两场均原假设备实际退出且释放，所有原真实直接 SDK worker 已观察退出
   （不推断远端或其他后代的清退/计费）。

首次运行1/2，负例fixture在刻意阻塞解码后仍尝试馈送额外尾静音，
其等待超时，并且测试的假设备全局锁patch在真close前复原，
产生释放未确认提示。两处均为**测试夹具缺陷**；改为按原VAD真正最终帧
终止注入、持有私有假设备锁直到清理，保持生产代码不变。
最终2/2（11.926s）；再补实际旧HTTP处理器完成回执尝试见证后2/2（12.047s）。
不主张真人正确识别、自动改口、真实外发、系统输入、声画配对或实际UI本轮签核。

复现：锁版Node SDK已按现有lock安装、同[固定本机公开资产](PREP-2.3-TIMED-POINT-SPEECH-20261224.md)
已校验；仓根执行：
```sh
XK_POINT_ASR_MODEL=/path/to/verified/model \
python -m unittest -v desktop.voice.test_dsh_public_voice_turn
```
缺锁SDK/固定资产跳过，不算真实验证。纯假服务路径，与本人Linux原生公开音源
草稿实机证据另见[原窗专项](PREP-LINUX-NATIVE-LOCAL-VOICE-20261224.md)；
实际Linux原生语音与DSH/Team仍分别明确选择，后续联合实际准入另核。
无私人录音、真实模型或费用、系统设备与用户机采集；只把唯一公开样音在本机内存
分段解码，文本仅由本机假接收者在独立进程临时接收，不入公开仓。
回滚撤上述独立测试/记录，不影响生产页面、运行时或用户档案。

## 接管提示的复用边界（用户认可既有风格，不重复绘制）

独立 [V5 最后冻结35ab9058](https://github.com/weiyu199173/KouWen/tree/35ab9058ce4a412660b17cfd87d2d762f4586d40)
（实际渲染代码528d220、材质78004cc、原生442d269）保留程序生成
`materialBank/prepareFrame/paintFrame` 的共享缓存暖金/深黑材质、同一边缘
引力轨迹/凹井内旋、中央透明；原生 V5 空输入 Shape、无焦及 GNOME
ScreenSaver 状态失效关闭可作后续适配依据。实际独立层序/透点漏测，
V5 生成频率中位24.3Hz不是显示合成FPS；用户对其阶段式视觉先收口，
不是生产联动/所有平台签核。禁止把原 `stage_at` 合成时钟或演练配对器转
正式操作事实，不能仅由麦克风开启、Host普通acting、文字DSH、原只读指认
或已识别草稿宣称接管。等待原真实明确授权同 task/revision/turn、设备范围、
当前monitor和实际动作状态；只有实际获准输入在途显示「叩问正在操作」，
聆听/暂停/等待真实分别显示，撤回、离场、失联或锁屏立即清除。
先重用以上已定材质，不重新画风格；真层序/连续性/无焦穿透后续独立验收。
