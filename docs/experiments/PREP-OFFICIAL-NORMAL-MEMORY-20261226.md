# 正常使用的同官自然记忆（独立 alpha.2 候选）

基线 b57bffe37f6a8bfb859584eeb54eb31067baa217。原 P7/试验顺序与
旧 preview.3 包可独立回退。本片只新增/修改独立记忆包和公开软件
preflight，不改主线、原 Host、普通模型、真实用户档或默认权限。

## 软件入口和用户体验

- 原官方正常配对完整用户输入→原签名 carrier actual 已验证票
  →classifyNormalMemory(text)；非明确记忆（如普通网页查找、单纯
  询问记住了吗）仍原官 Chat。明确自然记住可在语句尾部（例如
  “我喜欢暖铜，记住”），按明确内容存；查回、更正、忘记同样可
  直接表达，不要求新用户命令语序、测试顺序或前序模型已答。
- createNormalMemoryOwnerConnector({ctx,owner,selected,
  verifyCurrentRequest,currentOwner}) 复用原同一 selectedMemoryConfig
  和原真实 CommandRuntime。verifyCurrentRequest 必须由原实际
  正常 private owner carrier 核已认证的当次 nonce/taskId/revision/
  requestId/goalHash 与实际选中 Session/Agent，返回该受信内容
  加 same sessionId；whole complete text 的 hash 必须精确。
  currentOwner 再核同一原签名票/真实 Agent/Session/选档和本人仍
  当前；不依赖此前一个 M、旧 completion 或另签第二套传输。
  run(owner,{raw,text,agent,citation},actualSignal) 返回同官
  真实 native command/run + command/done 独立 M0 回执，allow
  真实 Agent idle/running；其它任务事件允许并存，只核实际本次
  exact commandId。普通模型实际配置、工具、推理、费用不由记忆
  入口固定；无240s批次、64次试验上限、固定两步或强制语音顺序。
  helper 自身的原本机进程 watchdog、用户撤回和一次请求拒重复
  保持，未知不自动重试。
- 查询只取本人明示匹配，一条显示、多条只返回编号/数量；自然
  正确匹配/忘记先精确 local lookup (不显示正文) 取原列表 CAS，
  单条才更改。刚核对的最近一条绑定原当前会话/Agent，同一
  CAS 检验；含糊旧编号、不明指代、全部或多个匹配不自动变更。
  已忘原记录不删除历史官 command 显示，原模式没有自动送全库。
- 未知的自由语义留原普通模型；可选官方自然模型工具
  attachNaturalMemoryIngress(normal:true) 继续使用 exact current
  user insertion/真实 ToolRunContext，并允许模型在本人当次明确
  召回的文本中逐字缩窄查找词；不允许模型决定新的保存事实、
  任意档案、检索全库。实际 provider 检索/历史授权和现正常
  carrier 模型工具挂接仍待单独真实闭环，不默认开启。

## 实际与兼容证据

真实锁 alpha.1 AgentLoop/Controller/CommandRuntime、两实际
独立 Agent、83 次实际原 SQLite 操作（含超过64个明确本机查询）
与1次现成正常普通模型流（in-process synthetic adapter），
记忆模型0。没有前序回答也能保存；普通任务真实在途时另有保存、
召回、更正均成功，原实际普通模型3072/high不由记忆限制。新
Session 找回、自然更正/忘记、多匹配拒正文、旧票/撤回拒、普通
查找不截走。原官方模型工具 fixture 35流/18实际tool/11原库；
原2+3纯规则和原官CommandRuntime10回归绿。所有资料虚构。

alpha.2 官方 tag 22f5e5ba5fe4990824a6d5101e75d752763d9ac0：
实际公开源 CommandRuntime e938bede34827612ab1bcf8d452ceef0e4c240e9、
ToolRunContext contracts 3b44695707d99023d172670e546f6a6c37711fcf、
AgentLoop agent.ts c07836b886c743aa38fff613d7d9e6c8d2535b38、
AgentRegistry 331545381a3659038b44c038ba9119ba28fab9ec 均两版
相同；Controller整体 fe0a72ce... 变，实际 prompt 方法仍同；
testkit alpha.2 f7a37fdc... 改内部 ctx.agents.create 而外部
h.create 契约同。根实际公开完整官 α2 AppImage/ASAR 读取主 JS
指纹：official-alpha2-artifact-lock.json；Commands、Tools和
CommandRuntime 所用除 Cordis 外9依赖的 compiled JS 与之前
已实际运行的官 α1 主JS逐字相同，Cordis为4.2.2-alpha.4新编译。
当前云新α2 npm一次实际DNS超时、未重复安装。旧α1实际证据
不冒完整α2运行。

1b 的真实官网完整 AppImage/ASAR锁用于新纯软件 preflight：
在基于官方公开已验 alpha.2 app.asar 的授权环境，从仓库根：

    python3 -B -m desktop.qa.prepare_official_alpha2_memory_modules ABS_PUBLIC_APP_ASAR ABS_NEW_DIR
    node packages/dsh-memory-commands/test/official-normal-command-shipped-fixture.mjs ABS_NEW_DIR/node_modules ABS_NEW_DIR/pins.json

extractor 校验 ASAR 完整 SHA/尺寸/build 与逐11包 manifest、实际
主 JS hash、每个提取成员内置SHA；不打开实际官应用、不读用户
档案。fixture实际官 Cordis scope 和 CommandRuntime，2虚构
Session事件替身+原SQLite；cloud现α1实7原库/M0绿，actual α2
须实际根授权环境运行才确认。完整真实普通 AgentLoop α2、安装/
原 paired carrier/真人尚不能拿此预检替代。所有外发/实际设备0。
