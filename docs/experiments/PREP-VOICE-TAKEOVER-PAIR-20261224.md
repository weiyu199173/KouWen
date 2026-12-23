# 原生双窗配对视觉演练（未接管）

以最新已合 main [ffcf767](https://github.com/weiyu199173/KouWen/commit/ffcf7673f8e3d947909bd202d001bc9332bacf96) 为基线，保留负责人已经确认的原小黑洞、共同气泡流、设置、权限与验收文档。独立摘入 [C 岗透明屏缘 V3 完整冻结 c78a6409](https://github.com/weiyu199173/KouWen/tree/c78a6409f2f729284f24d51e3a1d804d9f32b2dc/desktop/qa) 中五个 QA 文件及[单项说明](PREP-VOICE-TAKEOVER-HALO-V3-20261224.md)，没有用旧分支覆盖 main。新增入口仅用于同机视觉评审，**不是在实际操控电脑**：

```sh
/usr/bin/python3 -B -m desktop.qa.takeover_pair_native
```

在已登录、具 RGBA 与 XShape 的 Linux X11/XWayland 图形桌面，原有 GTK/WebKit 桌宠壳加载真正的现有 UI、已有19幅角色素材及相应状态动效；另一窗用 C 独立原型生成透明边界流光和顶部提示。保留中间透明、不对真实桌面拍照/取像，不调整系统合成器、桌面配置或用户档案。同用一次**合成**单调时间窗，5秒准备后18秒依次演示聆听(0–3s)、操作态(3–11s)、待确认(11–14s)、暂停(14–16s)、操作态(16–18s)，原宠通过原有 phase 映射呈现，光场通过同一 stage_at 代码。顶部明确标记演示、未接管；两窗独立原生调度可能有页面轮询/渲染延迟，不承诺每帧同步。准备阶段原宠闲置、屏缘透明，无虚假操作中提示。

普通生产 desktop.host 不接这种状态，也没有开启此夹具的参数：专用临时 SQLite 档案、新建只读 Host、原本机回环 /api/state 投影，不提供任务ID或成功效果回执；专用 Handler 在所有 POST 派发前直接409拒绝并计数，绝不调用工具、模型、设备、真实声源/屏采或系统输入。配对进程仅继承必要原生显示及语言环境，不把环境中的任意 API 密钥/模型端点传入子进程。父进程共同拥有两组独立子进程和临时目录，在共同绝对截止时间结束，任一窗提前关掉、出错或 Ctrl+C/SIGTERM 时共同退出；对自己的存活组有界终止与收回，正常无需强杀。原生宠的独立定时器和 halo 自己的截止也会在监督者失联时停止演练。退出不保留真实用户档案或模拟任务历史。若平台拒绝所需窗口/透明/穿透，不假冒浏览器或真正接管。

限定工程回归（云，无真实显示）：

- `python3 -B -m unittest -v desktop.qa.test_takeover_pair_native desktop.qa.test_takeover_halo_native` 8/8（配对5＋透明3）：共同阶段边界，实际本机回环5种命令全部拒绝（text、voice_capture、dsh_preview_start、dsh_scope_grant、stop），原无任务/模型/声音/设备执行器生效事实不变，父子启动相同 start/deadline，最小子进程环境不传模拟密钥，早退保护，两个自建的短睡眠测试进程组及时回收。这里的进程测试不是 WebKit 全树实机退出证据。
- `node --test desktop/qa/test_takeover_halo.cjs` 7/7：纯生成纹理及透明安静中间、阶段均未接管、原 recessed 顶部凹陷与粒子、减少动效；不是 GPU/物理屏幕测试。
- Linux 实际 GNOME/XWayland 上的同开视觉、同步时间、真正全穿透与两个窗口共同退出由独立验证和本人观察另记；未调用真实语音、屏幕模型或控制设备。阶段2.2仍红、2.3/2.6未签、R7不改变；本实验不进入普通主线。

如需复看只运行此 QA 入口，退出仅关闭演示创建的窗口；不用真实账号、密钥或私有素材。回退不采纳独立预览分支即可。
