# 独立根模型：格式修正及可读反馈（独立候选）
 
基线 046a76af0912f7fd6cca18d1be4e87f26283f289。真实测试中，用户请求操作电脑时看到“模型返回的答复或任务格式未通过核对，没有派发工作。”旧源码仅在收到 kind=root-model-text/status=completed 的签名完整正文、原 RootIntent.parse 拒绝时发出这句话。无原模型正文可采，不推断究竟哪个字段错误，也不宣称浏览器/系统设置已经打开。
 
锁定官方 DSH 0.4.0-alpha.2 (22f5e5ba5fe4990824a6d5101e75d752763d9ac0) 的 packages/llm/llm/src/types.ts (f7ffde1badad86692f4a56b4aeb5ff9a3b6c30a5) GenerateOptions 没有 response_format/schema；packages/llm/llm/src/index.ts (d214f8d32d557effa104ff76647cc609cf2a0514) PreparedLlmCall.stream 单次使用。继续通过原真实官模型调用，不猜参数、不另开模型、无Agent/Session/工具。
 
- 只接受原有精确字段及单个完整可选 JSON fence；无提取局部 JSON，无丢弃额外字段，无制造执行权限。明确无派发且已经正常完整返回的纯格式问题，当前授权、provider/model/effort/config 都仍相同，至多重新准备同一路由一次。修正提示只包含固定类别，不反向发送原错误正文；原授权当前输入和已披露上下文的同一或更短完整后缀，无设备/派工/外调工具。任何流断开、非 stop finish、认证、未知结果、旧任务/目标/能力拒绝均不重复执行。原 Host 的上下文、授权、CAS 和实际执行回执一律不降低。
- Node 的确定格式拒因经原 HMAC 回执现有 status 字段传递，无新诊断文件；Python 保留唯一真实原 RootIntent 验证，并给出固定类别（JSON、重复字段、kind/shape/fields/value、不可用能力、先前任务、目标、原文记忆、计划等）。用户看到简明事实提示，不显示原模型文本、私密输入、凭据或内部代码；详细类别只在原独立根诊断字段。
- 该措施修复可证软件格式断点，不代替真实视觉安全准入。应用与设备是否实际操作成功仍需真实独立回执核验。低延迟 Root 推理另行检查官方可选模型元数据，不改变本候选的 DSH 用户选择及视觉配置。
 
软件：原模型 adapter 旧定向红 1/1（完整格式异常直接返回），本候选 Node 原及新 21/21；原 Host/SQLite/解析/计划 72/72（虚构数据，无模型API、无真实输入设备）。未做真实 provider 或用户本机验收；2.2/R7 不变。
