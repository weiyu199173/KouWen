# 官方桌面同任务双语段：原请求／最终 wire 联合（开发候选，未启用）

基底 `046a4d9aab7704236167b69088def921720ba0e6`（真实 P7 后的正式内容型气泡修复）。保留真实单句语音证据及已安装 P7 包不变；不混入 Three 视觉实验。复用 B 独立开发证据 `b0a268d9f48ef2747982526c9f756a3ce0138a71` / tree `8c4a92525f7264fe2777288fb22bf51ed08fa02a` 的 `revision-contract.mjs` 与官方 alpha.1 固定依赖/testkit，未新增第三方运行时或联网安装。B 的七项纯合同测试同样保留。此分支不打包、不安装、不启动真实语音，不能直接替代已验证的 P7。

## 已实现

- `revision-runtime.mjs`：受信原 Host 在明确另授“两次完整语段，同一叩问任务”后可以调用的内部执行层。在已核对的**同一新建官方 Agent/session**监听真正 synchronous session/event + agent/pre-step，只有 exact requestId/goalHash/turn/step/AbortSignal 与授权仍当前才可进入原请求层。原 `sessionController.prompt`、`state`、`cancel` 而非模拟另一个 Agent。前一句未结束时，新真实 onset 只即时撤旧结果及阻进一步 wire；完整第二句受理后，以 exact Agent、同 scene session seq、同已占用 turn/step/signal、无其他 inbox 或 pending input 的同栈校验，才发一次原 cancel。其 ACK 不代表执行已停。必须观察确切旧 turn/end 且 active idle + queue=[] + pendingInput=[]，才能送第二个真实 prompt。等待未知、外来手工输入、超期、撤销均 fail closed，不盲 retry、不 auto-resume、不清不确定队列。第一版若第一句实际上未调用/返回非空队列，保守关闭；不声称已覆盖所有抢占场景。
- `contract.mjs` / `request-fence.mjs` / `wire-fence.mjs` 原路径不放宽：只有内部 exact 可修订 lease 才能取代已撤销的同任务上一 revision。普通 addLease 仍拒同 session 重用，普通 P7 grant 仍只 revision=1，原授权方式/default startup 不变。双语段路径仍 0 tools、原模型 `deepseek-flash`、1024/off、官方既有目的地与最窄 headers、实际原调用体校验。只准同一真实 session 已观测过的完整用户/模型文字 history，拒伪造或夹带正文、文件/媒体、第二次同轮 POST。锁版公开 [serialize.ts L125–128](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/llm/llm-deepseek/src/serialize.ts#L125-L128) 实际相邻同 role 合并；故持有旧请求被取消后，第二轮 [user,user] 必须精确成为一个 user 的两个 text blocks，非扩大允许任意历史。只对将被发送的真实 shape 计算校验摘要，不重写官历史或替它作答。已结束旧答不自动再显示；每个真实新终态只可取一次；调用者还须在原本机真正发布前做 exact current 检查。

## 实际软件受控验收

云端已有 B 的完整官方公开 alpha.1 依赖树、真实 `AgentLoop`、`SessionController` 公共方法 + 公开 command/state 实现；运行 `experiments/revision-runtime/actual-runtime.mjs`。真实官控制器的本地 provider 是**独立自有数字 127.0.0.1 HTTP 替身**，而非真实 DeepSeek，还额外使用原 production request/final wire fence。两份不同 canonical 16k mono PCM16 合成 WAV/epoch+ordinal/原 speech grant/hash/MAC 验证是**本地协议见证**，没有真 ASR 推理；controller 唯一 Agent/session 为实际官方软件。替身 adapter 按锁版官方 serializer 同-role 合并形状构造请求，仅测试原 wire 守卫，不等于已执行实际官方 DeepSeek serializer/network provider。B 网络 guard 拒非拥有端口、DNS、子进程、UDP、真 fetch；测试结束固定 owned receiver，外部0、设备0、真实服务0。不是 OS 隔离证明。

| 合成情形 | 实际观测 |
|---|---|
| 旧模型替身响应 held，完整第二句 | 2 个完整见证，实际同 session 两次 turn/end，旧 exact cancel=1 并真实 aborted/idle，替身 POST=2，新答取到，旧晚答0；第二轮实际 body 仅同 user 两段 |
| 首轮已完成后连续一句 | 同 session 两个真实 turn/end，POST=2，cancel=0，真实已观测 user/assistant/user 保序，新答取到，重复取答0 |
| 官工作台自身外来的手输抢先 | 仅首轮 POST=1，cancel=0，新语句不会派发 |
| 最终序列化恶意添加未授权内容 | 进入替身 stream=1，但原 final wire gate 阻 POST=0 |
| 旧 held 时父授权撤销 | 只已有 POST=1，未额外广义 cancel，新/晚答0 |
| 只听到第二个 onset，没完整第二句 | 已有 POST=1，cancel=0，新 prompt=0，旧输出立即 veto |

最终六个实际场景均 exit0。原 P7 Node tests 13/13 + B 原七项合同 tests 7/7（合计20/20）。初次真实联合触发 fixture 修改错误：在 request-fence 返回 maxTokens 对象里误夹函数，官方 structuredClone 确切拒绝，0POST；已更正并按同一官方实际入口回归。没有把错误循环解释为产品/用户麦克风故障。

复现：独立检出 B 的 `experiments/official-voice-revision`，按其验收文档准备已验证 alpha.1 公共包和 controller-src 及 `actual-revision-guard.mjs`，为本实验目录单独提供该 graph 的 `node_modules`（仅开发夹具，非官用户配置）后，在本分支运行：

```sh
node --test packages/dsh-companion-bridge/test/*.mjs packages/dsh-companion-bridge/experiments/revision-runtime/revision-contract.test.mjs
KOUWEN_ALPHA_FIXTURE=/path/to/prepared-official-alpha1-fixture node --experimental-transform-types packages/dsh-companion-bridge/experiments/revision-runtime/actual-runtime.mjs
```

## 未接入、不可宣称完成的边界

P7 真实单句已通；不能把本候选的六个实际官软件场景说成真人连续改口。P7 `OrdinaryAudioApproval`/`OfficialDesktopAsrAccess` 仅一次；长档 `ContinuousFixtureSession._bind_ordinary_task_capture` 现明确等原生 capture known-release 才允许模型，`OfficialDesktopLink.ask` finally reset 整 pair，官方 plugin `spent`/`speechSpent` 也都是一次。绝不能简单改次数、去掉 release 检查或复用旧原音许可。本候选**未改 P7 Python 源/配对/CLI/实际插件入口、package manifest 与安装版本**。

下一片最小真实接线：①新显式独立授权，两次选定完整语段（每段原 cap 666×30ms、整体时限及最多2 ASR/2 DSH，具体真实计量/范围由本人授权），麦暂停/Stop/源未知均可同步撤回；明确首句任务期间可继续听本人新声音，与 P7 单句早释放不同。②原 capture 同 native owner/epoch 的下一确切 onset/ordinal 立刻撤旧可见结果，等待真实完整第二句；不要将未完成音频发送或自动继续旧操作。原 source receipt/token/ASR hash/HMAC 独立绑定每段，不能借 typed input 或 provider 文本。③原官方模块唯一 ASR 注册与任务 service，在同 pair 独立接收第二完整句时，第一官方模型尚可运行；固定独立每段 nonce 与同 task/revision/request，保证旧通道退但不 reset 整 pair。接 `attachRevisionRuntime` 的 finalCurrent/onsetCurrent/current 必须是真正原 source+Host witness，调用前由原 Host 持久受理同 task 修订，完成返回后再次 exact 本地发布。④先用两份原 synthetic PCM、真实 pair/官方 ASR 替身与实际官方 session 打通联合，验证 Stop、未知、断网、旧晚回执；人机正式试验需独立明确同意（无默认扩大真实权限）。原 P7 包、正式用户程序、视觉和实时设备均未触碰。长期 Siri-like 唤醒、多任务独立目标/改口意图判定、工具/视操、R7 等待后续验收。
