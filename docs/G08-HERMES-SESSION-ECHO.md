# G08 · 桌宠 Hermes 回包与会话绑定

基线：`8f127e2bd648860cd26195b929c06493214008ea`。两大核心中的桌宠与 Hermes 一体化。

**问题与用户变化**：Hermes 网关返回 HTTP 200、完整文字和一个格式正确但属于另一会话的 ID 时，旧桌宠会把文字当作本轮答复，并把下一问续接到那个 ID。现在只显示属于明确发出会话的答复。无法确认时沿用现有“服务端结果未知，未重试”，下一次显式发送才开启新会话。不会凭网关文字确认任何系统操作。

**设计与范围**：按 `docs/SUPERVISED-HERMES.md` 固定的 Hermes 兼容 API，明确指定的会话 ID 在非流式回包回显。网关仅接受唯一且与所发完全一致的响应头；缺少、畸形、重复和不同值均不接受。不改正式 `--hermes` 入口、文字请求、进度状态或停止机制，不新增 API、重试或工具权限。

**验证**：在正式桌面 Host 和网关适配器之间使用两个本机回环 HTTP 入口，以虚构文字对照。原版对“另一个合法会话号”误报 done，另外五项对照通过。修复后六项均通过：正确回显保留会话；错会话号、漏回显、畸形、重复同值、重复冲突值一律不展示答复；无自动补发、无桌面任务。现有普通听写、显式撤回及本机接管按原路径复核。

```sh
python3 -B -m unittest -v desktop.assistant.test_hermes_session_echo desktop.assistant.test_hermes_gateway desktop.voice.test_local_asr desktop.voice.test_passive_draft_handoff desktop.voice.test_passive_draft_withdrawal desktop.voice.test_passive_voice_stop_scope
```

**已知边界**：有意不兼容不回显请求 ID 或重写此头的代理。没有真实 Hermes 或语言模型、实体麦克风和系统操作；真实 ASR 固定音频语料未安装时跳过。即使回显一致，也不能证明服务端没有工具副作用，不能当作工具或系统读回回执。
