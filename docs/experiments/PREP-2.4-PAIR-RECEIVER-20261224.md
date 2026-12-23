# 2.4 隔离准备：有各自来源的两图逐次准入 & 真实锁 SDK 回环

基线 `50f8394dca6c4a49b311e642143772a9ef37fa9c`。旧[双图 SDK 对照](PREP-2.4-SDK-REFERENCE-PAIR-20261223.md)已证两图按序到达直连 SDK 接收方、正式生产原一图许可仍拒第二图。这次解决下一小段接缝：**记住已见证的两张源图，与实际接收内容独立比对；每次发送前检验同一委托的额外双图授权和仍然在场的来源。** 仍不把生产一图许可改成双图，不启用真实屏幕/麦克风、真实模型、真实费用或系统输入、不修改原宠/CORE/状态。

## 接点与边界

- 从现有 `ReferenceWindow`（同一 Origin、任务修订、合成语段/指针时轴，明确1个讲话时集与1个后续current）和真正 source Frame 开始。QA `RecordedSource` 只在原来源登记帧时保留两份 Frame 及准确序号/采样区间，以后不从待发图片反推期望。已选择的两图来自同一窗口见证/几何与短时当前源；双方各自的 PNG/解码 RGBA 摘要从独立源预先取得。缺的、模糊的、错源/错时间、过期或无显式双图委托则无许可；同像素图的 SDK 去重规则未证，首版安全拒绝，不因相同内容跨角色赋权。
- `PairRelay` 仅 QA：两角色分别复用原 `VisualRelay.file_body` 的严格解码像素、尺寸、去元数据重编码与受控引用机制，按实际内容而非 Files 到达顺序匹配，确切两个角色各一次；每次等待、连接与实际写入前再核对同一 Origin/当前语段/当前源/期限与独立双图许可。一旦未知/拒绝/撤销就退休整个接缝、不修补重发。Messages 只允许同一确切图例+目标与讲话时→当前两块图；拒绝颠倒、份数/摘要/引用偷换及工具。原来的单图中继不变，QA 不注册新产品模式/接收者，不能传正式 key；所有上游仍是固定 127.0.0.1 的独立虚构收件器。
- 锁定的官方 MIT [DSH](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/LICENSE) `DeepSeekHarness.session().run(SdkPromptContentBlock[])` 既有多图接口、`sdk-minimal` 和原禁工具 patch 保留；复用现有 `reference-pair.ts` 的进程内独立角色检查（本例 Node 配置由可信测试夹具提供，不是外部授权）。设备侧继续参考 [XDG ScreenCast](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html) 原窗口会话及 [RemoteDesktop](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.RemoteDesktop.html) 独立输入授权；本次无接线/外发到真实云。不捆绑社区多模态 recorder 或 AT-SPI 决策。

## 实证（2026-12-24，云端）

- `python3 -B -m unittest -v desktop.qa.test_reference_pair_relay.PairCases` **7/7（0.322s）**，全部为实际本机 HTTP relay→独立收件器，两个明确虚构 PNG。接收计数 Files/Messages：反序 Files 正例 2/1，Messages 仍历史→当前；缺双图同意与同像素不明确 0/0；错图 0/0，之后不复活；重复历史图 1/0；两图已收但 Messages 角色反置 2/0；第一张实际已被接收方读完即撤权 1/0；两张已收后原 source 退休 2/0。真正已发送的一图/两图明确计数，没有用拒绝回复抹去已经发生的发送。
- 云 npm ci 正常官方源出现 DNS EAI_AGAIN，未绕过；复用团队已验证锁文件一致的只读 SDK 安装（lock SHA256 `9cb0797e7d7cada8a00c20fa135ad9502af15824def99119478d5a66a714c1ab`，Node 24.24.0）。`KW_PAIR_LOCKED_SDK=1 python3 -B -m unittest -v desktop.qa.test_reference_pair_relay.LockedSDK`：本轮分开执行原两正例 2/2（1.713s）及新增单撤回负例 1/1（0.693s）；两正例各真实 SDK 2 Files/1 Messages，分别为真实 file 引用与两图404后内联；接收端独立解码确认讲话时→当前和对应确切目标/图例，实际固定文字仅“只观察”。第一张真实 File 已抵达后撤回，真实 SDK 不返回本次成功文字、独立计数保留1/0。没有真实模型推断能力、语义理解或屏幕操作。
- `python3 -B -m unittest -v desktop.dsh_visual.test_reference_pair_boundary desktop.dsh_visual.test_scope_relay` **6/6（0.217s）**：正式生产原单图限制、错图、第二张到达/角色偷换、撤回、元数据剥除及按请求刷新归属均仍过（原代码无变化）。上述组分别记录，不相加换算旗舰进度。

下一步仅当真实同一声源/指认的明确范围、指定两图的逐角色许可与当前原生准入都能正确关联，并获真实模型、接收者、留存和费用授权，才接正式入口。实际多种设备/图片相同或SDK混合fallback、真实模型语义/视觉能力与应用结果尚未验。不得把独立 QA 当作正式二图外发许可，不得在一图批准时拼贴或另起SDK规避。2.2红、2.3/2.4/2.5黄，其余验收不变。可仅撤回独立新增的 QA 文件/说明，不将已发生的模拟发送或将来真实副作用当作可撤回。
