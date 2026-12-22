# Sonoma TextEdit 只读元数据资格探针（不等于编辑器验收）

基线 `0961f91c3f8aa9c93cd131a4ddc62dd099c7d034`。这是单独的 QA 入口，不修改开发候选、Host、WK 来源、应用前台策略、权限设置或发行版。目标是回答最小的问题：在一台已获批准、隔离的 Mac 14 普通用户图形会话中，当前 TextEdit 是否真的能在一个人工新建的标准空白文稿上返回我们需要的同一编辑区的 AX 只读元数据？

## 将来仅在授权的独立试验台运行

在目标构建、架构、源码 SHA 和锁定 Python/PyObjC 环境记录齐全后：

```sh
"$QA_PYTHON" -m desktop.smoke.macos_textedit_metadata --confirm-isolated-read-only
```

前提是专用、干净、没有任何私人文稿的 Sonoma 桌面。该解释器如尚未具备已批准的辅助功能权限，记录缺项并停止；不弹出授权、不更改权限、不以提权运行、不绕过。TextEdit 由操作员事先在专用桌面用正常系统方式打开，不允许恢复已有文稿；先保证它没有任何窗口，把验收终端放在屏幕一侧，让输出在 TextEdit 前台时仍可见。可在这次验收前由操作员手动处置锁定/打开文件选择器等干扰；工具绝不代做。

启动后 15 秒内通过正常应用切换把已经运行且没有任何窗口的系统 TextEdit 带到前台。若点击 Dock 会让系统恢复窗口，应使用正常应用切换，或记为当前平台基线不满足；不自动消除干扰。只在看到 `baseline-no-windows` 后，从一直位于前台的 TextEdit 手工选 **文件→新建** 或 ⌘N 一次。12 秒内完成，不再聚焦终端，也不输入、切窗、保存或关闭。无需敲 Enter 通知工具，手建新窗就是该阶段唯一输入。若基线先看到已有文稿，只取窗口数量就拒绝，不试图识别它们或读取任何属性／内容；无窗必须由实际空清单和不存在焦点窗口共同证明。

唯一通过状态是 `metadata-observed`（退出码 0），代表：原来那个前台系统 TextEdit 的正确信息、同一运行代际和 PID 仍在；只有一个新出现且保持同一保留 AX 身份、无已知路径的规范无标题标准窗口；焦点同在这一非最小化窗口和唯一所属的 AX 编辑区；生产候选的只读批次在该区得到严格布尔真和整数 0。窗清单、焦点与应用身份最后还要重查，同一候选资料不能太旧。AX 属性不可证、零窗口证据失败、权限拒绝、应用变更、窗口换掉、晚到或多个窗口皆非成功（退出码 3）。在日志中只记固定状态，不记录 PID、窗口/应用路径、标题、对象 ID 或 AXValue；无授权效果的字段始终为假。程序只用系统只读身份与元数据接口；既不激活或启动 TextEdit、不发送按键或菜单动作，也不写入、读取 AXValue、保存、关闭、接入 WK 或控制其它应用。

样本仍是非原子前台/AX 观测，不证明不能在两次采样之间离开又返回，不证明交互控制台未锁或所有路径均无持久化，不证明未来写入/读回成功。现无获准 Sonoma 实机，现代 macOS、Linux 或替身都不是此验收的实测。下一阶段需要分别记录原生 Intel / Apple Silicon 的这份固定病例，之后另行授权并测试写一次及独立读回，最后才是明确绑定已审批来源、撤销和实际跨应用工作流。

## Cloud 合同检查

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  desktop.smoke.macos_textedit_metadata_test desktop.execution.test_native_textedit \
  desktop.execution.test_editor_draft desktop.smoke.macos_source_test -q
```

最终 78/78（新增 13 项，既有 sandbox Chromium 固定 DOM 单独跑通，不能算真实 Mac 试验）。实际 Linux CLI 仅返回 platform-unavailable（退出码 3）。新增测试覆盖人工基线、已有窗零读取、真实焦点被替换的模拟、未知/拒绝／不完整都不出正状态、多个窗口、晚到元数据、固定状态及不可访问 AXValue/原生动作；另可运行仓库已有 Linux Chromium 中固定合成 DOM（它不是 AppKit 或 WK 的证据）。

