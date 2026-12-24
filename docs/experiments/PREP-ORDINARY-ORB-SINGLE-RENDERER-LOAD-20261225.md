# 普通原黑洞浮球：取消不可见的重复WebGL及待机/几何降载（独立组合）

用户实际反馈：每次开球后风扇明显提速，但官方DSH单独开着没有同样问题（本人现场**定性**对照，不是CPU/GPU测量）。用户已拒显式光学三维预览的外观，普通模式保持其已确认的现有 layered-orb 原素材/动态/点击语义。基最新16fa1a9cee777b882cc09b229ce14b4e4e5fd658（生产edf21f8），先摘入B后继 **307484fb7897b95d542054667a42d34da536c391 / tree6bf70c25e1c86574d8502929e2ffd88581c466f3** 三个完整准确blob（63c3e8e9… linux_overlay.py、6d07a2d…新test、2ba4912d…档），不以B旧树覆盖A/C。再单独叠本性能小片，不动B Linux文件、原图、官设置包、授权/操作逻辑、真实DSH及模型路径。

## 确定源码风险与最窄修复

- 原 index 同时载入 black-hole.js 与 layered-orb.js；visual-refresh.css原 L390 仅 opacity:0 隐藏WebGL画布，原black-hole.js L393–448仍可能在普通模式初始化WebGL、算shader、按64ms idle/48ms活跃定时与rAF绘制，同时原layered-orb.js L441几乎每个rAF（非sleep）执行380×300 Canvas2D整图、面部/盘片cache与渐变；双工作现成代码明确，实际设备有无GL、驱动/温度/CPU份额未知。
- 原 black-hole.js 同时是原唯一姿态计算生产者，不能一删了之。只把原共同 appearance/proximity/phaseAt 曲线提取为同一小函数，并在正常无 data-optics-stage 的原球**完全不进入WebGL prepare/draw**。原phase/近处shy-close/idle 43s sleep/完成820ms happy→satisfied均保；普通姿态仅在实际状态、鼠标或时间边界唤醒，不做同样姿态重复更新。原显式optics页面仍沿已有GL路径，老黑金图层不是新WebGL外观。原appearance cap仅接受实际已见referencePose及可见canvas，兼容原真实orbReady，不声称正常有GPU shader。
- 原2D layer全部素材尺寸/画法/beat及真实当前状态保留，只当稳定calm idle/standby且非拖、非点击起势且已过700ms时，原整个绘制调度改40ms timer再rAF，而非每刷新刷新；活跃、拖动、状态切换与初期动画仍即时rAF，sleep/减少动效原语义、隐藏/pagehide取消、恢复立即真实绘制。没有自动退成静态或换脸，不把测试帧数当实际显示率。
- 原共享 native LAYOUT_BODY 全subtree MutationObserver被每帧无几何用途的目光/盘厚/进度调试attrs唤起。仅忽略原summon确切高频scene/orbit/eye诊断属性，且只在同属性值变化时写，不忽略实际referencePose/drag/style/hidden/childList/transition/resize/其他目标。原B Linux placement/orb splice、输入Shape与透明区域照旧，未改其linux_overlay.py任何行。原 300ms Host/bridge polling（真实状态/停止/提醒/历史）暂不变，避免随意牺牲新鲜性；该轮询及本机数据库/设置小文件读为后续实际测量后才考虑的另一个负载项。

## 实际受控测试与限制

云仍不能作为当前这轮的实际浏览器/用户窗口，本轮通过 V8 隔离直接执行从精确公开源码重构后的原 JS 与同一测试主体中的虚拟16ms时钟、模拟Canvas/DOM/observer，实际断言通过（不创造WebGL真实context、不触主机器件/真实API）。原源码对照执行：正常getContext('webgl')尝试1次（模拟不提供GL，故不等同实际shader成功）；原稳定idle 1秒63次paint；诊断attrs1次几何读。新源码实际执行：普通GL尝试 **0**、显式optics模拟尝试1；正常idle→sleep阶段2次回调、近处原shy→close→calm、完成/忙/实际聆听/acting/standby/减少动效断言通过；稳定idle 1秒 **17次paint**（虚拟时钟，非真实FPS）、拖63、实际聆听62、隐藏/pagehide0；原diagnostic属性0次geometry read、真实变更3次，应用B实际LAYOUT_BODY拼接后仍报告exact placement/orb，debug0、有效变更2次原rect读。对应可本机复跑 `node --test desktop/pet/tests/test_orb_load.cjs`。本轮没有实际运行Node命令/原全套或真实浏览器，B原独立14/14及用户之前edf本机Python24/24、JS108/108为历史基线，不冒本次新树整体已经绿。

## 下次本人实机一次对照（尚未做）

保持同一官方DSH已打开且闲置，不开启麦、不提交任务、不改屏幕/系统策略。先让DSH单独保持同等时长（如预热60s、采样60s），再开启正式原球，先记录稳定待机同长度，再按原球实际少量拖/点击；比较同设备之前旧版与新版，尽量固定屏幕亮度/其它应用/电源模式。分别对属于这次已批准官方App及GTK/其WebKitWebProcess/GPU子进程树进行CPU时间差÷墙时间、RSS/PSS（若原有可读）以及GPU/温度/风扇定性记录（设备有可信系统计数才测，不盲装、不拓权限）；分清DSH与宠物，不由风扇直接推出某模块CPU/GPU份额。帧数可按上述纯测试重现或下一受控真实GUI只计无内容的paint、GL调用和geometry次数；不能以虚拟帧数冒硬件。

四项本人看感：①原黑洞主体保持其认可素材、平稳待机与明显活跃转换；②原中心/上下拖及透明区、停止按钮正常；③点击任务键只聚焦同原官App，不重发任务；④官叩问设置页外观保存后同一个球响应，原真实单条任意文字仍可正常提交（真实服务须沿原明确许可/由本人触发）。本轮不打开设备/用户窗口、不开麦、不调用API，不改主线。
