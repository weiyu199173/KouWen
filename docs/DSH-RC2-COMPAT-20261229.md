# DSH 0.4.0-rc.2 灰度兼容候选（独立，不切换已配置的真人测试环境）

2026-12-29 北京时间 19:06 官方 Linux stable 更新源发布 0.4.0-rc.2，stagingPercentage: 10。核对时 GitHub Releases 仍显示 rc.1。此处按官方更新源真实包确认，而非推测所有用户已收到更新。承接 rc.1 真机准备记录 9cf48f73117b37090cf669d5ae98bcc2ade1f850。

- [官方稳定通道](https://download.deepseek.com/dsh-desk/feeds/linux-x64/stable-linux.yml) 与 [rc.2 官包](https://download.deepseek.com/dsh-desk/bin/linux-x64/stable/deepseek-harness-0.4.0-rc.2-linux-x86_64.AppImage)：411,680,540 bytes，SHA512 1797e5c180b5e4508c43924aa700b4ac83036ace7602ef42fa205e1e9b883be7e6348bcce13f1dc71626b1dc097264b186e85b45a5dccdbfd941c5ca112e8967，本人目标机独立下载校验通过；真实 CLI 0.4.0-rc.2，Node 24.22.3。
- 实际两版官包内 18 个模块的 lib/index.js SHA256 全部相同（ASR/provider/auth、Session Controller、LLM、API key/account、Session store/data、agent/loop、workspace、default model、Cordis 与 Loader）。因此仅更新精确包、版本与插件 engines 锁；不放宽源码指纹、范围授权或首决策，不更换模型。考虑原 rc.1 历史，既有测试文件名、环境变量 XK_DSH_RC1_ASAR_MODULES 保留，实际候选严格断言 rc.2 版本。
- 插件 0.1.0-preview.9，包 SHA256 408e0501d988d38682a5f663d1a4d3800195acef3a58f1c56b5ef4215a628cb3，候选解包仅用于软件 fixture，未安装进用户已配置 rc.1 档案。
- 目标机软件回归：精确官包检查接受 rc.2 且拒绝 rc.1；五项真实官 SDK fixtures 通过；Node 24 测试 23 通过、1 既有跳过；官 ASR 合成 WAV 场景五项全部通过，实际 Cordis Loader + 候选插件测试一项通过。Host 联合 111 项，108 通过、3 跳过；初次四项错误因 Node 不在 PATH 与测试模块不在 PYTHONPATH，补全路径后完整重跑通过，不修改标准。
- rc.1 已配置的人机测试环境保留，不在灰度期间擅自迁移 API key、配置、启动入口。rc.2 新 profile 安装和实际配对未发生；真人键盘、语音、视觉及性能仍待实测。主线、历史 Stage 9 与其他分支未修改。
