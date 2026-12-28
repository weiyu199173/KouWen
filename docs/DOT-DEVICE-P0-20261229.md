# Dot 真机第 0 轮 · Linux 准备记录（2026-12-29）

基线：main `269c425401542310295f41239d61f208859db803`；独立测试分支 `agent/dot/device-test-20261229`。阶段 2.2 仍未正式验收。原本机设计工作树有 32 个未提交条目，另建工作树，不覆盖、不回退、不清理原成果。权限与顺序按 [主控真机工作单](DOT-DEVICE-PLAN.md)，正式 VIS、CORE、R7 不改。

## 已核实（本机设备元数据或实际软件）

| 项 | 结果 | 备注 |
|---|---|---|
| 系统 | 通过 | Ubuntu 24.04.5 LTS / Linux x86_64 / GNOME X11，Intel i5-5350U 4逻辑线程，7.7 GiB RAM |
| 原生系统依赖 | 元数据通过 | GTK3 / WebKit2 4.1、PipeWire 1.0.5、PortAudio已存在；用户 namespace 与隔离 network namespace 通过 |
| 显示设备 | 元数据通过 | 单内置 X11 1440×900；实际新 native metadata-only 报一个 eDP-1，ID 1，64位十六进制签名形状。签名留本机，用户确认、有效帧及物理输入另验 |
| 收音设备 | 元数据通过 | HDA Intel PCH/CS4208 Analog、PipeWire 默认内置 source；未开麦，未录音，未作 ASR |
| 恢复档案 | 本机重新发现并保全 | 历史 Stage 9 私有成功归档仍在本机，独立只读用途备份约 1.1 GiB；原与副本 zip SHA256 相同，runtime-restore 全部既有 SHA256SUMS 校验通过。历史证据私有保留，不提交、不上传，不凭旧产物替代新主线。 |
| 固定上游 | 通过 | Freefall 9c899c04a16f013cac4e5ec325580dcf4c4253e4、MiniSkydive ea8252910bd03098c0fe0563aabea74e0f2f65fd；CI verify 精确版本、许可证与干净源码 |
| Python | 通过 | 3.12.3 独立 venv，固定依赖，补 socksio / PyYAML / sounddevice，pip check 通过；按 prepare_engine 新构建 Freefall wheel，实际 -I 导入新 freefall/computer_engine/runtime/session 与系统 GI 成功。未下载本地模型。 |
| Native Rust | 构建通过 | Rust 1.98.1，锁定依赖的 Linux X11 release（默认 features，未编译实际 PipeWire）完成；ELF GLIBC max 2.39，4,542,080 bytes，SHA256 d1cd61ca7cacc44bc6c63ae66d2e8f39e2d08e412d13e31d46e835806274017c。 |
| DSH 官方 | 部分 | 固定 alpha.1 AppImage 411320769 bytes，SHA512 与原 `_image` 精确匹配；官 CLI 0.4.0-alpha.1，bundled Node 24.22.3；官包内 speech-to-text-deepseek / experimental-speech-to-text 均 0.4.0-alpha.1 |
| 官方隔离 profile | 软件/安装通过 | 第一次离线初始化失败（只读临时目录），第二次独立只写临时目录、隔离网络初始化成功；有界退出 124（非正常真实运行验收）。官 CLI 离线安装本次 preview.7 bridge、16个实际文件与本分支源码一致；未绑定私人账号、未访问用户原历史。 |
| 叩问档案/工作区 | 准备 | 新私有 Assistant 数据库、空测试 workspace；原正式档案与历史用户资料不动。D 路需独立实际选择与官方权限。 |
| 首脑密钥 | 阻塞 | 当前环境没有独立 `KOUWEN_FIRST_DEEPSEEK_API_KEY`。不读取或复制 DSH 密钥，不把 key 写进命令行、库或报告。需本人在本机安全配置。 |
| 官 ASR / DSH 云账户 | 待本人 | 新隔离 profile 安装已核，实际登录/服务 readiness、外发范围和费用未验。 |
| 实际原生启动/退出、可逆 C、真人 | 部分 | 原 `_image` 验证通过、真实 GTK `_prepare_native` 和 Web assets 前置通过；独立官方未配对窗口实际启动并有运行进程，已交本人配置后正常退出。尚未实际启动统一配对入口，当前无真实任务模型POST/ASR/截图/输入；拒绝/撤权/Stop、物理测试另记。 |

本轮回归：主控指定 P0 + 原 installed launcher 120/120 软件测试；最终限权配置与选屏定向 7/7；桥接 Node 21项（20过、1跳过）。独立新限权配置下实际 installed factory 负例再次通过，合成首脑擅自提议 D 时，零专业派发、零会话、零原生输入。软件证据不代表真机或云服务结果。

## P0 独立限权入口

新可选 `--native-disable-d` 不改变普通默认 D 功能。启动时不创建 D owner/dispatcher，也不把 D 接收者写进本次范围；真实 V2 manifest 不提供 D new/continue/revise，Host 不接未授权回执，不从旧 D 固定入口回退。开关开启时可不提供任何 DSH workspace/preset（不得伪造 ID）；恢复 D 主链须选择实际 workspace/preset，重新审核范围及官方工具权。**只看/无屏不约束 DSH 工作台自己的工具权限。** P0 不确定工具限制时先禁 D。

完成实际 native artifact 校验、用户选择当前真实显示器 ID/签名后，第一轮只看键盘：
```sh
python3 -m desktop.qa.native_direct_entry --native-list-owner-displays \
  --native-owner-executable <verified> --native-owner-executable-sha256 <verified-sha256>
# 正式测试启动参数见 UNIFIED-OPTIMIZATION-ACCEPTANCE-20261229.md;
# X11 追加 --native-x11-preview --native-display <chosen-id> \
# --native-display-signature <chosen-signature> --native-view-only --native-disable-d
# D禁用时 omit 三个 --native-official-workspace-id/path/agent-preset 参数。
```
不允许自动开麦或测试输入；用户清空屏幕敏感内容并主动审核接收范围/费用后再提交普通问答。随后同限权范围本人主动开麦；D、C 独立放行。未经明确同意不启用额外统计、不持久化录音或图片。

## 回退

不使用仓库清理命令；停本轮独立应用，保存报告并切回已验证构建。原私有成功归档、用户数据库、旧本机工作树均保留。后续证据附独立提交，不自行合入 main。

### 本机交互准备后续

本机专用测试目录留有 `open-official.sh`（独立未配对官工作台）与 `start-p0-keyboard.sh`（只看+禁D、实际指纹、已核 artifact SHA、私有档案、明确用户确认；Key 由本人终端无回显输入，仅在本进程环境，脚本不存储）。`--timings` 作为显式选择，默认关闭；原用户档案及原设计分支仍不触碰。新 profile 原官工作台已经打开供本人配置；只验证新官应用原进程尚运行，未观察用户账号内容，不声称真实配对设备链已开通。未跨越权限前置。不曾上传私有归档、截图、密钥或真实任务材料。

下一个阻塞：本人在本地官方工作台配置账户/模型并正常退出，独立首脑 Key 由本人本机输入，确认 eDP-1 屏幕与接收方后才开始真实限权 A 键盘；ASR、D、C、Stop 与性能均按主控工作单独立推进。
