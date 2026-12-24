# 原官方 Desktop 本地插件安装与启动证据

2026-12-25：官方 Linux x64 0.4.0-alpha.1 实物 SHA512 已独立核对，实际 build 30555dc7f7cc1e0e88573621ef7839e155cd7deb（非公开 release tag），本人此前已看到官 App、本人确认正常正式原版 Key 登录及 API 任务成功。以下合成安装与该用户正式 profile 完全隔离。

- c32322ac6732bc53ea4ef212716937d40bf85d0b / tree bdc22fb4ecab2ff42653320bdb58e0d09f4067db，preview.1 七文件本地 tgz 9946B SHA256 8e03d9b0b1558ba5f0f39a66fd426db38ffac42148708d5be0732fca5aa0f278，A/B 独立纯测5/5；本人机真实官方 bundled CLI 版本准确，独立新空白无Key profile 先由实际官 App 初始化，随后实际 `dsh plugin --profile desktop add <absolute tgz> --offline --ignore-scripts`，外层 only-lo bwrap，exit0。实际安装 dependency、selected bundle、exact manifest 三项 true。
- 该隔离 profile 冷启动22s有界、实际 exit124，固定 log host_start_failure=false、sandbox_fallback=false、plugin_error_observed=false。只证明未见这些启动错误，不宣称活动授权 preset 或模型调用通过；bridge 默认禁用。用户正式 profile 未触碰。
- 之前独立合成官方 Desktop 同原Host任务一次（fbd8，1/1 36.002s，真实官方 session/turn、替身M1、原Host回执1、0真实API/设备），非本地正式插件安装后真实API闭环。此前 f92握手失败保留。用户要求后续不反复弹新的临时窗口，正式验证直接使用本人已登录官 App 与同一现有 profile。
