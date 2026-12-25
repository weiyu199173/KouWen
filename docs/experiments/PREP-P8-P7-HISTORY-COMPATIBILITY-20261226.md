# P8 双句候选与 P7 联合树的局部兼容复核（不替换默认）

**本次仅工程兼容核对，未接通或部署 P8。** 联合基线 [dd1edfeed](https://github.com/weiyu199173/KouWen/tree/dd1edfeed790cdb83a570624f29b79375bfa8dff) / tree `f76e575eb6ab5c4b32fe318c6ca47536b74fe343`，P8 双句源 [ec4eb7b](https://github.com/weiyu199173/KouWen/tree/ec4eb7b797f97316db986e6631165544ab5fd758) / tree `d7c8c8f25e5f7b27d090b61ad0fbbf8a40e73e4a`，其隔离 Desktop runner [72c1098](https://github.com/weiyu199173/KouWen/tree/72c109853b0fe34c6ca0bf435b8431f329dc8a12) / tree `fc91557ab1f4a8d419fb91f3f487fea6ffed5fca`。共享历史基线 [046a4d9](https://github.com/weiyu199173/KouWen/tree/046a4d9aab7704236167b69088def921720ba0e6)。

## 真实差量：不改默认 P7

- 原 P8 明确另设 `OfficialRevisionDesktopLink`、`RevisionSpeechPair` 和 `RevisionHostBinding`，只准独立 software fixture；原 P7 exact class 与单句入口不允许该模式。P8 JS activation 只认固定本机 fixture origin、专用 env 标记及非普通 voice preview。
- P8 和 P7 在同一个插件目录使用不同 package version。P8 在模块顶层改变 `inject`（新增 `typertGateway`），还修改原 request/wire fence；不能因为专用 env 分支仍关闭就断言默认旧包不变。**不将 P8 覆盖联合树的 P7 包**，不替换现有部署或凭已知旧测试扩大真实功能。
- 72c runner 的 `_source_archive` 只读取该版本已跟踪源码、固定插件包；原外层 preflight 保持独立临时 profile、私有 Xvfb、隔离网络、严格官方 AppImage 和 P8 包哈希，不允许降级到普通桌面。未运行应用或安装过程。当前隔离云未提供固定 AppImage，缺 Xvfb；因此旧 runner 的实际安装/官方私有 Unix 与当前官方 session 验证尚未执行，不能继续宣称真实可用。
- 实际在临时分离工作树从 dd1edfeed 仅合取 P8 相对 046a4d9 的 Python 差量（`desktop/assistant desktop/host.py desktop/voice`，12 路径），`git apply --3way --index` 无冲突；原 P7 package 目录不改。在此仅作为局部软件复核 overlay，未合代码至本分支或正式 main。合成 `task_history.py` blob `373aad73e2b826a500cf3169f335711cf7670a29`、`desktop/host.py` blob `28956dd852508c658558a4975639c9ab6a18b905`。与 P7 的真实已接受关联路径共存，未放宽 exact type 或修改权限。

## 实际临时 SQLite 与包复验

`task_history.revision_paused` 为原 P8 已有函数；原当前 delegation 的真实 SQLite pause、准确 revision/epoch/project/owner marker、观察行状态独立核验。新 P7 历史两列保持严格由原 `_AcceptedOfficialSession` / exact `OfficialDesktopLink` / 本机原 Observation identity 接纳，只认当前合法原请求 stamp。P8 link 是明确的 `local_fixture`，P8 `session_id` 或转换后的 `sdk_received` 不是 P7 accepted receipt，也不是新官方权限；不能把本机 revision 的普通进度冒同一真实官方会话。**P8 两 revision 的官会话身份为 unknown/NULL**，不加特殊转换/补填，不推断真实会话可导航。

在上述 Python overlay 内真实使用临时虚构 SQLite 的两项检查（2/2，0.053 s）：
1. `reserve_revision_voice_root` 不创建任务；原 `delegation.start(...,source="voice",expected_predecessor=None,_revision_root=reservation)` 后使用 `task_history.begin(...,kind="text",receiver="local_fixture")`；进度后 pause 前 `revision_paused` 拒，实际 pause 确认后允许 withdrawn。原 revise 保同 task_id，revision 2、turn 2；迟到旧 append 拒，第二行真实状态 reply。两行私有列都是 NULL，裸 SID 不能建立关联，forget 清行后旧票不能补写。
2. 若 revision 1 已合法完成 reply，真正暂停及第二次 revise 保留旧 reply；revision 2 观察中经实际 revoke 与 `task_history.stopped` 成为 withdrawn。两行同样 unknown，不把原成功本地历史误改为当前权限。

同时运行该 overlay 上的既有原 P7 HMAC/JSONL/Host/SQLite fixture 两项（2/2，0.157 s，无实际官方 peer），确认原正常 accepted 持久及 forget/新 epoch 的旧回执拒绝：

```sh
python3 -B -m unittest -v \
  desktop.assistant.test_official_session_history.OfficialHistory.test_actual_accepted_current_reply_persisted_but_not_in_public_projection \
  desktop.assistant.test_official_session_history.OfficialHistory.test_accepted_receipt_cannot_restore_new_epoch_or_different_turn
```

另仅从两个已公开版本 `git archive <commit> packages/dsh-companion-bridge` 到分别隔离的临时目录，用原 `pack_local.py` 纯本地确定性打包（不安装/发布/访问网络），实测：
- 联合基线 P7 0.1.0-preview.7：SHA256 `b93630a94129ee617591aaf081201a339a6cdf598c404c0a31ad56de0377e7e6`，与原 P7 完全相同。
- 72c 隔离 P8 0.1.0-preview.8：34358 B、SHA256 `9f72387cda3d1c878cbdcf8d18f4f47c452c5fbed0047f74cd2e5f170e9e505d`，与 runner 原固定锁完全相同。

这些是局部软件兼容证据，**不是** P8 实际官方 App/Unix/第二次真实语音改口、历史精确会话关联或实际导航通过。下一门仍需在另有明确授权的隔离环境取得确切受信官 App/真实 Unix peer/当前官方会话证据；不重做模型/语音替身循环冒进展，不另造授权桥，不修改默认 P7、正式 native 或已有权限。未使用真实设备、用户数据或服务；CORE/R7、56 项状态、main 不改。
