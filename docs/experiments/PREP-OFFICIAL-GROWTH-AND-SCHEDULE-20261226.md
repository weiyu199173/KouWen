# 人格、经验成长、长期任务：复用正式官组件的下一条主线

独立软件准备（非修改当前真人联验）。基线公开
731e3c1aaf72a83386b02da84aac4be4e2a36b80 /
8f93b8e5776b096270b6b8c84200e4e437ae22b4；CORE、TASKS、56状态、
原 P7/记忆包/默认权限和正式界面完全不动。

## 真正已有的官能力 / 仍缺的叩问能力

逐文件核官 [alpha.1](https://github.com/deepseek-ai/deepseek-harness/tree/e018ed8b99eca2bef24dcd5299146e4e9ab002c4)
及 [alpha.2](https://github.com/deepseek-ai/deepseek-harness/tree/22f5e5ba5fe4990824a6d5101e75d752763d9ac0)：

- **人格（5.1）**：现 P7 cordis.patch.yml 已实际注册唯一官
  kouwen-native-text 官方 dsh-agent-preset、dsh-persona（固定诚实身份
  prefix、complete:true/no default runtime context）。真实 P7 对该系统
  文本有精确请求/最终 wire 核验。官方 packages/preset/agent-preset/src/index.ts
  两版 blob 2e718fa4543e6fe6e0c562044bf20e372000b071；
  packages/preset/persona/src/index.ts 两版 f534213e868f14a936fb474e51a1835f624dec14。
  官 preset 控制 Agent 的子插件，改变声明仅作用于后来新建的 Agent；
  persona 系统段为 Agent-scope 真实 prefix/suffix，complete 会抑制其他
  系统段。不需要人格模型或另一 Agent，但当前固定句不等于称呼/
  性格/声音/跨重启、换模型适配。新正式完整 preset 应同一稳定人格
  identity 与所选档案，使用现有官设置入口保存用户明确的昵称/语言/
  风格；安全前缀不随模型改变，昵称等只作为受控值而非任意新指令。
  模板插值需审计，不直接把原记忆拼成 system prompt；新配置版本与
  原请求/最终 wire 同一核验，当前 1M P7 独立回退。
- **记忆/自动经验（5.2–5.6）**：既有明确原 SQLite notes/profile/
  project、来源时间/更正/CAS 与本次独立官明确记忆闭环是事实存储，
  不等于自动从所有对话、操作和录音提炼。原官 dsh-skill
  packages/skill/skill/src/index.ts 两版 26cf15277b9d1a701fcf3e49b2dd8202690531a9；
  skill-filesystem/src/index.ts 8311da1ff18679bf7204492a0e71f3562a41c0a5；
  tool-skill/src/index.ts 4cc0cd4b6a17509401a35fcc3e83340147c5f021。
  已有 SkillRegistry provider、按需查询、项目和用户来源、同名优先级、
  userInvocable/modelInvocable、官方 SKILL.md 文件发现与 watch、原
  官技能目录/按需调用；没有“自动从实际核验动作学习”的前提判断。
  经验不是第二 note DB。先从原 linked action 独立核验的真实成功/
  失败证据和用户明确示范，自动提出目的、适用范围、判断、验收的
  候选；区分用户事实与模型推断、来源、可信度，用户可删/改/拒。
  沿原同官 Skill provider 保存获准的 SKILL.md（私有明确根、关闭
  跟随链接、不默认扫描其他项目；未复验时禁止 model 自动调用），
  不存旧屏像/坐标/账号，不附带操作权限。下次在真实新页面重新
  观察并独立读回；可复用的才升级为已验证经验。原 CAP 及任务
  Stop 不从技能读取。
- **长期任务（4.5/4.6）**：原官 dsh-schedule 已有 Host 级持久 plan、
  create/list/catalog/view/history/edit/run，目标 existing Session、
  new_once 或 new，定时/周期/daily/weekly/cron/rrule，expectedUpdatedAt
  CAS、schedule/changed、本地投递历史。官方
  packages/schedule/schedule/src/types.ts 两版 841c66507e48f31c93869cb19dcefe182f071ae9，
  tool-schedule/src/index.ts 两版 50022bcca4376bc6c667f9895b532c47d94952be；
  schedule/src/index.ts alpha.1 f39103d0a14c83a71cb6856704868c4e6ea3cf30
  →alpha.2 0867eb598dc10f3ca6e6cfec884c3b8f02a01dc5 的代码差为
  workspace/session-stop 单 ID→多个 ID 串行删除预定，去除该路径原
  变更通知。现官方 Automation UI（packages/client/ui-schedule/README.zh.md
  alpha.2 blob 54e4cc480ba6cdc6ab9531855de60b0fca9bd538）已做真实任务
  规则、暂停/恢复、CAS冲突、运行记录分页、同现有 Session 导航。
  应完整复用，不另造调度员/列表。原
  [rc4实际3次重启持久调度](PREP-DSH-OFFICIAL-SCHEDULE-20261224.md)
  已证收件与错过合并、暂停、CAS、一次模型收件，不是生产启用。

长期授权硬缺口：官 runtime.ts alpha.2 50aa20dcebbd2c2b86a7a28f88d70c96b36242a5
recoverOutstandingExecution 找同 messageId 的待收件重新唤醒 Agent，
send 只有 source.kind:schedule 与真实 inbox 持久 ack；单 messageId
可合并多个计划，executionActive 仅表示复用目标队列/执行。进度、
停止、费用及目标核验不可由 Plan 或 Agent idle 推导。现 P7 独立
明示单轮，计划交付即运行不自动合法。下一同官正式长期授权应在
真实同 Session 原 pre-step/wire/action scope 验本次 delivery id、
exact任务、期限、预算/当前 source，违规收件可留历史不可启动实质
模型/输入。原 Stop 即时撤当前授权，暂停未来独立 CAS；正在/共享
收件以同会话原停止（不能删除另一计划任务），未知结果不续发。
跨重启默认告知并等待本人；只有原明确持久约定及当前性复验才允许
新交付。官 runtime 已有 deliverSource/AutomationCandidate 受控条件
来源，下一监测挂原正式感知门和有限事件判定，不增独立 scheduler
或永久采屏。

## 本片首次可复用实际接缝

packages/xk-agent/experiments/native-schedule/observe-current.mjs：
内部同一原 owner proof/opaque scope，只读 exact schedule.view 和
history(limit:1)，两次 view 对账，原 live Session 不自动激活。
实际 current Session 事件按 lastDelivery.messageId 核到同 turn：
“已投递”“排队/运行未定位”“同会话观察到运行/轮次终止/混杂/未知”，
始终 goalVerified:false；不外露标题/正文/完整历史/其他任务。
显式授权 future-pause 仅当前 CAS，排队/运行拒并返回同会话管理，
拒绝过期旧票和不明状态，不做 Resume 或自动执行。原官 UI 已有
恢复和计划控制；正式持续授权未完成前不能擅自启动。

一次获取当前 alpha.1 dsh-schedule、dsh-storage-json 两小包的
registry TLS 连接实际超时，当前版本新服务未装，不重复下载/
不冒实际服务测试。沿现有已锁官方 alpha.1 101包 runtime（原
b0a268d9... 完整 package-lock，Node 24.24.0，无新增依赖）
用 observe-current-fixture.mjs 实际 AgentLoop/SessionStore 和
createUserMessage(...source.kind:schedule) 产生真实同 Session
事件；Schedule catalog/ack、CAS service 为明确形态替身。
实际3模型流（仅 in-process 虚构 adapter、外部0），当前运行/结束
不冒目标成功，实际同 turn 人工 steer 混杂退为 ambiguous，错目标、
撤权、旧 CAS、运行中 pause、假批准拒；明确未来 CAS 替身仅调用
一次。无计时器、无新 DB、无真实 Schedule 长期启用。此前实际 rc4
持久测试独立保留。

复现：在上述独立 runtime 复制
packages/xk-agent/experiments/native-schedule/observe-current-fixture.mjs：
node /absolute/runtime/observe-current-fixture.mjs /absolute/checkout。
明确此软件证据与真正官 Automation service/本人机验收区分。

## 下一批集中用户验收（非更改正式任务状态）

1. 唯一官设置设定显示称呼、中文简洁和固定人格；同官新/旧会话、
   模型切换、重启保持身份，实际语音同一角色；更正后不再使用旧
   称呼，不改变工具/费用范围。
2. 完成一个真实、独立读回已验证的虚构示范；显示自动生成的
   可查看经验候选/依据，经允许进入官方 Skill 目录；换一个用户
   之前未见页面仍先观察再执行/核验；可拒绝、改、删，不借旧屏幕
   坐标或原授权。
3. 正式 Automation 创建一个已批准的短定时及周期任务，指向
   当前已核原官 Session；到时气泡真实接收/执行，官工作台可打开
   同真实会话和运行记录；只有实际目标核验才显示完成。暂停/
   停止/恢复各真实，跨重启默认未完成询问，明确持久授权和当前
   目标有效才按约继续；任一个任务结束不影响其它活动任务。
   先无副作用任务，再另经原范围批准实际 API/监测/输入。原
   正式 R7 和 56 个阶段不变。
