# 从只读试指到语音改口 · 集成记录

基线 [098a51f](https://github.com/weiyu199173/xukong-kouwen/commit/098a51f)。下表按提交去重，覆盖快照中 109 个开放 PR 和另 28 个从基线分出的分支头。全量核对分支、提交与改动范围，对入选及高风险路径进一步阅读或复现。未对每份候选逐行审计或运行。保留其他分支供[下一轮同题比较](../TASKS.md)。

## 合入与衔接

- 官网、媒体和 README 完整保留 fb9d288 的设计。用 git diff 核对，未发布 Pages。
- #65 提供独立评分入口。7daa65d 的规则与 #69 的失效提示原本各自运行。在 0e17a25 中由 voice/controller.py 将明确唤醒后下一句的分类交给 timeline.py，仅允许枚举。timeline.js 把结果交给 order-demo.js。只有稳定指向、有效版本和选择终稿才能触发语音试指。保留手动 P。取消和否定清除候选，不能授权操作。没有把完整离线状态机、外部窗口或流式规划接到执行器。普通语音命令通道仍然独立。
- #74 检查时钟域，#63 显式捕获设备关闭失败，未确认释放时保留占用。#62 保留原草稿，179937e 区分 30 秒正常结束和故障。#84 对状态不明的查询保持保守，#57 约束计算器指令。39aa8e7 同步关闭接口测试，避免测试替身报错后占住全局麦克风。
- #103 支持「把第 1 条记忆改成：项目代号是夜航」，校验原值并拒绝重复。39aa8e7 补测「可以吗」「好不好」。成功后清空近期对话以防旧事实被带回，可能损失无关上下文。尚未按项目隔离。
- #79 增加本机接口授权回归并减少服务版本暴露。27ef17d 为邪月增加文件路径与字节证据，补足静态接口无法区分注释等变化的局限。仅限授权源码，不能据此判断行为兼容。

## 取舍依据

|候选|判断和下次验证|
|---|---|
|#37、#71、#30|暂缓。#37 先取得发送许可再撤销屏幕，旧许可仍能交付。#71 依赖该路径。#30 的取消输入仍可进入 decided。分别补交付时撤权和取消优先的反例。|
|#141|暂缓。普通文字、批准、拒绝或停止可以提前重置重试限制。应绑定具体操作和已核实结果。|
|#140、#143、#146|暂缓整体引入便携版会话恢复链。先分离停止生成与会话保存，验证草稿存储的明确选择、清除和重启行为。|
|#150、#148、#149|可借鉴首屏和读回测试。#150 草稿写死星河商店与金额，执行器为替身。#148 使用模拟外部来源。#149 和 #150 的字符串等待条件需在现有 CSP 下复跑。不能算真实外部闭环。|
|#67、#68、#124、#80、#98|采用另一版取消规则和 #69 的保守重指交互，先不引入移动后推断。到期统一走 expired，保留草稿时避免用「未采纳」概括整个输入框。|
|#39、#70、#83、#92、#87、#139|复用多帧历史与窗口身份的对照方法。X11 证据不能替代目标系统验收。|
|#130、#132、#135、#138、#142、#144|借鉴尝试计数、读回、恢复入口。下一轮用独立接收端核对实际提交次数，以及回执丢失再重启的结果。|
|#100、#118、#123、#109、#115|借鉴项目隔离、续办收据和版本对照。需在已合入的更正与文件证据上复测迁移、回滚及旧格式兼容。|

## 复核

- Linux 桌面 unittest 枚举 711 项，694 通过、17 跳过。另指定 Chromium 后 14 项 DOM 测试通过。余下 3 项缺固定本地模型、合成音频语料或唤醒模型。另跑 check_order_demo、check_timeline_privacy、check_timeline、check_voice_partials 四个浏览器场景。语音控制器和浏览器分别注入测试输入，未验证真实麦克风到外部应用的整链。
- `node --test desktop/pet/tests/*.cjs` 20 项通过，`python3 site/test_site.py` 10 项通过。
- `python3 -m desktop.grounding.order_turn_v2_replay --independent docs/POINTING-HELD-OUT.json`。首次漏判「帮我圈一下这项」「请先取消」，补规则后四组分别通过 14、16、8、13 例。均为已知回归数据，不能再用于证明泛化。

## 快照索引

「借鉴」表示保留对照方向，「待复核」只完成范围筛查。两者均未合入。

|来源|提交|主题分支末段|处理|
|---|---|---|---|
|[#150](https://github.com/weiyu199173/xukong-kouwen/pull/150)|[525efba](https://github.com/weiyu199173/xukong-kouwen/commit/525efba6cd08667079eaafc948116bf1c3034d3f)|order-draft-readback|暂缓|
|[#148](https://github.com/weiyu199173/xukong-kouwen/pull/148)|[51e725d](https://github.com/weiyu199173/xukong-kouwen/commit/51e725d82f1682117c4085488e3516b6fdffbf4e)|first-demo-acceptance|借鉴|
|[#149](https://github.com/weiyu199173/xukong-kouwen/pull/149)|[d53ac70](https://github.com/weiyu199173/xukong-kouwen/commit/d53ac70f9c7dc1a4df4ef57c1635dccf24ebda7b)|timeline-first-paint|借鉴|
|分支|[fb9d288](https://github.com/weiyu199173/xukong-kouwen/commit/fb9d28879caf80a3c32b5f19a12af9dc4bdfaf80)|official-home|合入|
|分支|[1bbab88](https://github.com/weiyu199173/xukong-kouwen/commit/1bbab88f70bb1a4010103587ae6eeee5f3cd008a)|g01-voice-approval-revision-proof|借鉴|
|分支|[7b3f2d2](https://github.com/weiyu199173/xukong-kouwen/commit/7b3f2d258c373c3e21a2f3d296d11a3f47ba79ac)|g08-composer-owner-proof|借鉴|
|[#147](https://github.com/weiyu199173/xukong-kouwen/pull/147)|[f0f50c4](https://github.com/weiyu199173/xukong-kouwen/commit/f0f50c48a3ef2fdab8fe7c0afea0db9affaa7e8b)|pet-split|待复核|
|[#146](https://github.com/weiyu199173/xukong-kouwen/pull/146)|[5ee6dcf](https://github.com/weiyu199173/xukong-kouwen/commit/5ee6dcfb62d363655293b9fd703013aba3bf5378)|stop-generation|暂缓|
|[#145](https://github.com/weiyu199173/xukong-kouwen/pull/145)|[ddb3f97](https://github.com/weiyu199173/xukong-kouwen/commit/ddb3f9763060067c5045135ff9228943d6ad4e74)|coverage-matrix|待复核|
|[#141](https://github.com/weiyu199173/xukong-kouwen/pull/141)|[8cfdb88](https://github.com/weiyu199173/xukong-kouwen/commit/8cfdb880afa85e99ba3c5ac47efbdb4c37493980)|risky-resubmit|暂缓|
|分支|[939c6a6](https://github.com/weiyu199173/xukong-kouwen/commit/939c6a6a019740558f57c7bf185c3b331a817919)|g04-x11-window-evidence-review|借鉴|
|[#144](https://github.com/weiyu199173/xukong-kouwen/pull/144)|[b00c338](https://github.com/weiyu199173/xukong-kouwen/commit/b00c338cb22dc98a5fa8c2e88abcbf18fce15ae9)|g10-host-recovery|借鉴|
|分支|[bd15c3f](https://github.com/weiyu199173/xukong-kouwen/commit/bd15c3fdad8f44762303f2d2699b3e481641bff8)|g01-g08-local-reply-chain-proof|借鉴|
|[#143](https://github.com/weiyu199173/xukong-kouwen/pull/143)|[07d047c](https://github.com/weiyu199173/xukong-kouwen/commit/07d047c7e425f83b6a24c36ea867a6a410c95a6b)|session-interrupted|暂缓|
|分支|[513a741](https://github.com/weiyu199173/xukong-kouwen/commit/513a7414be355e56757d9484802ef0726baa085e)|g08-composer-provenance-trial|借鉴|
|[#142](https://github.com/weiyu199173/xukong-kouwen/pull/142)|[e09e484](https://github.com/weiyu199173/xukong-kouwen/commit/e09e484a0437652d9dba0c255505a58588c29351)|g10-recovery-entry|借鉴|
|[#124](https://github.com/weiyu199173/xukong-kouwen/pull/124)|[5e7eff3](https://github.com/weiyu199173/xukong-kouwen/commit/5e7eff37ce15d25584503fd78bf88270394e8b2b)|g05-reason-display|借鉴|
|[#138](https://github.com/weiyu199173/xukong-kouwen/pull/138)|[502684f](https://github.com/weiyu199173/xukong-kouwen/commit/502684fd626208f7d29482686427cb9b5fbcccfe)|g10-readback-replan|借鉴|
|[#140](https://github.com/weiyu199173/xukong-kouwen/pull/140)|[80691df](https://github.com/weiyu199173/xukong-kouwen/commit/80691dfe8250f7865ee9c371ab00ac874f6996f0)|session-restore|暂缓|
|[#139](https://github.com/weiyu199173/xukong-kouwen/pull/139)|[5c62067](https://github.com/weiyu199173/xukong-kouwen/commit/5c620672d059454fac2e1e922b6317fffed035af)|g04-x11-window-evidence|借鉴|
|分支|[09baaff](https://github.com/weiyu199173/xukong-kouwen/commit/09baaff7f5605f2b7d09433d7c53f36f5d4eabaf)|g12-unknown-readback-crosscheck|借鉴|
|[#136](https://github.com/weiyu199173/xukong-kouwen/pull/136)|[5653616](https://github.com/weiyu199173/xukong-kouwen/commit/565361632e6dee49b03a5ae6028fcd3c39693f5b)|error-copy-height|待复核|
|[#137](https://github.com/weiyu199173/xukong-kouwen/pull/137)|[3b3b37e](https://github.com/weiyu199173/xukong-kouwen/commit/3b3b37e0bde712095052462cf64385d8f0ca4312)|error-copy|待复核|
|[#135](https://github.com/weiyu199173/xukong-kouwen/pull/135)|[67d693a](https://github.com/weiyu199173/xukong-kouwen/commit/67d693ac33f4d6bb761d845449348abe281bc082)|g10-attempts-ui|借鉴|
|[#134](https://github.com/weiyu199173/xukong-kouwen/pull/134)|[79d0966](https://github.com/weiyu199173/xukong-kouwen/commit/79d096696a45cad24e7e17368eb6c34b7c19482e)|error-next-step|待复核|
|分支|[b544e31](https://github.com/weiyu199173/xukong-kouwen/commit/b544e314638e7593b1b8e82155c9e3919ea8c812)|g01-g07-observer-seam-proof|借鉴|
|分支|[b7658da](https://github.com/weiyu199173/xukong-kouwen/commit/b7658da761ea84e40815a5d1312f3adb97c1f68d)|g08-host-reply-mark|借鉴|
|[#133](https://github.com/weiyu199173/xukong-kouwen/pull/133)|[a444486](https://github.com/weiyu199173/xukong-kouwen/commit/a444486aa73bad954833ee85e3c7c78f382a6634)|first-run|待复核|
|[#132](https://github.com/weiyu199173/xukong-kouwen/pull/132)|[a1d7cbd](https://github.com/weiyu199173/xukong-kouwen/commit/a1d7cbdfa6758ebe03fb93e004597962878f22e3)|g10-host-attempts|借鉴|
|[#131](https://github.com/weiyu199173/xukong-kouwen/pull/131)|[43c5a66](https://github.com/weiyu199173/xukong-kouwen/commit/43c5a663a3788ccf002b311d6ecd540f671646ca)|win-launcher-static|待复核|
|分支|[2d18751](https://github.com/weiyu199173/xukong-kouwen/commit/2d187517f58ab9fbbdb88e57f84ccaf069fe44f0)|g08-manual-playback-suggestion|借鉴|
|[#126](https://github.com/weiyu199173/xukong-kouwen/pull/126)|[8c7ac04](https://github.com/weiyu199173/xukong-kouwen/commit/8c7ac0407374e7bfe2b313f5eb2a953d693c6824)|notice-hold|待复核|
|[#130](https://github.com/weiyu199173/xukong-kouwen/pull/130)|[d2c2ae9](https://github.com/weiyu199173/xukong-kouwen/commit/d2c2ae9025efdb5bc36758e648be39f0d17f5f96)|g10-submission-count|借鉴|
|[#129](https://github.com/weiyu199173/xukong-kouwen/pull/129)|[6b6f367](https://github.com/weiyu199173/xukong-kouwen/commit/6b6f36705345220c70c0e34a90726b07bb5ce597)|message-language|待复核|
|分支|[16d9bd3](https://github.com/weiyu199173/xukong-kouwen/commit/16d9bd3707c7d95ac51dd67eac8176af230e63ef)|g02-pointing-age-evidence|借鉴|
|[#128](https://github.com/weiyu199173/xukong-kouwen/pull/128)|[c4f07f1](https://github.com/weiyu199173/xukong-kouwen/commit/c4f07f1a6ef6562568ba8e6c54f9c05ddd2a7a05)|g10-submission-authority|借鉴|
|分支|[ff11eba](https://github.com/weiyu199173/xukong-kouwen/commit/ff11ebad3d5b18e0028825dd16bed10a62857825)|g01-local-turn-observer|借鉴|
|[#127](https://github.com/weiyu199173/xukong-kouwen/pull/127)|[2a5ef70](https://github.com/weiyu199173/xukong-kouwen/commit/2a5ef707817bf339131db974e554341eed41be31)|launcher-exec-check|待复核|
|分支|[b466768](https://github.com/weiyu199173/xukong-kouwen/commit/b46676811b17709387ba28439b42a3a8c29bf43e)|g08-playback-availability|借鉴|
|分支|[5fa42fd](https://github.com/weiyu199173/xukong-kouwen/commit/5fa42fd761c8b179c5679c0585fbe9486ad426c8)|g07-two-passive-sessions-proof|借鉴|
|分支|[a856fa7](https://github.com/weiyu199173/xukong-kouwen/commit/a856fa7506446ffe0e9d325f6701a7ac59ab2593)|g04-g09-visibility-holdout|借鉴|
|[#125](https://github.com/weiyu199173/xukong-kouwen/pull/125)|[a50b6a5](https://github.com/weiyu199173/xukong-kouwen/commit/a50b6a5a5ad5e017ffbfc7b39b77168e09921dbf)|g08-stop-timing|借鉴|
|[#123](https://github.com/weiyu199173/xukong-kouwen/pull/123)|[bd673a1](https://github.com/weiyu199173/xukong-kouwen/commit/bd673a1940bde243da6ef9c15242dde8789f43a2)|upgrade-proposal|借鉴|
|[#122](https://github.com/weiyu199173/xukong-kouwen/pull/122)|[7094eb4](https://github.com/weiyu199173/xukong-kouwen/commit/7094eb4e4c7b4915a1972eab66c8b5c0b0ff79ce)|g09-policy-counts|借鉴|
|[#116](https://github.com/weiyu199173/xukong-kouwen/pull/116)|[ad1bf99](https://github.com/weiyu199173/xukong-kouwen/commit/ad1bf99bbe103dbf7071cb021e5499b331b64ff8)|pointing-coverage|待复核|
|[#121](https://github.com/weiyu199173/xukong-kouwen/pull/121)|[1ff059d](https://github.com/weiyu199173/xukong-kouwen/commit/1ff059ddec4050ad33ae83e56c5cea8ea65b759d)|first-run-failures|待复核|
|[#120](https://github.com/weiyu199173/xukong-kouwen/pull/120)|[3478f2c](https://github.com/weiyu199173/xukong-kouwen/commit/3478f2c1514eaa9a2bc5365c5fcc931eba2b38b8)|g09-decision-policy|借鉴|
|分支|[20b709e](https://github.com/weiyu199173/xukong-kouwen/commit/20b709ec9eb873d79b50b8166d39e1ef016c5a74)|merge-readiness|待复核|
|[#119](https://github.com/weiyu199173/xukong-kouwen/pull/119)|[21f6d82](https://github.com/weiyu199173/xukong-kouwen/commit/21f6d82e7e91eabaf95404f8c55a98ef35e096d7)|g04-partial|借鉴|
|[#114](https://github.com/weiyu199173/xukong-kouwen/pull/114)|[2a00b80](https://github.com/weiyu199173/xukong-kouwen/commit/2a00b80c143c40f34eba2a21fecdf013f2fba3b1)|g08-stale-control|借鉴|
|[#118](https://github.com/weiyu199173/xukong-kouwen/pull/118)|[12eda97](https://github.com/weiyu199173/xukong-kouwen/commit/12eda9782fd9935c46ef59a9492690d3dcea7231)|g12-resume-ledger|借鉴|
|[#117](https://github.com/weiyu199173/xukong-kouwen/pull/117)|[7f2e340](https://github.com/weiyu199173/xukong-kouwen/commit/7f2e3408e8a4b098fdc6c98a15c2d60c195da984)|engine-wait-progress|待复核|
|[#115](https://github.com/weiyu199173/xukong-kouwen/pull/115)|[3a4e7dc](https://github.com/weiyu199173/xukong-kouwen/commit/3a4e7dcb5ad2f67f85bf07c5f4a4e2d078ef188d)|g13-bundle-adapter|借鉴|
|[#113](https://github.com/weiyu199173/xukong-kouwen/pull/113)|[f728c79](https://github.com/weiyu199173/xukong-kouwen/commit/f728c7954b3835b17854f38e6842a75666ab6fc8)|engine-ready-edge|待复核|
|[#112](https://github.com/weiyu199173/xukong-kouwen/pull/112)|[596b78c](https://github.com/weiyu199173/xukong-kouwen/commit/596b78cfbb65f63f04e86ee4eecf372f98e07bff)|reminder-boundary|待复核|
|[#111](https://github.com/weiyu199173/xukong-kouwen/pull/111)|[83db17a](https://github.com/weiyu199173/xukong-kouwen/commit/83db17a89b0230ad8cb9569ed317bbc04cf00d67)|preview-chunk-budget|待复核|
|[#109](https://github.com/weiyu199173/xukong-kouwen/pull/109)|[970f5ca](https://github.com/weiyu199173/xukong-kouwen/commit/970f5cae630b364d6a753eb9e95e7e4f82fbb55f)|g13-version-evidence|借鉴|
|[#108](https://github.com/weiyu199173/xukong-kouwen/pull/108)|[7f76c7b](https://github.com/weiyu199173/xukong-kouwen/commit/7f76c7be5c0b74be07e992399842d9c2e681cc56)|notice-collision|待复核|
|[#107](https://github.com/weiyu199173/xukong-kouwen/pull/107)|[0e3d37b](https://github.com/weiyu199173/xukong-kouwen/commit/0e3d37b16db494477f0d26980a2106315480edaa)|g10-plan-gate|借鉴|
|[#110](https://github.com/weiyu199173/xukong-kouwen/pull/110)|[3f12d08](https://github.com/weiyu199173/xukong-kouwen/commit/3f12d08c0c008e59b0810731b7658c78aecc65eb)|g10-plan-stream|借鉴|
|[#89](https://github.com/weiyu199173/xukong-kouwen/pull/89)|[166153d](https://github.com/weiyu199173/xukong-kouwen/commit/166153d7196be4aaeea7e896ccba70b66be55fe1)|g07-session-boundary|借鉴|
|[#106](https://github.com/weiyu199173/xukong-kouwen/pull/106)|[ffac864](https://github.com/weiyu199173/xukong-kouwen/commit/ffac8642bb47be3bc55c19eefa02fead870fd01a)|engine-ready-push|待复核|
|[#94](https://github.com/weiyu199173/xukong-kouwen/pull/94)|[f29c9a8](https://github.com/weiyu199173/xukong-kouwen/commit/f29c9a85d2c58c973c38b3e14243fe3fe906d35d)|preview-race|待复核|
|[#105](https://github.com/weiyu199173/xukong-kouwen/pull/105)|[cfb03ca](https://github.com/weiyu199173/xukong-kouwen/commit/cfb03ca1193a44066782280d508049d8aae4677a)|g07-preview-compare|借鉴|
|[#104](https://github.com/weiyu199173/xukong-kouwen/pull/104)|[39686b1](https://github.com/weiyu199173/xukong-kouwen/commit/39686b113bb995293e4988188fb4ae291cc904b1)|g07-presence|借鉴|
|[#103](https://github.com/weiyu199173/xukong-kouwen/pull/103)|[d539d40](https://github.com/weiyu199173/xukong-kouwen/commit/d539d409554a470ab7d37415e76aa85495174704)|g11-memory-edit|合入|
|[#102](https://github.com/weiyu199173/xukong-kouwen/pull/102)|[2ed953a](https://github.com/weiyu199173/xukong-kouwen/commit/2ed953a15b85c3595acd67ae7c6e7362df09ee05)|g04-identity|借鉴|
|[#101](https://github.com/weiyu199173/xukong-kouwen/pull/101)|[5e0015c](https://github.com/weiyu199173/xukong-kouwen/commit/5e0015c4d4869e9537498c84eb0730801938bede)|pet-check-audit|待复核|
|[#100](https://github.com/weiyu199173/xukong-kouwen/pull/100)|[e76c453](https://github.com/weiyu199173/xukong-kouwen/commit/e76c4533fa7ec0320e85f408386f066d117ff221)|g11-projects|借鉴|
|[#99](https://github.com/weiyu199173/xukong-kouwen/pull/99)|[b764fc3](https://github.com/weiyu199173/xukong-kouwen/commit/b764fc393ed007736942463c809159caf8e069dc)|comparison-decisions|待复核|
|[#98](https://github.com/weiyu199173/xukong-kouwen/pull/98)|[8d89828](https://github.com/weiyu199173/xukong-kouwen/commit/8d89828ce687604eaf078155d510a9a69d380baf)|g07-repro|借鉴|
|[#97](https://github.com/weiyu199173/xukong-kouwen/pull/97)|[9b6c74f](https://github.com/weiyu199173/xukong-kouwen/commit/9b6c74f0fb73854da3db0f83c6735ffa35dd6304)|g12-memory|借鉴|
|[#96](https://github.com/weiyu199173/xukong-kouwen/pull/96)|[b773a08](https://github.com/weiyu199173/xukong-kouwen/commit/b773a08c6fd3abf50b9def43bbef7030b752ce10)|startup-latency|待复核|
|[#95](https://github.com/weiyu199173/xukong-kouwen/pull/95)|[a6e91b9](https://github.com/weiyu199173/xukong-kouwen/commit/a6e91b91d30fc9777f109d352399828b4b4a2bb8)|g09-confidence|借鉴|
|[#92](https://github.com/weiyu199173/xukong-kouwen/pull/92)|[0a22684](https://github.com/weiyu199173/xukong-kouwen/commit/0a22684db1d4f6451bcf53edff452db5e1c27b86)|g02-compare|借鉴|
|[#78](https://github.com/weiyu199173/xukong-kouwen/pull/78)|[e1dccc2](https://github.com/weiyu199173/xukong-kouwen/commit/e1dccc2c258df16d28cffa39cd824bd67bcc3756)|gate-fault-injection|待复核|
|[#93](https://github.com/weiyu199173/xukong-kouwen/pull/93)|[d7c6ad2](https://github.com/weiyu199173/xukong-kouwen/commit/d7c6ad2aba3af03ebb6a7700eef88f9b7db9fa28)|first-run|待复核|
|分支|[cf58ae7](https://github.com/weiyu199173/xukong-kouwen/commit/cf58ae7ee04f7c9372bc9a2dab4f454a201eec74)|g10-note-stream-fixture|借鉴|
|[#86](https://github.com/weiyu199173/xukong-kouwen/pull/86)|[f64130a](https://github.com/weiyu199173/xukong-kouwen/commit/f64130a6485057e85e2d9d1636c74d16ae752ce2)|failure-recovery|待复核|
|[#91](https://github.com/weiyu199173/xukong-kouwen/pull/91)|[b367249](https://github.com/weiyu199173/xukong-kouwen/commit/b3672492e07cc5e8f508613192c1b79b5601ba1e)|g03-compare|借鉴|
|[#90](https://github.com/weiyu199173/xukong-kouwen/pull/90)|[45b15a4](https://github.com/weiyu199173/xukong-kouwen/commit/45b15a4287031753ceda12e6d98517785edea28d)|g08-restart-recovery|借鉴|
|[#88](https://github.com/weiyu199173/xukong-kouwen/pull/88)|[94b3fc3](https://github.com/weiyu199173/xukong-kouwen/commit/94b3fc35f06b0b161caeac65bfc698876a4acca2)|g01-compare|借鉴|
|分支|[ba40b72](https://github.com/weiyu199173/xukong-kouwen/commit/ba40b726bc91dcb8dfe9517b8fcbf38c64473ee0)|g04-fixture-identity|借鉴|
|分支|[179937e](https://github.com/weiyu199173/xukong-kouwen/commit/179937e62d5bbbab2cef9245667c43f5833b7bc9)|g07-passive-session-expiry|合入|
|[#87](https://github.com/weiyu199173/xukong-kouwen/pull/87)|[0b894ba](https://github.com/weiyu199173/xukong-kouwen/commit/0b894ba1c51e474040898bc89afac8d0a189df8c)|g04-window-identity|借鉴|
|分支|[2909c1b](https://github.com/weiyu199173/xukong-kouwen/commit/2909c1b76fb911b21c4323c07360e89cce1a8804)|g09-decision-ab-evidence|借鉴|
|[#80](https://github.com/weiyu199173/xukong-kouwen/pull/80)|[62ceb33](https://github.com/weiyu199173/xukong-kouwen/commit/62ceb33d0b73fe976ce83593053cb56eacdd638e)|session-limit-hint|借鉴|
|分支|[5fea18c](https://github.com/weiyu199173/xukong-kouwen/commit/5fea18c24ed678c9f666e8219b3485e36bdb9f1c)|g08-task-stop-scope|借鉴|
|分支|[27ef17d](https://github.com/weiyu199173/xukong-kouwen/commit/27ef17d50e3df6943828c1516b094f5612217642)|g13-source-byte-evidence|合入|
|[#85](https://github.com/weiyu199173/xukong-kouwen/pull/85)|[d569ee7](https://github.com/weiyu199173/xukong-kouwen/commit/d569ee7ac24454f15601bbf2616b3f96341386e6)|g03-send-gate|借鉴|
|[#84](https://github.com/weiyu199173/xukong-kouwen/pull/84)|[ae2ded2](https://github.com/weiyu199173/xukong-kouwen/commit/ae2ded2c750d7c2c82ac2dd45f00edfbae198161)|voice-last-command|合入|
|[#82](https://github.com/weiyu199173/xukong-kouwen/pull/82)|[d4b93a9](https://github.com/weiyu199173/xukong-kouwen/commit/d4b93a9667d5ed838b8de9bbd19da1eb6f01c5cb)|g01-revisions|借鉴|
|[#83](https://github.com/weiyu199173/xukong-kouwen/pull/83)|[15902d9](https://github.com/weiyu199173/xukong-kouwen/commit/15902d9e441dc5701f9ae2fad5fd5ceb5d707fcc)|g02-speech-pointer|借鉴|
|[#72](https://github.com/weiyu199173/xukong-kouwen/pull/72)|[e43f4cc](https://github.com/weiyu199173/xukong-kouwen/commit/e43f4cc21aecf2748f30d0e1225e52d3996644c5)|g08-stop-timing|借鉴|
|分支|[c83769c](https://github.com/weiyu199173/xukong-kouwen/commit/c83769c46f979a49d9919490d069676bc1719f48)|g02-source-proof|借鉴|
|[#81](https://github.com/weiyu199173/xukong-kouwen/pull/81)|[9a4b33e](https://github.com/weiyu199173/xukong-kouwen/commit/9a4b33eca172b5bec797332f21c157aa6073a213)|inspect-offline-smoke|待复核|
|[#79](https://github.com/weiyu199173/xukong-kouwen/pull/79)|[026eaa5](https://github.com/weiyu199173/xukong-kouwen/commit/026eaa5030a9313ec827ab348fa284a9194364c3)|loopback-authz|合入|
|分支|[a3ca79e](https://github.com/weiyu199173/xukong-kouwen/commit/a3ca79e6a52264a795a8d4b204a78b9c454cf222)|g12-readonly-resume-receipts|借鉴|
|分支|[7daa65d](https://github.com/weiyu199173/xukong-kouwen/commit/7daa65de5d704de92582ff68be2adc9f22e19e6f)|g01-anchored-cancel-variant|合入|
|[#77](https://github.com/weiyu199173/xukong-kouwen/pull/77)|[08a46f7](https://github.com/weiyu199173/xukong-kouwen/commit/08a46f7c981cef47965c9d7df273667f7bc76827)|authz-bypass-audit|待复核|
|分支|[3b74f4d](https://github.com/weiyu199173/xukong-kouwen/commit/3b74f4d4b80fa5821c8998b39c63ee9d74c45660)|g03-local-consent-fixture|借鉴|
|[#76](https://github.com/weiyu199173/xukong-kouwen/pull/76)|[2751176](https://github.com/weiyu199173/xukong-kouwen/commit/2751176bbdc9278e66ad6718241f201259616d21)|pointing-replay|待复核|
|[#75](https://github.com/weiyu199173/xukong-kouwen/pull/75)|[90c7fdc](https://github.com/weiyu199173/xukong-kouwen/commit/90c7fdc2ef47cd63d33d68a7de469744093ad5d3)|consent-flow|待复核|
|[#74](https://github.com/weiyu199173/xukong-kouwen/pull/74)|[634a1d6](https://github.com/weiyu199173/xukong-kouwen/commit/634a1d62f25f11db9a534d33e96f113cdd1f3824)|mic-clock-domain|合入|
|[#37](https://github.com/weiyu199173/xukong-kouwen/pull/37)|[80ed7eb](https://github.com/weiyu199173/xukong-kouwen/commit/80ed7eb967d74b6b22303691032b2d7a128619f5)|consent-split|暂缓|
|[#73](https://github.com/weiyu199173/xukong-kouwen/pull/73)|[d0af4dd](https://github.com/weiyu199173/xukong-kouwen/commit/d0af4dd42650353955cc93a2adf5f8f37b5129cb)|pointing-cases-reader|待复核|
|[#71](https://github.com/weiyu199173/xukong-kouwen/pull/71)|[bf169fc](https://github.com/weiyu199173/xukong-kouwen/commit/bf169fcd0663962c2c83a3c2d76ff64c2a8825f5)|grounding-pipeline|暂缓|
|[#70](https://github.com/weiyu199173/xukong-kouwen/pull/70)|[7aa401b](https://github.com/weiyu199173/xukong-kouwen/commit/7aa401b8fecb843adb79d373dfed73247a7bb05a)|g02-pointer-span|借鉴|
|[#69](https://github.com/weiyu199173/xukong-kouwen/pull/69)|[581afe0](https://github.com/weiyu199173/xukong-kouwen/commit/581afe039f80a2074de7c4aeb2b65350485fed7b)|g05-repoint-feedback|合入|
|[#68](https://github.com/weiyu199173/xukong-kouwen/pull/68)|[23fea2a](https://github.com/weiyu199173/xukong-kouwen/commit/23fea2a478afe0b30ce9e034413658933377361d)|g05-evidence-panel|借鉴|
|分支|[7f630e2](https://github.com/weiyu199173/xukong-kouwen/commit/7f630e2a3245c41166e5cfa61d65dda9e83881b4)|g02-utterance-history|借鉴|
|分支|[d836353](https://github.com/weiyu199173/xukong-kouwen/commit/d836353caa54f24cb615c6baeae184f69da7aaa1)|g11-project-format-snapshot|借鉴|
|[#67](https://github.com/weiyu199173/xukong-kouwen/pull/67)|[288f2aa](https://github.com/weiyu199173/xukong-kouwen/commit/288f2aa9bdba64d32873dbc1056a6d7a570c4727)|g01-order-turn-epoch|借鉴|
|[#66](https://github.com/weiyu199173/xukong-kouwen/pull/66)|[7bb3ec5](https://github.com/weiyu199173/xukong-kouwen/commit/7bb3ec58012cea68edc1294170660742630eef1f)|g01-revision-ledger|借鉴|
|[#65](https://github.com/weiyu199173/xukong-kouwen/pull/65)|[d69ab6a](https://github.com/weiyu199173/xukong-kouwen/commit/d69ab6aab57af20827d6b3e5df36f4e8a3db5e29)|g06-pointing-replay|合入|
|[#64](https://github.com/weiyu199173/xukong-kouwen/pull/64)|[dcee76a](https://github.com/weiyu199173/xukong-kouwen/commit/dcee76abdd3a33484f7c2e06f1acf97963bda51a)|g06-pointing-cases|借鉴|
|[#61](https://github.com/weiyu199173/xukong-kouwen/pull/61)|[3fd3740](https://github.com/weiyu199173/xukong-kouwen/commit/3fd3740926109f9cab4571fc2633d3d1a59bcc1d)|js-checks|待复核|
|[#63](https://github.com/weiyu199173/xukong-kouwen/pull/63)|[a078c24](https://github.com/weiyu199173/xukong-kouwen/commit/a078c2425ccd2953d8de73e92fe370c0fbc71f0e)|checked-mic-close|合入|
|[#62](https://github.com/weiyu199173/xukong-kouwen/pull/62)|[e29e865](https://github.com/weiyu199173/xukong-kouwen/commit/e29e865c682ea3c694b25993036368b61e3cda38)|passive-fault-draft-feedback|合入|
|[#60](https://github.com/weiyu199173/xukong-kouwen/pull/60)|[3a7bbda](https://github.com/weiyu199173/xukong-kouwen/commit/3a7bbda4bf2a8009585483a7730d62f5107e3295)|fixture-invocations|待复核|
|[#59](https://github.com/weiyu199173/xukong-kouwen/pull/59)|[b641fc0](https://github.com/weiyu199173/xukong-kouwen/commit/b641fc0a2f26951b69d7b5f57074d2f3d6cb978d)|pr-go-checks|待复核|
|[#57](https://github.com/weiyu199173/xukong-kouwen/pull/57)|[0e1ae51](https://github.com/weiyu199173/xukong-kouwen/commit/0e1ae5149e2a3d03e266ca6ebcf2d7eb783ec61d)|calculator-grammar-tests|合入|
|[#56](https://github.com/weiyu199173/xukong-kouwen/pull/56)|[8279fda](https://github.com/weiyu199173/xukong-kouwen/commit/8279fda60db9a043a09c7562179d71554204f3c7)|chromium-gate-docs|待复核|
|[#55](https://github.com/weiyu199173/xukong-kouwen/pull/55)|[c954a98](https://github.com/weiyu199173/xukong-kouwen/commit/c954a98d5279790a6cd396ef30e729f3332d903b)|orb-startup-plan|借鉴|
|[#42](https://github.com/weiyu199173/xukong-kouwen/pull/42)|[91393c6](https://github.com/weiyu199173/xukong-kouwen/commit/91393c69c310f175e51b4052b9f411df840c30cf)|one-command-tests|待复核|
|[#54](https://github.com/weiyu199173/xukong-kouwen/pull/54)|[7dd959a](https://github.com/weiyu199173/xukong-kouwen/commit/7dd959afeb89c212dcec7fbb405a8d380036271a)|flake-audit|借鉴|
|[#43](https://github.com/weiyu199173/xukong-kouwen/pull/43)|[a44b3b1](https://github.com/weiyu199173/xukong-kouwen/commit/a44b3b1d8180b699ceebd79d2d9d293d1f0621dd)|plan-gate|借鉴|
|[#44](https://github.com/weiyu199173/xukong-kouwen/pull/44)|[03d0b0c](https://github.com/weiyu199173/xukong-kouwen/commit/03d0b0c413ff87a1bab1b6387a236077724e3d42)|decision-layer|借鉴|
|[#30](https://github.com/weiyu199173/xukong-kouwen/pull/30)|[04baa62](https://github.com/weiyu199173/xukong-kouwen/commit/04baa62ad4818a0f46d1a9b8723f5cef8c70d213)|issue-25|暂缓|
|[#50](https://github.com/weiyu199173/xukong-kouwen/pull/50)|[b1f3293](https://github.com/weiyu199173/xukong-kouwen/commit/b1f3293147ca5eb2c399612233b9c956e8ef6c70)|voice-draft-origin|借鉴|
|[#49](https://github.com/weiyu199173/xukong-kouwen/pull/49)|[a1b7b00](https://github.com/weiyu199173/xukong-kouwen/commit/a1b7b00666d1e519c5ef72874cdcb88cb15a4230)|playback-receipt-contract|待复核|
|[#39](https://github.com/weiyu199173/xukong-kouwen/pull/39)|[9b786e3](https://github.com/weiyu199173/xukong-kouwen/commit/9b786e3460b287adfefaccf86722d303fc4532f6)|frame-keyframes|借鉴|
|[#47](https://github.com/weiyu199173/xukong-kouwen/pull/47)|[c2fda83](https://github.com/weiyu199173/xukong-kouwen/commit/c2fda8310ee316d7c1fe64879251f3d1c41968eb)|isolated-voice-preview|借鉴|
|[#31](https://github.com/weiyu199173/xukong-kouwen/pull/31)|[34b03c5](https://github.com/weiyu199173/xukong-kouwen/commit/34b03c5bd56f6b33c8d4917e0760e9ec4b69b44e)|issue-26|待复核|
|[#46](https://github.com/weiyu199173/xukong-kouwen/pull/46)|[5c1bd71](https://github.com/weiyu199173/xukong-kouwen/commit/5c1bd718912efc934336409b59c6d70a5244243c)|timeline-flake-note|待复核|
|[#45](https://github.com/weiyu199173/xukong-kouwen/pull/45)|[d7ac427](https://github.com/weiyu199173/xukong-kouwen/commit/d7ac4277d36518f599fe33831d2256b37a1485ea)|step-release|借鉴|
|[#41](https://github.com/weiyu199173/xukong-kouwen/pull/41)|[281dc85](https://github.com/weiyu199173/xukong-kouwen/commit/281dc85cb656ed621cc02f0e9a250b6aec776ef2)|chromium-bin-optional|待复核|
