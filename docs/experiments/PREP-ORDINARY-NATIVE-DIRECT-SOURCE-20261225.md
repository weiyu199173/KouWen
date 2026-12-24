# 普通云端 ASR：原生明确直开源与 Host 受理准备

源冻结：`0e94fd92ad84b617de81480d1b398a45201f5a24`，tree `2f2b532965095b02ef4a72cddd8795649e9b5bef`；本机同树 `893a6f163c3c743d628eba4b92e6f7597ca81e3e`。父为已冻 fake-only 源 `92325f9636005332a0db84e77438e7d9dfddb85a`。内含开发期间确切 A 依赖（consent 和 official adapter），**正式运行只以最终联合候选为准**，不能将此独立较早依赖树作为真人入口。

真实形状源复用原 Capture、原 ordered reader、原 quiet gate 和同源 immutable prefix/final；仅独立明确原生 direct raw-audio approval 与该 approval 生成的唯一 DSH access 可选择真实分支。源首次打开仍由原本人开麦路由；准备不启麦、不加载本地 ASR/KWS。新源只读 bound 诊断，不随配置或开麦即宣称可发送。原 Host 只接受同 approval/owner/grant/source 的实际 OfficialAsrAccess 最新唯一完整回执；旧 fixture/任意字符串/通用 on_final 不可升级。原完整回执与原 scope/ordinal/本机 Event/绝对期限核对，关麦/撤回/旧源阻断后续原 DSH；临时回执仅当前字幕，无任务、不可直接执行。调用已发送不能承诺远端撤回。

原小球同原 DOM 样式，不新增任务泡。真实 bound 且 quiet/current 才显示聆听；临时字幕标识在状态 chip，字幕泡仅文本；错 receiver、未知 proof、Stop 后不伪装听/待命。旧入口与原授权独立。现有采样顺序只是软件序列，不能证明物理驱动点击前无样本；实际单次直开必须由本人另明示本次原音发送及潜在设备缓冲风险，不得用于默认后台待命。无电脑操作、Search、屏幕、文件及其他工具授权。

## 测试

- `python3 -B -m unittest desktop.qa.test_native_ordinary_direct_official.DirectOfficialGate -v` 2/2 (2.642s)；最终只读 source-bound 诊断后 2/2 (1.820s)。
- 独立 B 对 Python frozen `61fd5e291eaafd0c922cfed89c56cf85593b89ac`/tree `fb3043608d6d4030ca9eda89fb4edbe0f1ddb17f` 原断言 2/2 (2.530s)，仅数字 127 实际连接4、非回环0。
- 实际原 Host/实际软件 Capture scripted PortAudio 44.1k、synthetic native-shaped approval/key、两个固定官方 HTTPS 符号改由自有 127 TLS：正例实际 prefix+final 两次 ASR、一次 DSH 文字 POST、无 Search；负例 hold verified candidate 真关麦后释放，0 Messages。实际官方服务/用户 Key/真实硬件均0。无真正 SDK 子进程模型交换的证明（DSH frame exchange fixture），真实协议和 launcher 以 A 的最终组合另验。
- `node --test --test-name-pattern='direct ordinary source readiness' desktop/pet/tests/test_pet_split.cjs` 1/1，实原 DOM、两 mode；原两 JS 模块联合 `node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs` 85/85 (5.260s) 含此项，非重复相加。
- 初次新测试缺 A helper 导致 loader error，没有产品代码；随后实际真形态 gateway 资格错误，两个新 case 未进入设备/网络（六旧 fixture 通过）。修复仅匹配真实/fixture provenance；原真实 DSH gateway 的 is_loopback_fixture 为 False，明确真分支须正确、旧 fake gate 不放宽。保留首轮错误，不计为通过。

真实设备、真人风险确认与开麦、服务实际费用/回执、实际 native GUI 看感和真人识别延迟未验。这是独立候选准备，不等于旗舰完整连续操控。
