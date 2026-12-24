# 异步重绘：仅自有窗口的有界独立读回准备（NOCA P1）

## 基线、动机与当前裁决

从已核 main 21ef4e41acd256cc91af44759da8b1cf55a5ff0f / tree 2e9484e50225710e8be3137e09d1b56f5a3cbc9d 建立独立分支（初始 efbb17c8，主控期间合入接管工程准备，相关原控制/观察文件无差异）。按 START-HERE/CORE R2/R3/R7、TASKS 2.5/2.6 与 [NOCA 固定评估](../NOCA-REUSE-ASSESSMENT-20261224.md)。借鉴 NVIDIA/NOCA [0807956d 的 X11 repaint watch](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/platforms/linux/x11.py) 的有界等待与独立新观测思想，**不采用其全 root DAMAGE 或全屏后裁切**，不复制 Apache 文件、引入运行时、模型、监控服务或依赖。

原 `desktop/control/loop.py:run` 在已提交输入后固定 `pause(.35)`；首次新帧相同即 unverified，不再到模型；若后续请求预算还有且新帧变化，则只给 history 的 pixelsChanged=True/verified=False，另需核验。完成与未知不重发是原硬门，本轮不降。真实应用有异步绘图的可能，但目前尚无本次真实自有窗口延迟实证。先测事实，再决定是否需要扩大纯本地读回窗口。

**本轮云主机没有 Xvfb/xvfb-run。** Debian 13 的唯一独立官方 apt 临时下载 `apt-get download xvfb xserver-common` 返回 100、两包均 Unable to locate package；未改 apt sources、无 sudo、无全局安装，没有任何 X server/桌面创建、共享屏幕、物理输入、音频或 API，也没有连接用户机。不继续尝试恢复云 X11、绝不替代原 guard。以下结果为原控制/观察代码 + 明确内存替身，实际私有 Xvfb 待做；不是 Linux、Win 或 macOS 原生验收。

## 可复用窄夹具

`desktop/qa/owned_repaint_readback.py` 只有显式 `--synthetic` 或 `--private-xvfb` 两入口。原 `control.loop.run`、原 `ForegroundScreen`、原 `OwnedBoundary` 接缝、真实单调时钟及 PNG 生成路径不替代、不改动。它的 apply **明确为一条合成自有程序触发**，不是调用 ForegroundScreen.apply、不产实际输入 receipt、不对真实应用投递任何动作。仅一条程序自己的 Timer 改变虚构格点。第二次决策如被原循环允许，也只是固定本机 ask、验证保留未决，无真实模型。额外的独立观测仅一次，在起点+950ms 尝试，原期限最晚+1350ms、同一 owner/scope/geometry/focus、原 capture_for_review/current、same clock、dispatch 之后且此次采集开始后、非旧帧；无用户/应用输入、不续权限，不更改状态或发第二模型调用。发生 Stop、期限、目标变化即拒额外读回；未知不能当成功。输出只有虚构颜色标记枚举、计数、相对时长，不导出图像、XID、坐标、任何用户数据。

原 `desktop/qa/owned_xvfb_window.py` 仅新增 QA observation_only，默认原行为不改；此试验选 True，不加载/绑定 Xtst、click 拒绝。原 require_private_xvfb 在加载/连接 Xlib 前核真正 xvfb-run 的同用户专属进程、DISPLAY、Xauthority；目标由该程序创建，原 XComposite 只取自己窗口 backing pixmap，前后采集原目标。focus 负例只在真实私有 X server 内创建另一个自己的窗，绝不碰用户窗口或注入输入。Timer 正常 cleanup cancel/join，原 owned window context manager 退出。此入口不挂 Host、DSH、产品 renderer 或原 CLI。未测真实 X11，仍可能存在 compositor/时序区别。

## 现有控制循环 + 真单调时钟/PNG 内存替身测定

    python -B -m desktop.qa.owned_repaint_readback --synthetic

初次完整内存试跑即发现550/800遗漏。随后用真正本地 Event 模拟明确 Stop、证据在timer cleanup后汇总，再跑一次，仍同结论（350.4ms首次550/800均未变，950.2/950.1ms唯一晚读均已变）。归档前云重启清除该临时 checkout，不是 X11 或实际设备执行失败。按同 main 重建已完成文件，修补等待差值取一次的微小负睡眠竞争，最终精确恢复树复验，不再下载 Xvfb。最终测量（毫秒相对于 fixture app trigger；原 capture 时刻是采集起点，paint_done 为替身绘制完成，不是显示器合成帧）：

