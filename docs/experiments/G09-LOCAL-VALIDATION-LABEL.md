# G09 · 本机校验没通过，不显示「已完成」

固定主线 `ed4f7a4f5bdea9e38400239f0fe20574525940e0`。不涉及紧邻的已接收/未确认、审批卡、草稿领取、提醒策略或网站。其他分支 #151 只处理独立网页的等待计时，不是这个桌宠入口。相关旧改分别用可信结构区分澄清、聊天和任务回执；本例补一个未覆盖的分类。

## 主线复现

使用真实本机 Host 和一次性 SQLite 档案，手动输入「把第 999 条记忆改成：项目代号是虚构灯塔」或「把『虚构的不存在的清单』提醒改到明早九点」（名称请用实际输入 `「…」`）。消息正常被 Host 接收，助手明确返回 `invalid` 类型，正文说明未更正/未改期；没有改动记忆、提醒、结果、对话或其版本字段。主线面对该类型的期望失败是：显示「已完成」而不是「未执行」。

## 只改显示，不改处理和权限

保留 Host 阶段 `done`、原正文、HTTP 提交语义和任务状态。仅对内置本机解析器返回、带非空文字的 `kind=invalid` 给出展示标记 `replySource=local_validation_rejection`。前端只在相符的 `done`、无任务 ID、没有当前回执时显示「未执行」；仍可阅读原来的具体原因。未用正文关键词判断，也不让模型选这个标记；模型返回逐字同一段文字仍显示「文字回复」。原样保留已确认任务、正常聊天、正常提醒、等待、澄清、用户明确清空最近对话、丢弃迟到答复、原应用结果未核对、以及收到旧任务取消回执后的上下文。不会生成操作、权限、请求、自动重试或真实消息。此提交不改变样式及旧有动画；其他结构尚未区分的本机结果不在这里猜。

## 复跑和结果

```sh
python3 -B -m unittest -v desktop.qa.check_local_validation_label desktop.test_review_text_block
set -o pipefail
python3 -B -m desktop.qa.check_local_validation_label --fixture | node desktop/qa/check_local_validation_projection.cjs
XUKONG_DRAFT_FIXTURE="$(python3 -B -m desktop.qa.check_draft_handoff_feedback)" \
XUKONG_REVIEW_FIXTURE="$(python3 -B -m desktop.test_review_text_block --fixture)" \
  node --test desktop/pet/tests/*.cjs
```

Linux 云端 CPython 3.12.16、Node v24.24.0。使用临时档案、真实本机 Assistant/Host 和控制中的本地模型/执行器元数据替身，空结果查询保持只读；等待中清除的对照使用第二个本机 Host，仅对同一份虚构档案。不接真实模型、系统应用、设备、用户资料或浏览器。Node 实际 pet.js 与 HTML 在最小 DOM 替身上验证，包括同字面反例、来源错误、旧回执和零派发命令。
