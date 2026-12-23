# 4.5 准备：DSH 原生持久调度的隔离回环证据

这是独立准备，不是阶段 4.5 验收。基线 e50d4c3604675b63a63ab28a6bfd69b4986ad5ca。
沿用锁定的官方 DeepSeek Harness SDK 0.3.0-rc.4 与 `sdk-minimal` / 原
`desktop.patch.yml`；仅合成用例载入官方
`dsh-storage`、`dsh-storage-json`、`dsh-storage-domain`、`dsh-schedule`。
不开 `dsh-tool-schedule`，不切全量 DSH profile，不注册生产调度员、没有副作用工具；
测试操作者直接调用官方 ScheduleService 的 create/list/view/history/edit，
不是假设模型已执行，不用自研定时器替代官方调度。

## 复现

在具有原 package-lock 安装依赖与 Node 24.22.3+ 兼容版本的隔离目录：

```sh
cd packages/xk-agent
timeout 42s node experiments/native-schedule/run.mjs
```

只使用保留假 key `offline-fixture`，固定 127.0.0.1 随机端口、
原 Team QA fetch/普通 TCP 回环闸（不是 OS 网络沙箱）、私有临时 HOME/SDK
JSON 持久档案，以及进程专用假墙钟偏移（+185 秒，模拟客户端停机后错过三次
60 秒周期；不修改系统时钟，不改官方调度器）。所有原生 SDK 子进程在 test
scope 内启动并正常关闭；独立测试结束仅清其自建临时目录。不能用于真实用户
档案或真实模型。接收器严格最多两个 POST，每个为无图、无工具的虚构文字用例，
model=deepseek-flash、512 输出上限、reasoning off。无真实外发、费用、屏幕、
麦克风或设备操作。

## 已实测（云，Node 24.24.0）

实际 locked SDK 三次启动、同一虚构持久档案、同一确切官方 Session，
两次 SDK 正常关闭后重开；最终整组退出 0。

- 首次 SDK：正常固定合成文字根一次本机 POST；官方持久表创建三条
  每 60 秒提醒，成功暂停一条、删除一条。过时 expectedUpdatedAt 的
  resume 和 delete 均返回 schedule_conflict；仅剩两条，交付历史 0。
- 第二次 SDK：过程假墙钟跨过三次间隔；官方恢复记录仍是两条，
  暂停记录的 updatedAt 不变、历史 0，已删记录不存在。官方 timer/dispatch
  自行把最新一次送给原 Session；该合成接收请求实际到达后人为保持 HTTP
  响应待定，官方 history 已有且仅有 1 条 durable delivery receipt，
  executionActive=true、targetSessionId 核对原根。历史 occurrence 对齐
  180 秒，下一次仍是原周期的 240 秒。然后释放合成文字 SSE 并等待实际
  SDK Session 安静；这才是本机用例收尾。没有补三次历史请求。
- 第三次 SDK：同假钟偏移重启，原记录/同 messageId 的唯一回执保留，
  没有重新提交任何模型请求；随后用读取的最新 CAS 暂停 recurring，
  保留已写的一条历史。最终接收器合计 2 个 POST（seed 1，最新恢复 1），
  拒绝 0。未在原窗启任何调度或模型能力。

首两次执行未通过测试驱动：seed 身份暂存和首阶段报告原误用统一文件名，
第二次 SDK 验证读到了错误测试文件；改成独立 schedule-ids.json 后成功。
不把失败运行计入通过数，也不声称发现官方存储缺陷。此用例用实际官方服务、
实际 JSON storage / Session 持久化、实际 SDK 与本机收件器；不依赖
纯定时模拟产生假成功。

## 接入约束与下一步

官方 Schedule 不是任务已完成的证据。receipt 仅 session inbox 持久交付，
不是模型答复或工具执行；官方还可从旧 receipt 恢复仍在 inbox 的同一
messageId 并唤醒目标 Agent。因此不可直接把本实验 patch 打开在默认生产
桌宠；仅有旧计划、重启、收到消息或达到时间，均不能自动扩展真实模型、
费用/设备/外部工具或恢复执行权限。暂停/删除针对本地未来计划，不得
解释成已撤回既发动作；保留用户可核实历史。

待接：原 Host 一次明确的本地授权与项目/任务/修订/轮次绑定；同一个
原档案只读计划/真实收件状态再归入既有观察账本（只持久脱敏证据、重启
旧运行仍待核实），正确区分暂停、删除、跨项目、失效许可、异常恢复；
先以不连接真实服务的本机目标接通原任务列表/详情和明示重新授权。
尚未证实异常强杀、系统 suspend、日历/DST/其他 recurrence、真实系统
定时运行、真实模型或真实费用边界；不签 4.5 或 R7/验收项。
回退：只移除独立实验目录，本次无生产路径变更。
