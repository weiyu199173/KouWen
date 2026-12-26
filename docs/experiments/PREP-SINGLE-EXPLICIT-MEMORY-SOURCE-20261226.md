# 原本机文字入口：单条明确记忆的来源查看（5.1/5.2 局部）

基于 [adc6d0f](https://github.com/weiyu199173/KouWen/tree/adc6d0f090c6f2b12340bdcf4a32fe7b38f22a60) / tree fc64fc75f0443d0302853532a030f2bee779aa49。不修改 CORE、56 项或 R7 验收。

## 先查原官方人格，不另造第二 Agent

官方 0.4.0-alpha.1 公共固定 tag [e018ed8b · persona 源](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/preset/persona/src/index.ts) blob f534213e868f14a936fb474e51a1835f624dec14（实际公开 tag，不冒已安装原 build 的同源码）。原 dsh-persona 由所属 preset 的原 systemPrompt 注册前后段，支持 complete 前段及关闭可选 RuntimeContext；[官方原说明](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/preset/persona/README.md) blob f035767f0d1ebfb60f6dcbe2f17f4e11c3b0ae46；[实际 system-prompt](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/core/system-prompt/README.md) blob 9889f07f9d6abed89486352fbd79f690a1b964ee。动态配置变化在正式 session 后续组装形成自己的系统文本更新，不能将更新后的 persona 假称原已承诺的固定旧请求。

原 P7 已用此官专属 preset，固定产品身份与真实文字任务不装作设备执行；当前 contract.mjs 中 PERSONA、cordis.patch.yml 中 persona prefix、最终 wire-fence.mjs 对同一常量的要求真实逐项一致（静态 Node 核对成功），complete 与 includeRuntimeContext:false 保持。旧 P7 原 Agent 选择固定 provider/model，原包和单次权限不改，插件目录 Git tree d1ad29f52da842520b45bfb29caec611f1282e3b 与基线完全相同。现实际代码没有可设置称呼、性格、偏好语言的通用结构，也没有跨模型后已验人格连续；原独立本机纯文字模型的系统文明确默认中文、P7 固定身份并不规定模型实际语言。不得把提示词、任意用户旧记录、模型应答或原笔记解释为已配置人格。未来需要原角色配置、由同一受信官方 preset 组装、准确请求/隐私授权及真实语言体验的独立验证，不改现 P7 包或放宽固定系统/模型/工具/接收方门。本轮未安装或发真实官方任务。

## 一个现有用户可见缺口及最小补齐

原 notes(id,body) 保存和更正已记录 note_explicit_meta（来源、实际本机 UTC 记录时间、观察修订、已知首次时间）；普通「查看记忆」仍只有编号和正文，无法从原用户入口看到这些事实。实际旧代码先用虚构笔记保存，再问「查看第1条记忆来源」，原无自由模型时得到 unavailable、无来源，已独立复现。参考此前 [05c75af 独立来源候选](https://github.com/weiyu199173/KouWen/commit/05c75af21816cad76d0baa7a01b558e576e28003) 的固定 metadata 校验/UTC 格式，不引入整份长列表、旧确认摘要机制或新表。此处保持原短列表编号、正文和旧更正／删除行为，按确切编号读一条：

- 「查看记忆来源 1」「查看第1条记忆来源」「查看第一条记忆来源」等原编号规则。直接原普通本机 Host 文字入口，「你能做什么」原帮助提示可发现；缺/零号提示明确说明，不存在或已删除则不猜。
- 只从原本机已存在精确档案的一次 SQLite mode=ro 读事务取得单条正文和现有来源。只有实际原保存/更正记录给出明确来源、UTC、观察修订和首次保存；旧/非法未知不补造。只展示本机记录事实，不代表模型推断、用户身份或正式官 Agent 的人格设置。
- 正文多行独立前缀，既有 400 字以内全文，历史异常较长明确截 400 字，不增加全档案传输；查询无写入、迁移、新字段、任务调用、工具或模型请求。原 Host 使用现有查询归属，不新增权限。原正式 P7 text-only 单次输入仍是另一个经本人明确授权的完整 DSH task 入口，不拦截/reinterpret 为本机查询、不新增旁路，不宣称官方设置或人格接通。

## 实际软件复核

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v desktop.assistant.test_memory_source_detail
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -q \
 desktop.assistant.test_memory_source_detail desktop.assistant.test_explicit_note_metadata \
 desktop.assistant.test_memory_fact_epoch desktop.assistant.test_memory_commands \
 desktop.assistant.test_memory_edit desktop.assistant.test_memory_list_review_fixture \
 desktop.assistant.test_delete_question_guard desktop.assistant.test_session desktop.test_local_reply_stop
```

新 6/6（0.065s；后补原 help 断言），同最终源码联合 **58/58（1.121s）**，无 skip。真实 SQLite 临时虚构档案、原实际 Host 数字 127 HTTP /api/command 与 /api/state，并非另造 UI/工作台：实际明确保存→选择编号→看到来源和正文→正式原按号更正→新来源及正文；旧 UTC 首次未知/旧无 side table 不迁移，读取时 DB 原字节不变，长短中文及正文伪字段分隔，缺、零、已删除、档案替换拒，原普通列表不变；通过真实普通 Host 的能力提示和详情输出，原已用文本模型替身未调用、执行器0、未写 recent。实机显示、正式官设置/Agent 接入、真实语音和模型语言行为仍待联合验证，未使用真实用户资料、账户、API、麦、屏或输入设备。不改变用户数据保留或授权范围。

## 独立复核发现的迟到旧档案边界及修复

原候选 [6b412fbe](https://github.com/weiyu199173/KouWen/tree/6b412fbeb0f9d5801aa976e18a6d170b08a94d6b) / tree 6570cbc968c547973fcba54cc39782562a3f076e 已保留。独立 C 发现真正普通 Host 的迟到发布：原 Assistant 单条查询读事务及其前后 file identity 均通过，随后在返回 Host 前保持结果，原本机虚构 DB 被另文件替换，同路径旧内容仍显示。新增两项相同真实 HTTP 回归在上述旧生产代码实际 **2 项失败（0.105s）**，分别为迟到查询发布和已经显示后旧文件被替换。

仅在此次新增单条 memory_source 结果使用原 Host 当前档案归属及内存私有 publication witness：
- 原 scoped lookup 在读之前及正式返回时还核原 Assistant file identity；已观察不匹配不显示旧资料。
- 只有本次真实新单条读取结果对应的当前 Host view 才保有原进程内 profile/path/detail 引用（不新增持久内容、字段、权限或 renderer 入口）。原 snapshot 最终返回前重核同一 current view/文件；若观察到替换，清除旧内容并提示「档案已变更…请重新查看」。旧快照不会清除新请求的 view；已观察失效后即使旧 inode 恢复也不能自动复活此前旧显示，须明确新查询。原同一 Host 的新文字/更正仍取代原显示。此片不另加旧记忆编辑确认摘要、跨进程同文件内容版本或其它查询的新机制。
- 修复后同两反例和原6共 **8/8（0.201s）**；同上一节联合命令最终 **60/60（1.353s）**、0 skip。仅真实云端虚构 SQLite 和原数字127 HTTP，未使用真实档案/用户设备/模型；原 P7 包、原数据保留、权限与既有 56 状态无变化。
