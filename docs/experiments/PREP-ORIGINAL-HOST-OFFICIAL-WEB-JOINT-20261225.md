# 原 Host → 官方 DSH Web 同一次委托（2026-12-25）

实际执行的固定树：`37047c980696b7159172ad28b13e581647c9082a` / `53e7802150a90201606fa3b270522ce9513d99ae`。两新增代码 blob 经独立静核：Python `9bf9a9eb86f71396f155465c04eed5d0e7bc21ae`，官方插件 `7023916ec1297be7c6d23e073bb67098a72845b4`。沿用实际安装的官方 DSH 0.3.0-rc.4 锁版完整 Web profile（另见 PREP-OFFICIAL-WEB-SAME-SESSION-PROOF-20261225.md）。开发云没有锁依赖，A 的语法与缺依赖前置检查不是完整执行。

本人机由主控实际运行原脚本，两项全部通过，exit 0，23.898s。第一次工具传输断开没有可核结果；确认无对应遗留进程后只重跑这组合成 QA，不是真 API 重试。

| 固定事实 | 正常完整委托 | 在途模型持有时原任务 Stop |
| --- | --- | --- |
| 原 Capture/Host 接纳、源最终释放 | 完整源 true；1/true | 1/true |
| 原 Host 最终答复 | 1 | 0 |
| 原 Host task/request 与官方唯一实际会话 | sameTaskAndRequest true，officialListed true，actualFollowTerminal true | exactLocalVeto true，lateRejected 1 |
| 官方 Web 私有替身 Messages | 1 尝试、1 验证 | 1 尝试、0 验证 |
| 旧受限 relay Messages | 0 | 0 |
| 整组退出 | true | true |
| 真人设备/实际 provider/GUI 渲染 | 0/0/false | 0/0/false |

命令（使用已装官方锁依赖和 Node 的独立工作树；不装新软件）：

```sh
env -u DEEPSEEK_API_KEY -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY PYTHONDONTWRITEBYTECODE=1 python3 -B -m desktop.qa.native_dsh_official_web_host_probe --node-root <existing-node-root>
```

原合成音源、原完整语段、原 Host、真实原 DshGateway._exchange 与同任务 current/admit/Stop 校验均参与。仅 fixture 用两条匿名私管替换 worker 启动，把请求交给单一官方 Web runtime 的受信插件；用真实官方 SessionController create/prompt/list/follow 和精确 rpcId/turn/end 验证答复，固定合成模型 HTTPS 留在自有数字 127.0.0.1，实际 Web 消息与旧生产 relay 计数分开。没有启动第二 SDK agent。

这是官方完整工作台方向的同任务软件证据，不是生产迁移许可、非真人语音/真服务复验、不代表已实现原生可见 GUI 导航，也未开放 Web standard 工具给叩问。真实官方用户 owner 权限不能当叩问授权；正式 per-session provider、工具、队列清退、留存须分别验证。下一片独立展示同一合成会话的官方原页面，不重做工作台，不泄露官方 token，不复用真实用户 profile。