| 应用预定延迟 | 绘制完成 | 原首次读回采集开始 | 原首次读回 | 原循环结束 | 单次额外新观察 |
|---:|---:|---:|---|---|---|
| 0 | 0.0 | 350.1 | 已变化 | needs_user | 950.1 已变化 |
| 150 | 150.4 | 350.4 | 已变化 | needs_user | 950.2 已变化 |
| 350 | 350.4 | 350.5 | 已变化 | needs_user | 950.1 已变化 |
| 550 | 550.3 | 350.4 | 未变 | unverified | 950.4 已变化 |
| 800 | 800.6 | 350.6 | 未变 | unverified | 950.1 已变化 |
| 不重绘 | 无 | 350.1 | 未变 | unverified | 950.2 未变 |

350ms 时刻临界，另一调度次序可能不同，不以本次通过宣称稳定。0/150/350 三场两个合成决策；550/800/no-change 原循环只第一合成决策，之后无需盲重发。上述6场每场恰1个自有程序事件、3次实际原 ForegroundScreen→OwnedBoundary 内存 PNG 抓取（初始/原读回/附加仅测量），均 0 model/API、0真实输入、0已核实业务结果、0错误。额外三个800ms反例：150ms异步 Stop event、150ms授权期限及模拟失焦永久退休，分别 stopped/stopped/readback_unavailable；各1初始抓取、0后续/额外读图、仅最先一条合成决策/自有事件、0真实输入与模型。该三场后续定时器在退出取消；不能表示真实已发送外部动作可撤回。

确定时钟反例比较同 owner/focus、失焦、替换 owner/代际、撤回与期限，验证原350ms逻辑和缺失 readback 不重复事件，不声称模型/输入效果。专属私有 display guard 无权限反例、observation_only 不加载Xtst/不能 click、late observation 对已退休或撤回源拒且零新像素：

    python -B -m unittest desktop.qa.test_owned_repaint_readback desktop.qa.test_owned_window_readback desktop.qa.test_private_fixture_x11 desktop.control.test_readback_scope desktop.control.test_target_scope -v

原试跑及最终恢复精确源均38项：34通过、4个既有真实 private Xvfb/SDK 必须显式启用的测试 skip；5个新专项全过。没有真实用户窗口/原本机照片/物理操作/DSH或模型 API。

## 未来一次受控私有 Xvfb 实测（仅环境与授权满足后）

以下示范需已有官方签名 Xvfb/xvfb-run/Xauth、libX11/libXcomposite及 Python/Pillow，运行于独立临时父级目录，不提供任意 DISPLAY 或 XID。无须模型、麦或系统输入；不得将普通真实共享桌面环境变量交给它。本次云未执行（Xvfb 缺失）。

    qa=$(mktemp -d)
    chmod 700 "$qa"
    mkdir -m 700 "$qa/home" "$qa/tmp"
    env -i HOME="$qa/home" TMPDIR="$qa/tmp" PATH=/usr/bin:/bin LANG=C.UTF-8 \
      timeout 30s xvfb-run -e "$qa/xvfb-error" -a -s '-screen 0 800x600x24 -nolisten tcp' \
      /usr/bin/python3 -B -m desktop.qa.owned_repaint_readback --private-xvfb

从当前仓库根执行，xvfb-run 必须是试验 Python 的已核真实父级；私有证据缺失时不会连接；如使用已有官方签名临时解包版本则仅明确其私有 PATH，不能绕 guard。退出后清理该次新建临时目录。独立复验需记录实际 paint 与获取 XComposite backing 的起止及目标身份/FocusOut、正常6场与3负例、无 native input/重发/API；仍不等于真实外部业务完成、用户界面交互、平台正式验收。若失败则记录拒因或真实未验，不靠降低 owner/新图门或改系统设置绕开。

只有真实自有 Xvfb/独立新图证实存在有价值的遗漏后，才评估原 loop 仅对**已知一次提交且首次未见变化**的同一仍有效目标，再做至多1–2次有界本机新观察。新的样本也只能候选变化而非成功；读图用原 fresh authority，限额不延长、到期/Stop/失焦/输入未知立即不再读，不重复原动作、不给新权限，原最终独立核验、未决与气泡一致性保留。不要为此增加第三方全屏重绘监听。回滚此分支仅移除独立 runner、回归及档案、QA-only Window flag；原生产读回/Host/语音/真实输入均未改。未签2.5/2.6，未合 main/发布。
